"""對 Neon production 做一次可清理的本機 API 煙霧測試；不輸出秘密。"""
from contextlib import closing
from pathlib import Path
import os
import ssl
import subprocess
import sys
import time
import uuid
import urllib.error
import urllib.request
import json
import re

import pg8000.dbapi as driver

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.envfile import load_local_env
from app.runtime import RuntimeSettings, is_pooler_host
from scripts.bootstrap_neon_schema import connect, inspect, main as bootstrap_schema

driver.paramstyle = 'qmark'
MARKER = 'LW_NEON_SMOKE_TEST_DELETE_ME'


def request(method, url, body=None, headers=None, cookies=None):
    data = None if body is None else json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header('Accept', 'application/json')
    if body is not None:
        req.add_header('Content-Type', 'application/json')
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    if cookies:
        req.add_header('Cookie', cookies)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read()
            payload = json.loads(raw.decode('utf-8')) if raw else None
            return response.status, payload, response.headers
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        payload = json.loads(raw.decode('utf-8')) if raw else {'error': {'message': str(exc)}}
        return exc.code, payload, exc.headers


def cookie_header(headers):
    values = headers.get_all('Set-Cookie') if hasattr(headers, 'get_all') else [headers.get('Set-Cookie')]
    parts = []
    for item in values or []:
        if item:
            parts.append(item.split(';', 1)[0])
    return '; '.join(parts)


def cleanup(settings, owner_id):
    raw = connect(settings)
    try:
        raw.autocommit = False
        with closing(raw.cursor()) as cursor:
            cursor.execute('SET search_path TO lw_core_draft,pg_catalog')
            cursor.execute(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='lw_core_draft' AND c.relkind='r' ORDER BY c.relname")
            tables = [row[0] for row in cursor.fetchall()]
            cursor.execute(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "JOIN pg_attribute a ON a.attrelid=c.oid "
                "WHERE n.nspname='lw_core_draft' AND c.relkind='r' AND a.attname='owner_id' "
                "AND a.attnum>0 AND NOT a.attisdropped")
            with_owner = {row[0] for row in cursor.fetchall()}
            def ident(name):
                if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
                    raise ValueError('Unexpected identifier')
                return '"' + name + '"'
            cursor.execute(
                "SELECT child.relname, child_att.attname, parent.relname, parent_att.attname "
                "FROM pg_constraint k "
                "JOIN pg_class child ON child.oid=k.conrelid "
                "JOIN pg_namespace cn ON cn.oid=child.relnamespace "
                "JOIN pg_class parent ON parent.oid=k.confrelid "
                "JOIN pg_attribute child_att ON child_att.attrelid=child.oid AND child_att.attnum=k.conkey[1] "
                "JOIN pg_attribute parent_att ON parent_att.attrelid=parent.oid AND parent_att.attnum=k.confkey[1] "
                "WHERE k.contype='f' AND cn.nspname='lw_core_draft'")
            for child, column, parent, parent_column in cursor.fetchall():
                if child in with_owner or child == 'users':
                    continue
                if parent == 'users' and parent_column == 'id':
                    cursor.execute('DELETE FROM ' + ident(child) + ' WHERE ' + ident(column) + '=?', (owner_id,))
                elif parent in with_owner:
                    cursor.execute(
                        'DELETE FROM ' + ident(child) + ' WHERE ' + ident(column) +
                        ' IN (SELECT ' + ident(parent_column) + ' FROM ' + ident(parent) + ' WHERE owner_id=?)',
                        (owner_id,))
            remaining = sorted(with_owner)
            for _ in range(24):
                if not remaining:
                    break
                failed = []
                for table in remaining:
                    cursor.execute('SAVEPOINT smoke_cleanup')
                    try:
                        cursor.execute('DELETE FROM ' + ident(table) + ' WHERE owner_id=?', (owner_id,))
                        cursor.execute('RELEASE SAVEPOINT smoke_cleanup')
                    except Exception:
                        cursor.execute('ROLLBACK TO SAVEPOINT smoke_cleanup')
                        failed.append(table)
                if failed == remaining:
                    raw.rollback()
                    raise RuntimeError('Unable to clean smoke-test rows')
                remaining = failed
            cursor.execute('DELETE FROM users WHERE id=?', (owner_id,))
            leftover = 0
            for table in with_owner:
                cursor.execute('SELECT count(*) FROM "' + table + '" WHERE owner_id=?', (owner_id,))
                leftover += int(cursor.fetchone()[0])
            cursor.execute('SELECT count(*) FROM users WHERE id=?', (owner_id,))
            leftover += int(cursor.fetchone()[0])
            if leftover:
                raw.rollback()
                raise RuntimeError('Smoke-test rows still present after cleanup')
            raw.commit()
    finally:
        raw.close()


def main():
    load_local_env()
    # 避免把本機 API 誤判成 Cloud Run。
    os.environ.pop('K_SERVICE', None)
    settings = RuntimeSettings.from_env()
    if settings.backend != 'postgresql' or is_pooler_host(settings.db_host):
        raise SystemExit('Smoke test requires a direct Neon PostgreSQL configuration')
    raw = connect(settings)
    try:
        has_schema, tables, rows = inspect(raw)
        print(f'precheck schema_present={has_schema} tables={len(tables)} existing_rows={rows}')
    finally:
        raw.close()
    if not tables:
        if bootstrap_schema() != 0:
            raise SystemExit('Schema bootstrap failed')

    port = int(os.environ.get('LIFEWORLD_SMOKE_PORT', '8765'))
    env = os.environ.copy()
    env['PORT'] = str(port)
    env.setdefault('LIFEWORLD_TRUSTED_HOSTS', '127.0.0.1,localhost,testserver')
    proc = subprocess.Popen(
        [sys.executable, '-m', 'app.serve'],
        cwd=str(ROOT), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = f'http://127.0.0.1:{port}'
    owner_id = None
    try:
        deadline = time.time() + 40
        while time.time() < deadline:
            try:
                status, payload, _ = request('GET', base + '/health')
                if status == 200 and payload and payload.get('status') == 'ok':
                    break
            except Exception:
                time.sleep(0.4)
        else:
            raise SystemExit('API did not become healthy in time')
        ready_status, ready_payload, _ = request('GET', base + '/ready')
        print(f'health=ok ready={ready_status}')
        if ready_status != 200:
            raise SystemExit(f'ready failed: {ready_payload}')

        status, guest, headers = request('POST', base + '/api/auth/guest')
        if status not in (200, 201):
            raise SystemExit(f'guest failed: {status}')
        cookies = cookie_header(headers)
        csrf = guest['csrf_token']
        owner_id = guest.get('owner_id')
        if not owner_id:
            me_status, me, _ = request('GET', base + '/api/auth/me', headers={'X-CSRF-Token': csrf}, cookies=cookies)
            if me_status != 200:
                raise SystemExit('could not read owner id after guest create')
            owner_id = me.get('owner_id')
        headers = {'X-CSRF-Token': csrf}
        profile_status, _, _ = request('PUT', base + '/api/profile',
                                       body={'name': MARKER, 'bio': MARKER, 'timezone': 'Asia/Taipei'},
                                       headers=headers, cookies=cookies)
        request_id = 'neon-smoke-' + uuid.uuid4().hex
        goal_body = {
            'request_id': request_id,
            'title': MARKER,
            'outcome': MARKER,
            'deadline': '2026-12-31',
            'actions': [
                {'title': title, 'unit': unit, 'target': '1', 'level': index + 1, 'weekdays': [0, 2, 4],
                 'dates': ['2026-12-01']}
                for index, (title, unit) in enumerate([('煙霧練習', '次'), ('煙霧記錄', '篇'), ('煙霧交流', '回')])
            ],
        }
        goal_status, goal, _ = request('POST', base + '/api/goals', body=goal_body, headers=headers, cookies=cookies)
        print(f'profile={profile_status} guest_owner={"yes" if owner_id else "no"} create_goal={goal_status}')
        if goal_status != 201:
            raise SystemExit(f'create goal failed: {goal}')
        goal_id = goal.get('id') if isinstance(goal, dict) else None
        get_status, fetched, _ = request('GET', base + f'/api/goals/{goal_id}', headers=headers, cookies=cookies)
        title = fetched.get('title') if isinstance(fetched, dict) else None
        if get_status != 200 or title != MARKER:
            raise SystemExit('goal readback did not persist on Neon')
        print(f'goal_persisted=yes goal_get={get_status}')
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        if owner_id:
            cleanup(settings, owner_id)
            print('cleanup=ok')
        else:
            print('cleanup=skipped')


if __name__ == '__main__':
    raise SystemExit(main())
