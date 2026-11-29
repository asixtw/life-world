"""儲存容量計算須維持既有 payload 定義，但不可對每張表各跑一趟往返。"""
from types import SimpleNamespace

from app.auth_rate_limit import AlphaDatabase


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
