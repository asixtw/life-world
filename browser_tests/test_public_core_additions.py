"""只驗證新增UI／偏好；傳輸明示替身，不宣稱真實模型或素材已核准。"""
import os
import re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
from test_journey import BASE, page
from test_today import start_first_goal

ROOT=Path(__file__).resolve().parents[1]


def test_audio_independent_switches_approval_gate_and_receipt_deduplication():
    with sync_playwright() as pw:
        browser=pw.chromium.launch();page=browser.new_page()
        page.route('https://synthetic.test/**',lambda route:route.fulfill(body='<details id="audio-preferences"></details>',content_type='text/html'))
        page.goto('https://synthetic.test/');page.evaluate('()=>{localStorage.clear();window.played=[];window.Audio=class{constructor(url){this.url=url}play(){played.push(this.url);return Promise.resolve()}pause(){}};}')
        page.add_script_tag(path=str(ROOT/'app/static/audio.js'));page.evaluate("document.dispatchEvent(new Event('DOMContentLoaded'))")
        page.locator('summary').click()
        expect(page.get_by_label('音效',exact=True)).not_to_be_checked();expect(page.get_by_label('音樂',exact=True)).not_to_be_checked()
        page.get_by_label('音效',exact=True).check();expect(page.get_by_label('音樂',exact=True)).not_to_be_checked()
        page.evaluate("WorldAudio.configure({assets:{'experience-confirmed':{kind:'sound',url:'/static/audio/test.wav',approved:false}}});WorldAudio.feedback('/drafts/d/confirm','POST',{experience_id:'e'},'owner')")
        assert page.evaluate('played.length')==0
        page.evaluate("WorldAudio.configure({assets:{'experience-confirmed':{kind:'sound',url:'/static/audio/test.wav',approved:true},'music':{kind:'music',url:'https://unapproved.invalid/test.mp3',approved:true}}});WorldAudio.feedback('/drafts/d/confirm','POST',{experience_id:'e2'},'owner');WorldAudio.feedback('/drafts/d/confirm','POST',{experience_id:'e2'},'owner')")
        assert page.evaluate('played')==['/static/audio/test.wav']
        page.get_by_label('音樂',exact=True).check();page.get_by_label('音效',exact=True).uncheck()
        assert page.evaluate('WorldAudio.preferences')=={'sound':False,'music':True}
        browser.close()


def test_private_notes_share_one_screen_and_never_start_simulation(page):
    """舊連結、人物卡與帳號都可回讀，開啟頁面不觸發模擬或寫入。"""
    requests = []
    errors = []
    page.on('request', lambda request: requests.append(request))
    page.on('pageerror', lambda error: errors.append(str(error)))
    # 即使通用 AI 可用，私人筆記也只保留手動寫入入口。
    page.route('**/api/capabilities', lambda route: route.fulfill(
        json={**route.fetch().json(), 'ai_available': True},
    ))
    start_first_goal(page)
    expect(page.locator('.today-habits')).to_be_visible()
    csrf = page.request.get(BASE + '/api/auth/me').json()['csrf_token']
    claim = page.request.post(BASE + '/api/auth/claim', headers={'X-CSRF-Token': csrf}, data={
        'username': 'private_notes_' + uuid4().hex[:10], 'password': 'synthetic-notes-password',
    })
    assert claim.ok, claim.text()
    headers = {'X-CSRF-Token': claim.json()['csrf_token']}

    def post(path, data):
        response = page.request.post(BASE + '/api/' + path, headers=headers, data=data)
        assert response.status == 201, response.text()
        return response.json()

    person = post('people', {'name': '林先生'})
    other = post('people', {'name': '小雅'})
    script = '<script>window.noteExecuted = true</script>'
    unbound_text = '下次開會前，先寫下三個想問的問題。'
    person_text = '想先聽聽林先生對作品方向的想法。'
    post('notes', {'kind': 'simulation', 'title': '舊模擬筆記', 'content': script, 'person_id': other['id']})
    post('notes', {'kind': 'preparation', 'title': '給自己的提醒', 'content': unbound_text})
    post('notes', {'kind': 'message', 'title': '下次聊作品', 'content': person_text, 'person_id': person['id']})
    page.reload()
    expect(page.locator('.today-habits')).to_be_visible()
    old_names = re.compile('人物劇場|小劇場|草稿箱')
    expect(page.locator('body')).not_to_contain_text(old_names)

    nav = page.locator('#nav')
    expect(nav.get_by_role('link')).to_have_count(4)
    for index, name in enumerate(('世界', '目標', '紀錄', '關係')):
        expect(nav.get_by_role('link').nth(index)).to_have_accessible_name(name)
    records = nav.get_by_role('link', name='紀錄', exact=True)
    relationships = nav.get_by_role('link', name='關係', exact=True)
    records.click()
    primary = page.get_by_role('link', name='新的經歷')
    notes_link = page.get_by_role('link', name='私人筆記', exact=True)
    expect(primary).to_have_class('primary')
    expect(notes_link).to_have_class('text-button')
    assert primary.bounding_box()['y'] < notes_link.bounding_box()['y']
    notes_link.click()

    def check_notes_screen():
        expect(page.get_by_role('heading', name='私人筆記', exact=True)).to_be_visible()
        expect(page.get_by_text('僅存在你的帳號內，不計入正式紀錄或連勝，不會自動交給 AI。', exact=True)).to_be_visible()
        expect(page.locator('#note-form').get_by_role('textbox')).to_have_count(1)
        expect(page.locator('#note-form select, #note-form [name=title]')).to_have_count(0)
        expect(page.locator('body')).not_to_contain_text(old_names)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    def capture(filename):
        output = os.environ.get('LIFEWORLD_PRIVATE_NOTES_SCREENSHOTS')
        if output:
            page.screenshot(path=str(Path(output) / filename), animations='disabled')

    check_notes_screen()
    expect(records).to_have_attribute('aria-current', 'page')
    expect(page.locator('.note-card')).to_have_count(3)
    expect(page.get_by_text(unbound_text, exact=True)).to_be_visible()
    expect(page.get_by_text(person_text, exact=True)).to_be_visible()
    expect(page.get_by_text(script, exact=True)).to_be_visible()
    assert page.locator('.note-card script').count() == 0
    assert page.evaluate('window.noteExecuted === undefined')
    capture('private-notes-list.png')

    relationships.click()
    page.get_by_role('tab', name='收藏冊').click()
    page.get_by_role('button', name='選取林先生', exact=True).click()
    page.get_by_role('link', name='查看人物卡', exact=True).click()
    expect(page.locator('body')).not_to_contain_text(old_names)
    page.get_by_role('link', name='私人筆記', exact=True).click()
    check_notes_screen()
    expect(relationships).to_have_attribute('aria-current', 'page')
    expect(page.locator('.note-card')).to_have_count(1)
    expect(page.get_by_text(person_text, exact=True)).to_be_visible()
    expect(page.get_by_text('關於〈林先生〉的私人筆記', exact=True)).to_be_visible()
    capture('person-card-private-notes.png')

    page.locator('#account-button').click()
    page.locator('#account-dialog').get_by_role('link', name='私人筆記', exact=True).click()
    expect(page.locator('#account-dialog')).not_to_be_visible()
    expect(page.locator('.note-card')).to_have_count(3)

    for route in ('notes', 'private-notes'):
        page.goto(BASE + '/#' + route)
        expect(page).to_have_url(BASE + '/#private-notes')
        check_notes_screen()
        expect(page.locator('.note-card')).to_have_count(3)
    for route in (f"notes?person={person['id']}", f"theater/{person['id']}?mode=simulation"):
        page.goto(BASE + '/#' + route)
        expect(page).to_have_url(BASE + '/#private-notes?person=' + person['id'])
        check_notes_screen()
        expect(page.locator('.note-card')).to_have_count(1)
        expect(page.get_by_text(person_text, exact=True)).to_be_visible()

    def note_requests():
        return [request for request in requests if request.method == 'POST' and request.url.endswith('/api/notes')]

    assert note_requests() == []
    new_text = '下次先問對方想看哪個版本。'
    page.get_by_label('筆記內容', exact=True).fill(new_text)
    with page.expect_response(lambda response: response.url.endswith('/api/notes')) as saved:
        page.get_by_role('button', name='留下這段想法').click()
    assert saved.value.status == 201
    assert saved.value.request.post_data_json == {'content': new_text, 'person_id': person['id']}
    expect(page.locator('.note-card')).to_have_count(2)
    expect(page.get_by_text(new_text, exact=True)).to_be_visible()
    assert len(note_requests()) == 1
    assert not any(request.url.endswith('/simulation') for request in requests)

    page.goto(BASE + '/#theater/missing-person?mode=review')
    expect(page.get_by_text('找不到這位人物。', exact=False)).to_be_visible()
    expect(page.locator('#note-form')).to_have_count(0)
    page.get_by_role('link', name='返回關係', exact=True).click()
    expect(page.get_by_role('tab', name='收藏冊')).to_have_attribute('aria-selected', 'true')
    assert errors == []


def test_audio_success_hook_never_runs_for_failed_api_response():
    """直接執行新增hook所在的正式api函式；失敗不得播放成功回饋。"""
    import re
    source=(ROOT/'app/static/app.js').read_text()
    api=source[source.index('async function api('):source.index('async function refresh(')]
    with sync_playwright() as pw:
        browser=pw.chromium.launch();page=browser.new_page();page.set_content('<main></main>')
        page.evaluate('''()=>{window.calls=[];window.state={csrf:'synthetic',me:{owner_id:'o'}};window.WorldAudio={feedback:(...args)=>calls.push(args)};window.fetch=async()=>new Response(JSON.stringify({experience_id:'e'}),{status:201,headers:{'Content-Type':'application/json'}});}''')
        page.add_script_tag(content=api)
        assert page.evaluate("api('/drafts/d/confirm',{method:'POST',body:{request_id:'synthetic'}})")=={'experience_id':'e'}
        assert page.evaluate('calls.length')==1
        page.evaluate("window.fetch=async()=>new Response(JSON.stringify({error:{message:'合成失敗'}}),{status:500,headers:{'Content-Type':'application/json'}})")
        assert page.evaluate("async()=>{try{await api('/drafts/d/confirm',{method:'POST',body:{}});return false;}catch(e){return true;}}") is True
        assert page.evaluate('calls.length')==1
        browser.close()


def test_mobile_private_note_prompts_and_lifecycle(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    start_first_goal(page)
    expect(page.locator('.today-habits')).to_be_visible()
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()
    page.get_by_role('link', name='私人筆記', exact=True).click()
    expect(page.get_by_role('heading', name='私人筆記', exact=True)).to_be_visible()
    expect(page.get_by_text('不是每件事都需要有答案。有時候，先寫下來就好。')).to_be_visible()
    expect(page.get_by_text('僅存在你的帳號內，不計入正式紀錄或連勝，不會自動交給 AI。')).to_be_visible()
    editor = page.get_by_placeholder('想到什麼就寫下來…')
    editor.fill('下週再試一次。')
    prompts = page.get_by_role('group', name='寫作靈感')
    expect(prompts.get_by_role('button')).to_have_count(3)
    writes = []
    page.on('request', lambda request: writes.append(request.url)
            if request.method in ('POST', 'PATCH', 'DELETE') and '/api/' in request.url else None)
    for label, opening in (
        ('最近卡住的事', '最近卡住的是 '),
        ('想對某人說的話', '我想對你說 '),
        ('還沒成形的念頭', '我有個還沒成形的念頭 '),
    ):
        prompts.get_by_role('button', name=label, exact=True).click()
        expect(editor).to_have_value(opening + '下週再試一次。')
        expect(editor).to_be_focused()
    assert writes == []

    editor.fill('今天先把這個念頭留下來。')
    with page.expect_response(lambda response: response.url.endswith('/api/notes') and response.request.method == 'POST') as saved:
        page.get_by_role('button', name='留下這段想法').click()
    assert saved.value.status == 201
    path = '/api/notes/' + saved.value.json()['id']
    card = page.locator('.note-card')
    expect(card.get_by_text('今天先把這個念頭留下來。', exact=True)).to_be_visible()
    edit = card.get_by_role('button', name='編輯', exact=True)
    delete = card.get_by_role('button', name='刪除', exact=True)
    expect(edit).to_be_visible()
    expect(delete).to_be_visible()
    expect(page.locator('[href^="#goal-new"], [data-action*="goal"]')).to_have_count(0)
    # 用完整 UI 的文字驗證，避免只依賴某個預期的按鈕屬性。
    expect(page.locator('.private-notes')).not_to_contain_text('設成' + '目標')
    if screenshots := os.environ.get('LIFEWORLD_P0_SCREENSHOTS'):
        expect(page.locator('#toast')).not_to_have_class('visible')
        page.evaluate('window.scrollTo(0, 0)')
        expect(prompts).to_be_in_viewport()
        expect(edit).to_be_in_viewport()
        expect(delete).to_be_in_viewport()
        page.screenshot(path=str(Path(screenshots) / 'private-notes-p0.png'), animations='disabled')

    editor.fill('這是尚未送出的另一段筆記。')
    edit.click()
    inline = card.get_by_label('編輯筆記內容', exact=True)
    expect(inline).to_have_value('今天先把這個念頭留下來。')
    inline.fill('想多留一點時間，把接下來的一步想清楚。')
    with page.expect_response(lambda response: response.url.endswith(path) and response.request.method == 'PATCH') as edited:
        card.get_by_role('button', name='保存修改').click()
    assert edited.value.status == 200
    expect(card.get_by_text('想多留一點時間，把接下來的一步想清楚。', exact=True)).to_be_visible()
    expect(editor).to_have_value('這是尚未送出的另一段筆記。')
    editor.fill('')
    page.reload()
    expect(card.get_by_text('想多留一點時間，把接下來的一步想清楚。', exact=True)).to_be_visible()

    delete.click()
    confirm = card.get_by_role('button', name='確認刪除')
    expect(confirm).to_be_visible()
    assert not any(url.endswith(path) for url in writes[2:])
    card.get_by_role('button', name='取消', exact=True).click()
    expect(card).to_have_count(1)
    delete.click()
    with page.expect_response(lambda response: response.url.endswith(path) and response.request.method == 'DELETE') as removed:
        confirm.click()
    assert removed.value.status == 204
    expect(page.get_by_text('還沒有私人筆記。')).to_be_visible()
    page.reload()
    expect(page.get_by_text('還沒有私人筆記。')).to_be_visible()
    assert writes == [BASE + '/api/notes', BASE + path, BASE + path]
