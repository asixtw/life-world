import base64  # 解碼虛構的測試圖片

import pytest  # 使用測試資源、參數化及例外斷言
from fastapi.testclient import TestClient  # 載入此模組需要的相依工具

from conftest import onboard, register, draft, confirm_payload  # 共用測試資料與前置流程

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNkaGBgYGBgYmBgYGBgAAAGKgCE5tEtPAAAAABJRU5ErkJggg==')  # 準備供上傳驗收使用的有效虛構圖片


def upload(client, goal, content=PNG, name='成果.png', mime='image/png'):  # 驗證權限與圖片內容後保存目標佐證
    return client.post('/api/goals/' + goal['id'] + '/evidence', files={'file': (name, content, mime)})  # 回傳後續測試步驟所需資料


def test_goal_needs_evidence_and_explicit_human_confirmation(client):  # 驗證：完成成果須有佐證與使用者明確確認
    _, goal = onboard(client)  # 完成訪客、Bio 與第一目標的測試前置流程
    path = '/api/goals/' + goal['id'] + '/complete'  # 保存「path」供後續驗證或回傳使用
    assert client.post(path, json={'request_id': 'done-1', 'evidence_ids': [], 'confirmed': True}).status_code == 422  # 核對 HTTP 狀態，避免失敗請求被當成成功
    evidence = upload(client, goal)  # 驗證權限與圖片內容後保存目標佐證
    assert evidence.status_code == 201, evidence.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    eid = evidence.json()['id']  # 保存「eid」供後續驗證或回傳使用
    assert client.post(path, json={'request_id': 'done-1', 'evidence_ids': [eid], 'confirmed': False}).status_code == 422  # 核對 HTTP 狀態，避免失敗請求被當成成功
    body = {'expected_revision': goal['revision'], 'request_id': 'done-1', 'evidence_ids': [eid], 'confirmed': True, 'reflection': '我確認已完成成果'}  # 保存「body」供後續驗證或回傳使用
    result = client.post(path, json=body)  # 透過實際測試用戶端操作 API 並保留回應
    assert result.status_code == 200, result.text  # 核對 HTTP 狀態，避免失敗請求被當成成功
    assert client.post(path, json=body).json() == result.json()  # 斷言完成成果須有佐證與使用者明確確認的預期結果
    assert client.get('/api/state').json()['goals'][0]['status'] == 'completed'  # 斷言完成成果須有佐證與使用者明確確認的預期結果
    assert client.get('/api/state').json()['rewards']['total'] == 0  # 核對積分帳本符合本案例預期
    assert client.get('/api/evidence/' + eid).content == PNG  # 斷言完成成果須有佐證與使用者明確確認的預期結果


def test_duplicate_upload_reuses_evidence(client):  # 驗證：相同圖片重傳沿用原佐證
    _, goal = onboard(client)  # 完成訪客、Bio 與第一目標的測試前置流程
    a = upload(client, goal); b = upload(client, goal)  # 驗證權限與圖片內容後保存目標佐證
    assert a.json()['id'] == b.json()['id']  # 斷言相同圖片重傳沿用原佐證的預期結果
    assert len(client.get('/api/goals/' + goal['id']).json()['evidence']) == 1  # 斷言相同圖片重傳沿用原佐證的預期結果


@pytest.mark.parametrize('content,name,mime,code', [(b'', 'empty.png', 'image/png', 422), (b'x' * 4097, 'large.png', 'image/png', 413), (b'<script>bad</script>', 'fake.png', 'image/png', 415), (PNG, '../../secret.png', 'image/png', 422), (PNG, 'file.svg', 'image/svg+xml', 415), (PNG[:30], 'broken.png', 'image/png', 415)])  # 以同一組斷言涵蓋多種正常、異常或邊界輸入
def test_invalid_upload(client, content, name, mime, code):  # 驗證：拒絕空檔、過大、偽造或損毀圖片
    _, goal = onboard(client)  # 完成訪客、Bio 與第一目標的測試前置流程
    assert upload(client, goal, content, name, mime).status_code == code  # 核對 HTTP 狀態，避免失敗請求被當成成功
    assert client.get('/api/goals/' + goal['id']).json()['evidence'] == []  # 斷言拒絕空檔、過大、偽造或損毀圖片的預期結果


def test_other_goal_and_other_owner_evidence_rejected(app, client):  # 驗證：拒絕引用其他目標或帳號的佐證
    _, goal = onboard(client); evidence = upload(client, goal).json()  # 完成訪客、Bio 與第一目標的測試前置流程
    from conftest import goal_payload  # 共用測試資料與前置流程
    assert client.post('/api/goals/' + goal['id'] + '/complete', json={'expected_revision': goal['revision'], 'request_id': 'first-done', 'evidence_ids': [evidence['id']], 'confirmed': True}).status_code == 200  # 單一目標規則要求先完成前一個。
    second = client.post('/api/goals', json=goal_payload('goal-2')).json()  # 透過實際測試用戶端操作 API 並保留回應
    assert client.post('/api/goals/' + second['id'] + '/complete', json={'expected_revision': second['revision'], 'request_id': 'done', 'evidence_ids': [evidence['id']], 'confirmed': True}).status_code == 404  # 核對 HTTP 狀態，避免失敗請求被當成成功
    with TestClient(app) as other:  # 以區塊生命週期確保資源在結束時關閉
        _, g = onboard(other)  # 完成訪客、Bio 與第一目標的測試前置流程
        assert other.get('/api/evidence/' + evidence['id']).status_code == 404  # 核對 HTTP 狀態，避免失敗請求被當成成功
        assert upload(other, goal).status_code == 404  # 核對 HTTP 狀態，避免失敗請求被當成成功
        assert other.post('/api/goals/' + g['id'] + '/complete', json={'expected_revision': g['revision'], 'request_id': 'done', 'evidence_ids': [evidence['id']], 'confirmed': True}).status_code == 404  # 核對 HTTP 狀態，避免失敗請求被當成成功


def test_completed_goal_contribution_policy_is_explicit_and_preserves_draft(client):  # 驗證：已完成目標的貢獻更正被明確限制且草稿保留
    _, goal = onboard(client); d = draft(client, goal); e = upload(client, goal).json()  # 完成訪客、Bio 與第一目標的測試前置流程
    assert client.post('/api/goals/' + goal['id'] + '/complete', json={'expected_revision': goal['revision'], 'request_id': 'done', 'evidence_ids': [e['id']], 'confirmed': True}).status_code == 200  # 核對 HTTP 狀態，避免失敗請求被當成成功
    result = client.post('/api/drafts/' + d['id'] + '/confirm', json=confirm_payload(d))  # 透過實際測試用戶端操作 API 並保留回應
    assert result.status_code == 409  # 核對 HTTP 狀態，避免失敗請求被當成成功
    assert result.json()['error']['code'] == 'policy_required'  # 斷言已完成目標的貢獻更正被明確限制且草稿保留的預期結果
    assert client.get('/api/drafts/' + d['id']).json()['status'] == 'draft'  # 斷言已完成目標的貢獻更正被明確限制且草稿保留的預期結果


@pytest.mark.parametrize('kind', ['preparation', 'simulation', 'message'])  # 以同一組斷言涵蓋多種正常、異常或邊界輸入
def test_creative_notes_never_change_reality(client, kind):  # 驗證：準備、模擬與訊息筆記不改正式事實或積分
    onboard(client); register(client)  # 完成訪客、Bio 與第一目標的測試前置流程
    p = client.post('/api/people', json={'name': '朋友'}).json()  # 透過實際測試用戶端操作 API 並保留回應
    result = client.post('/api/notes', json={'person_id': p['id'], 'kind': kind, 'title': '先練習表達', 'content': '模擬台詞，非真人發言'})  # 透過實際測試用戶端操作 API 並保留回應
    assert result.status_code == 201  # 核對 HTTP 狀態，避免失敗請求被當成成功
    state = client.get('/api/state').json()  # 透過實際測試用戶端操作 API 並保留回應
    assert len(state['notes']) == 1  # 斷言準備、模擬與訊息筆記不改正式事實或積分的預期結果
    assert state['experiences'] == []  # 斷言準備、模擬與訊息筆記不改正式事實或積分的預期結果
    assert state['rewards']['total'] == 0  # 核對積分帳本符合本案例預期
    assert state['people'][0]['interaction_count'] == 0  # 斷言準備、模擬與訊息筆記不改正式事實或積分的預期結果


def test_body_only_note_preserves_legacy_notes_and_formal_progress(app, client):
    _, goal = onboard(client)
    register(client)
    person = client.post('/api/people', json={'name': '朋友'}).json()
    d = draft(client, goal)
    confirmed = client.post('/api/drafts/' + d['id'] + '/confirm', json=confirm_payload(d, person_id=person['id']))
    assert confirmed.status_code == 201, confirmed.text
    source = confirmed.json()['experience_id']
    legacy = client.post('/api/notes', json={
        'person_id': person['id'], 'kind': 'message', 'title': '舊標題', 'content': '舊筆記原文',
        'source_experience_ids': [source],
    })
    assert legacy.status_code == 201, legacy.text
    before = client.get('/api/state').json()

    unbound = client.post('/api/notes', json={'content': '記下今天的想法'})
    bound = client.post('/api/notes', json={'content': '留給自己的備忘', 'person_id': person['id']})
    assert unbound.status_code == bound.status_code == 201, (unbound.text, bound.text)
    assert unbound.json()['person_id'] is None
    assert unbound.json()['title'] == bound.json()['title'] == ''
    assert client.post('/api/notes', json={'content': '  \n  '}).status_code == 422

    after = client.get('/api/state').json()
    assert {note['id']: note for note in after['notes']} == {
        note['id']: note for note in (legacy.json(), unbound.json(), bound.json())
    }
    overview = client.get('/api/people/' + person['id'] + '/overview').json()
    assert {note['id'] for note in overview['notes']} == {legacy.json()['id'], bound.json()['id']}
    for key in ('experiences', 'streak', 'goals', 'rewards', 'people'):
        assert after[key] == before[key]
    with TestClient(app) as other:
        onboard(other)
        register(other, 'private_note_other_owner')
        assert other.get('/api/state').json()['notes'] == []
        assert other.post('/api/notes', json={'content': '其他帳號', 'person_id': person['id']}).status_code == 404


def test_data_survives_new_app_instance(app, client, tmp_path):  # 驗證：重建服務後仍可讀已保存資料
    from app.main import create_app  # 使用正式 App 工廠建立服務或測試實例
    _, goal = onboard(client); d = draft(client, goal)  # 完成訪客、Bio 與第一目標的測試前置流程
    client.post('/api/drafts/' + d['id'] + '/confirm', json=confirm_payload(d))  # 透過實際測試用戶端操作 API 並保留回應
    register(client)  # 升級測試帳號並更新 CSRF 標頭
    # 重啟必須沿用同一 backend；PG 不可藉建立空 SQLite 假裝驗證持久性。
    database = None
    if app.state.service.db.backend == 'postgresql':
        from app.postgres import PostgresDatabase
        database = PostgresDatabase(app.state.service.db.settings)
    with TestClient(create_app(data_dir=tmp_path, database=database, policy=app.state.service.policy, clock=app.state.service.clock)) as restarted:  # 以區塊生命週期確保資源在結束時關閉
        assert restarted.post('/api/auth/login', json={'username': 'lumi_user', 'password': 'a-good-password-2026'}).status_code == 200  # 核對 HTTP 狀態，避免失敗請求被當成成功
        state = restarted.get('/api/state').json()  # 透過實際測試用戶端操作 API 並保留回應
        assert state['rewards']['total'] == 3  # 核對積分帳本符合本案例預期
        assert state['goals'][0]['actions'][0]['progress'] == '0.5'  # 斷言重建服務後仍可讀已保存資料的預期結果
        assert len(state['experiences']) == 1  # 斷言重建服務後仍可讀已保存資料的預期結果


def test_note_edit_and_delete_preserve_formal_data(app, client):
    _, goal = onboard(client)
    register(client)
    person = client.post('/api/people', json={'name': '朋友'}).json()
    d = draft(client, goal)
    confirmed = client.post('/api/drafts/' + d['id'] + '/confirm', json=confirm_payload(d, person_id=person['id']))
    assert confirmed.status_code == 201, confirmed.text
    source = confirmed.json()['experience_id']
    created = client.post('/api/notes', json={
        'content': '原文', 'title': '舊標題', 'kind': 'message',
        'person_id': person['id'], 'source_experience_ids': [source],
    })
    assert created.status_code == 201, created.text
    note = created.json()
    path = '/api/notes/' + note['id']
    before = client.get('/api/state').json()

    with TestClient(app) as anonymous, TestClient(app) as other:
        onboard(other)
        for method, payload in [('PATCH', {'content': '其他人的修改'}), ('DELETE', None)]:
            assert anonymous.request(method, path, json=payload).status_code == 401
            assert other.request(method, path, json=payload).status_code == 404
        csrf = client.headers.pop('X-CSRF-Token')
        try:
            for method, payload in [('PATCH', {'content': '缺少安全驗證'}), ('DELETE', None)]:
                response = client.request(method, path, json=payload)
                assert response.status_code == 403 and response.json()['error']['code'] == 'csrf_failed'
        finally:
            client.headers['X-CSRF-Token'] = csrf
    for invalid in ('', '  \n ', '字' * 20001):
        assert client.patch(path, json={'content': invalid}).status_code == 422
    assert client.get('/api/state').json()['notes'] == [note]

    edited = client.patch(path, json={'content': '  ' + '字' * 20000 + '  '})
    assert edited.status_code == 200, edited.text
    assert edited.json() == {**note, 'content': '字' * 20000}
    edited = client.patch(path, json={'content': '  新正文  ', 'title': ' 新標題 '})
    assert edited.status_code == 200, edited.text
    assert edited.json() == {**note, 'content': '新正文', 'title': '新標題'}
    assert client.get('/api/people/' + person['id'] + '/overview').json()['notes'] == [edited.json()]

    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 404
    with app.state.service.db.connect() as c:
        assert c.execute('SELECT note_id FROM note_sources WHERE note_id=?', (note['id'],)).fetchone() is None
    after = client.get('/api/state').json()
    assert after['notes'] == []
    for key in ('experiences', 'streak', 'goals', 'rewards', 'people'):
        assert after[key] == before[key]


def test_person_profile_note_mutations_are_indistinguishable_from_missing(client):
    import json
    from app.persons import PROFILE_TITLE
    from legacy_profile_support import save_legacy_profile

    onboard(client)
    register(client)
    person = client.post('/api/persons', json={'name': '人物甲', 'request_id': 'person-1'}).json()
    saved = save_legacy_profile(client, person['id'], {
        'request_id': 'profile-1', 'expected_profile_id': None, 'fields': {'background': '正式設定'},
    })
    assert saved.status_code == 200, saved.text
    profile = saved.json()
    with client.app.state.service.db.connect() as c:
        original = c.execute('SELECT * FROM notes WHERE id=?', (profile['id'],)).fetchone()
        assert original['title'] == PROFILE_TITLE
    path = '/api/notes/' + profile['id']
    for method, payload in [('PATCH', {'content': '覆寫設定'}), ('DELETE', None)]:
        response = client.request(method, path, json=payload)
        missing = client.request(method, '/api/notes/missing', json=payload)
        assert response.status_code == missing.status_code == 404
        assert response.json() == missing.json()
    with client.app.state.service.db.connect() as c:
        assert dict(c.execute('SELECT * FROM notes WHERE id=?', (profile['id'],)).fetchone()) == dict(original)
    assert client.get('/api/persons/' + person['id']).json()['profile'] == profile

    # 相同內容但無正式保存回執的舊筆記仍可編輯及刪除。
    private = client.post('/api/notes', json={
        'title': PROFILE_TITLE, 'person_id': person['id'],
        'content': json.dumps(json.loads(original['content']), ensure_ascii=False),
    })
    assert private.status_code == 201, private.text
    private_path = '/api/notes/' + private.json()['id']
    assert client.patch(private_path, json={'content': '新的私人內容'}).status_code == 200
    assert client.delete(private_path).status_code == 204
