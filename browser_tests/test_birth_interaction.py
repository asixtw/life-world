"""孵化只改前端呈現；隔離頁測試三次輸入與動畫鎖。"""
import json
from pathlib import Path
import re
import pytest
from playwright.sync_api import sync_playwright, expect
from intro_support import dismiss_intro
from test_journey import BASE, page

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
        enter=page.get_by_role('button',name='走進我的世界')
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
                expect(page.locator('[data-birth-lumi]')).to_be_hidden()
                expect(egg).to_be_enabled(timeout=3000)
            else:
                expect(enter).to_be_visible(timeout=3000)
                expect(page.locator('[data-birth-lumi]')).to_be_visible()
        context.close(); browser.close()


def create_first_goal(page):
    page.goto(BASE)
    dismiss_intro(page)
    for label in ('開始我的目標', '多益 800', '下一步', '30 天', '就這樣開始'):
        page.get_by_role('button', name=label, exact=True).click()
    expect(page).to_have_url(re.compile(r'#birth$'))


@pytest.mark.parametrize('width', [390, 1440])
def test_first_goal_hatches_on_a_full_screen_stage(page, width):
    """驗證主舞台尺寸、三段音效及確認進世界前後的畫面。"""
    page.set_viewport_size({'width': width, 'height': 844})
    page.emulate_media(reduced_motion='no-preference')
    create_first_goal(page)
    birth = page.locator('[data-birth]')
    egg = birth.locator('[data-birth-egg]')
    lumi = birth.locator('[data-birth-lumi]')
    enter = birth.get_by_role('button', name='走進我的世界')
    for selector in ('.sidebar', '.topbar', '.world-extras', '.today-habits'):
        expect(page.locator(selector)).to_be_hidden()
    expect(page.locator('.today-page')).to_have_count(0)
    expect(page.get_by_role('navigation', name='主要導覽')).to_be_hidden()
    expect(birth).to_have_attribute('data-stage', '0')
    expect(egg).to_be_in_viewport(ratio=1)
    expect(enter).to_be_hidden()
    expect(birth.get_by_text('還要輕觸 3 次')).to_be_visible()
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
            expect(enter).to_be_hidden()
            expect(birth.get_by_text(f'還要輕觸 {3 - stage} 次')).to_be_visible()
    expect(lumi).to_be_visible()
    assert page.evaluate('performance.now() - hatchStarted') < 3500
    assert page.evaluate('hatchSounds') == ['egg-fine', 'egg-deep', 'first-hatch']
    expect(lumi.locator('img')).to_have_attribute('src', '/static/art/design-v1/lumi-welcome-512.png')
    expect(page).to_have_url(re.compile(r'#birth$'))
    expect(birth.get_by_text('你好，我是 Lumi。從現在起，我們一起慢慢走。')).to_be_in_viewport(ratio=1)
    expect(lumi).to_be_in_viewport(ratio=1)
    expect(enter).to_be_in_viewport(ratio=1)
    assert page.evaluate('document.documentElement.scrollHeight === innerHeight && scrollY === 0')
    scene = birth.locator('.birth-scene').bounding_box()
    assert abs(scene['x'] + scene['width'] / 2 - width / 2) <= 1

    enter.click()
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(birth).to_have_count(0)
    expect(page.get_by_role('navigation', name='主要導覽')).to_be_visible()
    expect(page.get_by_role('button', name='做完了', exact=True).first).to_be_visible()
    page.get_by_role('link', name='記錄其他進度').click()
    expect(page.locator('#raw-text')).to_be_visible()


def test_unfinished_birth_is_shared_by_world_and_birth_after_reload(page):
    create_first_goal(page)
    birth = page.locator('[data-birth]')
    egg = birth.locator('[data-birth-egg]')
    enter = birth.get_by_role('button', name='走進我的世界')
    egg.click()
    page.reload()
    expect(birth).to_have_attribute('data-stage', '1')
    page.goto(BASE + '/#world')
    expect(page).to_have_url(re.compile(r'#birth$'))
    expect(birth).to_have_attribute('data-stage', '1')
    egg.click()
    expect(birth).to_have_attribute('data-stage', '2')
    page.reload()
    expect(birth).to_have_attribute('data-stage', '2')
    expect(birth.locator('[data-birth-lumi]')).to_be_hidden()
    egg.click()
    expect(birth).to_have_attribute('data-stage', '3')
    expect(enter).to_be_visible()
    page.reload()
    expect(page).to_have_url(re.compile(r'#birth$'))
    expect(birth).to_have_attribute('data-stage', '3')
    expect(enter).to_be_visible()
    enter.click()
    expect(birth).to_have_count(0)
    expect(page.locator('#notice')).to_contain_text('已保存在這個瀏覽器。')
    page.goto(BASE + '/#birth')
    expect(page).to_have_url(re.compile(r'#world$'))
    expect(page.get_by_role('button', name='做完了', exact=True).first).to_be_visible()


def test_birth_plays_approved_sounds_then_crossfades_to_the_world_loop(page):
    assets = json.loads((ROOT / 'app/static/audio-approved.json').read_text())['assets']
    login_seconds = assets['login']['loop_seconds']
    world_seconds = assets['world']['loop_seconds']
    # 擷取原生播放結果，保留實際解碼、開始播放與場景切換。
    page.add_init_script("""(() => {
        localStorage.setItem('lifeworld-audio-preferences-v1', '{"sound":true,"music":true}');
        window.startedLoops = [];
        window.stoppedLoops = [];
        window.playedSounds = [];
        const start = AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start = function (...args) {
            start.apply(this, args);
            if (this.loop) startedLoops.push(this.loopEnd - this.loopStart);
        };
        const stop = AudioBufferSourceNode.prototype.stop;
        AudioBufferSourceNode.prototype.stop = function (...args) {
            stop.apply(this, args);
            if (this.loop) stoppedLoops.push(this.loopEnd - this.loopStart);
        };
        const play = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = async function () {
            const path = new URL(this.src).pathname;
            await play.call(this);
            playedSounds.push(path);
        };
    })();""")
    create_first_goal(page)
    page.wait_for_function('seconds => startedLoops.at(-1) === seconds', arg=login_seconds)
    world_loops_before = page.evaluate(
        'seconds => startedLoops.filter(time => time === seconds).length', world_seconds,
    )
    for _ in range(3):
        page.locator('[data-birth-egg]').click()
    sounds = [assets[name]['url'] for name in ('egg-fine', 'egg-deep', 'first-hatch')]
    page.wait_for_function(
        'sounds => sounds.every(sound => playedSounds.includes(sound))', arg=sounds,
    )
    assert page.evaluate('sounds => playedSounds.filter(path => sounds.includes(path))', sounds) == sounds

    page.get_by_role('button', name='走進我的世界').click()
    expect(page.locator('.today-habits')).to_be_visible()
    page.wait_for_function('seconds => startedLoops.at(-1) === seconds', arg=world_seconds)
    assert page.evaluate(
        'seconds => startedLoops.filter(time => time === seconds).length', world_seconds,
    ) == world_loops_before + 1
    assert page.evaluate('seconds => stoppedLoops.at(-1) === seconds', login_seconds)
