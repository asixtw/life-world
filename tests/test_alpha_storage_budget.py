"""儲存容量計算須維持既有 payload 定義，但不可對每張表各跑一趟往返。"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from app.auth_rate_limit import AlphaDatabase, AuthRateLimiter
from app.errors import DomainError
from app.postgres import execute_before_commit


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class RecordingConnection:
    def __init__(self, tables, total_bytes=42):
        self.tables = tables
        self.total_bytes = total_bytes
        self.statements = []

    def execute(self, statement, parameters=()):
        self.statements.append(statement)
        if 'FROM pg_class' in statement:
            return Result([{'name': name} for name in self.tables])
        if 'octet_length' in statement or 'UNION ALL' in statement:
            return Result([{'bytes': self.total_bytes}])
        raise AssertionError('unexpected statement: ' + statement)


def test_postgres_logical_bytes_uses_one_aggregate_query():
    connection = RecordingConnection(['users', 'sessions', 'schema_migrations', 'goals'])
    database = AlphaDatabase(SimpleNamespace(backend='postgresql'), limiter=None)
    database.backend = 'postgresql'
    assert database.logical_bytes(connection) == 42
    catalog = [statement for statement in connection.statements if 'FROM pg_class' in statement]
    aggregates = [statement for statement in connection.statements if 'UNION ALL' in statement]
    assert len(catalog) == 1
    assert len(aggregates) == 1
    assert 'schema_migrations' not in aggregates[0]
    assert aggregates[0].count('to_jsonb(budget_row)') == 3
    assert connection.statements[-1] is aggregates[0]


def test_logout_revokes_session_without_running_storage_gate(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.runtime import RuntimeSettings

    app = create_app(tmp_path, settings=RuntimeSettings(
        access_mode='public_alpha', auth_rate_secret='synthetic-alpha-budget-key-' * 3,
        auth_source_mode='direct',
    ))
    with TestClient(app, client=('198.51.100.10', 50000)) as client:
        guest = client.post('/api/auth/guest')
        assert guest.status_code == 201
        token = client.cookies['lw_session']

        def unexpected_scan(*_):
            raise AssertionError('撤銷 session 不需要計算保存容量')

        monkeypatch.setattr(app.state.service.db, 'logical_bytes', unexpected_scan)
        assert client.post('/api/auth/logout', headers={'X-CSRF-Token': 'incorrect'}).status_code == 403
        assert client.post('/api/auth/logout', headers={'X-CSRF-Token': guest.json()['csrf_token']}).status_code == 204
        client.cookies.set('lw_session', token)
        assert client.get('/api/auth/me').status_code == 401


@pytest.fixture
def budget(app):
    service = app.state.service
    limiter = AuthRateLimiter(app.state.settings, service.now)
    limiter.backend = service.db.backend
    database = AlphaDatabase(service.db, limiter)
    yield database
    database.close()


def test_storage_guard_counts_final_writes_and_allows_shrinking_above_cap(budget):
    insert = "INSERT INTO users(id,status,name,created_at) VALUES (?,'guest',?,?)"
    now = '2026-10-27T07:00:00+00:00'
    with budget.connect(write=True) as c:
        c.execute(insert, ('existing', '合成' * 100, now))
    with budget.connect() as c:
        used = budget.logical_bytes(c)
    budget.limiter.settings = replace(budget.limiter.settings, alpha_storage_bytes=used)
    with pytest.raises(DomainError, match='目前保存容量已滿') as caught:
        with budget.connect(write=True) as c:
            execute_before_commit(c, insert, ('deferred', '合成', now))
    assert caught.value.code == 'storage_capacity_reached'
    with budget.connect() as c:
        assert budget.logical_bytes(c) == used
        assert c.execute("SELECT id FROM users WHERE id='deferred'").fetchone() is None

    budget.limiter.settings = replace(budget.limiter.settings, alpha_storage_bytes=1)
    with pytest.raises(DomainError, match='目前保存容量已滿'):
        with budget.connect(write=True) as c:
            c.execute("UPDATE users SET name=name WHERE id='existing'")
    with budget.connect(write=True) as c:
        c.execute("UPDATE users SET name='小' WHERE id='existing'")
    with budget.connect() as c:
        assert 1 < budget.logical_bytes(c) < used
        assert c.execute("SELECT name FROM users WHERE id='existing'").fetchone()[0] == '小'


def test_storage_guard_detects_other_commits_outside_alpha_lock(budget):
    if budget.backend != 'postgresql':
        pytest.skip('dedicated synthetic PG18 required')
    now = '2026-10-27T07:00:00+00:00'
    budget.limiter.settings = replace(budget.limiter.settings, alpha_storage_bytes=1)
    with pytest.raises(DomainError, match='目前保存容量已滿'):
        with budget.connect(write=True, authentication=True):
            with budget.inner.connect(write=True, owner='external') as c:
                c.execute("INSERT INTO users(id,status,created_at) VALUES (?,'guest',?)", ('external', now))
    with budget.connect() as c:
        assert c.execute('SELECT id FROM users').fetchone()[0] == 'external'
