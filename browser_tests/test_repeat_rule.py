"""用可重用編輯器驗證月份邊界、手動例外與休息日呈現。"""
import os
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import expect

from intro_support import dismiss_intro
from test_journey import BASE, page


def mount_editor(page, mode, start, end):
    """使用現行樣式及產品元件，帶入固定日期，不呼叫任何資料寫入。"""
    page.set_viewport_size({'width': 390, 'height': 844})
    fixture = BASE + '/__repeat-rule-test'
    page.route(fixture, lambda route: route.fulfill(content_type='text/html', body='''
      <!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
      <link rel="stylesheet" href="/static/styles.css">
      <link rel="stylesheet" href="/static/goals.css?v=20261206b">
      <script src="/static/schedule-model.js" defer></script>
      <script src="/static/repeat-rule.js?v=20261206" defer></script>
      <script src="/static/goals.js?v=20261206b" defer></script>
      </head><body><main class="card"><div id="fixture"></div></main></body></html>
    '''))
    page.goto(fixture)
    page.evaluate('''({mode,start,end}) => {
      const host = document.querySelector('#fixture');
      const habit = {dates:[], weekdays:[], cycle:'week'};
      const draw = () => { host.innerHTML = GoalsUI.calendar(habit, 0, start, end, 'start', mode); };
      draw();
      host.addEventListener('click', event => {
        const button = event.target.closest('[data-gj]');
        if (!button || button.disabled) return;
        GoalsUI.changeCalendar(button, habit, start, end);
        draw();
        GoalsUI.calendarFocus(host, button);
      });
    }''', {'mode': mode, 'start': start, 'end': end})
    return page.locator('#fixture')


def capture(page, filename, scroll_to_summary=False):
    folder = os.environ.get('LIFEWORLD_REPEAT_ARTIFACTS')
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        selector = '.gj-schedule-summary' if scroll_to_summary else '.gj-calendar'
        page.locator(selector).evaluate('(node) => node.scrollIntoView({block:"start"})')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=Path(folder) / f'{filename}.png', animations='disabled')


def test_repeat_editor_months_and_manual_overrides(page):
    editor = mount_editor(page, 'schedule', '2027-01-01', '2027-05-31')

    def button(name):
        return editor.get_by_role('button', name=name, exact=True)

    summary = editor.get_by_role('status')
    expect(button('每週')).to_have_attribute('aria-pressed', 'true')
    expect(button('固定日期')).to_have_count(0)
    expect(button('平日')).not_to_have_attribute('aria-pressed', 'true')
    assert button('平日').get_attribute('aria-pressed') is None
    capture(page, 'weekly-default')
    for day in ('一', '三', '五'):
        button('星期' + day).click()
        expect(button('星期' + day)).to_have_attribute('aria-pressed', 'true')
        expect(button('星期' + day)).to_have_css('background-color', 'rgb(32, 75, 64)')
        expect(button('星期' + day)).to_have_css('color', 'rgb(255, 255, 255)')
    expect(summary).to_contain_text('每週 一、三、五')
    expect(editor.locator('.gj-legend')).to_contain_text('● 已安排　+ 額外加入　✕ 手動排除')
    expect(button('2027-01-01').locator('small')).to_have_text('●')
    expect(button('2027-01-02').locator('small')).to_have_text('○')
    capture(page, 'weekly-mon-wed-fri')
    button('2027-01-01').click()
    expect(button('2027-01-01')).to_have_attribute('aria-description', '手動排除，再點一次還原')
    expect(button('2027-01-01')).to_have_attribute('aria-pressed', 'false')
    expect(button('2027-01-01').locator('small')).to_have_text('✕')
    capture(page, 'manual-exclusion')
    button('2027-01-01').click()
    expect(button('2027-01-01')).to_have_attribute('aria-pressed', 'true')
    button('2027-01-02').click()
    expect(button('2027-01-02')).to_have_attribute('aria-description', '額外加入，再點一次還原')
    expect(button('2027-01-02')).to_have_attribute('aria-pressed', 'true')
    expect(button('2027-01-02').locator('small')).to_have_text('+')
    button('2027-01-02').click()
    expect(button('2027-01-02')).to_have_attribute('aria-pressed', 'false')

    button('每月').click()
    button('31 號').click()
    expect(button('2027-01-31')).to_have_attribute('aria-pressed', 'true')
    expect(summary).to_have_text('每月 31 號 · 安排 3 天')
    button('下一個月').click()
    expect(editor.locator('.gj-month-title b')).to_have_text('2027 年 02 月')
    expect(editor.get_by_text('這個月沒有 31 號，不會安排；想每月都有，請改選「最後一天」。')).to_be_visible()
    expect(editor.locator('.gj-day[aria-pressed=true]')).to_have_count(0)
    capture(page, 'monthly-31-february', scroll_to_summary=True)
    button('下一個月').click()
    button('下一個月').click()
    expect(editor.locator('.gj-month-title b')).to_have_text('2027 年 04 月')
    expect(editor.locator('.gj-day[aria-pressed=true]')).to_have_count(0)
    capture(page, 'monthly-31-april', scroll_to_summary=True)
    button('最後一天').click()
    expect(summary).to_have_text('每月最後一天 · 安排 5 天')
    expect(button('2027-04-30')).to_have_attribute('aria-pressed', 'true')
    capture(page, 'monthly-last-day', scroll_to_summary=True)
    button('下一個月').click()
    button('第 N 個週幾').click()
    button('第 2 個').click()
    button('星期日').click()
    expect(summary).to_have_text('每月第 2 個 週日 · 安排 5 天')
    expect(button('2027-05-09')).to_have_attribute('aria-pressed', 'true')
    capture(page, 'monthly-second-sunday-may')


def test_repeat_editor_reuses_same_controls_for_rest_days(page):
    editor = mount_editor(page, 'rest', '2027-05-01', '2027-05-31')
    expect(editor.get_by_role('heading', name='休息日重複規則')).to_be_visible()
    editor.get_by_role('button', name='每月', exact=True).click()
    editor.get_by_role('button', name='第 N 個週幾').click()
    editor.get_by_role('button', name='最後一個', exact=True).click()
    editor.get_by_role('button', name='星期日').click()
    expect(editor.get_by_role('status')).to_have_text('每月最後一個 週日 · 休息 1 天')
    expect(editor.get_by_role('button', name='2027-05-30')).to_have_attribute('aria-pressed', 'true')
    expect(editor.locator('.gj-legend')).to_contain_text('● 休息　+ 額外加入　✕ 手動排除')
    expect(editor.get_by_role('button', name='2027-05-30')).to_have_attribute('aria-description', '休息')
    expect(editor.get_by_role('button', name='2027-05-31')).to_have_attribute('aria-description', '非休息')
    capture(page, 'rest-same-editor')


def test_onboarding_persists_expanded_dates_and_reopens_without_month_rule(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '90 天（建議）'):
        page.get_by_role('button', name=label, exact=True).click()
    page.get_by_text('調整天數', exact=True).first.click()
    editor = page.locator('.gj-calendar').first
    editor.get_by_role('button', name='每月', exact=True).click()
    editor.get_by_role('button', name='最後一天', exact=True).click()
    page.get_by_role('button', name='就這樣開始').click()
    expect(page.locator('[data-birth]')).to_be_visible()
    goal = page.request.get(BASE + '/api/state').json()['goals'][0]
    start = date.fromisoformat(goal['start_date'])
    expected = []
    for offset in range(91):
        day = start + timedelta(days=offset)
        if day.day == monthrange(day.year, day.month)[1]:
            expected.append(day.isoformat())
    first = goal['actions'][0]
    assert (first['cycle'], first['weekdays'], first['dates']) == ('month', [], expected)
    assert goal['actions'][1]['cycle'] == 'week'
    for _ in range(3):
        page.locator('[data-birth-egg]').click()
    page.get_by_role('button', name='走進我的世界').click()
    page.goto(BASE + '/#goal/' + goal['id'])
    page.get_by_role('button', name='調整未來安排', exact=True).click()
    editor = page.locator('.gj-calendar').first
    expect(editor.get_by_role('button', name='每週', exact=True)).to_have_attribute('aria-pressed', 'true')
    expect(editor.get_by_role('status')).to_contain_text('目前依已存日期安排')
    expect(editor.get_by_role('button', name=expected[0], exact=True)).to_have_attribute('aria-pressed', 'true')
