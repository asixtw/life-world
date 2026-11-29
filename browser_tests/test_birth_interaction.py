"""孵化只改前端呈現；隔離頁測試三次輸入與動畫鎖。"""
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect
from test_journey import page

ROOT = Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('mobile,reduced', [(False,False),(True,False),(False,True),(True,True)])
def test_three_deliberate_hatch_inputs(mobile, reduced):
    """鍵盤與觸控都不能連點跨過階段；第三下才顯示 Lumi。"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(viewport={'width':390 if mobile else 1280,'height':844},
            has_touch=mobile, reduced_motion='reduce' if reduced else 'no-preference')
        page=context.new_page()
        page.set_content('<main id="app"></main>')
        page.add_style_tag(path=str(ROOT/'app/static/birth.css'))
        page.add_script_tag(path=str(ROOT/'app/static/birth.js'))
        page.evaluate("document.querySelector('#app').innerHTML=BirthUI.view('<div>Lumi 現有角色</div>'); BirthUI.mount()")
        egg=page.locator('[data-birth-egg]')
        expect(egg).to_have_accessible_name('輕觸目標蛋，出現細裂痕')
        enter=page.get_by_role('link',name='進入我的世界')
        expect(enter).to_be_hidden()
        for stage in range(1,4):
            if mobile: egg.tap()
            else: egg.focus(); egg.press('Enter')
            expect(egg).to_be_disabled()
            # 動畫中重送 click 不得跳到下一階段。
            page.evaluate("document.querySelector('[data-birth-egg]').click()")
            expect(page.locator('[data-birth]')).to_have_attribute('data-stage',str(stage))
            if stage<3:
                expect(enter).to_be_hidden()
                expect(egg).to_be_enabled(timeout=3000)
            else:
                expect(enter).to_be_visible(timeout=3000)
                expect(page.locator('[data-birth-lumi]')).to_be_visible()
        context.close(); browser.close()


def test_first_goal_hatches_in_three_touches_with_sound_and_survives_reload(page):
    """驗證正式首次引導的三次輸入、角色圖與三段聲音。"""
    from intro_support import dismiss_intro
    from test_journey import BASE

    page.set_viewport_size({'width': 390, 'height': 844})
    page.emulate_media(reduced_motion='no-preference')
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '30 天', '就這樣開始'):
        page.get_by_role('button', name=label, exact=True).click()
    birth = page.locator('[data-birth]')
    egg = birth.locator('[data-birth-egg]')
    lumi = birth.locator('[data-birth-lumi]')
    expect(birth).to_have_attribute('data-stage', '0')
    page.evaluate("""() => {
        window.hatchSounds = [];
        window.WorldAudio = {...window.WorldAudio, play: name => window.hatchSounds.push(name)};
        window.hatchStarted = performance.now();
    }""")
    for stage in range(1, 4):
        egg.click()
        expect(birth).to_have_attribute('data-stage', str(stage))
        if stage < 3:
            expect(lumi).to_be_hidden()
    expect(lumi).to_be_visible()
    assert page.evaluate('performance.now() - hatchStarted') < 3500
    assert page.evaluate('hatchSounds') == ['egg-fine', 'egg-deep', 'first-hatch']
    expect(lumi.locator('img')).to_have_attribute('src', '/static/art/design-v1/lumi-welcome-512.png')
    expect(page.get_by_role('button', name='做完了', exact=True).first).to_be_visible()


def test_unfinished_birth_is_shared_by_world_and_birth_after_reload(page):
    from intro_support import dismiss_intro
    from test_journey import BASE

    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '30 天', '就這樣開始'):
        page.get_by_role('button', name=label, exact=True).click()
    page.locator('[data-birth-egg]').click()
    page.reload()
    expect(page.locator('[data-birth]')).to_have_attribute('data-stage', '1')
    page.goto(BASE + '/#birth')
    expect(page.locator('[data-birth]')).to_have_attribute('data-stage', '1')
    page.locator('[data-birth-egg]').click()
    expect(page.locator('[data-birth]')).to_have_attribute('data-stage', '2')
    page.reload()
    expect(page.locator('[data-birth]')).to_have_attribute('data-stage', '2')
    expect(page.locator('[data-birth-lumi]')).to_be_hidden()
    page.locator('[data-birth-egg]').click()
    page.get_by_role('link', name='進入我的世界').click()
    expect(page.locator('[data-birth-egg]')).to_have_count(0)
    expect(page.get_by_role('button', name='做完了', exact=True).first).to_be_visible()
