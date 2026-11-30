from datetime import datetime, timezone  # 處理 UTC、發生時間與期限

import pytest  # 使用測試資源、參數化及例外斷言
import os
from fastapi.testclient import TestClient  # 載入此模組需要的相依工具

from app.main import create_app  # 使用正式 App 工廠建立服務或測試實例
from app.config import DemoPolicy  # 載入本機開發設定


@pytest.fixture  # 註冊可由 pytest 注入並清理的測試資源
def app(tmp_path):  # 建立使用暫存資料庫與固定時鐘的測試 App
    database = None
    if os.environ.get('LIFEWORLD_TEST_BACKEND') == 'postgresql':
        from pg_support import database as pg_database
        database = pg_database()
    return create_app(data_dir=tmp_path, database=database, policy=DemoPolicy(points_per_experience=3, max_upload_bytes=4096),
                      clock=lambda: datetime(2026, 10, 27, 7, 0, tzinfo=timezone.utc))  # 回傳後續測試步驟所需資料


@pytest.fixture  # 註冊可由 pytest 注入並清理的測試資源
def client(app):  # 提供自動關閉的 FastAPI 測試用戶端
    with TestClient(app) as client:  # 以區塊生命週期確保資源在結束時關閉
        yield client  # 提供區塊或測試使用的資源，之後繼續清理


@pytest.fixture
def enable_person_simulation(monkeypatch):
    # 只在驗證保留的舊路由契約時開旗標，模型仍使用測試替身。
    monkeypatch.setenv('LIFEWORLD_PERSON_SIMULATION_ENABLED', 'true')


def memory_closed_on_postgres(app, clients):
    """規格（表規格與擬真資料交接 v1.1）：relationship_features／relationship_memory_preferences 這一輪 PostgreSQL 不建。
    PostgreSQL 上改驗證功能關閉：兩表不存在、個人化 API 一律 503 memory_not_open、帳號資料不變。
    SQLite 回傳 False，由原測試照常驗證完整行為；PostgreSQL 驗證完回傳 True。"""
    if app.state.service.db.backend != 'postgresql':
        return False
    assert app.state.feature_store is None  # 預設不開；PostgreSQL 沒有這兩張表，不能開
    with app.state.service.db.connect() as c:
        absent = c.execute("SELECT to_regclass('relationship_features') IS NULL AND to_regclass('relationship_memory_preferences') IS NULL")
        assert bool(absent.fetchone()[0])  # PG 連線層把布林轉成 1／0
    for client in clients:
        before = client.get('/api/state').json()
        for method, body in (('GET', None), ('PUT', {'enabled': True, 'preferences': {'summary_style': 'concise'}}), ('DELETE', None)):
            response = client.request(method, '/api/personalization', json=body)
            assert response.status_code == 503 and response.json()['error']['code'] == 'memory_not_open', (method, response.text)
        assert client.get('/api/state').json() == before
    return True


@pytest.fixture
def sqlite_app(tmp_path):
    """專門重現 SQLite 歷史上可存在、PG 約束已禁止的舊資料狀態。"""
    return create_app(data_dir=tmp_path, policy=DemoPolicy(points_per_experience=3, max_upload_bytes=4096),
                      clock=lambda: datetime(2026,10,27,7,0,tzinfo=timezone.utc))


@pytest.fixture
def sqlite_client(sqlite_app):
    with TestClient(sqlite_app) as client:
        yield client


def guest(client):  # 取得既有訪客身分或建立新的訪客世界
    result = client.post('/api/auth/guest')  # 透過實際測試用戶端操作 API 並保留回應
    assert result.status_code in (200, 201), result.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    client.headers['X-CSRF-Token'] = result.json()['csrf_token']  # 保存「client.headers['X-CSRF-Token']」供後續驗證或回傳使用
    return result.json()  # 回傳後續測試步驟所需資料


def goal_payload(request_id='goal-1'):  # 建立含三項行動的目標測試資料
    return {'request_id': request_id, 'title': '靠近更好的自己', 'outcome': '完成一個自己的作品', 'deadline': '2026-11-30',
            'actions': [{'title': title, 'unit': unit, 'target': '10', 'level': i + 1, 'weekdays': [0, 2, 4], 'dates': ['2026-10-' + str(day) for day in [28, 30]] + ['2026-11-' + str(day).zfill(2) for day in [2, 4, 6, 9, 11, 13, 16, 18, 20, 23, 25, 27, 30]]}
                        for i, (title, unit) in enumerate([('練習', '小時'), ('記錄', '篇'), ('交流', '次')])]}  # 回傳後續測試步驟所需資料


def onboard(client):  # 完成訪客、Bio 與第一目標的測試前置流程
    me = guest(client)  # 取得既有訪客身分或建立新的訪客世界
    assert client.put('/api/profile', json={'name': '小光', 'bio': '每天前進一點', 'timezone': 'Asia/Taipei'}).status_code == 200  # 核對 HTTP 狀態，避免失敗請求被當成成功
    response = client.post('/api/goals', json=goal_payload())  # 透過實際測試用戶端操作 API 並保留回應
    assert response.status_code == 201, response.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    return me, response.json()  # 回傳後續測試步驟所需資料


def register(client, username='lumi_user'):  # 升級測試帳號並更新 CSRF 標頭
    result = client.post('/api/auth/claim', json={'username': username, 'password': 'a-good-password-2026'})  # 透過實際測試用戶端操作 API 並保留回應
    assert result.status_code == 200, result.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    client.headers['X-CSRF-Token'] = result.json()['csrf_token']  # 保存「client.headers['X-CSRF-Token']」供後續驗證或回傳使用
    return result.json()  # 回傳後續測試步驟所需資料


def draft(client, goal, **overrides):  # 建立可覆寫欄位的虛構經歷草稿
    # 共用成功案例必須在新目標期間內；期外拒絕由專用邊界測試明確覆蓋。
    payload = {'raw_text': '今天練習了半小時，感到很充實。', 'occurred_at': '2026-10-27T00:10:00+08:00',
               'goal_id': goal['id'], 'contributions': [{'action_id': goal['actions'][0]['id'], 'quantity': '0.5'}]}  # 準備將送出或用於指紋比對的完整內容
    payload.update(overrides)  # 合併本次明確設定的欄位
    response = client.post('/api/experiences/drafts', json=payload)  # 透過實際測試用戶端操作 API 並保留回應
    assert response.status_code == 201, response.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    return response.json()  # 回傳後續測試步驟所需資料


def confirm_payload(d, request_id='confirm-1', **overrides):  # 建立攜帶版本與提交代碼的人工確認測試資料
    result = {'request_id': request_id, 'expected_revision': d['revision'], 'summary': '練習了半小時。',
              'person_id': d.get('person_id'), 'contributions': d['contributions'], 'tasks': ['明天繼續練習']}  # 透過實際測試用戶端操作 API 並保留回應
    result.update(overrides)  # 合併本次明確設定的欄位
    return result  # 回傳後續測試步驟所需資料


def grant_draft_ai_consent(client, request_id='draft-consent'):
    """測試必須明確選用草稿AI；不以背景或其他用途授權代替。"""
    policy=client.get('/api/ai/draft-consent')
    assert policy.status_code==200,policy.text
    response=client.post('/api/ai/draft-consent',json={'request_id':request_id,'policy_fingerprint':policy.json()['policy_fingerprint'],'confirmed':True})
    assert response.status_code==200,response.text
    return response.json()
