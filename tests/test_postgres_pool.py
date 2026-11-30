"""池內過期／損壞連線必須丟棄並重連，不得把 Neon 休眠後的死連線歸還。"""
import time
import pytest

from app.errors import DomainError
from app.postgres import PostgresDatabase, driver
from app.runtime import RuntimeSettings


def _settings(**overrides):
    values = dict(backend='postgresql', connection_mode='tcp', db_password='synthetic',
                  db_host='127.0.0.1', pool_size=2, pool_timeout=1, pool_idle_evict_seconds=180)
    values.update(overrides)
    return RuntimeSettings(**values)


class FakeCursor:
    def __init__(self, raw):
        self.raw = raw
        self.rowcount = 0
        self.description = None

    def execute(self, statement, parameters=()):
        self.raw.executed.append(statement)
        if self.raw.fail_on_set and 'SET TRANSACTION' in statement:
            raise self.raw.fail_on_set
        if self.raw.fail_on_execute:
            raise self.raw.fail_on_execute

    def fetchall(self):
        return []

    def close(self):
        self.raw.cursor_closed += 1


class FakeRaw:
    def __init__(self, name, fail_on_set=None, fail_on_execute=None, fail_on_rollback=None):
        self.name = name
        self.fail_on_set = fail_on_set
        self.fail_on_execute = fail_on_execute
        self.fail_on_rollback = fail_on_rollback
        self.executed = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.cursor_closed = 0

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1
        if self.fail_on_rollback:
            raise self.fail_on_rollback

    def close(self):
        self.closed = True


def _pool_raws(database):
    items = []
    while True:
        try:
            items.append(database._available.get_nowait())
        except Exception:
            break
    for item in items:
        database._available.put(item)
    return [item[0] for item in items]


def test_stale_pooled_connection_is_discarded_and_retried():
    database = PostgresDatabase(_settings())
    stale = FakeRaw('stale', fail_on_set=driver.InterfaceError('server closed the connection'))
    fresh = FakeRaw('fresh')
    database._available.put((stale, time.monotonic()))
    database._open = lambda: fresh
    try:
        with database.connect() as connection:
            assert connection.raw is fresh
            connection.execute('SELECT 1')
        assert stale.closed is True
        assert stale is not fresh
        assert _pool_raws(database) == [fresh]
        assert fresh.closed is False
        assert fresh.commits == 1
        assert any('SET TRANSACTION' in statement for statement in fresh.executed)
    finally:
        database.close()
    assert fresh.closed is True


def test_broken_connection_mid_transaction_is_discarded():
    database = PostgresDatabase(_settings())
    broken = FakeRaw('broken')
    database._available.put((broken, time.monotonic()))
    database._open = lambda: (_ for _ in ()).throw(AssertionError('_open must not be called for mid-transaction failure'))
    try:
        with pytest.raises(DomainError) as error:
            with database.connect() as connection:
                assert connection.raw is broken
                broken.fail_on_execute = driver.InterfaceError('network error')
                connection.execute('SELECT 1')
        assert error.value.status == 503
        assert error.value.code == 'database_unavailable'
        assert broken.closed is True
        assert broken.rollbacks == 1
        assert _pool_raws(database) == []
    finally:
        database.close()


def test_rollback_failure_discards_connection():
    database = PostgresDatabase(_settings())
    broken = FakeRaw('broken-rollback', fail_on_rollback=RuntimeError('rollback failed'))
    database._available.put((broken, time.monotonic()))
    try:
        with pytest.raises(DomainError) as error:
            with database.connect() as connection:
                broken.fail_on_execute = driver.IntegrityError({'C': '23505', 'n': 'users_username_key'})
                connection.execute('INSERT INTO users VALUES (?)', ('x',))
        assert error.value.status == 409
        assert broken.closed is True
        assert _pool_raws(database) == []
    finally:
        database.close()


def test_idle_pooled_connection_is_evicted_before_reuse():
    database = PostgresDatabase(_settings(pool_idle_evict_seconds=180))
    idle = FakeRaw('idle')
    fresh = FakeRaw('fresh')
    database._available.put((idle, time.monotonic() - 200))
    opened = {'n': 0}

    def open_fresh():
        opened['n'] += 1
        return fresh

    database._open = open_fresh
    try:
        with database.connect() as connection:
            assert connection.raw is fresh
        assert opened['n'] == 1
        assert idle.closed is True
        assert idle.executed == []
        assert _pool_raws(database) == [fresh]
        assert fresh.closed is False
    finally:
        database.close()


def test_sql_conflict_keeps_healthy_connection_in_pool():
    database = PostgresDatabase(_settings())
    healthy = FakeRaw('healthy')
    database._available.put((healthy, time.monotonic()))
    try:
        with pytest.raises(DomainError) as error:
            with database.connect() as connection:
                healthy.fail_on_execute = driver.IntegrityError({'C': '23505', 'n': 'users_username_key'})
                connection.execute('INSERT INTO users VALUES (?)', ('x',))
        assert error.value.status == 409
        assert error.value.code == 'username_taken'
        assert healthy.closed is False
        assert healthy.rollbacks == 1
        assert _pool_raws(database) == [healthy]
    finally:
        database.close()


def test_discard_shortens_socket_timeout_before_close():
    database = PostgresDatabase(_settings())
    raw = FakeRaw('dead')
    raw._usock = raw
    raw.timeout = 20
    raw.fail_on_rollback = None

    def settimeout(seconds):
        raw.timeout = seconds

    raw.settimeout = settimeout

    def close():
        raw.close_timeout = raw.timeout
        raw.closed = True

    raw.close = close
    try:
        database._discard(raw)
        assert raw.closed is True
        assert raw.close_timeout <= 0.2
    finally:
        database.close()


def test_pooled_begin_uses_short_probe_timeout_then_restores():
    database = PostgresDatabase(_settings(connect_timeout=20))
    stale = FakeRaw('stale', fail_on_set=TimeoutError('timed out'))
    stale._usock = stale
    stale.timeout = 20
    stale.timeouts = []
    stale.settimeout = lambda seconds: stale.timeouts.append(seconds) or setattr(stale, 'timeout', seconds)
    fresh = FakeRaw('fresh')
    fresh._usock = fresh
    fresh.timeouts = []
    fresh.settimeout = lambda seconds: fresh.timeouts.append(seconds) or setattr(fresh, 'timeout', seconds)
    database._available.put((stale, time.monotonic()))
    database._open = lambda: fresh
    try:
        with database.connect() as connection:
            assert connection.raw is fresh
        assert stale.closed is True
        assert stale.timeouts and stale.timeouts[0] <= 1.0
        assert any(value >= 15 for value in fresh.timeouts)
        assert _pool_raws(database) == [fresh]
    finally:
        database.close()
