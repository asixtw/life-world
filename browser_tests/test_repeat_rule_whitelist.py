"""透過真實登入驗證 test 旗標下六步精靈及重開日期。"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect

from browser_tests.repeat_whitelist_server import USERNAME
from intro_support import dismiss_intro
from test_journey import page

SYNTHETIC_PASSWORD = 'synthetic-browser-only-password'


@pytest.fixture
def whitelist_base(tmp_path):
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    # 子行程只取隔離設定，共用 core 的 all 旗標與外部連線設定皆不繼承。
    env = {
        'PYTHONPATH': str(root), 'PYTHONDONTWRITEBYTECODE': '1',
        'LIFEWORLD_DATA_DIR': str(tmp_path / 'whitelist-data'),
        'LIFEWORLD_REPEAT_RULE_EDITOR': 'test',
        'LW_SYNTH_REVIEW_PASSWORD': SYNTHETIC_PASSWORD,
    }
    base = f'http://127.0.0.1:{port}'
    with (tmp_path / 'whitelist-server.log').open('w') as log:
        server = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'browser_tests.repeat_whitelist_server:factory',
             '--factory', '--host', '127.0.0.1', '--port', str(port),
             '--no-access-log', '--log-level', 'warning'],
            cwd=root, env=env, stdout=log, stderr=log,
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    pytest.fail('白名單隔離服務提前退出，請查閱 whitelist-server.log')
                try:
                    with urlopen(base + '/health', timeout=.2):
                        break
                except (URLError, TimeoutError):
                    time.sleep(.1)
            else:
                pytest.fail('白名單隔離服務未在期限內通過健康檢查')
            yield base
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def begin_whitelist_goal(page, base):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(base)
    dismiss_intro(page)
    capabilities = page.request.get(base + '/api/capabilities')
    assert capabilities.ok and capabilities.json()['password_login_available'] is True
    page.get_by_role('link', name='我已經有帳號', exact=True).click()
    login = page.locator('#login-form')
    login.locator('#username').fill(USERNAME)
    login.locator('#password').fill(SYNTHETIC_PASSWORD)
    login.get_by_role('button', name='登入我的世界', exact=True).click()
    expect(page).to_have_url(base + '/#goal-new')
    expect(page.locator('#goal-title')).to_be_visible()
    identity = page.request.get(base + '/api/auth/me')
    assert identity.ok
    me = identity.json()
    assert (me['status'], me['username'], me['today']) == ('registered', USERNAME, '2026-10-27')
    assert me['repeat_rule_editor'] is True
    assert me['lumi_hatched'] is False

    page.locator('#goal-title').fill('合成閱讀目標')
    next_step = page.get_by_role('button', name='下一步 →', exact=True)
    next_step.click()
    page.locator('#outcome').fill('整理心得')
    page.locator('#goal-deadline').fill('2026-11-04')
    next_step.click()
    page.locator('#action-title-0').fill('閱讀')
    editor = page.locator('#goal-form .gj-calendar')
    return editor, next_step


def choose_weekly_exclusion(editor):
    for day in ('一', '三', '五'):
        editor.get_by_role('button', name=f'星期{day}', exact=True).click()
    excluded = editor.get_by_role('button', name='2026-10-28', exact=True)
    expect(excluded).to_have_attribute('aria-pressed', 'true')
    excluded.click()
    expect(excluded).to_have_attribute('aria-pressed', 'false')
    expect(excluded.locator('small')).to_have_text('✕')
    expect(editor.get_by_role('status')).to_have_text('每週 一、三、五・到 11/4 共 3 次')


def finish_whitelist_goal(page, base, editor, next_step, shots=None):
    next_step.click()
    for index, title in enumerate(('心得', '整理'), start=1):
        page.locator(f'#action-title-{index}').fill(title)
        editor.get_by_role('button', name='每天', exact=True).click()
        next_step.click()
    with page.expect_response(lambda response: response.url == base + '/api/goals'
                              and response.request.method == 'POST') as created:
        page.get_by_role('button', name='確認設定，建立目標蛋 →', exact=True).click()
    assert created.value.status == 201
    expect(page.locator('[data-birth]')).to_be_visible()
    if shots:
        page.screenshot(path=shots / 'whitelist-wizard-submitted.png', animations='disabled')

    return created.value.json()['id']


def hatch_and_open_goal(page, base, goal_id):
    for stage in range(1, 4):
        page.locator('[data-birth-egg]').click()
        expect(page.locator('[data-birth]')).to_have_attribute('data-stage', str(stage))
    page.get_by_role('button', name='走進我的世界', exact=True).click()
    expect(page.locator('.home-lumi')).to_be_visible()
    page.goto(f'{base}/#goal/{goal_id}')


def test_registered_whitelist_restores_weekly_exclusion_on_reopen(whitelist_base, page):
    """重開還原每週一、三、五與手動排除，直接保存保留原日期。"""
    base = whitelist_base
    shots = Path(os.environ.get('LIFEWORLD_REPEAT_ARTIFACTS') or
                 Path(__file__).resolve().parents[2] / 'lw-candidate-notes' / 'shots-1206e')
    shots.mkdir(parents=True, exist_ok=True)
    editor, next_step = begin_whitelist_goal(page, base)
    choose_weekly_exclusion(editor)
    editor.locator('h3').evaluate("(heading) => heading.scrollIntoView({block:'start'})")
    page.screenshot(path=shots / 'whitelist-wizard-exclusion.png', animations='disabled')
    goal_id = finish_whitelist_goal(page, base, editor, next_step, shots)
    response = page.request.get(f'{base}/api/goals/{goal_id}')
    assert response.ok
    saved = response.json()['actions'][0]
    expected = ['2026-10-30', '2026-11-02', '2026-11-04']
    assert (saved['dates'], saved['cycle'], saved['weekdays']) == (expected, 'week', [0, 2, 4])

    hatch_and_open_goal(page, base, goal_id)
    page.get_by_role('button', name='調整未來安排', exact=True).click()
    editor = page.get_by_role('region', name='閱讀・重複規則', exact=True)
    expect(editor.get_by_role('status')).to_have_text('每週 一、三、五・到 11/4 共 3 次')
    for label in ('每週', '星期一', '星期三', '星期五'):
        expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', 'true')
    for label in ('每月', '星期二', '星期四', '星期六', '星期日', '平日', '每天'):
        expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', 'false')
    reopened = editor.get_by_role('button', name='2026-10-28', exact=True)
    expect(reopened).to_have_attribute('aria-pressed', 'false')
    expect(reopened.locator('small')).to_have_text('✕')
    editor.locator('h3').evaluate("(heading) => heading.scrollIntoView({block:'start'})")
    page.screenshot(path=shots / 'whitelist-reopened-editor.png', animations='disabled')

    # 逐月比較全部已安排日期，並確認跨月後仍是同一份保存結果。
    cells = editor.locator('.gj-day[aria-pressed=true]')
    expect(cells).to_have_count(1)
    october = cells.evaluate_all('(buttons) => buttons.map(button => button.dataset.date)')
    editor.get_by_role('button', name='下一個月', exact=True).click()
    expect(cells).to_have_count(2)
    november = cells.evaluate_all('(buttons) => buttons.map(button => button.dataset.date)')
    assert october + november == saved['dates']

    form = page.locator('#goal-review-form')
    form.locator('input[name=confirmed]').check()
    goal_url = f'{base}/api/goals/{goal_id}'
    with page.expect_response(lambda response: response.url == goal_url + '/review'
                              and response.request.method == 'POST') as reviewed:
        form.get_by_role('button', name='確認保存安排', exact=True).click()
    assert reviewed.value.ok, reviewed.value.status
    response = page.request.get(goal_url)
    assert response.ok, response.status
    saved_again = response.json()['actions'][0]
    assert (saved_again['dates'], saved_again['cycle'], saved_again['weekdays']) == (expected, 'week', [0, 2, 4])


@pytest.mark.parametrize('cycle', ['week', 'month'])
def test_registered_whitelist_extends_repeat_schedule(whitelist_base, page, cycle):
    """走真實建立、孵化、延長與 API 回讀，驗證各週期的新期間。"""
    base = whitelist_base
    editor, next_step = begin_whitelist_goal(page, base)
    if cycle == 'week':
        choose_weekly_exclusion(editor)
        initial_dates = ['2026-10-30', '2026-11-02', '2026-11-04']
        new_dates = ['2026-11-06', '2026-11-09', '2026-11-11',
                     '2026-11-13', '2026-11-16', '2026-11-18']
        deadline = '2026-11-18'
        weekdays = [0, 2, 4]
    else:
        for label in ('每月', '固定日期', '最後一天'):
            editor.get_by_role('button', name=label, exact=True).click()
        initial_dates = ['2026-10-31']
        new_dates = []
        deadline = '2026-11-30'
        weekdays = []
    goal_id = finish_whitelist_goal(page, base, editor, next_step)
    goal_url = f'{base}/api/goals/{goal_id}'
    before = page.request.get(goal_url)
    assert before.ok
    habit = before.json()['actions'][0]
    assert (habit['dates'], habit['cycle'], habit['weekdays']) == (initial_dates, cycle, weekdays)

    hatch_and_open_goal(page, base, goal_id)
    page.get_by_role('button', name='延長挑戰', exact=True).click()
    field = page.locator('#review-deadline')
    field.fill(deadline)
    editor = page.get_by_role('region', name='閱讀・重複規則', exact=True)

    def assert_day(day, marker, pressed):
        cell = editor.get_by_role('button', name=day, exact=True)
        expect(cell).to_have_attribute('aria-pressed', pressed)
        expect(cell.locator('small')).to_have_text(marker)

    if cycle == 'week':
        for label in ('每週', '星期一', '星期三', '星期五'):
            expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', 'true')
        assert_day('2026-10-28', '✕', 'false')
        assert_day(initial_dates[0], '●', 'true')
    else:
        expect(editor.get_by_text('新增期間沒有自動安排，新日期請自己點選。', exact=True)).to_be_visible()
        expect(editor.get_by_role('status')).to_have_text('目前依已存日期安排・到 11/30 共 1 次')
        for label, pressed in [('每月', 'true'), ('固定日期', 'false'), ('第 N 個週幾', 'false')]:
            expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', pressed)
        assert_day(initial_dates[0], '●', 'true')

    editor.get_by_role('button', name='下一個月', exact=True).click()
    if cycle == 'week':
        for day in initial_dates[1:] + new_dates:
            assert_day(day, '●', 'true')
    else:
        assert_day('2026-11-30', '○', 'false')
    folder = os.environ.get('LIFEWORLD_REPEAT_ARTIFACTS')
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        editor.get_by_role('status').evaluate("(node) => node.scrollIntoView({block:'start'})")
        page.screenshot(path=Path(folder) / f'whitelist-{cycle}-extension.png', animations='disabled')

    form = page.locator('#goal-review-form')
    form.locator('input[name=confirmed]').check()
    with page.expect_response(lambda response: response.url == goal_url + '/review'
                              and response.request.method == 'POST') as reviewed:
        form.get_by_role('button', name='確認保存安排', exact=True).click()
    assert reviewed.value.ok, reviewed.value.status
    after = page.request.get(goal_url)
    assert after.ok
    goal = after.json()
    assert goal['deadline'] == deadline
    habit = goal['actions'][0]
    assert (habit['dates'], habit['cycle'], habit['weekdays']) == (initial_dates + new_dates, cycle, weekdays)
