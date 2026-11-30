"""若 Neon 目標資料庫是空的，才建立 lw_core_draft（010 快照 + 011）。

只接受 Neon direct 主機，不連 Cloud SQL，不輸出連線字串或密碼。
若 schema 或業務表已存在，直接結束、不覆寫。
"""
from contextlib import closing
import ssl
import sys
import time
from pathlib import Path

import pg8000.dbapi as driver

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.envfile import load_local_env
from app.runtime import RuntimeSettings, is_pooler_host
from scripts.pg_test_bootstrap import SCHEMA, schema_statements

driver.paramstyle = 'qmark'


def connect(settings):
    if is_pooler_host(settings.db_host) or not settings.db_host.endswith('.neon.tech'):
        raise ValueError('Refusing to bootstrap a non-Neon or pooler host')
    if settings.pg_tls == 'disable':
        raise ValueError('TLS cannot be disabled for Neon')
    last = None
    raw = None
    for index in range(max(1, int(settings.connect_attempts))):
        try:
            raw = driver.connect(user=settings.db_user, password=settings.db_password,
                                 database=settings.db_name, host=settings.db_host, port=settings.db_port,
                                 ssl_context=ssl.create_default_context(), timeout=settings.connect_timeout,
                                 application_name='lifeworld-neon-bootstrap')
            break
        except (TimeoutError, ConnectionError, OSError) as exc:
            last = exc
            if index == max(1, int(settings.connect_attempts)) - 1:
                raise
            time.sleep(min(2 ** index, 8))
    if raw is None:
        raise last
    raw.autocommit = True
    with closing(raw.cursor()) as cursor:
        cursor.execute('SHOW server_version_num')
        if int(cursor.fetchone()[0]) // 10000 != 18:
            raw.close()
            raise ValueError('PostgreSQL 18 required')
    return raw


def inspect(raw):
    with closing(raw.cursor()) as cursor:
        cursor.execute("SELECT nspname FROM pg_namespace WHERE nspname=?", (SCHEMA,))
        has_schema = cursor.fetchone() is not None
        tables = []
        rows = 0
        if has_schema:
            cursor.execute(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=? AND c.relkind='r' ORDER BY c.relname",
                (SCHEMA,))
            tables = [row[0] for row in cursor.fetchall()]
            for table in tables:
                cursor.execute('SELECT count(*) FROM "' + SCHEMA + '"."' + table + '"')
                rows += int(cursor.fetchone()[0])
    return has_schema, tables, rows


def apply_schema(raw):
    with closing(raw.cursor()) as cursor:
        cursor.execute('CREATE SCHEMA IF NOT EXISTS ' + SCHEMA)
        cursor.execute('SET search_path TO ' + SCHEMA + ',pg_catalog')
        cursor.execute('BEGIN')
        try:
            for statement in schema_statements():
                cursor.execute(statement)
            cursor.execute('COMMIT')
        except BaseException:
            cursor.execute('ROLLBACK')
            raise


def main():
    load_local_env()
    settings = RuntimeSettings.from_env()
    if settings.backend != 'postgresql' or settings.connection_mode != 'tcp':
        raise SystemExit('Need a direct Neon PostgreSQL configuration')
    raw = connect(settings)
    try:
        has_schema, tables, rows = inspect(raw)
        print(f'schema_present={has_schema} tables={len(tables)} rows={rows}')
        if tables:
            print('schema already present; refusing to overwrite')
            return 0
        apply_schema(raw)
        has_schema, tables, rows = inspect(raw)
        print(f'applied schema_present={has_schema} tables={len(tables)} rows={rows}')
        if not tables or rows != 0:
            raise SystemExit('Schema bootstrap did not leave an empty structure')
        return 0
    finally:
        raw.close()


if __name__ == '__main__':
    raise SystemExit(main())
