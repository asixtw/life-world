"""用可重用編輯器驗證月份邊界、手動例外與休息日呈現。"""
import os
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import expect

from intro_support import dismiss_intro
from test_goal_flow import begin
from test_journey import BASE, page


def mount_editor(page, mode, start, end, saved=None):
    """使用現行樣式及產品元件，帶入固定日期，不呼叫任何資料寫入。"""
    page.set_viewport_size({'width': 390, 'height': 844})
    fixture = BASE + '/__repeat-rule-test'
    page.route(fixture, lambda route: route.fulfill(content_type='text/html', body='''
      <!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
      <link rel="stylesheet" href="/static/styles.css">
      <link rel="stylesheet" href="/static/goals.css?v=20261206g">
      <script src="/static/schedule-model.js" defer></script>
      <script src="/static/repeat-rule.js?v=20261207" defer></script>
      <script src="/static/goals.js?v=20261207a" defer></script>
      </head><body><main class="card"><div id="fixture"></div></main></body></html>
    '''))
    page.goto(fixture)
    page.evaluate('''({mode,start,end,saved}) => {
      const host = document.querySelector('#fixture');
      const habit = saved ?? {dates:[], weekdays:[], cycle:'week', repeatEditor:GoalsUI.weeklyEditor([])};
      const draw = () => { host.innerHTML = GoalsUI.calendar(habit, 0, start, end, 'start', mode); };
      draw();
      host.addEventListener('extend-period', event => {
        GoalsUI.extendRepeatEditor(habit, start, event.detail, end);
        end = event.detail;
        draw();
      });
      host.addEventListener('click', event => {
        const button = event.target.closest('[data-gj]');
        if (!button || button.disabled) return;
        GoalsUI.changeCalendar(button, habit, start, end);
        draw();
        GoalsUI.calendarFocus(host, button);
      });
    }''', {'mode': mode, 'start': start, 'end': end, 'saved': saved})
    return page.locator('#fixture')


def capture(page, filename, scroll_to_summary=False):
    folder = os.environ.get('LIFEWORLD_REPEAT_ARTIFACTS')
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        selector = '.gj-schedule-summary' if scroll_to_summary else '.gj-calendar'
        page.locator(selector).first.evaluate('(node) => node.scrollIntoView({block:"start"})')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=Path(folder) / f'{filename}.png', animations='disabled')


def test_repeat_editor_months_and_manual_overrides(page):
    editor = mount_editor(page, 'schedule', '2027-01-01', '2027-05-31')

    def button(name):
        return editor.get_by_role('button', name=name, exact=True)

    summary = editor.get_by_role('status')
    expect(button('每週')).to_have_attribute('aria-pressed', 'true')
    expect(button('固定日期')).to_have_count(0)
    for name in ('平日', '每天'):
        expect(button(name)).to_have_class('secondary gj-shortcut')
        expect(button(name)).to_have_css('background-color', 'rgba(0, 0, 0, 0)')
        expect(button(name)).to_have_attribute('aria-pressed', 'false')
    expect(button('每週')).to_have_css('background-color', 'rgb(32, 75, 64)')
    expect(button('每週')).to_have_css('color', 'rgb(255, 255, 255)')
    assert button('每週').evaluate("el => getComputedStyle(el, '::before').content.includes('✓')")
    capture(page, 'weekly-default')
    capture(page, 'weekday-shortcuts')
    for name, other in (('每天', '平日'), ('平日', '每天')):
        button(name).click()
        expect(summary).to_contain_text(name + '・')
        expect(button(name)).to_have_attribute('aria-pressed', 'true')
        expect(button(name)).to_have_css('background-color', 'rgb(32, 75, 64)')
        expect(button(name)).to_have_css('color', 'rgb(255, 255, 255)')
        assert button(name).evaluate("el => getComputedStyle(el, '::before').content.includes('✓')")
        expect(button(other)).to_have_attribute('aria-pressed', 'false')
    button('清除安排').click()
    button('確定').click()
    for day in ('一', '三', '五'):
        button('星期' + day).click()
        expect(button('星期' + day)).to_have_attribute('aria-pressed', 'true')
        expect(button('星期' + day)).to_have_css('background-color', 'rgb(32, 75, 64)')
        expect(button('星期' + day)).to_have_css('color', 'rgb(255, 255, 255)')
    expect(summary).to_contain_text('每週 一、三、五')
    expect(editor.locator('.gj-legend')).to_contain_text('● 已安排　○ 未安排　+ 額外加入　✕ 手動排除')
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
    capture(page, 'manual-addition')
    button('2027-01-02').click()
    expect(button('2027-01-02')).to_have_attribute('aria-pressed', 'false')

    button('每月').click()
    expect(summary).to_have_text('每月：請選固定日期・到 5/31 共 65 次')
    expect(button('2027-01-01')).to_have_attribute('aria-pressed', 'true')
    button('31 號').click()
    expect(button('2027-01-31')).to_have_attribute('aria-pressed', 'true')
    expect(summary).to_have_text('每月 31 號・到 5/31 共 3 次')
    button('下一個月').click()
    expect(editor.locator('.gj-month-title b')).to_have_text('2027 年 02 月')
    expect(editor.get_by_text('這個月沒有 31 號，已略過。')).to_be_visible()
    expect(editor.locator('.gj-day[aria-pressed=true]')).to_have_count(0)
    capture(page, 'monthly-31-february', scroll_to_summary=True)
    button('下一個月').click()
    button('下一個月').click()
    expect(editor.locator('.gj-month-title b')).to_have_text('2027 年 04 月')
    expect(editor.locator('.gj-day[aria-pressed=true]')).to_have_count(0)
    capture(page, 'monthly-31-april', scroll_to_summary=True)
    button('最後一天').click()
    for name in ('31 號', '最後一天'):
        expect(button(name)).to_have_attribute('aria-pressed', 'true')
        expect(button(name)).to_have_css('background-color', 'rgb(32, 75, 64)')
        expect(button(name)).to_have_css('color', 'rgb(255, 255, 255)')
        assert button(name).evaluate("el => getComputedStyle(el, '::before').content.includes('✓')")
    expect(editor.get_by_role('heading', name='實際安排預覽')).to_be_visible()
    expect(summary).to_have_text('每月 31 號、最後一天・到 5/31 共 5 次')
    expect(button('2027-04-30')).to_have_attribute('aria-pressed', 'true')
    capture(page, 'monthly-last-day', scroll_to_summary=True)
    button('下一個月').click()
    button('第 N 個週幾').click()
    button('第 2 個').click()
    expect(summary).to_have_text('每月：請選第幾個與星期・到 5/31 共 5 次')
    assert editor.locator('.gj-ordinals button').evaluate_all('''buttons => {
      const top = buttons[0].getBoundingClientRect().top;
      return buttons.length === 5 && buttons.every(button =>
        button.getBoundingClientRect().top === top &&
        getComputedStyle(button).whiteSpace === 'nowrap' && button.scrollWidth <= button.clientWidth);
    }''')
    button('星期日').click()
    expect(summary).to_have_text('每月第 2 個週日・到 5/31 共 5 次')
    expect(button('2027-05-09')).to_have_attribute('aria-pressed', 'true')
    capture(page, 'monthly-second-sunday-may')
    button('清除安排').click()
    expect(editor.get_by_role('alert')).to_contain_text('這會清空這段安排')
    expect(button('2027-05-09')).to_have_attribute('aria-pressed', 'true')
    button('取消').click()
    expect(button('2027-05-09')).to_have_attribute('aria-pressed', 'true')
    button('清除安排').click()
    button('確定').click()
    expect(summary).to_contain_text('到 5/31 共 0 次')


def test_repeat_editor_reuses_same_controls_for_rest_days(page):
    editor = mount_editor(page, 'rest', '2027-05-01', '2027-05-31')
    expect(editor.get_by_role('heading', name='休息日重複規則')).to_be_visible()
    editor.get_by_role('button', name='每月', exact=True).click()
    editor.get_by_role('button', name='第 N 個週幾').click()
    editor.get_by_role('button', name='最後一個', exact=True).click()
    editor.get_by_role('button', name='星期日').click()
    expect(editor.get_by_role('status')).to_have_text('每月最後一個週日・到 5/31 共 1 次休息')
    expect(editor.get_by_role('button', name='2027-05-30')).to_have_attribute('aria-pressed', 'true')
    expect(editor.locator('.gj-legend')).to_contain_text('● 休息　○ 非休息　+ 額外加入　✕ 手動排除')
    expect(editor.get_by_role('button', name='2027-05-30')).to_have_attribute('aria-description', '休息')
    expect(editor.get_by_role('button', name='2027-05-31')).to_have_attribute('aria-description', '非休息')
    capture(page, 'rest-same-editor')
    editor.get_by_role('button', name='清除休息日').click()
    expect(editor.get_by_role('alert')).to_contain_text('這會清空這段休息日安排')
    editor.get_by_role('button', name='確定', exact=True).click()
    expect(editor.get_by_role('status')).to_contain_text('到 5/31 共 0 次休息')


@pytest.mark.parametrize('edit_dates', [False, True], ids=['defaults', 'accordion'])
def test_onboarding_daily_summary_and_mobile_actions(page, edit_dates):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '90 天（建議）'):
        page.get_by_role('button', name=label, exact=True).click()

    expect(page.get_by_role('heading', name='每天做這三件事', exact=True)).to_be_visible()
    expect(page.get_by_text('先給自己一個方向', exact=True)).to_be_visible()
    summaries = page.locator('.start-repeat-habit > summary')
    expect(summaries.locator('.start-repeat-name')).to_have_text(['背 20 個單字', '聽力 1 回', '做 10 題閱讀'])
    expect(summaries.locator('.start-repeat-rhythm')).to_have_text(['每天・91 天'] * 3)
    calendars = page.locator('.gj-calendar')
    expect(calendars).to_have_count(0)
    submit = page.get_by_role('button', name='就這樣開始', exact=True)
    expect(submit).to_be_in_viewport(ratio=1)
    expect(page.get_by_role('link', name='上一步', exact=True)).to_be_in_viewport(ratio=1)
    assert page.evaluate('document.documentElement.scrollHeight <= 1200')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    today = date.fromisoformat(page.request.get(BASE + '/api/auth/me').json()['today'])
    dates = [today + timedelta(days=offset) for offset in range(91)]
    first_dates = dates
    if edit_dates:
        summaries.nth(0).click()
        expect(calendars).to_have_count(1)
        expect(calendars.get_by_role('heading', name='背 20 個單字・重複規則', exact=True)).to_be_visible()
        summaries.nth(1).click()
        expect(calendars).to_have_count(1)
        expect(calendars.get_by_role('heading', name='聽力 1 回・重複規則', exact=True)).to_be_visible()
        # 檢查展開當下的位置，避免 Playwright 點擊快捷時自行捲動而掩蓋遮擋。
        page.wait_for_function("""() => {
          const habit = document.querySelector('.start-repeat-habit[open]');
          const row = habit?.querySelector('.gj-shortcuts');
          const bar = document.querySelector('.start-repeat-actions');
          if (!row || !bar || habit.querySelector('summary').getBoundingClientRect().top > 60) return false;
          const limit = Math.min(innerHeight, bar.getBoundingClientRect().top);
          return [row, ...row.children].every(el => {
            const rect = el.getBoundingClientRect();
            return rect.top >= 0 && rect.bottom <= limit && rect.left >= 0 && rect.right <= innerWidth;
          });
        }""")
        expect(calendars.get_by_role('button', name='每天', exact=True)).to_have_attribute('aria-pressed', 'true')
        expect(calendars.get_by_role('status')).to_contain_text('每天・')
        summaries.nth(1).click()
        expect(calendars).to_have_count(0)
        summaries.nth(0).click()
        calendars.get_by_role('button', name='平日', exact=True).click()
        expect(summaries.nth(0)).to_contain_text('平日・65 天')
        calendars.get_by_role('button', name=today.isoformat(), exact=True).click()
        first_dates = [day for day in dates if (day.weekday() < 5) != (day == today)]
        expect(summaries.nth(0)).to_contain_text(f'平日・{len(first_dates)} 天')
        period = calendars.locator('.gj-period-count')
        expect(period).to_have_css('white-space', 'nowrap')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

        clear = calendars.get_by_role('button', name='清除安排', exact=True)
        clear.evaluate('(button) => button.scrollIntoView({block: "end"})')
        assert clear.bounding_box()['y'] + clear.bounding_box()['height'] < submit.bounding_box()['y']
        clear.click()
        expect(calendars.get_by_role('alert')).to_contain_text('這會清空這段安排')
        calendars.get_by_role('button', name='取消', exact=True).click()
        summaries.nth(0).click()
        expect(calendars).to_have_count(0)

    submit.click()
    expect(page.locator('[data-birth]')).to_be_visible()
    goal = page.request.get(BASE + '/api/state').json()['goals'][0]
    assert [action['dates'] for action in goal['actions']] == [
        [day.isoformat() for day in arrangement] for arrangement in (first_dates, dates, dates)
    ]


def test_onboarding_persists_expanded_dates_and_reopens_without_month_rule(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '90 天（建議）'):
        page.get_by_role('button', name=label, exact=True).click()
    page.locator('.start-repeat-habit > summary').first.click()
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
    expect(editor.get_by_role('button', name='每月', exact=True)).to_have_attribute('aria-pressed', 'true')
    expect(editor.get_by_role('button', name='固定日期', exact=True)).to_have_attribute('aria-pressed', 'false')
    expect(editor.get_by_role('button', name='第 N 個週幾', exact=True)).to_have_attribute('aria-pressed', 'false')
    expect(editor.get_by_role('status')).to_contain_text('目前依已存日期安排')
    expect(editor.get_by_role('button', name=expected[0], exact=True)).to_have_attribute('aria-pressed', 'true')
    capture(page, 'reopen-editor')


def test_saved_dates_preserved_until_rule_selection_or_confirmation(page):
    editor = mount_editor(page, 'schedule', '2027-05-01', '2027-05-10',
                          {'dates': ['2027-05-03']})

    def button(name):
        return editor.get_by_role('button', name=name, exact=True)

    summary = editor.get_by_role('status')
    for label in ('每週', '每月'):
        expect(button(label)).to_have_attribute('aria-pressed', 'false')
    expect(summary).to_have_text('目前依已存日期安排・到 5/10 共 1 次')
    button('每月').click()
    button('第 N 個週幾').click()
    button('第 2 個').click()
    button('固定日期').click()
    expect(summary).to_have_text('每月：請選固定日期・到 5/10 共 1 次')
    expect(button('2027-05-03')).to_have_attribute('aria-pressed', 'true')
    button('每週').click()
    for name in ('平日', '每天', '星期一'):
        button(name).click()
        expect(editor.get_by_role('alert')).to_have_text('會重算今天起的安排，原例外不保留')
        expect(button('2027-05-10')).to_have_attribute('aria-pressed', 'false')
        button('取消').click()
    button('星期一').click()
    button('確定').click()
    expect(button('2027-05-10')).to_have_attribute('aria-pressed', 'true')
    button('2027-05-09').click()
    expect(button('2027-05-09').locator('small')).to_have_text('+')
    button('每月').click()
    button('第 N 個週幾').click()
    button('第 2 個').click()
    expect(button('2027-05-09').locator('small')).to_have_text('+')
    button('星期日').click()
    expect(button('2027-05-09').locator('small')).to_have_text('●')
    expect(summary).to_have_text('每月第 2 個週日・到 5/10 共 1 次')


def extend_period(page, deadline):
    page.locator('#fixture').evaluate(
        "(host, deadline) => host.dispatchEvent(new CustomEvent('extend-period', {detail: deadline}))",
        deadline,
    )


def test_repeat_editor_extension_fills_weekly_dates(page):
    editor = mount_editor(page, 'schedule', '2027-05-01', '2027-05-03',
                          {'dates': ['2027-05-03'], 'cycle': 'week', 'weekdays': [0]})
    extend_period(page, '2027-05-10')
    for label in ('每週', '星期一'):
        expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', 'true')
    expect(editor.get_by_role('status')).to_have_text('每週 一・到 5/10 共 2 次')
    added = editor.get_by_role('button', name='2027-05-10', exact=True)
    expect(added).to_have_attribute('aria-pressed', 'true')
    expect(added.locator('small')).to_have_text('●')


def test_repeat_editor_extension_preserves_weekly_exclusion(page):
    editor = mount_editor(page, 'schedule', '2027-05-01', '2027-05-10',
                          {'dates': ['2027-05-03'], 'cycle': 'week', 'weekdays': [0]})
    extend_period(page, '2027-05-17')
    excluded = editor.get_by_role('button', name='2027-05-10', exact=True)
    expect(excluded).to_have_attribute('aria-pressed', 'false')
    expect(excluded.locator('small')).to_have_text('✕')
    expect(editor.get_by_role('button', name='2027-05-17', exact=True).locator('small')).to_have_text('●')


def test_repeat_editor_extension_prompts_for_monthly_dates(page):
    editor = mount_editor(page, 'schedule', '2027-04-01', '2027-04-30',
                          {'dates': ['2027-04-30'], 'cycle': 'month', 'weekdays': []})
    extend_period(page, '2027-05-31')
    expect(editor.get_by_text('新增期間沒有自動安排，新日期請自己點選。', exact=True)).to_be_visible()
    expect(editor.get_by_role('status')).to_have_text('目前依已存日期安排・到 5/31 共 1 次')
    for label, pressed in [('每月', 'true'), ('固定日期', 'false'), ('第 N 個週幾', 'false')]:
        expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', pressed)
    editor.get_by_role('button', name='下一個月', exact=True).click()
    expect(editor.get_by_role('button', name='2027-05-31', exact=True).locator('small')).to_have_text('○')


@pytest.mark.parametrize('entry', ['onboarding', 'wizard'])
def test_reopen_and_save_goal_preserves_monthly_manual_dates(page, entry):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    if entry == 'onboarding':
        page.goto(BASE)
        dismiss_intro(page)
        for label in ('開始我的目標', '多益 800', '下一步', '90 天（建議）'):
            page.get_by_role('button', name=label, exact=True).click()
        today = date.fromisoformat(page.request.get(BASE + '/api/auth/me').json()['today'])
        expect(page.locator('.gj-calendar')).to_have_count(0)
        page.locator('.start-repeat-habit > summary').first.click()
        expect(page.get_by_text('調整天數', exact=True)).to_have_count(0)
    else:
        begin(page)
        today = date.fromisoformat(page.request.get(BASE + '/api/auth/me').json()['today'])
        page.locator('#goal-title').fill('重複規則驗收')
        page.get_by_role('button', name='下一步').click()
        page.locator('#outcome').fill('完成三個有安排的習慣')
        page.locator('#goal-deadline').fill((today + timedelta(days=90)).isoformat())
        page.get_by_role('button', name='下一步').click()
        page.locator('#action-title-0').fill('閱讀')
    expect(page.get_by_role('button', name='按月檢視', exact=True)).to_have_count(0)
    first_of_month = today.replace(day=1)
    next_month = (first_of_month + timedelta(days=32)).replace(day=1)
    added = next_month.replace(day=2).isoformat()
    excluded = next_month.replace(day=monthrange(next_month.year, next_month.month)[1]).isoformat()

    editor = page.locator('.gj-calendar').first
    title = '背 20 個單字' if entry == 'onboarding' else '閱讀'
    expect(editor.get_by_role('heading', name=title + '・重複規則', exact=True)).to_be_visible()
    expect(editor.get_by_role('button', name='每週', exact=True)).to_be_visible()
    if entry == 'onboarding':
        editor.get_by_role('button', name='清除安排', exact=True).click()
        expect(editor.get_by_role('alert')).to_contain_text('這會清空這段安排')
        editor.get_by_role('button', name='確定', exact=True).click()
        page.locator('.start-repeat-habit > summary').first.click()
        expect(page.locator('.gj-calendar')).to_have_count(0)
        page.get_by_role('button', name='就這樣開始').click()
        expect(page.locator('#notice')).to_contain_text('請為習慣 1 至少安排一天')
        expect(editor.get_by_role('button', name='每週', exact=True)).to_be_focused()
    for label in ('每月', '最後一天', '下一個月', added, excluded):
        editor.get_by_role('button', name=label, exact=True).click()
    expect(editor.get_by_role('button', name=added, exact=True).locator('small')).to_have_text('+')
    expect(editor.get_by_role('button', name=excluded, exact=True).locator('small')).to_have_text('✕')
    if entry == 'onboarding':
        page.get_by_role('button', name='就這樣開始').click()
    else:
        page.get_by_role('button', name='下一步').click()
        for i, title in enumerate(('整理', '分享'), start=1):
            page.locator(f'#action-title-{i}').fill(title)
            page.get_by_role('button', name='平日', exact=True).click()
            expect(page.locator('.gj-schedule-summary')).to_contain_text('平日・')
            page.get_by_role('button', name='下一步').click()
        page.get_by_role('button', name='確認設定，建立目標蛋').click()
    expect(page.locator('[data-birth]')).to_be_visible()
    goal = page.request.get(BASE + '/api/state').json()['goals'][0]
    assert goal['actions'][0]['cycle'] == 'month'
    before = [action['dates'] for action in goal['actions']]
    expected = {added}
    for offset in range(91):
        day = today + timedelta(days=offset)
        if day.day == monthrange(day.year, day.month)[1] and day.isoformat() != excluded:
            expected.add(day.isoformat())
    assert before[0] == sorted(expected)
    for _ in range(3):
        page.locator('[data-birth-egg]').click()
    page.get_by_role('button', name='走進我的世界').click()

    goal_url = BASE + '/api/goals/' + goal['id']
    page.goto(BASE + '/#goal/' + goal['id'])
    page.get_by_role('button', name='調整未來安排', exact=True).click()
    form = page.locator('#goal-review-form')
    editor = form.locator('.gj-calendar').first
    expect(editor.get_by_role('status')).to_contain_text('目前依已存日期安排')
    expect(editor.get_by_role('button', name='每月', exact=True)).to_have_attribute('aria-pressed', 'true')
    for label in ('每週', '固定日期', '第 N 個週幾'):
        expect(editor.get_by_role('button', name=label, exact=True)).to_have_attribute('aria-pressed', 'false')
    form.locator('input[name=confirmed]').check()
    with page.expect_response(lambda response: response.url == goal_url + '/review'
                              and response.request.method == 'POST') as saved:
        form.get_by_role('button', name='確認保存安排', exact=True).click()
    assert saved.value.ok, saved.value.status
    response = page.request.get(goal_url)
    assert response.ok, response.status
    assert [action['dates'] for action in response.json()['actions']] == before


def test_repeat_flag_off_keeps_onboarding_disclosure_and_legacy_calendar(page):
    """在同一隔離服務模擬身份旗標關閉，驗證使用者看到的舊操作。"""
    def disable_editor(route):
        response = route.fetch()
        if not response.ok:
            route.fulfill(response=response)
            return
        body = response.json()
        identity = body['user'] if route.request.url.partition('?')[0] == BASE + '/api/state' else body
        identity['repeat_rule_editor'] = False
        route.fulfill(response=response, json=body)

    # 訪客請求帶時區，之後讀取世界時也可能用 world.user 更新身份。
    identity_urls = {BASE + path for path in ('/api/auth/me', '/api/auth/guest', '/api/state')}
    page.route(lambda url: url.partition('?')[0] in identity_urls, disable_editor)
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '30 天'):
        page.get_by_role('button', name=label, exact=True).click()
    expect(page.get_by_role('heading', name='每天做這三件事', exact=True)).to_be_visible()
    expect(page.locator('.start-repeat-habit, .start-repeat-actions')).to_have_count(0)
    disclosure = page.get_by_text('調整天數', exact=True).first
    expect(disclosure).to_be_visible()
    expect(page.locator('.gj-calendar')).to_have_count(0)
    disclosure.click()
    editor = page.locator('.gj-calendar')
    expect(editor.get_by_role('button', name='按週檢視', exact=True)).to_be_visible()
    expect(editor.get_by_role('button', name='按月檢視', exact=True)).to_be_visible()
    expect(page.get_by_role('heading', name='重複規則', exact=False)).to_have_count(0)
