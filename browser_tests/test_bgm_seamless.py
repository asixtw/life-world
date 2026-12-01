"""用隔離 App 與 Chromium 的原生 Web Audio 驗證音樂開關與 AAC 接點。"""
import os
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright


BASE = os.environ.get("LIFEWORLD_TEST_URL", "http://127.0.0.1:8012")
PROBE = """
    window.bgmProbe = {started: [], ended: 0};
    const createSource = AudioContext.prototype.createBufferSource;
    AudioContext.prototype.createBufferSource = function () {
      const source = createSource.call(this);
      const start = source.start.bind(source);
      source.start = (...args) => {
        const result = start(...args);
        const {buffer, loopStart, loopEnd} = source;
        const end = Math.round(loopEnd * buffer.sampleRate);
        let seamJump = 0;
        for (let channel = 0; channel < buffer.numberOfChannels; channel++) {
          const pcm = buffer.getChannelData(channel);
          seamJump = Math.max(seamJump, Math.abs(pcm[0] - pcm[end - 1]));
        }
        window.bgmProbe.started.push({
          loop: source.loop, loopStart, loopEnd, seamJump, contextState: this.state,
        });
        document.documentElement.dataset.bgmStarted = window.bgmProbe.started.length;
        source.addEventListener('ended', () => {
          document.documentElement.dataset.bgmEnded = ++window.bgmProbe.ended;
        }, {once: true});
        return result;
      };
      return source;
    };
"""


@pytest.fixture
def browser_page():
    # 隔離旅程只允許連本機服務，避免載入任何外部資源。
    parsed = urlsplit(BASE)
    assert parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "::1", "localhost")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        def open_page(**options):
            context = browser.new_context(service_workers="block", **options)
            context.route("**/*", lambda route: route.continue_() if
                          route.request.url.startswith(f"{BASE.rstrip('/')}/") else route.abort())
            return context.new_page()

        try:
            yield open_page
        finally:
            browser.close()


@pytest.mark.parametrize("width", [390, 1440])
def test_bgm_checkbox_native_loop_and_master_switch(browser_page, width):
    touch = width == 390
    page = browser_page(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=touch)
    page.add_init_script(PROBE)

    def activate(locator):
        if touch:
            locator.tap()
        else:
            locator.click()

    with page.expect_response("**/static/audio-approved.json") as manifest:
        page.goto(BASE)
    assert manifest.value.ok
    expected_seconds = manifest.value.json()["assets"]["login"]["loop_seconds"]
    master = page.locator("#sound-toggle")
    html = page.locator("html")
    expect(master).to_have_text("🔇")
    activate(master)
    expect(master).to_have_text("🔊")
    assert page.evaluate("window.bgmProbe.started.length") == 0

    more = page.get_by_role("button", name="更多選項")
    settings = page.locator("#audio-preferences summary")
    music = page.get_by_role("checkbox", name="音樂", exact=True)

    def show_settings():
        if more.is_visible() and more.get_attribute("aria-expanded") == "false":
            activate(more)
        if not music.is_visible():
            activate(settings)

    show_settings()
    expect(music).not_to_be_checked()
    activate(music)
    expect(music).to_be_checked()
    expect(html).to_have_attribute("data-bgm-started", "1")
    first = page.evaluate("window.bgmProbe.started[0]")
    assert first["loop"] is True
    assert first["loopStart"] == 0
    assert first["loopEnd"] == pytest.approx(expected_seconds)
    assert first["contextState"] == "running"
    assert first["seamJump"] < 0.02

    activate(master)
    expect(master).to_have_text("🔇")
    expect(html).to_have_attribute("data-bgm-ended", "1")
    activate(master)
    expect(master).to_have_text("🔊")
    show_settings()
    expect(music).not_to_be_checked()
    assert page.evaluate("window.bgmProbe.started.length") == 1
    activate(music)
    expect(music).to_be_checked()
    expect(html).to_have_attribute("data-bgm-started", "2")
    assert page.evaluate("window.bgmProbe.started[1]") == first


@pytest.mark.parametrize("rate", [44_100, 48_000])
def test_native_renderer_crosses_all_four_aac_seams(browser_page, rate):
    page = browser_page()
    page.goto(BASE)
    by_scene = page.evaluate("""async rate => {
      const {assets} = await (await fetch('/static/audio-approved.json')).json();
      const rendered = {};
      for (const name of ['login', 'world', 'journal', 'memory']) {
        const {url, loop_seconds: length} = assets[name];
        // 分別量測單樣本跳變與半秒音樂動態。
        const margin = Math.round(.5 * rate);
        const context = new OfflineAudioContext(2, 2 * margin, rate);
        const response = await fetch(url);
        const source = context.createBufferSource();
        source.buffer = await context.decodeAudioData(await response.arrayBuffer());
        source.loop = true;
        source.loopStart = 0;
        source.loopEnd = length;
        source.connect(context.destination);
        source.start(0, length - margin / rate);
        const audio = await context.startRendering();
        const size = margin;
        let before = 0, after = 0, jump = 0;
        for (let channel = 0; channel < audio.numberOfChannels; channel++) {
          const pcm = audio.getChannelData(channel);
          jump = Math.max(jump, Math.abs(pcm[margin - 1] - pcm[margin]));
          for (let n = 0; n < size; n++) {
            before += pcm[margin - 1 - n] ** 2;
            after += pcm[margin + n] ** 2;
          }
        }
        rendered[name] = {jump, ratio: Math.sqrt(before / after)};
      }
      return rendered;
    }""", rate)
    for scene, result in by_scene.items():
        assert result["jump"] < 0.02, (scene, result)
        assert 0.5 <= result["ratio"] <= 2, (scene, result)


def test_recording_releases_bgm_before_recorder_starts(browser_page):
    from test_media_flow import prepare

    page = browser_page()
    page.add_init_script(PROBE)
    page.add_init_script("""
      localStorage.setItem('lifeworld-audio-preferences-v1', '{"music":true,"sound":false}');
      Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
        value: () => new Promise(resolve => {
          window.allowMicrophone = () => resolve({getTracks: () => [{stop() {}}]});
        }),
      });
      window.MediaRecorder = class extends EventTarget {
        static isTypeSupported() { return true; }
        state = 'inactive';
        mimeType = 'audio/webm';
        start() {
          window.musicEndedAtRecorderStart = window.bgmProbe.ended;
          this.state = 'recording';
        }
        stop() {
          this.state = 'inactive';
          this.dispatchEvent(new Event('stop'));
        }
      };
    """)
    prepare(page, BASE)
    page.get_by_role("tab", name="語音", exact=True).click()
    html = page.locator("html")
    expect(html).to_have_attribute("data-bgm-started", "1")
    page.get_by_role("button", name="開始錄音", exact=True).click()
    expect(page.locator("#recorder-status")).to_contain_text("等待麥克風權限")
    expect(html).to_have_attribute("data-bgm-ended", "1")
    page.evaluate("window.allowMicrophone()")
    expect(page.locator("#recorder-status")).to_contain_text("錄音中")
    assert page.evaluate("window.musicEndedAtRecorderStart") == 1
    expect(html).to_have_attribute("data-bgm-started", "1")
    page.get_by_role("button", name="停止錄音", exact=True).click()
    expect(html).to_have_attribute("data-bgm-started", "2")
    assert page.evaluate("window.bgmProbe.started[1]") == page.evaluate("window.bgmProbe.started[0]")
