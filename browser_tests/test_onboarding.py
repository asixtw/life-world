"""以隔離瀏覽器驗證新訪客、首頁孵化與保留的人物路由。"""
import re
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from test_journey import BASE, page


@pytest.mark.parametrize('width,reduced', [(390, 'reduce'), (1440, 'no-preference')])
def test_first_goal_home_hatch_and_three_tabs(page, width, reduced):
    page.set_viewport_size({'width': width, 'height': 844})
    page.emulate_media(reduced_motion=reduced)
    page.goto(BASE)
    expect(page.get_by_role('heading', name='一次專心完成一個目標')).to_be_visible()
    page.get_by_role('link', name='我已經有帳號').click()
    expect(page.locator('#login-form')).to_be_visible()
    page.get_by_role('button', name='關閉', exact=True).click()
    expect(page.get_by_text('訪客模式：資料先存在這個瀏覽器。')).to_be_visible()
    expect(page.locator('#about-google')).not_to_be_visible()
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
    expect(page.get_by_role('heading', name='每天做這三件事')).to_be_visible()
    for i, title in enumerate(['背 20 個單字', '聽力 1 回', '做 10 題閱讀']):
        expect(page.get_by_label(f'習慣 {i+1}', exact=True)).to_have_value(title)

    assert (me['name'], me['bio'], me['timezone']) == (
        '你', '', page.evaluate('Intl.DateTimeFormat().resolvedOptions().timeZone'))
    first = page.get_by_label('習慣 1', exact=True)
    first.fill(' ')
    page.get_by_role('button', name='就這樣開始').click()
    expect(page.locator('#notice')).to_contain_text('每個習慣都要有名稱')
    assert page.request.get(BASE+'/api/state').status == 409
    first.fill('背 20 個單字')
    page.get_by_text('調整天數', exact=True).first.click()
    day = page.get_by_role('button', name=today.isoformat(), exact=True)
    expect(day).to_have_attribute('aria-pressed', 'true')
    day.click()
    expect(day).to_have_attribute('aria-pressed', 'false')

    with page.expect_response(lambda response: response.url.endswith('/api/goals')
                              and response.request.method == 'POST') as created:
        page.get_by_role('button', name='就這樣開始').click()
    assert created.value.status == 201
    expect(page).to_have_url(re.compile(r'#world$'))
    assert (created.value.json()['title'], created.value.json()['outcome']) == ('多益 800', '多益 800')
    goal = page.request.get(BASE+'/api/state').json()['goals'][0]
    assert goal['deadline'] == deadline
    assert [len(action['dates']) for action in goal['actions']] == [30, 31, 31]
    assert all(action['per_occurrence'] == '1' for action in goal['actions'])

    egg = page.get_by_role('button', name='點一下，叫醒 Lumi')
    expect(egg).to_be_visible()
    egg.click()
    expect(page.get_by_text('我是 Lumi。先完成今天第一件事吧。')).to_be_visible()
    page.reload()
    expect(egg).to_have_count(0)
    expect(page.get_by_text('我是 Lumi。先完成今天第一件事吧。')).to_be_visible()

    nav = page.get_by_role('navigation', name='主要導覽')
    expect(nav.get_by_role('link')).to_have_count(3)
    for name in ('今天', '目標', '紀錄'):
        expect(nav.get_by_role('link', name=name, exact=True)).to_be_visible()
    expect(nav.get_by_role('link', name='今天')).to_have_attribute('aria-current', 'page')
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
