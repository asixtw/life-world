"""以隔離瀏覽器驗證新訪客、獨立孵化與保留的人物路由。"""
import os
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import expect

from intro_support import dismiss_intro
from test_journey import BASE, page


def test_deadline_presets_with_old_goals_asset_cached(page):
    """舊網址已有快取時，三個期限快選與自選日期仍應正常。"""
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')

    def cached_goals(route):
        response = route.fetch()
        # 模擬首次引導加入前的公開介面，舊網址缺少引導流程使用的函式。
        route.fulfill(response=response, body=response.text() + '''
            delete GoalsUI.add;
            delete GoalsUI.allDays;
            delete GoalsUI.calendar;
            delete GoalsUI.changeCalendar;
        ''')

    page.route(BASE + '/static/goals.js', cached_goals)
    page.route(BASE + '/static/goals.js?v=20261203', cached_goals)
    with (
        page.expect_request(re.compile(r'/static/goals\.css\?v=20261206g$')),
        page.expect_request(re.compile(r'/static/goals\.js\?v=20261206h$')),
        page.expect_request(re.compile(r'/static/repeat-rule\.js\?v=20261206h$')),
        page.expect_request(re.compile(r'/static/onboarding\.js\?v=20261206g$')),
    ):
        page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步'):
        page.get_by_role('button', name=label, exact=True).click()
    expect(page).to_have_url(re.compile(r'#start/deadline$'))
    today = date.fromisoformat(page.request.get(BASE + '/api/auth/me').json()['today'])
    deadline = page.get_by_label('截止日')
    notice = page.locator('#notice')
    previous = page.get_by_role('link', name='上一步')
    custom = page.get_by_role('button', name='自己選日期')
    next_step = page.get_by_role('button', name='下一步')
    for days, label in ((30, '30 天'), (60, '60 天'), (90, '90 天（建議）')):
        page.get_by_role('button', name=label, exact=True).click()
        expect(notice).not_to_contain_text('GoalsUI')
        expect(page).to_have_url(re.compile(r'#start/habits$'))
        previous.click()
        custom.click()
        expect(deadline).to_have_value((today + timedelta(days=days)).isoformat())
        expect(notice).not_to_be_visible()

    artifacts = os.environ.get('LIFEWORLD_DEADLINE_ARTIFACTS')
    if artifacts:
        page.screenshot(path=Path(artifacts) / 'deadline-90-days-390x844.png')

    custom_value = (today + timedelta(days=45)).isoformat()
    deadline.fill(custom_value)
    next_step.click()
    expect(page).to_have_url(re.compile(r'#start/habits$'))
    previous.click()
    expect(deadline).to_have_value(custom_value)
    previous.click()
    expect(page.get_by_label('目標名稱')).to_have_value('多益 800')
    next_step.click()
    expect(deadline).to_have_value(custom_value)
    expect(notice).not_to_be_visible()


@pytest.mark.parametrize('width,reduced', [(390, 'reduce'), (1440, 'no-preference')])
def test_first_goal_birth_and_four_tabs(page, width, reduced):
    page.set_viewport_size({'width': width, 'height': 844})
    page.emulate_media(reduced_motion=reduced)
    page.goto(BASE)
    dismiss_intro(page)
    page.get_by_role('link', name='我已經有帳號').click()
    expect(page.locator('#login-form')).to_be_visible()
    page.get_by_role('button', name='關閉', exact=True).click()
    expect(page.get_by_text('訪客模式：資料先存在這個瀏覽器。')).to_be_visible()
    expect(page.locator('#about-google')).not_to_be_visible()
    if width <= 760:
        page.get_by_role('button', name='更多選項').click()
    page.get_by_text('關於', exact=True).click()
    expect(page.get_by_text('訪客尚無帳號恢復保障', exact=False)).to_be_visible()
    page.get_by_text('關於', exact=True).click()

    page.get_by_role('button', name='開始我的目標').click()
    expect(page).to_have_url(re.compile(r'#start/goal$'))
    expect(page.get_by_role('button', name='下一步')).to_be_disabled()
    expect(page.locator('#profile-form')).to_have_count(0)
    page.get_by_role('button', name='多益 800').click()
    expect(page.get_by_role('button', name='多益 800')).to_have_attribute('aria-pressed', 'true')
    page.get_by_role('button', name='下一步').click()
    expect(page.get_by_role('heading', name='預計什麼時候完成？')).to_be_visible()
    me = page.request.get(BASE+'/api/auth/me').json()
    today = date.fromisoformat(me['today'])
    deadline = (today+timedelta(days=30)).isoformat()
    if width == 390:
        page.get_by_role('button', name='30 天', exact=True).click()
    else:
        expect(page.get_by_label('截止日')).not_to_be_visible()
        page.get_by_role('button', name='自己選日期').click()
        page.get_by_label('截止日').fill(deadline)
        page.get_by_role('button', name='下一步').click()
    expect(page.get_by_role('heading', name='每天做這三件事', exact=True)).to_be_visible()
    for i, title in enumerate(['背 20 個單字', '聽力 1 回', '做 10 題閱讀']):
        expect(page.get_by_label(f'習慣 {i+1}', exact=True)).to_have_value(title)

    assert (me['name'], me['bio'], me['timezone']) == (
        '你', '', page.evaluate('Intl.DateTimeFormat().resolvedOptions().timeZone'))
    first = page.get_by_label('習慣 1', exact=True)
    if me['repeat_rule_editor']:
        page.locator('.start-repeat-habit > summary').first.click()
    first.fill(' ')
    page.get_by_role('button', name='就這樣開始').click()
    expect(page.locator('#notice')).to_contain_text('每個習慣都要有名稱')
    assert page.request.get(BASE+'/api/state').status == 409
    first.fill('背 20 個單字')
    if not me['repeat_rule_editor']:
        page.get_by_text('調整天數', exact=True).first.click()
    editor = page.locator('.gj-calendar').first
    day = editor.get_by_role('button', name=today.isoformat(), exact=True)
    expect(day).to_have_attribute('aria-pressed', 'true')
    day.click()
    expect(day).to_have_attribute('aria-pressed', 'false')

    with page.expect_response(lambda response: response.url.endswith('/api/goals')
                              and response.request.method == 'POST') as created:
        page.get_by_role('button', name='就這樣開始').click()
    assert created.value.status == 201
    expect(page).to_have_url(re.compile(r'#birth$'))
    assert (created.value.json()['title'], created.value.json()['outcome']) == ('多益 800', '多益 800')
    goal = page.request.get(BASE+'/api/state').json()['goals'][0]
    assert goal['deadline'] == deadline
    assert [len(action['dates']) for action in goal['actions']] == [30, 31, 31]
    assert all(action['per_occurrence'] == '1' for action in goal['actions'])

    birth = page.locator('[data-birth]')
    egg = birth.get_by_role('button', name='輕觸目標蛋，出現細裂痕')
    expect(egg).to_be_visible()
    art = egg.locator('.egg-rest')
    expect(art).to_be_visible()
    page.wait_for_function('document.querySelector("[data-birth] .egg-rest")?.naturalHeight > 0')
    egg_box, stage_box = art.bounding_box(), birth.bounding_box()
    assert egg_box['height'] >= 96
    assert abs((egg_box['x'] + egg_box['width'] / 2) - (stage_box['x'] + stage_box['width'] / 2)) <= 2
    prompt = birth.locator('.birth-prompt')
    expect(prompt).to_have_text('每次輕觸，讓裂痕慢慢展開；第三次，迎接 Lumi。')
    for _ in range(3):
        birth.locator('[data-birth-egg]').click()
    expect(prompt).to_have_text('你好，我是 Lumi。從現在起，我們一起慢慢走。')
    expect(prompt).to_have_count(1)
    birth.get_by_role('button', name='走進我的世界').click()
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(birth).to_have_count(0)

    notice = page.locator('#notice')
    expect(notice.get_by_text('已保存在這個瀏覽器。', exact=False)).to_be_visible()
    risk = notice.get_by_text('清除Cookie或工作階段到期後可能無法取回', exact=False)
    expect(risk).not_to_be_visible()
    notice.get_by_text('了解更多').click()
    expect(risk).to_be_visible()
    notice.get_by_text('了解更多').click()

    lumi = page.locator('.today-lumi')
    copy = lumi.locator('.hero-copy p')
    message = page.request.get(BASE+'/api/state').json()['lumi']['message']
    expect(copy).to_have_text(message)
    prompt_size = copy.evaluate('(p) => getComputedStyle(p).fontSize')
    page.reload()
    expect(birth).to_have_count(0)
    expect(copy).to_have_text(message)
    expect(copy).to_have_count(1)
    expect(copy).to_have_css('font-size', prompt_size)

    nav = page.get_by_role('navigation', name='主要導覽')
    expect(nav.get_by_role('link')).to_have_count(4)
    for name in ('世界', '目標', '紀錄', '關係'):
        expect(nav.get_by_role('link', name=name, exact=True)).to_be_visible()
    expect(nav.get_by_role('link', name='世界')).to_have_attribute('aria-current', 'page')
    nav.get_by_role('link', name='紀錄').click()
    history = page.get_by_role('heading', name='收藏每一段真實。')
    expect(history).to_be_visible()
    expect(page.locator('.heading .eyebrow')).to_have_count(0)
    retry = page.get_by_role('button', name='重試已刪草稿的本機素材清理')
    expect(retry).to_have_count(0)
    page.evaluate('''owner => {
        localStorage.setItem('lifeworld:deleted-draft-media-cleanup',
            JSON.stringify([{owner, id: 'synthetic-deleted-draft'}]));
    }''', me['owner_id'])
    nav.get_by_role('link', name='世界').click()
    expect(lumi).to_be_visible()
    nav.get_by_role('link', name='紀錄').click()
    expect(retry).to_be_visible()
    retry.click()
    expect(retry).to_have_count(0)

    page.get_by_role('link', name='＋ 新的經歷').click()
    expect(page.get_by_role('heading', name='記錄這一刻。')).to_be_visible()
    expect(page.locator('.heading .eyebrow')).to_have_count(0)

    for route in ('people', 'connections'):
        page.evaluate('(route) => location.hash = route', route)
        expect(page.locator('#connections-explorer')).to_be_visible()

    page.get_by_role('button', name='帳號設定').click()
    page.get_by_role('link', name='編輯個人資料').click()
    page.locator('#profile-name').fill('合成小光')
    page.locator('#bio').fill('合成自我介紹')
    page.get_by_role('button', name='保存個人資料').click()
    expect(page).to_have_url(re.compile(r'#world$'))
    updated = page.request.get(BASE+'/api/auth/me').json()
    assert (updated['owner_id'], updated['name'], updated['bio']) == (
        me['owner_id'], '合成小光', '合成自我介紹')


def test_weekly_example_schedules_only_monday_wednesday_friday(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '每週運動 3 次', '下一步', '30 天'):
        page.get_by_role('button', name=label, exact=True).click()
    expect(page.get_by_role('heading', name='週一、三、五做這三件事', exact=True)).to_be_visible()
    if page.request.get(BASE + '/api/auth/me').json()['repeat_rule_editor']:
        summaries = page.locator('.start-repeat-habit > summary')
        expect(summaries).to_have_count(3)
        for summary in summaries.all():
            expect(summary).to_contain_text('每週一、三、五・')
        expect(page.locator('.gj-calendar')).to_have_count(0)
    page.get_by_role('button', name='就這樣開始', exact=True).click()
    expect(page).to_have_url(re.compile(r'#birth$'))
    goal = page.request.get(BASE+'/api/state').json()['goals'][0]
    start = date.fromisoformat(goal['start_date'])
    expected = [(start+timedelta(days=i)).isoformat()
                for i in range(31) if (start+timedelta(days=i)).weekday() in (0, 2, 4)]
    for habit in goal['actions']:
        assert habit['weekdays'] == [0, 2, 4]
        assert habit['cycle'] == 'week'
        assert habit['dates'] == expected
    for _ in range(3):
        page.locator('[data-birth-egg]').click()
    page.get_by_role('button', name='走進我的世界').click()
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(page.get_by_role('heading', name='本週任務', exact=True)).to_have_count(0)

    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()
    page.get_by_role('link', name='查看目標 →', exact=True).click()
    week_end = start + timedelta(days=6-start.weekday())
    scheduled = 3 * sum(day <= week_end.isoformat() for day in expected)
    weekly = page.get_by_role('region', name='本週任務')
    expect(weekly).to_contain_text(f'已確認 0／安排 {scheduled} 次')


def test_guest_start_shows_busy_before_session_response(page):
    page.goto(BASE)
    dismiss_intro(page)
    held = []
    page.route('**/api/auth/guest?*', lambda route: held.append(route))
    start = page.locator('[data-action="guest"]')
    start.click()
    expect(start).to_have_attribute('aria-busy', 'true', timeout=300)
    expect(start).to_have_attribute('data-busy-label', '正在準備…')
    expect(start).to_be_disabled()
    assert len(held) == 1
    held[0].continue_()
    expect(page.locator('#start-form')).to_be_visible()
