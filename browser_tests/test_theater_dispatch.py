"""驗證舊劇場連結使用私人筆記，並沿用共用表單提交鎖。"""
from playwright.sync_api import expect
from test_integration_person_details import seed
from test_journey import BASE, page


def test_legacy_theater_link_submits_one_private_note_and_never_dispatches_simulation(page):
    person, _ = seed(page)
    writes = []
    page.on('request', lambda request: writes.append(request) if request.method == 'POST' else None)
    page.goto(f"{BASE}/#theater/{person['id']}?mode=simulation")
    page.reload()

    expect(page).to_have_url(f"{BASE}/#private-notes?person={person['id']}")
    expect(page.get_by_role('heading', name='私人筆記', exact=True)).to_be_visible()
    expect(page.locator('[data-action="theater-generate"], [name="simulation_facts"]')).to_have_count(0)

    content = '想先整理下次見面要聊的問題。'
    page.get_by_label('筆記內容', exact=True).fill(content)
    save = page.get_by_role('button', name='留下這段想法')
    with page.expect_response(lambda response: response.url == BASE + '/api/notes') as saved:
        # 在同一事件迴圈連按兩次，驗證等待儲存時共用鎖阻止重送。
        assert save.evaluate('button => { button.click(); const locked = button.disabled; button.click(); return locked; }')
    assert saved.value.status == 201
    expect(save).to_be_enabled()
    expect(page.locator('#saved-notes .note-card')).to_have_count(1)
    expect(page.locator('#saved-notes')).to_contain_text(content)
    assert [request.url for request in writes if '/api/notes' in request.url or '/simulation' in request.url] == [
        BASE + '/api/notes',
    ]
    assert saved.value.request.post_data_json == {'content': content, 'person_id': person['id']}
