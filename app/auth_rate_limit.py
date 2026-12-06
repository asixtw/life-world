"""DB共用限流與Alpha配額；識別經HMAC，不讀取或記錄憑證。"""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import hashlib
import hmac
import ipaddress
import logging
import re
from .errors import DomainError
from .media import is_multipart_upload
from .postgres import execute_batch

log=logging.getLogger(__name__)
TAIPEI = ZoneInfo('Asia/Taipei')
DAILY_WRITE_ERRORS = {
    'alpha_writes_total': ('alpha_global_daily_limit', '今天全站的寫入次數已用完'),
    'alpha_owner_writes': ('alpha_owner_daily_limit', '你今天的寫入次數已用完'),
}


def _bucket_window(now, scope, seconds, capacity):
    # 來源桶共用 scope，但有獨立 key，且維持滾動秒數視窗。
    if capacity and scope in DAILY_WRITE_ERRORS:
        midnight = now.astimezone(TAIPEI).replace(hour=0, minute=0, second=0, microsecond=0)
        # 台北午夜是日期標記，舊版白天時間與不同日期的標記都在首次寫入時重設。
        marker = midnight.astimezone(timezone.utc)
        return marker, marker, '<>'
    return now, (now - timedelta(seconds=seconds) if seconds is not None else None), '<='


def _capacity_error(scope):
    if scope in DAILY_WRITE_ERRORS:
        code, message = DAILY_WRITE_ERRORS[scope]
        log.warning('Alpha daily write quota exhausted: %s', scope)
        return DomainError(409, code, message + '，明天會重新計算；已保存內容仍可查看。')
    return DomainError(409, 'alpha_capacity_reached', '本輪 Alpha 測試額度已滿；已保存內容仍可查看，請留意後續開放。')


@contextmanager
def receipt_write(db, owner):
    """共用寫交易。呼叫端核對收據後，僅在新寫入前呼叫 charge。"""
    if isinstance(db, AlphaDatabase):
        with db.receipt_write(owner) as transaction:
            yield transaction
    else:
        with db.connect(write=True, owner=owner) as c:
            yield c, lambda: None


def protection_unavailable():
    return DomainError(503,'auth_protection_unavailable','登入保護暫時不可用，請保留內容並稍後重試。')


class AuthRateLimiter:
    """傳入同一寫交易；錯誤以值回傳，使登入失敗記次可先提交再回401。"""
    def __init__(self, settings, clock):
        self.settings,self.clock=settings,clock
        self.backend='sqlite'

    @property
    def enabled(self):
        return self.settings.auth_rate_enabled or self.settings.access_mode=='public_alpha'

    def ready(self,db):
        if not self.enabled:return
        self._check_config()
        try:
            with db.connect() as c:c.execute('SELECT scope,key_hash,window_started_at,attempts FROM auth_rate_buckets LIMIT 0')
        except Exception:raise protection_unavailable() from None

    def _check_config(self):
        s=self.settings
        if (len(s.auth_rate_secret.encode())<32 or s.auth_source_mode=='unconfigured'
                or (s.auth_source_mode=='proxy' and not s.auth_trusted_proxies)):
            raise protection_unavailable()

    def source(self,request):
        """僅原始peer直連或已明確信任的代理鏈；不接受任意最左XFF。"""
        self._check_config()
        if self.settings.auth_source_mode=='iap':
            subject=getattr(request.state,'lw_iap_subject',None)
            if not isinstance(subject,str) or not subject.startswith('iap:https://cloud.google.com/iap:'):raise protection_unavailable()
            return subject
        # 初期公開共用嚴格來源桶：不用XFF／IP猜測，攻擊者不能偽造標頭取得新額度。
        # 犧牲尖峰可用性換取保守總額保護；Owner與全域寫入／AI額度仍各自執行。
        if self.settings.auth_source_mode=='shared':return 'public-shared-source'
        try:
            peer=ipaddress.ip_address(request.client.host)
            def canonical(ip):return str(ip.ipv4_mapped or ip) if isinstance(ip,ipaddress.IPv6Address) else str(ip)
            if self.settings.auth_source_mode=='direct':return canonical(peer)
            networks=[ipaddress.ip_network(n) for n in self.settings.auth_trusted_proxies]
            def trusted(ip):return any(ip in net for net in networks)
            if not trusted(peer):raise ValueError('untrusted peer')
            values=request.headers.getlist('x-forwarded-for')
            if len(values)!=1 or len(values[0])>2048:raise ValueError('invalid chain')
            chain=[ipaddress.ip_address(v.strip()) for v in values[0].split(',')]
            if len(chain)>16:raise ValueError('long chain')
            while chain and trusted(chain[-1]):chain.pop()
            if not chain:raise ValueError('no source')
            return canonical(chain[-1])
        except (ValueError,AttributeError):raise protection_unavailable() from None

    def _bucket_key(self, scope, identifier):
        return hmac.new(self.settings.auth_rate_secret.encode(),
                        (scope+'\0'+identifier).encode(), hashlib.sha256).hexdigest()

    def take(self,c,scope,identifier,limit,seconds=None,capacity=False):
        """列鎖／SQLite寫鎖包住首次插入及門檻，拒絕不延長首次起算視窗。"""
        if self.backend == 'postgresql':
            return self.take_many(c, [(scope, identifier, limit, seconds, capacity)])
        now=self.clock().astimezone(timezone.utc)
        key = self._bucket_key(scope, identifier)
        window_start, cutoff, comparison = _bucket_window(now, scope, seconds, capacity)
        c.execute('INSERT INTO auth_rate_buckets(scope,key_hash,window_started_at,attempts) VALUES (?,?,?,0) ON CONFLICT(scope,key_hash) DO NOTHING',(scope,key,window_start.isoformat()))
        row=c.execute('SELECT window_started_at,attempts FROM auth_rate_buckets WHERE scope=? AND key_hash=?',(scope,key)).fetchone()
        started=datetime.fromisoformat(row['window_started_at'])
        used=row['attempts']
        if cutoff is not None and (started != cutoff if comparison == '<>' else started <= cutoff):
            started, used = window_start, 0
        if used>=limit:
            if capacity:return _capacity_error(scope)
            error=DomainError(429,'rate_limited','操作過於頻繁，請稍後再試。')
            error.headers={'X-RateLimit-Scope':scope,'Retry-After':str(max(1,int(seconds-(now-started).total_seconds()+.999))), 'Cache-Control':'no-store'}
            return error
        c.execute('UPDATE auth_rate_buckets SET window_started_at=?,attempts=? WHERE scope=? AND key_hash=?',(started.isoformat(),used+1,scope,key))
        return None

    def take_many(self, c, rules):
        """按原順序記次，第一個拒絕之後的桶不變更。"""
        if self.backend != 'postgresql':
            for rule in rules:
                error = self.take(c, *rule)
                if error:
                    return error
            return None
        return self._take_postgres(c, rules)[1]

    def _take_postgres(self, c, rules, before=()):
        """可在同一趟先讀取容量快照，再依序核發桶額度。"""
        now = self.clock().astimezone(timezone.utc)
        ctes, checks, parameters, keys = [], [], [], []
        for index, (scope, identifier, limit, seconds, capacity) in enumerate(rules):
            key = self._bucket_key(scope, identifier)
            keys.append(key)
            window_start, cutoff, comparison = _bucket_window(now, scope, seconds, capacity)
            cutoff = cutoff.isoformat() if cutoff is not None else None
            guard = f'WHERE EXISTS (SELECT 1 FROM bucket_{index-1})' if index else ''
            # UPSERT 在同一列鎖上比較期限與計數，首筆競爭及已存在的桶共用一條路徑。
            ctes.append(f"""bucket_{index} AS (
                INSERT INTO auth_rate_buckets AS b(scope,key_hash,window_started_at,attempts)
                SELECT ?::text, ?::text, ?::timestamptz, 1 {guard}
                ON CONFLICT (scope,key_hash) DO UPDATE SET
                    window_started_at=CASE WHEN b.window_started_at{comparison}?::timestamptz
                        THEN excluded.window_started_at ELSE b.window_started_at END,
                    attempts=CASE WHEN b.window_started_at{comparison}?::timestamptz THEN 1 ELSE b.attempts+1 END
                WHERE b.window_started_at{comparison}?::timestamptz OR b.attempts<?::integer
                RETURNING 1)""")
            checks.append(f'EXISTS (SELECT 1 FROM bucket_{index})')
            parameters.extend((scope, key, window_start.isoformat(), cutoff, cutoff, cutoff, limit))
        sql = 'WITH ' + ','.join(ctes) + ' SELECT ' + ','.join(checks)
        if before:
            *previous, result = execute_batch(c, [*before, (sql, tuple(parameters))])
        else:
            previous, result = (), c.execute(sql, parameters)
        row = result.fetchone()
        for index, (scope, _, _, seconds, capacity) in enumerate(rules):
            if row[index]:
                continue
            if capacity:
                return previous, _capacity_error(scope)
            # 否決的 UPSERT 已鎖住列。用下一個快照取得競爭後實際生效的視窗。
            started = datetime.fromisoformat(c.execute(
                'SELECT window_started_at FROM auth_rate_buckets WHERE scope=? AND key_hash=?',
                (scope, keys[index])).fetchone()[0])
            error = DomainError(429,'rate_limited','操作過於頻繁，請稍後再試。')
            error.headers = {'X-RateLimit-Scope': scope,
                             'Retry-After': str(max(1, int(seconds - (now-started).total_seconds() + .999))),
                             'Cache-Control': 'no-store'}
            return previous, error
        return previous, None

    def reset_account(self,c,username):
        key=hmac.new(self.settings.auth_rate_secret.encode(),('login_account_fail\0'+username.lower()).encode(),hashlib.sha256).hexdigest()
        c.execute('UPDATE auth_rate_buckets SET attempts=0,window_started_at=? WHERE scope=? AND key_hash=?',(self.clock().isoformat(),'login_account_fail',key))

    def login_admission(self,c,request):
        if not self.enabled:return None
        source=self.source(request)
        if self.settings.auth_source_mode=='shared':
            # 無法證實代理來源時不採信XFF；共用桶只能是粗全域，不能假裝單一使用者。
            error=self.take_many(c,[('login_global_attempt','v2:all',3000,86400,False),
                                    ('login_source_attempt','v2:unverified-global',1000,3600,False)])
            if error:return error
            from .security import digest
            token=request.cookies.get('lw_session')
            if token:
                row=c.execute('SELECT token_hash,expires_at FROM sessions WHERE token_hash=?',(digest(token),)).fetchone()
                if row and datetime.fromisoformat(row['expires_at'])>self.clock():
                    return self.take(c,'login_source_attempt','v2:session:'+row['token_hash'],30,900)
            return None
        return self.take_many(c,[('login_global_attempt','all',3000,86400,False),
                                 ('login_source_attempt',source,30,900,False)])

    def failure(self,c,username):
        if not self.enabled:return None
        return self.take(c,'login_account_fail',username.lower(),5,900)

    def guest_admission(self,c,request):
        if not self.enabled:return
        source=self.source(request)
        rules = []
        if self.settings.access_mode=='public_alpha':
            if not self.settings.alpha_writes_enabled:raise DomainError(503,'alpha_paused','Alpha 暫停新增，已保存內容仍可查看。')
            # 公開切換前已存在的Guest也計入硬上限；外層AlphaDatabase寫入鎖防競爭。
            guests=c.execute("SELECT count(*) AS n FROM users WHERE status='guest'").fetchone()['n']
            if guests>=self.settings.alpha_worlds_total:
                raise DomainError(409,'guest_capacity_reached','目前訪客世界數量已滿；已保存內容仍可查看。')
            rules.extend([('alpha_worlds_total','all',self.settings.alpha_worlds_total,None,True),
                          ('alpha_worlds_daily','all',self.settings.alpha_worlds_daily,86400,False)])
        shared = self.settings.auth_source_mode == 'shared'
        rules.append(('guest_source_create','v2:unverified-global' if shared else source,1000 if shared else 10,3600,False))
        error=self.take_many(c,rules)
        if error:raise error


class AlphaDatabase:
    """所有owner寫交易都有原子總額度，避免只限制建立世界卻無界寫其他表。"""
    def __init__(self,db,limiter):
        self.inner,self.limiter=db,limiter
        self.backend=db.backend

    def __getattr__(self,name):return getattr(self.inner,name)

    PG_TABLES = "SELECT relname AS name FROM pg_class WHERE relnamespace=current_schema()::regnamespace AND relkind='r'"
    PG_LOCK = 'SELECT pg_advisory_xact_lock(1420000001)'

    @staticmethod
    def _budget_tables(rows):
        names=[]
        for row in rows:
            table = row['name']
            if table=='schema_migrations':continue # immutable deployment receipts, runtime has no access
            if not re.fullmatch('[a-z_][a-z0-9_]*',table):raise protection_unavailable()
            names.append(table)
        return names

    @staticmethod
    def _budget_part(table):
        return f'SELECT COALESCE(sum(octet_length(to_jsonb(budget_row)::text)),0) AS bytes FROM "{table}" budget_row'

    def logical_bytes(self,c):
        """計算應用程式 row payload，容量單位與既有資料相同。"""
        import json
        catalog = (self.PG_TABLES if self.backend == 'postgresql'
                   else "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        names = self._budget_tables(c.execute(catalog).fetchall())
        if not names:
            return 0
        if self.backend=='postgresql':
            # 單一聚合查詢，避免冷啟動時對每張表各跑一趟往返（目前約 40+ 張表會拖到 10 秒以上）。
            parts=[self._budget_part(table) for table in names]
            row=c.execute('SELECT COALESCE(sum(bytes),0) AS bytes FROM ('+' UNION ALL '.join(parts)+') sizes').fetchone()
            return int(row['bytes'])
        total=0
        for table in names:
            total+=sum(len(json.dumps(dict(row),ensure_ascii=False,default=str,separators=(',',':')).encode()) for row in c.execute('SELECT * FROM "'+table+'"').fetchall())
        return total

    def storage_gate(self,c):
        if self.logical_bytes(c)>self.limiter.settings.alpha_storage_bytes:
            raise DomainError(409,'storage_capacity_reached','目前保存容量已滿；既有資料仍可讀取，請聯絡測試支援。')

    def authentication_connect(self,owner=None):
        return self.connect(write=True,owner=owner,authentication=True)

    @contextmanager
    def session_revocation(self):
        """撤銷只會刪除 session，保留寫鎖以便與容量快照及身分寫入序列化。"""
        with self.inner.connect(write=True) as c:
            if self.backend == 'postgresql':
                c.execute(self.PG_LOCK)
            yield c

    def _pg_budget_sql(self, names, before=None, snapshot=None):
        """重用未修改表的精確大小，統計關閉或可見快照變化時重新精算。"""
        parts = []
        if before is not None:
            if re.fullmatch(r'[0-9]+:[0-9]+:[0-9,]*', snapshot) is None:
                raise protection_unavailable()
            prefix = (f"WITH budget_state AS MATERIALIZED (SELECT current_setting('track_counts') = 'off' OR "
                      f"pg_current_snapshot()::text <> '{snapshot}' AS rescan) ")
        for table in names:
            size = f'({self._budget_part(table)})'
            if before is not None:
                oid = f"'{table}'::regclass"
                size = f"""CASE WHEN (SELECT rescan FROM budget_state) OR
                    pg_stat_get_xact_tuples_inserted({oid}) +
                    pg_stat_get_xact_tuples_updated({oid}) +
                    pg_stat_get_xact_tuples_deleted({oid}) > 0 THEN {size} ELSE {before[table]} END"""
            parts.append(f'SELECT \'{table}\' AS name, {size} AS bytes')
        sql = ' UNION ALL '.join(parts)
        if before is not None:
            return prefix + sql
        return 'SELECT sizes.*,pg_current_snapshot()::text AS snapshot FROM (' + sql + ') sizes'

    @contextmanager
    def connect(self,write=False,owner=None,authentication=False):
        if not write:
            with self.inner.connect(owner=owner) as c:
                yield c
            return
        rules = self._write_rules(owner) if owner and not authentication else []
        with self._write(owner, rules) as (c, error):
            if error:
                raise error
            yield c

    def _write_rules(self, owner):
        self.limiter._check_config()
        settings = self.limiter.settings
        if not settings.alpha_writes_enabled:
            raise DomainError(503, 'alpha_paused', 'Alpha 暫停寫入，已保存內容仍可查看。')
        return [('alpha_writes_total', 'all', settings.alpha_global_writes, None, True),
                ('alpha_owner_writes', owner, settings.alpha_owner_writes, None, True)]

    @contextmanager
    def receipt_write(self, owner):
        rules = self._write_rules(owner)
        # 先取得既有寫鎖，再查收據，避免兩個並行重送同時判定為新寫入。
        with self._write(owner, []) as (c, _):
            def charge():
                error = self.limiter.take_many(c, rules)
                if error:
                    raise error

            yield c, charge

    def source_write(self, identifier, limit):
        """來源限流獨立提交，無效的請求也消耗來源額度。"""
        with self._write(None, [('alpha_owner_writes', identifier, limit, 3600, False)]) as (_, error):
            return error

    @contextmanager
    def _write(self, owner, rules):
        cap = self.limiter.settings.alpha_storage_bytes
        storage_error = DomainError(409,'storage_capacity_reached','目前保存容量已滿；既有資料仍可讀取，請聯絡測試支援。')
        options = {'setup': self.PG_TABLES} if self.backend == 'postgresql' else {}
        with self.inner.connect(write=True, owner=owner, **options) as c:
            if self.backend == 'postgresql':
                names = self._budget_tables(c.setup_result)
                # 一次取得各表精確大小，並在相同網路往返執行本次需要的桶。
                sql = self._pg_budget_sql(names) if names else 'SELECT NULL AS name, 0 AS bytes WHERE FALSE'
                start = [(self.PG_LOCK, ()), (sql, ())]
                results, error = self.limiter._take_postgres(c, rules, start) if rules else (execute_batch(c, start), None)
                before = results[-1].fetchall()
                sizes = {row['name']: int(row['bytes']) for row in before}
                yield c, error
                if sizes:
                    after = self._pg_budget_sql(names, before=sizes, snapshot=before[0]['snapshot'])
                    total_before = sum(sizes.values())
                    # 超過容量後，只有本次確實縮減資料才能提交。
                    c.check_on_commit(f'(SELECT sum(bytes) FROM ({after}) sizes) >= {max(cap+1, total_before)}',
                                      storage_error)
            else:
                before = self.logical_bytes(c)
                error = self.limiter.take_many(c, rules)
                yield c, error
                after = self.logical_bytes(c)
                if after > cap and after >= before:
                    raise storage_error


class AlphaBodyLimit:
    """限制 JSON 寫入；multipart 上傳由獨立的串流護欄負責。"""
    def __init__(self,app,max_bytes=65536):self.app,self.max_bytes=app,max_bytes

    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or not scope['path'].startswith('/api/') or is_multipart_upload(scope) or scope['method'] in ('GET','HEAD','OPTIONS'):
            return await self.app(scope,receive,send)
        from starlette.responses import JSONResponse
        path, method = scope['path'], scope['method']
        # 20,000 字元的 JSON 最多可能每字使用 12 bytes（跳脫後的代理對）。
        note_write = (method == 'POST' and path == '/api/notes') or (
            method == 'PATCH' and re.fullmatch(r'/api/notes/[^/]+', path))
        limit = max(self.max_bytes, 256 * 1024) if note_write else self.max_bytes
        chunks=[];size=0
        while True:
            event=await receive()
            if event['type']=='http.disconnect':return
            chunk=event.get('body',b'');size+=len(chunk)
            if size>limit:
                return await JSONResponse({'error':{'code':'alpha_body_too_large','message':f'單次輸入超過 {limit // 1024} KiB，請縮短後重試。'}},status_code=413,headers={'Cache-Control':'no-store'})(scope,receive,send)
            chunks.append(chunk)
            if not event.get('more_body',False):break
        sent=False
        async def bounded():
            nonlocal sent
            if not sent:
                sent=True
                return {'type':'http.request','body':b''.join(chunks),'more_body':False}
            return await receive()
        await self.app(scope,bounded,send)
