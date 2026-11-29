"""在合成 PG18 驗證協定往返、交易錯誤與 pool 重用。"""
import pytest
import pg8000
from pg8000 import core, dbapi

from app.errors import DomainError
from app.postgres import execute_batch, execute_before_commit
from scripts.perf_db_roundtrips import count_wire


@pytest.fixture
def pg(app):
    db = app.state.service.db
    if db.backend != 'postgresql':
        pytest.skip('dedicated synthetic PG18 required')
    yield db
    db.close()


def test_parameterized_execute_and_transaction_boundaries_each_use_one_roundtrip(pg):
    with pg.connect():
        pass
    with count_wire() as transaction:
        with pg.connect(write=True, owner='synthetic') as c:
            assert c.raw._transaction_status == core.IN_TRANSACTION
            with count_wire() as statement:
                row = c.execute("SELECT '?' AS quoted, ?::text AS value, ?::numeric AS amount",
                                ("合成 ' ; -- ?", '0.1234567890123456789')).fetchone()
            assert dict(row) == {'quoted': '?', 'value': "合成 ' ; -- ?", 'amount': '0.1234567890123456789'}
            assert statement == {'roundtrips': 1, 'sql': 1}
    assert transaction['roundtrips'] == 3
    assert c.raw._transaction_status == core.IDLE


@pytest.mark.parametrize(('statement', 'state', 'code'), [
    ('SELECT ?::text FROM', '42601', 'database_unavailable'),
    ("INSERT INTO users(id,status,created_at) VALUES (?,'guest',now())", '23505', 'write_conflict'),
])
def test_parameterized_error_drains_ready_for_query_and_rolls_back(pg, statement, state, code):
    with pytest.raises(DomainError) as translated:
        with pg.connect(write=True) as c:
            c.execute("INSERT INTO users(id,status,created_at) VALUES (?,'guest',now())", ('synthetic',))
            with count_wire() as wire, pytest.raises(dbapi.DatabaseError) as error:
                c.execute(statement, ('synthetic',))
            assert wire == {'roundtrips': 1, 'sql': 1}
            assert error.value.args[0]['C'] == state
            assert c.raw._transaction_status == core.IN_FAILED_TRANSACTION
            raise error.value
    assert translated.value.code == code
    with pg.connect() as c:
        assert c.execute('SELECT count(*) FROM users').fetchone()[0] == 0


def test_parameterized_lock_timeout_keeps_connection_in_sync(pg):
    with pg.connect(write=True) as holder:
        holder.execute('SELECT pg_advisory_xact_lock(?)', (1234,))
        with pytest.raises(DomainError) as translated:
            with pg.connect(write=True, owner='another') as c:
                c.execute("SET LOCAL lock_timeout = '50ms'")
                with count_wire() as wire, pytest.raises(dbapi.DatabaseError) as error:
                    c.execute('SELECT pg_advisory_xact_lock(?)', (1234,))
                assert wire == {'roundtrips': 1, 'sql': 1}
                assert c.raw._transaction_status == core.IN_FAILED_TRANSACTION
                raise error.value
        assert translated.value.code == 'transaction_conflict'
        with pg.connect() as c:
            assert c.execute('SELECT ?::int', (1,)).fetchone()[0] == 1


def test_unknown_driver_version_uses_cursor_without_changing_result(pg, monkeypatch):
    with pg.connect():
        pass
    monkeypatch.setattr(pg8000, '__version__', 'future')
    with pg.connect() as c, count_wire() as wire:
        assert c.execute('SELECT ?::text', ('合成',)).fetchone()[0] == '合成'
        assert wire == {'roundtrips': 3, 'sql': 1}


@pytest.mark.parametrize('deferred', [False, True], ids=['batch', 'before-commit'])
def test_batch_drains_all_responses_and_rolls_back_on_first_error(pg, deferred):
    insert = "INSERT INTO users(id,status,created_at) VALUES (?,'guest',now())"
    with pytest.raises(DomainError) as error:
        with pg.connect(write=True) as c:
            first_connection = c.raw
            statements = [(insert, ('first',)), (insert, ('first',)), (insert, ('last',))]
            if deferred:
                for sql, parameters in statements:
                    execute_before_commit(c, sql, parameters)
            else:
                execute_batch(c, statements)
    assert error.value.code == 'write_conflict'
    with pg.connect() as c:
        assert c.raw is first_connection
        assert c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0
