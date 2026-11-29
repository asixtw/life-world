"""量測本機合成 PG18 的 Public Alpha API。使用 --rtt-ms 40 注入網路等待。"""
import argparse
from contextlib import contextmanager, redirect_stdout
from dataclasses import replace
from datetime import datetime, timezone
import io
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pg8000 import core
from pg8000.core import CoreConnection

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]

from app.main import create_app
from app.postgres import PostgresDatabase
from app.service import PASSWORDS
from conftest import goal_payload
from pg_support import reset, settings


@contextmanager
def count_wire(rtt_ms=0):
    """每次送出並等回應的 flush 計一趟，含同一 flush 內批次送出的 SQL。"""
    counts = {'roundtrips': 0, 'sql': 0}
    flush = core._flush
    query = CoreConnection.send_QUERY
    parse = CoreConnection.send_PARSE

    def flush_socket(sock):
        flush(sock)
        counts['roundtrips'] += 1
        if rtt_ms:
            sleep(rtt_ms / 1000)

    def send_query(connection, sql):
        # 本量測的 simple-query 批次只使用程式固定的分號分隔，使用者內容經 bind。
        counts['sql'] += sum(bool(part.strip()) for part in sql.split(';'))
        return query(connection, sql)

    def send_parse(connection, statement_name, sql, oids=()):
        counts['sql'] += 1
        return parse(connection, statement_name, sql, oids)

    with patch.object(core, '_flush', flush_socket), \
         patch.object(CoreConnection, 'send_QUERY', send_query), \
         patch.object(CoreConnection, 'send_PARSE', send_parse):
        yield counts


def journey(client, rtt_ms):
    """同一用戶端依首頁流程造合成資料，逐一驗證回應與量測。"""
    rows = {}

    def request(method, path, status, body=None, label=None, measured=True):
        with count_wire(rtt_ms if measured else 0) as count:
            start = perf_counter()
            with redirect_stdout(io.StringIO()):
                response = client.request(method, path, json=body)
            elapsed = (perf_counter() - start) * 1000
        if response.status_code != status:
            error = response.json().get('error', {}).get('code') if response.content else None
            raise RuntimeError(f'{method} {label or path} expected {status}, got {response.status_code} ({error})')
        if measured:
            rows[label or method + ' ' + path] = (count['roundtrips'], count['sql'], elapsed)
        return response.json() if response.content else None

    guest = request('POST', '/api/auth/guest', 201)
    client.headers['X-CSRF-Token'] = guest['csrf_token']
    me = request('GET', '/api/auth/me', 200)
    request('PUT', '/api/profile', 200, {'name': '合成訪客', 'bio': '量測', 'timezone': 'Asia/Taipei'})
    request('POST', '/api/goals', 422, {}, 'POST /api/goals (422)')
    goal = request('POST', '/api/goals', 201, goal_payload(uuid4().hex))
    request('GET', '/api/state', 200)
    contributions = [{'action_id': goal['actions'][0]['id'], 'quantity': '1'}]
    draft = request('POST', '/api/experiences/drafts', 201, {
        'request_id': uuid4().hex, 'raw_text': '完成：練習', 'occurred_at': me['server_now'],
        'goal_id': goal['id'], 'contributions': contributions,
    })
    request('POST', f"/api/drafts/{draft['id']}/confirm", 201, {
        'request_id': uuid4().hex, 'expected_revision': draft['revision'],
        'summary': '完成：練習', 'contributions': contributions,
    }, 'POST /api/drafts/{id}/confirm')
    session_id = str(uuid4())
    request('POST', '/api/onboarding/events', 204, {'event': 'landing', 'session_id': session_id}, measured=False)
    request('POST', '/api/onboarding/events', 204, {'event': 'start', 'session_id': session_id})
    request('POST', '/api/auth/logout', 204)
    request('POST', '/api/auth/login', 200, {'username': 'perf_user', 'password': 'synthetic-perf-password'})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rtt-ms', type=float, default=40)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.rtt_ms < 0 or args.samples < 1:
        parser.error('RTT 須為非負數，樣本數至少為一')
    results = {}
    for _ in range(args.samples):
        # 使用與 Alpha 權限對齊的測試 schema，reset 驗證 marker 後才清除資料。
        reset()
        pg_settings = replace(settings(), pool_size=2)
        alpha_settings = replace(pg_settings, access_mode='public_alpha', db_name='life_world_alpha',
                                 db_user='lw_alpha_app', auth_rate_enabled=True,
                                 auth_rate_secret='synthetic-perf-rate-key-' * 3,
                                 auth_source_mode='shared', alpha_login_enabled=True, registration_enabled=False)
        now = datetime(2026, 10, 27, 7, tzinfo=timezone.utc)
        with TemporaryDirectory(prefix='lw-perf-') as data_dir:
            db = PostgresDatabase(pg_settings)
            app = create_app(data_dir, database=db, settings=alpha_settings, clock=lambda: now)
            with TestClient(app) as client:
                # 預先開啟 pool 並種入合成帳號。資料庫只用本機標記過的測試庫。
                with db.connect(write=True) as c:
                    c.execute("INSERT INTO users(id,status,username,password_hash,created_at) VALUES (?,'registered',?,?,?)",
                              (uuid4().hex, 'perf_user', PASSWORDS.hash('synthetic-perf-password'), now.isoformat()))
                for path, sample in journey(client, args.rtt_ms).items():
                    results.setdefault(path, []).append(sample)
    lines = [f'Public Alpha，合成 PG18，warm pool_size=2，每趟注入 {args.rtt_ms:g} ms，{args.samples} 次中位數。',
             '', '| API | DB 往返 | SQL | 模擬延遲 ms |', '|---|---:|---:|---:|']
    for path, samples in results.items():
        rtt, sql, elapsed = (median(values) for values in zip(*samples))
        lines.append(f'| `{path}` | {rtt:g} | {sql:g} | {elapsed:.1f} |')
    report = '\n'.join(lines) + '\n'
    if args.output:
        args.output.write_text(report, encoding='utf-8')
    print(report, end='')


if __name__ == '__main__':
    main()
