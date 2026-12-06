"""新版Guest限流契約：真交易與來源分層；只使用本機隔離資料庫。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime,timedelta,timezone
import os
import secrets
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.runtime import RuntimeSettings


@pytest.fixture
def quota_app(tmp_path):
    """固定可推進時鐘；PG模式只允許既有帶marker的合成cluster。"""
    now=[datetime(2026,10,27,7,tzinfo=timezone.utc)]
    apps=[]
    def factory(**overrides):
        overrides.setdefault('auth_source_mode', 'shared')
        settings=RuntimeSettings(access_mode='public_alpha',auth_rate_enabled=True,auth_rate_secret=secrets.token_urlsafe(40),registration_enabled=False,**overrides)
        database=None
        if os.environ.get('LIFEWORLD_TEST_BACKEND')=='postgresql':
            from pg_support import database as pg_database
            database=pg_database()
        app=create_app(tmp_path,settings=settings,database=database,clock=lambda:now[0]);apps.append(app);return app
    yield factory,now
    for app in apps:app.state.service.db.close()


@contextmanager
def request_client(app,**kwargs):
    # 多個瀏覽器共用同一服務生命週期；每關閉一個HTTP客戶端不能關閉整個PG pool。
    kwargs.setdefault('client', ('198.51.100.1', 1000))
    c=TestClient(app,**kwargs)
    try:yield c
    finally:c.close()


def count(app,table):
    # 僅測試內固定資料表名稱；不將外部輸入插入SQL。
    assert table in ('users','sessions')
    with app.state.service.db.connect() as c:return c.execute('SELECT count(*) AS n FROM '+table).fetchone()['n']


def seed_hourly_boundary(app,now,used=999):
    """只把合成桶移到門檻前，避免測試為碰1000次上限建立1000個世界。"""
    limiter=app.state.service.db.limiter
    with app.state.service.db.connect(write=True) as c:
        assert limiter.take(c,'guest_source_create','v2:unverified-global',1000,3600) is None
        c.execute('UPDATE auth_rate_buckets SET attempts=?,window_started_at=? WHERE scope=?',(used,now.isoformat(),'guest_source_create'))


def test_global_capacity_survives_spoofed_source_headers(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=3,alpha_worlds_daily=30)
    owners=[]
    for i in range(6):
        with request_client(app,headers={'X-Forwarded-For':f'198.51.100.{i}','X-Real-IP':f'203.0.113.{i}'}) as c:
            r=c.post('/api/auth/guest')
            assert r.status_code==(201 if i<3 else 409)
            if i<3:owners.append(r.json()['owner_id'])
            else:assert r.json()['error']['code']=='guest_capacity_reached'
    assert len(set(owners))==3 and count(app,'users')==3 and count(app,'sessions')==3


def test_daily_limit_retry_after_and_next_window(quota_app):
    make,now=quota_app;app=make(alpha_worlds_total=20,alpha_worlds_daily=2)
    for _ in range(2):
        with request_client(app) as c:assert c.post('/api/auth/guest').status_code==201
    now[0]+=timedelta(seconds=123)
    with request_client(app) as c:
        denied=c.post('/api/auth/guest');assert denied.status_code==429
        assert denied.headers['X-RateLimit-Scope']=='alpha_worlds_daily'
        assert int(denied.headers['Retry-After'])==86400-123
    assert count(app,'users')==2
    now[0]+=timedelta(seconds=86400-123)
    with request_client(app) as c:assert c.post('/api/auth/guest').status_code==201


def test_shared_hourly_budget_cannot_be_reset_by_xff_or_rejection(quota_app):
    make,now=quota_app;app=make(alpha_worlds_total=30,alpha_worlds_daily=30)
    seed_hourly_boundary(app,now[0])
    with request_client(app) as c:assert c.post('/api/auth/guest').status_code==201
    now[0]+=timedelta(seconds=795)
    for forwarded in ['198.51.100.1','forged, arbitrary','203.0.113.19']:
        with request_client(app,headers={'X-Forwarded-For':forwarded}) as c:
            denied=c.post('/api/auth/guest');assert denied.status_code==429
            assert denied.headers['X-RateLimit-Scope']=='guest_source_create'
            assert int(denied.headers['Retry-After'])==2805
    assert count(app,'users')==1
    now[0]+=timedelta(seconds=2805)
    with request_client(app) as c:assert c.post('/api/auth/guest').status_code==201


def test_session_retries_do_not_create_world_or_consume_capacity(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=1,alpha_worlds_daily=1)
    with request_client(app) as c:
        first=c.post('/api/auth/guest');assert first.status_code==201
        for _ in range(5):
            retry=c.post('/api/auth/guest');assert retry.status_code==200
            assert retry.json()['owner_id']==first.json()['owner_id']
    assert count(app,'users')==1 and count(app,'sessions')==1
    with app.state.service.db.connect() as db:
        assert all(r['attempts']==1 for r in db.execute("SELECT attempts FROM auth_rate_buckets WHERE scope IN ('alpha_worlds_total','alpha_worlds_daily','guest_source_create')").fetchall())


def test_parallel_anonymous_creation_cannot_overshoot_global_capacity(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=3,alpha_worlds_daily=30)
    def create(_):
        with request_client(app) as c:return c.post('/api/auth/guest').status_code
    with ThreadPoolExecutor(max_workers=8) as executor:codes=list(executor.map(create,range(8)))
    assert codes.count(201)==3 and codes.count(409)==5
    assert count(app,'users')==3 and count(app,'sessions')==3


def test_parallel_valid_session_retries_keep_one_world(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=1,alpha_worlds_daily=1)
    with request_client(app) as c:
        first=c.post('/api/auth/guest');token=c.cookies.get('lw_session')
    def retry(_):
        with request_client(app) as c:
            c.cookies.set('lw_session',token);r=c.post('/api/auth/guest');return r.status_code,r.json()['owner_id']
    with ThreadPoolExecutor(max_workers=6) as executor:results=list(executor.map(retry,range(6)))
    assert all(code==200 and owner==first.json()['owner_id'] for code,owner in results)
    assert count(app,'users')==1 and count(app,'sessions')==1


def test_verified_direct_peer_retains_per_source_hourly_limit(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=30,alpha_worlds_daily=30)
    # 只替換測試設定中的模式；正式模式與門檻不因本測試而調低或放寬。
    from dataclasses import replace
    app.state.service.db.limiter.settings=replace(app.state.service.db.limiter.settings,auth_source_mode='direct')
    for i in range(11):
        with request_client(app,client=('198.51.100.1',1000+i)) as c:
            r=c.post('/api/auth/guest');assert r.status_code==(201 if i<10 else 429)
            if i==10:assert int(r.headers['Retry-After'])==3600
    with request_client(app,client=('198.51.100.2',1000)) as c:assert c.post('/api/auth/guest').status_code==201


def test_lifetime_creation_receipt_is_not_only_active_guest_count(quota_app):
    make,_=quota_app;app=make(alpha_worlds_total=3,alpha_worlds_daily=30)
    limiter=app.state.service.db.limiter
    with app.state.service.db.connect(write=True) as db:
        assert limiter.take(db,'alpha_worlds_total','all',3,capacity=True) is None
        db.execute("UPDATE auth_rate_buckets SET attempts=3 WHERE scope='alpha_worlds_total'")
    with request_client(app) as c:
        r=c.post('/api/auth/guest');assert r.status_code==409
        # 此代碼屬訪客開世界的終身桶，與每日業務寫入桶無關。
        assert r.json()['error']['code']=='alpha_capacity_reached'
    assert count(app,'users')==0


def write_attempts(app, owner):
    """只讀取業務桶，來源桶雖共用 scope 但使用獨立 HMAC key。"""
    limiter = app.state.service.db.limiter
    with app.state.service.db.connect() as db:
        return tuple(db.execute(
            'SELECT attempts FROM auth_rate_buckets WHERE scope=? AND key_hash=?',
            (scope, limiter._bucket_key(scope, key)),
        ).fetchone()['attempts'] for scope, key in
            [('alpha_writes_total', 'all'), ('alpha_owner_writes', owner)])


@pytest.mark.parametrize('owner_limit,global_limit,scope,code,message', [
    (1, 4, 'alpha_owner_writes', 'alpha_owner_daily_limit', '你今天的寫入次數已用完'),
    (4, 1, 'alpha_writes_total', 'alpha_global_daily_limit', '今天全站的寫入次數已用完'),
    (1, 1, 'alpha_writes_total', 'alpha_global_daily_limit', '今天全站的寫入次數已用完'),
])
def test_write_buckets_reset_at_taipei_midnight(quota_app, caplog, owner_limit, global_limit, scope, code, message):
    from conftest import guest
    make, now = quota_app
    app = make(auth_source_mode='direct', alpha_owner_writes=owner_limit, alpha_global_writes=global_limit)
    with request_client(app) as c:
        owner = guest(c)['owner_id']
        profile = {'name': 'SyntheticQuotaName', 'bio': '合成', 'timezone': 'UTC'}
        assert c.put('/api/profile', json=profile).status_code == 200
        now[0] = now[0].replace(hour=15, minute=59)
        denied = c.put('/api/profile', json=profile)
        assert denied.status_code == 409
        assert denied.json()['error'] == {
            'code': code, 'message': message + '，明天會重新計算；已保存內容仍可查看。'}
        assert write_attempts(app, owner) == (1, 1)
        messages = [record.getMessage() for record in caplog.records if record.name == 'app.auth_rate_limit']
        assert messages == [f'Alpha daily write quota exhausted: {scope}']
        now[0] += timedelta(minutes=1)
        assert c.put('/api/profile', json=profile).status_code == 200
        assert write_attempts(app, owner) == (1, 1)
        # 在午夜整點寫入的桶仍屬於今天，不能再次歸零。
        second = c.put('/api/profile', json=profile)
        assert second.status_code == 409
        assert second.json()['error']['code'] == code


def test_old_write_buckets_reused_in_place(quota_app):
    from conftest import guest
    make, now = quota_app
    app = make(auth_source_mode='direct', alpha_owner_writes=1, alpha_global_writes=1)
    with request_client(app) as c:
        owner = guest(c)['owner_id']
        profile = {'name': 'Synthetic', 'bio': '合成', 'timezone': 'UTC'}
        assert c.put('/api/profile', json=profile).status_code == 200
        source_key = app.state.service.db.limiter._bucket_key(
            'alpha_owner_writes', 'source-write:198.51.100.1')
        with app.state.service.db.connect(write=True) as db:
            db.execute("UPDATE auth_rate_buckets SET attempts=20000,window_started_at=? WHERE scope='alpha_writes_total' OR (scope='alpha_owner_writes' AND key_hash<>?)",
                       ((now[0]-timedelta(days=1)).isoformat(), source_key))
            before = db.execute("SELECT scope,key_hash FROM auth_rate_buckets ORDER BY scope,key_hash").fetchall()
        assert c.put('/api/profile', json=profile).status_code == 200
        assert write_attempts(app, owner) == (1, 1)
        with app.state.service.db.connect() as db:
            after = db.execute("SELECT scope,key_hash FROM auth_rate_buckets ORDER BY scope,key_hash").fetchall()
            assert [(row['scope'], row['key_hash']) for row in after] == [
                (row['scope'], row['key_hash']) for row in before]


def test_draft_replays_and_failed_writes_do_not_consume_daily_quota(quota_app):
    from conftest import onboard
    make, _ = quota_app
    app = make(auth_source_mode='direct', alpha_owner_writes=4, alpha_global_writes=4)
    with request_client(app) as c:
        me, _ = onboard(c)
        owner = me['owner_id']
        draft = {'raw_text': '合成經歷', 'occurred_at': '2026-10-27T00:10:00+08:00', 'request_id': 'draft-one'}
        path = '/api/experiences/drafts'
        assert c.post(path, json=dict(draft, goal_id='missing')).status_code == 404
        assert write_attempts(app, owner) == (2, 2)
        first = c.post(path, json=draft)
        assert first.status_code == 201
        retry = c.post(path, json=draft)
        assert retry.status_code == 201 and retry.json() == first.json()
        assert write_attempts(app, owner) == (3, 3)
        last = dict(draft, request_id='draft-two')
        saved = c.post(path, json=last)
        assert saved.status_code == 201
        retry = c.post(path, json=last)
        assert retry.status_code == 201 and retry.json() == saved.json()
        assert c.post(path, json=dict(last, raw_text='不同內容')).json()['error']['code'] == 'idempotency_conflict'
        assert c.post(path, json=dict(last, request_id='draft-three')).json()['error']['code'] == 'alpha_global_daily_limit'
        assert write_attempts(app, owner) == (4, 4)


def test_parallel_goal_creation_and_review_replays_do_not_consume_quota(quota_app):
    from conftest import goal_payload, guest
    make, _ = quota_app
    app = make(alpha_owner_writes=3)
    with request_client(app) as c:
        me = guest(c)
        token = c.cookies.get('lw_session')
        profile = {'name': 'Synthetic', 'bio': '合成', 'timezone': 'Asia/Taipei'}
        assert c.put('/api/profile', json=profile).status_code == 200

        def create(_):
            with request_client(app, headers={'X-CSRF-Token': me['csrf_token']}) as other:
                other.cookies.set('lw_session', token)
                return other.post('/api/goals', json=goal_payload())

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(create, range(4)))
        assert all(result.status_code == 201 for result in results)
        goal = results[0].json()
        assert all(result.json() == goal for result in results)
        assert write_attempts(app, me['owner_id']) == (2, 2)

        path = '/api/goals/' + goal['id'] + '/review'
        body = {'request_id': 'goal-review', 'expected_revision': goal['revision'],
                'decision': 'end', 'confirmed': True}
        first = c.post(path, json=body)
        assert first.status_code == 200
        again = c.post(path, json=body)
        assert again.status_code == 200 and again.json() == first.json()
        assert write_attempts(app, me['owner_id']) == (3, 3)


def test_alpha_write_defaults_and_env_overrides(monkeypatch):
    monkeypatch.delenv('LIFEWORLD_ALPHA_OWNER_WRITES', raising=False)
    monkeypatch.delenv('LIFEWORLD_ALPHA_GLOBAL_WRITES', raising=False)
    for settings in (RuntimeSettings(), RuntimeSettings.from_env()):
        assert (settings.alpha_owner_writes, settings.alpha_global_writes) == (500, 20000)
    monkeypatch.setenv('LIFEWORLD_ALPHA_OWNER_WRITES', '21')
    monkeypatch.setenv('LIFEWORLD_ALPHA_GLOBAL_WRITES', '305')
    settings = RuntimeSettings.from_env()
    assert (settings.alpha_owner_writes, settings.alpha_global_writes) == (21, 305)


def seed_bucket(app, scope, identifier, started, attempts):
    """以合成日期與計數建立既有桶。"""
    database = app.state.service.db
    key = database.limiter._bucket_key(scope, identifier)
    with database.connect(write=True) as db:
        db.execute(
            'INSERT INTO auth_rate_buckets(scope,key_hash,window_started_at,attempts) VALUES (?,?,?,?)',
            (scope, key, started.isoformat(), attempts),
        )


@pytest.mark.parametrize('scope,attempts,error_code', [
    ('alpha_owner_writes', 600, 'alpha_owner_daily_limit'),
    ('alpha_writes_total', 25000, 'alpha_global_daily_limit'),
])
@pytest.mark.parametrize('marker_offset', [7, -24, 24, 0],
                         ids=['legacy-daytime', 'yesterday', 'clock-rewind', 'same-day-marker'])
def test_seeded_daily_write_bucket(quota_app, scope, attempts, error_code, marker_offset):
    from conftest import guest
    make, _ = quota_app
    app = make()
    midnight = datetime(2026, 10, 26, 16, tzinfo=timezone.utc)
    with request_client(app) as client:
        owner = guest(client)['owner_id']
        identifier = owner if scope == 'alpha_owner_writes' else 'all'
        seed_bucket(app, scope, identifier, midnight + timedelta(hours=marker_offset), attempts)
        profile = {'name': 'Synthetic', 'bio': '合成', 'timezone': 'UTC'}
        response = client.put('/api/profile', json=profile)
        if marker_offset == 0:
            assert response.status_code == 409
            assert response.json()['error']['code'] == error_code
            return
        assert response.status_code == 200
        assert write_attempts(app, owner) == (1, 1)
        assert client.put('/api/profile', json=profile).status_code == 200
        assert write_attempts(app, owner) == (2, 2)
        with app.state.service.db.connect() as db:
            rows = db.execute(
                "SELECT window_started_at FROM auth_rate_buckets WHERE scope='alpha_writes_total' OR "
                "(scope='alpha_owner_writes' AND key_hash<>?)",
                (app.state.service.db.limiter._bucket_key('alpha_owner_writes', 'v2:global-write'),),
            ).fetchall()
        assert [datetime.fromisoformat(row['window_started_at']) for row in rows] == [midnight, midnight]


@pytest.mark.parametrize('mode,overrides,limit', [
    ('shared', {}, 3000),
    ('shared', {'alpha_global_writes': 3}, 3),
    ('direct', {}, 200),
])
def test_hourly_source_write_gate(quota_app, mode, overrides, limit):
    from conftest import guest
    make, now = quota_app
    app = make(auth_source_mode=mode, **overrides)
    started = now[0] + timedelta(minutes=17)
    now[0] = started
    scope = 'alpha_owner_writes'
    identifier = 'v2:global-write' if mode == 'shared' else 'source-write:198.51.100.1'
    seed_bucket(app, scope, identifier, started, limit - 1)
    with request_client(app, client=('198.51.100.1', 1000)) as client:
        guest(client)
        profile = {'name': 'Synthetic', 'bio': '合成', 'timezone': 'UTC'}
        assert client.put('/api/profile', json=profile).status_code == 200
        now[0] = started + timedelta(seconds=3599)
        denied = client.put('/api/profile', json=profile)
        assert denied.status_code == 429
        assert denied.json()['error']['code'] == 'rate_limited'
        assert denied.headers['X-RateLimit-Scope'] == scope
        assert denied.headers['Retry-After'] == '1'
        now[0] += timedelta(seconds=1)
        assert client.put('/api/profile', json=profile).status_code == 200


def test_shared_source_write_env(monkeypatch):
    name = 'LIFEWORLD_ALPHA_SHARED_SOURCE_WRITES'
    monkeypatch.delenv(name, raising=False)
    assert RuntimeSettings().alpha_shared_source_writes == 3000
    assert RuntimeSettings.from_env().alpha_shared_source_writes == 3000
    monkeypatch.setenv(name, '1234')
    assert RuntimeSettings.from_env().alpha_shared_source_writes == 1234
    for invalid in ('0', '-1', '1.5'):
        monkeypatch.setenv(name, invalid)
        with pytest.raises(ValueError):
            RuntimeSettings.from_env()
