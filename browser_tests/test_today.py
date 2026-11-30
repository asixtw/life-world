"""驗證 390×844 訪客首次快速確認及慶祝；使用隔離本機服務。"""
import re

from playwright.sync_api import expect

from test_journey import BASE, page


def start_first_goal(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(BASE)
    from intro_support import dismiss_intro
    dismiss_intro(page)
    clicks = 0

    def click(name, scope=page):
        nonlocal clicks
        scope.get_by_role('button', name=name, exact=True).click()
        clicks += 1

    for name in ('開始我的目標', '多益 800', '下一步', '30 天', '就這樣開始'):
        click(name)
    expect(page).to_have_url(re.compile(r'#birth$'))
    for name in ('輕觸目標蛋，出現細裂痕', '再輕觸一次，裂痕慢慢擴大', '最後輕觸一次，迎接 Lumi'):
        click(name)
    expect(page.get_by_text('你好，我是 Lumi。從現在起，我們一起慢慢走。')).to_be_in_viewport(ratio=1)
    click('走進我的世界')
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(page.locator('[data-birth]')).to_have_count(0)
    return click, lambda: clicks


def test_first_confirmation_within_eleven_clicks(page):
    click, clicks = start_first_goal(page)
    assert page.evaluate('scrollY') == 0
    expect(page.get_by_text('今天開始第 1 天', exact=True)).to_be_in_viewport(ratio=1)
    room = page.locator('.today-lumi')
    expect(room).to_be_in_viewport(ratio=1)
    expect(room.locator('.today-room')).to_have_css('object-fit', 'cover')
    expect(room.locator('.world-cabinet')).to_be_visible()
    expect(room.locator('.world-plant')).to_be_visible()
    page.wait_for_function("document.querySelector('.today-room')?.naturalWidth > 0")
    expect(page.get_by_role('heading', name='今天 0/3', exact=True)).to_be_in_viewport(ratio=1)
    tip = page.get_by_text('點一下完成今天的第一次紀錄', exact=True)
    expect(tip).to_be_in_viewport(ratio=1)
    habits = page.get_by_role('list', name='我的三個習慣')
    expect(habits.get_by_role('listitem')).to_have_count(3)
    actions = habits.get_by_role('button', name='做完了', exact=True)
    expect(actions).to_have_count(3)
    nav_top = page.locator('.sidebar').bounding_box()['y']
    for action in actions.all():
        expect(action).to_be_in_viewport(ratio=1)
        bounds = action.bounding_box()
        assert bounds['y'] + bounds['height'] <= nav_top + 4

    nav = page.locator('#nav')
    tabs = nav.get_by_role('link')
    expect(tabs).to_have_count(4)
    for label, tab in zip(('世界', '目標', '紀錄', '關係'), tabs.all()):
        expect(tab).to_have_accessible_name(label)
        expect(tab).to_be_in_viewport(ratio=1)
        box = tab.bounding_box()
        assert 56 <= box['height'] <= 60
        assert abs(box['width'] - (nav.bounding_box()['width'] - 12) / 4) <= 1
        assert tab.evaluate("""node => {
            const b = node.getBoundingClientRect();
            return node.contains(document.elementFromPoint(b.left + 8, b.top + b.height / 2));
        }""")
    expect(tabs.first).to_have_attribute('aria-current', 'page')

    writes, reads = [], []

    def requests(req):
        if req.method == 'POST' and not req.url.endswith('/api/onboarding/events'):
            writes.append(req.url)
        if req.method == 'GET' and req.url.endswith(('/api/auth/me', '/api/state')):
            reads.append(req.url)

    page.on('request', requests)
    click('做完了', habits.get_by_role('listitem').first)
    sheet = page.get_by_role('dialog', name='背 20 個單字，做完了？')
    expect(sheet.get_by_role('spinbutton')).to_have_value('1')
    expect(sheet.get_by_placeholder('想記一句話嗎？（選填）')).to_be_visible()
    with page.expect_response(lambda response: response.url.endswith('/api/onboarding/events')
                              and response.request.post_data_json['event'] == 'first_confirmed') as event:
        click('確認', sheet)
    assert event.value.status == 204
    payload = event.value.request.post_data_json
    assert set(payload) == {'event', 'session_id', 'elapsed_ms'}
    assert 0 <= payload['elapsed_ms'] < 60000
    assert clicks() <= 11
    celebration = page.get_by_role('dialog', name='第一天！')
    expect(celebration.get_by_text('背 20 個單字 +1 · 今天 1/3', exact=True)).to_be_visible()
    assert celebration.get_by_role('heading').evaluate('(node) => getComputedStyle(node).animationName') == 'none'
    assert len(writes) == 2 and writes[0].endswith('/api/experiences/drafts')
    assert re.search(r'/api/drafts/[^/]+/confirm$', writes[1])

    click('繼續', celebration)
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(tip).to_have_count(0)
    expect(page.get_by_text('🔥 連續 1 天', exact=True)).to_be_visible()
    expect(habits.get_by_role('listitem').first.get_by_text('✓ 已完成', exact=True)).to_be_visible()
    expect(page.get_by_text('今天做得很好，我也長大了一點。')).to_be_visible()
    assert reads == [BASE + '/api/state']
    page.reload()
    expect(page.get_by_role('heading', name='今天 1/3')).to_be_visible()
    expect(celebration).not_to_be_visible()
    world = page.request.get(BASE + '/api/state').json()
    assert len(world['experiences']) == len(world['rewards']['events']) == 1


def test_mobile_topbar_keeps_settings_and_account_accessible(page):
    start_first_goal(page)
    topbar = page.locator('.topbar')
    assert topbar.bounding_box()['height'] <= 48
    expect(topbar.locator('.breadcrumb')).to_be_hidden()
    mute = topbar.locator('#sound-toggle')
    expect(mute).to_be_visible()
    expect(mute).to_have_attribute('aria-pressed', 'false')
    expect(mute).to_have_text('🔇')
    box = mute.bounding_box()
    assert box['width'] >= 44 and box['height'] >= 44
    mute.click()
    expect(mute).to_have_attribute('aria-pressed', 'true')
    expect(mute).to_have_text('🔊')
    mute.click()
    expect(mute).to_have_attribute('aria-pressed', 'false')
    more = topbar.get_by_role('button', name='更多選項')
    sound = topbar.get_by_text('聲音設定', exact=True)
    about = topbar.get_by_text('關於', exact=True)
    account = topbar.get_by_role('button', name='帳號設定')
    expect(account).to_have_text('訪客模式')
    expect(sound).to_be_hidden()
    expect(about).to_be_hidden()
    more.click()
    mobile_guide = topbar.locator('.guide-mobile')
    mobile_guide.press('Enter')
    guide = page.get_by_role('dialog', name='使用指南')
    expect(guide).to_be_visible()
    page.keyboard.press('Escape')
    expect(guide).to_be_hidden()
    expect(mobile_guide).to_be_focused()
    sound.click()
    expect(topbar.get_by_role('checkbox', name='音效')).to_be_visible()
    expect(topbar.get_by_role('checkbox', name='音樂')).to_be_visible()
    sound.click()
    about.click()
    expect(topbar.locator('#about-google')).to_be_visible()
    topbar.get_by_role('button', name='加到主畫面').click()
    install = page.locator('#pwa-install-dialog')
    expect(install).to_be_visible()
    page.keyboard.press('Escape')
    expect(install).to_be_hidden()
    if more.get_attribute('aria-expanded')=='true':
        page.keyboard.press('Escape')
    if more.get_attribute('aria-expanded')=='true':
        more.click()
    expect(more).to_have_attribute('aria-expanded', 'false')
    account.click()
    expect(page.locator('#account-dialog')).to_be_visible()
    page.keyboard.press('Escape')
    expect(page.locator('#account-dialog')).to_be_hidden()

    page.set_viewport_size({'width': 1440, 'height': 844})
    expect(topbar.locator('.breadcrumb')).to_be_visible()
    expect(more).to_be_hidden()
    expect(sound).to_be_visible()
    expect(about).to_be_visible()
    expect(topbar.locator('.guide-mobile')).to_be_hidden()
    assert topbar.evaluate("(node) => getComputedStyle(node).gridTemplateColumns.split(' ').length") == 6
    desktop_guide = topbar.get_by_role('button', name='使用指南')
    if not desktop_guide.is_visible():
        about.click()
    desktop_guide.click()
    expect(guide).to_be_visible()
    guide.get_by_role('button', name='關閉').click()
    expect(guide).to_be_hidden()


def test_quick_confirm_retry_after_lost_response(page):
    click, _ = start_first_goal(page)
    click('做完了', page.get_by_role('list', name='我的三個習慣').get_by_role('listitem').first)
    sheet = page.get_by_role('dialog', name='背 20 個單字，做完了？')
    quantity = sheet.get_by_role('spinbutton', name='數量')
    for invalid in ('0', ''):
        quantity.fill(invalid)
        click('確認', sheet)
        expect(sheet.get_by_role('alert')).to_have_text('請輸入大於 0 的數量。')
    quantity.fill('0.25')
    expect(sheet.get_by_role('alert')).to_be_empty()
    expect(sheet.get_by_role('status')).to_be_empty()
    note = sheet.get_by_placeholder('想記一句話嗎？（選填）')
    note.fill('今天先複習四分之一')
    confirmations, drafts = [], []
    page.on('request', lambda req: drafts.append(req.url)
            if req.method == 'POST' and req.url.endswith('/api/experiences/drafts') else None)

    def lose_first_response(route):
        confirmations.append(route.request.post_data_json)
        response = route.fetch()
        assert response.status == 201
        if len(confirmations) == 1:
            route.abort()
        else:
            route.fulfill(response=response)

    page.route('**/api/drafts/*/confirm', lose_first_response)
    click('確認', sheet)
    expect(sheet.get_by_role('alert')).to_contain_text('目前無法連線')
    expect(note).to_have_value('今天先複習四分之一')
    expect(sheet.get_by_role('spinbutton')).to_have_value('0.25')
    expect(page.locator('#celebration')).not_to_be_visible()
    click('確認', sheet)
    expect(page.locator('#celebration')).to_contain_text('背 20 個單字 +0.25 · 今天 1/3')
    assert len(drafts) == 1
    assert len(confirmations) == 2 and confirmations[0] == confirmations[1]
    world = page.request.get(BASE + '/api/state').json()
    assert len(world['experiences']) == len(world['rewards']['events']) == 1
    assert world['goals'][0]['actions'][0]['progress'] == '0.25'


def test_quick_confirm_immediately_shows_pending_and_restores_on_failure(page):
    start_first_goal(page)
    row = page.get_by_role('list', name='我的三個習慣').get_by_role('listitem').first
    done = row.locator('[data-quick-action]')
    done.click()
    sheet = page.locator('#quick-confirm')
    confirm = sheet.locator('button.primary')
    held = []
    page.route('**/api/experiences/drafts', lambda route: held.append(route))
    confirm.click()
    expect(confirm).to_have_attribute('aria-busy', 'true', timeout=300)
    expect(confirm).to_be_disabled(timeout=300)
    expect(done).to_have_attribute('aria-busy', 'true', timeout=300)
    expect(done).to_have_attribute('data-busy-label', '✓ 確認中…')
    expect(page.get_by_role('heading', name='今天 0/3')).to_be_visible()
    assert len(held) == 1
    held[0].fulfill(status=422, json={'error': {'message': '合成送出失敗'}})
    expect(sheet.get_by_role('alert')).to_have_text('合成送出失敗')
    expect(confirm).to_be_enabled()
    expect(done).not_to_have_attribute('aria-busy', 'true')
    expect(page.locator('#celebration')).not_to_be_visible()
