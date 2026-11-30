"""PG18 DBAPI adapter：有界 pool、owner 交易鎖與既有 API 型別邊界。

不執行 DDL、不讀 migration role、不在遠端呼叫外包住領域交易。
qmark 交由 pg8000 原生參數解析器處理，絕不以字串取代資料或 SQL 方言。
"""
from contextlib import closing
from collections.abc import Mapping
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
import queue
import socket
import ssl
import threading
import time

import pg8000
from pg8000 import core
import pg8000.dbapi as driver

from .errors import DomainError
from .schemas import format_decimal

driver.paramstyle = 'qmark'


def legacy_value(value, type_code=None):
    """保留既有 JSON／Decimal／ISO 字串契約，不重算歷史 fingerprint。"""
    if value is None:
        return None
    if type_code in (114, 3802):  # JSON／JSONB 的值由 driver 解碼後再回既有 service 字串介面。
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format_decimal(value)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, memoryview):
        return value.tobytes()
    return value


class Row(Mapping):
    """兼容 dict(row)、row['name'] 及既有單欄 row[0]。"""
    def __init__(self, names, values):
        self.names, self.values = names, tuple(values)
        self.mapping = dict(zip(names, self.values))

    def __getitem__(self, key):
        return self.values[key] if isinstance(key, int) else self.mapping[key]

    def __iter__(self):
        return iter(self.mapping)

    def __len__(self):
        return len(self.mapping)


class Result:
    """交易內即時取回資料並關閉 cursor，避免 pool 留下跨請求游標。"""
    def __init__(self, cursor):
        self.rowcount = cursor.rowcount
        description = cursor.description
        self.rows = [] if description is None else [
            Row(tuple(d[0] for d in description),
                [legacy_value(v, d[1]) for v, d in zip(values, description)])
            for values in cursor.fetchall()]
        self.position = 0

    @classmethod
    def from_context(cls, context):
        result = cls.__new__(cls)
        result.rowcount = context.row_count
        columns = context.columns or ()
        names = tuple(col['name'] for col in columns)
        result.rows = [
            Row(names, [legacy_value(value, col['type_oid']) for value, col in zip(row, columns)])
            for row in context.rows or ()
        ]
        result.position = 0
        return result

    def fetchone(self):
        if self.position == len(self.rows):
            return None
        value = self.rows[self.position]
        self.position += 1
        return value

    def fetchall(self):
        values = self.rows[self.position:]
        self.position = len(self.rows)
        return values

    def __iter__(self):
        return iter(self.fetchall())


def _supports_wire_batch(raw):
    # 私有協定介面僅用在鎖定且已驗證的 driver 版本；傳送前決定是否退回 cursor。
    return (getattr(pg8000, '__version__', None) == '1.31.6' and isinstance(raw, driver.Connection)
            and callable(getattr(getattr(raw, '_sock', None), 'flush', None))
            and all(hasattr(raw, name) for name in ('py_types', '_client_encoding', '_in_transaction', 'autocommit'))
            and callable(getattr(driver, 'convert_paramstyle', None))
            and all(callable(getattr(raw, name, None)) for name in (
                'execute_simple', 'send_QUERY', 'send_PARSE', 'send_DESCRIBE_STATEMENT', 'send_BIND',
                'send_EXECUTE', 'handle_messages',
            ))
            and all(hasattr(core, name) for name in (
                'Context', 'make_params', 'NULL_BYTE', 'SYNC_MSG', '_write', '_flush',
            )))


def _send_query(raw, statement, params):
    # DESCRIBE 提供解碼欄位，BIND 固定使用文字格式，兩者可以和 EXECUTE 一起送出。
    raw.send_PARSE(core.NULL_BYTE, statement, ())
    raw.send_DESCRIBE_STATEMENT(core.NULL_BYTE)
    raw.send_BIND(core.NULL_BYTE, params)
    raw.send_EXECUTE()
    core._write(raw._sock, core.SYNC_MSG)


def _prepare_query(raw, statement, parameters):
    if parameters:
        statement, parameters = driver.convert_paramstyle('qmark', statement, parameters)
    return core.Context(statement), core.make_params(raw.py_types, parameters)


def _batch_size(raw, queries):
    # 保持送出量有界，避免大型結果與尚未送完的查詢同時阻塞 socket。
    encoding = raw._client_encoding
    return sum(len(ctx.statement.encode(encoding)) + 100
               + sum(4 + len(value.encode(encoding)) if value is not None else 4
                     for value in params) for ctx, params in queries)


def _receive_queries(raw, contexts):
    first_error = None
    for context in contexts:
        try:
            raw.handle_messages(context)
        except driver.Error as exc:
            if exc is not context.error:
                raise
            # 伺服器仍會回覆後續 SYNC，必須讀完再 rollback 或歸還連線。
            if first_error is None:
                first_error = exc
    if first_error is not None:
        raise first_error


class Connection:
    def __init__(self, raw):
        self.raw = raw
        self.setup_result = None
        self._final_writes = []
        self._commit_check = None

    def execute(self, statement, parameters=()):
        # 識別字只能由受控程式／驗證過 schema 產生；值始終走 driver bind。
        parameters = tuple(parameters)
        if parameters and _supports_wire_batch(self.raw) and (self.raw._in_transaction or self.raw.autocommit):
            context, params = _prepare_query(self.raw, statement, parameters)
            _send_query(self.raw, context.statement, params)
            core._flush(self.raw._sock)
            self.raw.handle_messages(context)
            return Result.from_context(context)
        with closing(self.raw.cursor()) as cursor:
            cursor.execute(statement, parameters)
            return Result(cursor)

    def execute_batch(self, statements):
        """在同一交易依序送出多個單句 SQL，保留各自的結果及第一個錯誤。"""
        raw = self.raw
        if not _supports_wire_batch(raw) or not raw._in_transaction:
            return [self.execute(sql, params) for sql, params in statements]
        queries = [_prepare_query(raw, sql, params) for sql, params in statements]
        if _batch_size(raw, queries) > 32_768:
            return [self.execute(sql, params) for sql, params in statements]
        if not queries:
            return []
        for context, params in queries:
            _send_query(raw, context.statement, params)
        core._flush(raw._sock)
        _receive_queries(raw, (context for context, _ in queries))
        return [Result.from_context(context) for context, _ in queries]

    def check_on_commit(self, condition, error):
        """可信 SQL 條件成立時，以除零中止同一批次內的 COMMIT。"""
        self._commit_check = (f'SELECT 1 / CASE WHEN {condition} THEN 0 ELSE 1 END', error)

    def commit(self):
        raw = self.raw
        check, error = self._commit_check or (None, None)
        if not _supports_wire_batch(raw):
            self.execute_batch(self._final_writes)
            try:
                if check:
                    self.execute(check)
            except driver.DatabaseError as exc:
                if exc.args and isinstance(exc.args[0], dict) and exc.args[0].get('C') == '22012':
                    raise error from None
                raise
            raw.commit()
            return
        sql = f'{check}; COMMIT' if check else 'COMMIT'
        queries = [_prepare_query(raw, statement, params) for statement, params in self._final_writes]
        if _batch_size(raw, queries) + len(sql) > 32_768:
            self.execute_batch(self._final_writes)
            queries = []
        context = core.Context(sql)
        for write, params in queries:
            _send_query(raw, write.statement, params)
        # Simple query 出錯時略過同一批次的 COMMIT，回到既有 rollback 路徑。
        raw.send_QUERY(sql)
        core._flush(raw._sock)
        try:
            _receive_queries(raw, [write for write, _ in queries] + [context])
        except driver.DatabaseError as exc:
            if check and exc is context.error and exc.args[0].get('C') == '22012':
                raise error from None
            raise


def execute_batch(connection, statements):
    """在 SQLite 沿用相同 SQL 與交易中的逐句執行。"""
    if isinstance(connection, Connection):
        return connection.execute_batch(statements)
    return [connection.execute(sql, params) for sql, params in statements]


def execute_before_commit(connection, statement, parameters):
    """登記交易尾端的寫入，呼叫端在這之後不可依賴該列已可查詢。"""
    if isinstance(connection, Connection):
        connection._final_writes.append((statement, parameters))
    else:
        connection.execute(statement, parameters)


def translated_error(exc):
    """只輸出固定領域碼，不回傳 server detail／SQL／密碼。"""
    info = exc.args[0] if exc.args and isinstance(exc.args[0], dict) else {}
    state, constraint = info.get('C'), info.get('n', '')
    if state == '23505':
        code = 'username_taken' if constraint == 'users_username_key' else 'write_conflict'
        if constraint == 'one_open_goal_per_owner':
            code = 'open_goal_exists'
        return DomainError(409, code, '資料已由另一提交更新，請重新讀取或核對原提交回執。')
    if state in ('40001', '40P01', '55P03', '57014'):
        return DomainError(409, 'transaction_conflict', '交易發生衝突，請沿用原提交代碼重新核對。')
    if state == '42501':
        return DomainError(503, 'database_permission_unavailable', '資料服務權限尚未就緒。')
    return DomainError(503, 'database_unavailable', '資料服務暫時不可用，請保留內容並沿用原提交代碼重試。')


def retryable_connect_error(exc):
    """冷啟動／網路逾時可重試；認證與權限錯誤立即失敗，避免鎖死帳號。"""
    if isinstance(exc, (TimeoutError, ConnectionError, OSError, BrokenPipeError)):
        return True
    info = exc.args[0] if exc.args and isinstance(exc.args[0], dict) else {}
    state = str(info.get('C', '') or '')
    if state in ('28P01', '28000', '3D000', '26712', '42501'):
        return False
    message = ' '.join(str(part).lower() for part in exc.args)
    if any(token in message for token in ('password', 'authentication', 'permission denied', 'ssl')):
        # 密碼／TLS 設定錯誤重試沒有幫助。
        if 'starting up' not in message and 'timeout' not in message and 'temporarily' not in message:
            return False
    if any(token in message for token in ('timed out', 'timeout', 'starting up', 'connection refused',
                                          'temporarily unavailable', 'compute is not available',
                                          'connection reset', 'server closed the connection')):
        return True
    return isinstance(exc, (driver.InterfaceError, driver.OperationalError))


def stale_checkout_error(exc):
    """取出池內連線並開始交易時，這類錯誤代表連線已斷，應丟棄並重連。"""
    return isinstance(exc, (driver.Error, OSError, EOFError, BrokenPipeError, TimeoutError, ConnectionError))


def stale_connection_error(exc):
    """交易進行中的連線／介面錯誤；SQL 衝突不可因此把健康連線丟棄。"""
    if isinstance(exc, (OSError, EOFError, BrokenPipeError, TimeoutError, ConnectionError)):
        return True
    if isinstance(exc, (driver.InterfaceError, driver.OperationalError)):
        return True
    if isinstance(exc, driver.Error):
        message = ' '.join(str(part).lower() for part in exc.args)
        tokens = ('connection', 'closed', 'broken pipe', 'eof', 'timed out', 'timeout',
                  'reset', 'not available', 'starting up', 'terminated', 'server closed')
        if any(token in message for token in tokens):
            info = exc.args[0] if exc.args and isinstance(exc.args[0], dict) else {}
            state = str(info.get('C', '') or '')
            if state not in ('23505', '40001', '40P01', '55P03', '57014', '42501'):
                return True
    return False



POOLED_PROBE_TIMEOUT = 1.0  # 池內連線若已死，必須在一秒內放棄，不可沿用 20 秒連線逾時。
DISCARD_SOCKET_TIMEOUT = 0.2


def set_socket_timeout(raw, seconds):
    """調整 pg8000 底層 TCP 逾時；測試或非 pg8000 連線沒有 _usock 時略過。"""
    usock = getattr(raw, '_usock', None)
    if usock is not None:
        usock.settimeout(seconds)


class PostgresDatabase:
    backend = 'postgresql'

    def __init__(self, settings, connector_factory=None):
        self.settings = settings
        self._available = queue.LifoQueue()
        self._slots = threading.BoundedSemaphore(settings.pool_size)
        self._mutex = threading.Lock()
        self._connector = None
        self._connector_openers = 0
        self._connector_factory = connector_factory
        self._closed = False

    def _connect_tcp(self):
        """遠端主機（含 Neon）在計算叢集從零喚醒時重試；認證失敗不重試。"""
        s = self.settings
        local = s.db_host in ('127.0.0.1', 'localhost', '::1')
        ssl_context = False if s.pg_tls == 'disable' or (local and s.pg_tls == 'auto') else ssl.create_default_context()
        attempts = max(1, int(s.connect_attempts))
        last = None
        for index in range(attempts):
            try:
                return driver.connect(user=s.db_user, password=s.db_password,
                                      database=s.db_name, host=s.db_host, port=s.db_port,
                                      ssl_context=ssl_context, timeout=s.connect_timeout,
                                      application_name='lifeworld-api')
            except Exception as exc:
                last = exc
                if not retryable_connect_error(exc) or index == attempts - 1:
                    raise
                time.sleep(min(2 ** index, 8))
        raise last

    def _discard(self, raw):
        """關閉已失效連線；先縮短 socket 逾時，避免對已休眠的 Neon 連線寫 Terminate 時卡住。"""
        if raw is None:
            return
        try:
            set_socket_timeout(raw, DISCARD_SOCKET_TIMEOUT)
        except Exception:
            pass
        try:
            raw.close()
        except Exception:
            usock = getattr(raw, '_usock', None)
            if usock is not None:
                try:
                    usock.close()
                except Exception:
                    pass
                try:
                    raw._usock = None
                    raw._sock = None
                except Exception:
                    pass

    def _restore_query_timeout(self, raw):
        timeout = getattr(self.settings, 'connect_timeout', 20) or 20
        try:
            set_socket_timeout(raw, max(float(timeout), 15.0))
        except Exception:
            pass

    def _put_available(self, raw):
        self._available.put((raw, time.monotonic()))

    def _take_available(self):
        """取出未過期的池內連線；閒置過久者關閉後略過，避免沿用 Neon 休眠後的死連線。"""
        while True:
            try:
                item = self._available.get_nowait()
            except queue.Empty:
                return None
            raw, last_used = item
            idle_limit = getattr(self.settings, 'pool_idle_evict_seconds', 180)
            if time.monotonic() - last_used >= idle_limit:
                self._discard(raw)
                continue
            return raw

    def _open_for_request(self):
        try:
            return self._open()
        except Exception:
            # ADC／網路／TLS／版本錯誤也不把 provider detail 傳給呼叫端。
            raise DomainError(503, 'database_unavailable', '資料服務連線尚未就緒。') from None

    def _begin(self, raw, write, owner, setup):
        c = Connection(raw)
        fast = _supports_wire_batch(raw)
        if write:
            namespace = self.settings.db_schema + '\0' + (owner or 'identity')
            key = int.from_bytes(hashlib.sha256(namespace.encode()).digest()[:8], 'big', signed=True)
            # 跨程序繼續使用同一個有號 64 位整數鎖鍵。先拿鎖，後續查詢才取新快照。
            sql = f'BEGIN ISOLATION LEVEL READ COMMITTED; SELECT pg_advisory_xact_lock({key})'
            if not fast:
                c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                c.execute('SELECT pg_advisory_xact_lock(?)', (key,))
        else:
            sql = 'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY'
            if not fast:
                c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        if setup and fast:
            # setup 是受控的唯讀目錄查詢，與 BEGIN 一起送出，各自接收欄位及交易狀態。
            raw.send_QUERY(sql)
            raw.send_QUERY(setup)
            core._flush(raw._sock)
            result = core.Context(setup)
            _receive_queries(raw, (core.Context(sql), result))
            c.setup_result = Result.from_context(result)
        elif fast:
            raw.execute_simple(sql)
        elif setup:
            c.setup_result = c.execute(setup)
        return c

    def _open(self):
        """TCP 僅是明確模式；cloud_sql 只在首次取連線時才取得 ADC。"""
        s = self.settings
        if s.connection_mode == 'tcp':
            raw = self._connect_tcp()
        else:
            with self._mutex:
                # shutdown 後不得再建立 Connector；與 close 共用同一判定鎖。
                if self._closed:
                    raise DomainError(503, 'database_unavailable', '資料服務已關閉。')
                if self._connector is None:
                    if self._connector_factory is None:
                        from google.cloud.sql.connector import Connector
                        self._connector_factory = Connector
                    # 使用執行服務的 ADC；不接受 SA JSON、不切到 public IP。
                    self._connector = self._connector_factory(ip_type='private', refresh_strategy='lazy', timeout=s.pool_timeout)
                # close 可摘除共享欄位，開啟中的操作仍持有明確的物件參照。
                connector = self._connector
                self._connector_openers += 1
            raw, opening_failed = None, False
            try:
                raw = connector.connect(s.instance_connection_name, 'pg8000',
                                        user=s.db_user, password=s.db_password, db=s.db_name)
            except BaseException:
                opening_failed = True
                raise
            finally:
                # close 不等網路；最後一個 opener 在 provider 呼叫結束後接手清理。
                cleanup = None
                with self._mutex:
                    self._connector_openers -= 1
                    if self._closed and self._connector_openers == 0:
                        cleanup, self._connector = self._connector, None
                if cleanup is not None:
                    try:
                        cleanup.close()
                    except BaseException:
                        # 未返回的 raw 尚無外層 finally 負責，必須在此避免遺失。
                        if raw is not None:
                            try:
                                raw.close()
                            except BaseException:
                                pass  # 保留較早的 Connector 清理錯誤。
                        if not opening_failed:
                            raise
                        # provider 原始錯誤優先；不讓後續清理覆蓋它。

        try:
            raw.autocommit = True
            with closing(raw.cursor()) as cursor:
                cursor.execute('SHOW server_version_num')
                if int(cursor.fetchone()[0]) // 10000 != 18:
                    raise ValueError('PostgreSQL 18 required')
                cursor.execute("SELECT set_config('search_path', ?, false)", (f'"{s.db_schema}",pg_catalog',))
                cursor.execute("SET TIME ZONE 'UTC'")
                cursor.execute("SET lock_timeout = '5s'")
                cursor.execute("SET statement_timeout = '15s'")
            raw.autocommit = False
            return raw
        except BaseException:
            raw.close()
            raise

    def read_one(self, statement, parameters):
        """一條唯讀查詢使用自己的隱式快照，仍沿用 pool 的失效連線處理。"""
        def read(raw):
            raw.autocommit = True
            try:
                return Connection(raw).execute(statement, parameters).fetchone()
            finally:
                raw.autocommit = False

        with self._connection(read) as row:
            return row

    def connect(self, write=False, owner=None, *, setup=None):
        """同 owner 的寫交易跨執行個體序列化；不同 owner 可並行。

        先取得 advisory lock 才讀 revision／request receipt。每個 statement
        使用 READ COMMITTED 的新快照，等待鎖後不沿用過期資料。
        """
        return self._connection(lambda raw: self._begin(raw, write, owner, setup), transaction=True)

    @contextmanager
    def _connection(self, start, transaction=False):
        if not self._slots.acquire(timeout=self.settings.pool_timeout):
            raise DomainError(503, 'database_busy', '資料服務忙碌，請稍後重試。')
        raw, reusable = None, True
        try:
            if self._closed:
                raise DomainError(503, 'database_unavailable', '資料服務已關閉。')
            pooled = self._take_available()
            from_pool = pooled is not None
            raw = pooled if from_pool else self._open_for_request()
            # 開連線可能阻塞；回來後重新確認是否仍接受新交易。
            with self._mutex:
                if self._closed:
                    raise DomainError(503, 'database_unavailable', '資料服務已關閉。')
            try:
                if from_pool:
                    try:
                        set_socket_timeout(raw, POOLED_PROBE_TIMEOUT)
                    except Exception:
                        pass
                result = start(raw)
                if from_pool:
                    self._restore_query_timeout(raw)
            except Exception as exc:
                if from_pool and (stale_checkout_error(exc) if transaction else stale_connection_error(exc)):
                    # Neon 休眠後池內連線已死：絕不可歸還，改開新連線再開始交易。
                    dead, raw = raw, None
                    self._discard(dead)
                    raw = self._open_for_request()
                    with self._mutex:
                        if self._closed:
                            raise DomainError(503, 'database_unavailable', '資料服務已關閉。')
                    result = start(raw)
                    self._restore_query_timeout(raw)
                else:
                    raise
            yield result
            if transaction:
                result.commit()
        except BaseException as exc:
            if raw is not None:
                try:
                    if _supports_wire_batch(raw) and raw._in_transaction:
                        raw.execute_simple('ROLLBACK')
                    else:
                        raw.rollback()
                except Exception:
                    reusable = False
                if stale_connection_error(exc):
                    reusable = False
            if isinstance(exc, driver.Error):
                raise translated_error(exc) from None
            raise
        finally:
            try:
                if raw is not None:
                    # 歸還與 shutdown 摘取共用短鎖，避免 close 返回後再入池。
                    with self._mutex:
                        returned = reusable and not self._closed
                        if returned:
                            self._put_available(raw)
                    # driver 清理可能阻塞或回呼；不可持有 pool 鎖。
                    # close 例外仍須在歸還名額後傳出，避免清理失敗被吞掉。
                    if not returned:
                        raw.close()
            finally:
                # 清理失敗仍須歸還名額；壞連線不可入pool，也不能讓close例外耗盡容量。
                self._slots.release()

    @staticmethod
    def audit_column(table):
        if table not in ('goal_reviews', 'story_history'):
            raise ValueError('Unknown audit table')
        return 'audit_seq'

    def check_ready(self):
        with self.connect() as connection:
            connection.execute('SELECT id FROM users LIMIT 0')
            connection.execute('SELECT id FROM goals LIMIT 0')

    def close(self):
        # 只同步停止歸還及摘取 idle 資源；不等待 active 借用者退出。
        with self._mutex:
            self._closed = True
            pending = []
            while True:
                try:
                    item = self._available.get_nowait()
                except queue.Empty:
                    break
                pending.append(item[0] if isinstance(item, tuple) else item)
            if self._connector is not None and self._connector_openers == 0:
                pending.append(self._connector)
                # 在鎖內移交清理責任，重複／並行 close 不得重領同一資源。
                self._connector = None
        first_error = None
        for resource in pending:
            try:
                resource.close()
            except BaseException as exc:
                # 每個資源都嘗試清理；保留首錯，不讓後續錯誤遮蔽它。
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error
