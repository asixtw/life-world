"""實際瀏覽器執行保存提示；缺少 GIS 時不得承諾帳號保存。"""
from pathlib import Path
import re
from playwright.sync_api import expect, sync_playwright
import pytest

from test_dashboard import seed
from test_journey import BASE, page

@pytest.mark.parametrize('google', [False, True])
def test_guest_notice_respects_enabled_login(google):
    source = Path('app/static/app.js').read_text()
    fn = re.search(r'function guestSaveNotice\(\).*?\n}', source, re.S).group()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content('<div id="notice"></div>')
        page.evaluate('window.state={me:{status:"guest"},capabilities:{google_login_available:'+str(google).lower()+'}}; window.$=s=>document.querySelector(s);'+fn+';guestSaveNotice();')
        notice = page.locator('#notice')
        summary = notice.locator('summary')
        details = notice.locator('p')
        assert summary.inner_text() == '已保存在這個瀏覽器。 了解更多'
        expect(details).to_be_hidden()
        summary.click()
        expect(details).to_be_visible()
        text = details.inner_text()
        assert '清除Cookie或工作階段到期後可能無法取回' in text
        if google:
            assert '使用 Google 帳號保存世界' in text
        else:
            assert '目前未開放 Google 保存世界' in text
            assert '登入功能可協助保存' not in text
        browser.close()

@pytest.mark.parametrize('fail', [False, True])
def test_loading_finishes_on_success_and_failure(page, fail):
    """以實際世界讀取的延遲與失敗驗證統一的載入回饋。"""
    seed(page, with_record=False)
    page.goto('about:blank')
    held = []
    page.route('**/api/state', lambda route: held.append(route))
    page.goto(BASE + '/#world')
    loading = page.locator('#app-loading')
    expect(loading).to_be_visible()
    expect(page.locator('#app')).to_have_attribute('aria-busy', 'true')
    assert len(held) == 1
    if fail:
        held[0].abort()
        expect(page.get_by_role('button', name='重新讀取', exact=True)).to_be_visible()
    else:
        held[0].continue_()
        expect(page.get_by_role('heading', name='今天 0/3')).to_be_visible()
    expect(loading).to_be_hidden()
    expect(page.locator('#app')).to_have_attribute('aria-busy', 'false')
