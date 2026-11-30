"""本機隔離Alpha實際Chromium操作；不是外部run.app驗收。"""
from intro_support import dismiss_intro
from test_journey import fill_followups, set_occurred
from datetime import datetime,timezone
import pytest
from browser_tests.local_server import serve_app
from playwright.sync_api import sync_playwright,expect
from app.main import create_app
from app.runtime import RuntimeSettings


@pytest.fixture
def alpha_url(tmp_path,request):
    app=create_app(tmp_path,settings=RuntimeSettings(access_mode='public_alpha',auth_rate_enabled=True,
        auth_rate_secret='synthetic-browser-key-'*3,auth_source_mode='direct',alpha_login_enabled=bool(getattr(request,'param',False))),clock=lambda:datetime(2026,10,27,7,tzinfo=timezone.utc))
    if app.state.settings.alpha_login_enabled:
        from app.service import PASSWORDS
        with app.state.service.db.connect(write=True) as c:
            c.execute("INSERT INTO users(id,status,username,password_hash,created_at) VALUES (?,'registered',?,?,?)",('synthetic-prebuilt-owner','browser_prebuilt',PASSWORDS.hash('synthetic-browser-password'),app.state.service.now().isoformat()))
    with serve_app(app) as url:
        yield url


def assert_alpha_outcome(page):
    # 今天頁顯示目標摘要，成果全文在目標儀表板讀回。
    goal = page.locator('.today-goal')
    goal.locator('summary').click()
    goal.get_by_role('link', name='查看目標', exact=True).click()
    expect(page.get_by_role('heading', name='完成Alpha作品', exact=True)).to_be_visible()
    expect(page.get_by_text('想達成的成果：留下三段學習過程', exact=True)).to_be_visible()
    page.locator('#nav').get_by_role('link', name='世界', exact=True).click()
    expect(page.locator('.today-habits')).to_be_visible()


@pytest.mark.parametrize('width',[390,1440])
def test_alpha_real_browser_goal_record_refresh_and_quota(alpha_url,width,tmp_path):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        try:
            context=browser.new_context(viewport={'width':width,'height':844},locale='zh-TW')
            page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(alpha_url)
            dismiss_intro(page)
            expect(page.get_by_role('heading',name='從一顆目標蛋，開始你的故事。')).to_be_visible()
            expect(page.locator('.lumi-art img')).to_be_visible()
            page.get_by_role('button',name='開始我的目標').click()
            expect(page.locator('#start-form')).to_be_visible()
            page.evaluate("location.hash = 'profile'")
            page.locator('#profile-name').fill('Alpha合成測試')
            page.locator('#bio').fill('只使用合成資料')
            page.get_by_role('button',name='接著，建立第一個目標').click()
            page.locator('#goal-title').fill('完成Alpha作品')
            page.get_by_role('button',name='下一步').click()
            page.locator('#outcome').fill('留下三段學習過程')
            page.locator('#goal-deadline').fill('2026-11-28')
            page.get_by_role('button',name='下一步').click()
            for i,name in enumerate(('閱讀','整理','分享')):
                page.locator('#action-title-'+str(i)).fill(name)
                page.get_by_role('button',name='平日',exact=True).click()
                page.get_by_role('button',name='下一步').click()
            page.get_by_role('button',name='確認設定，').click()
            expect(page.get_by_role('heading',name='目標蛋誕生了。')).to_be_visible()
            for _ in range(3):  # 每次動畫結束後才可進入下一階段。
                page.locator('[data-birth-egg]').click()
            page.get_by_role('button', name='走進我的世界').click()
            assert_alpha_outcome(page)
            page.reload()
            assert_alpha_outcome(page)
            # 經歷必須實際操作表單，不用API寫入代替UI驗收。
            page.locator('#nav').get_by_role('link',name='紀錄',exact=True).click()
            page.get_by_role('link',name='新的經歷').click()
            state=page.request.get(alpha_url+'/api/state').json();goal=state['goals'][0]
            page.locator('#raw-text').fill('今天閱讀合成文件並整理重點。')
            set_occurred(page,'2026-10-27T14:00')
            page.locator('[data-experience-next]').click()
            page.locator('#goal-id').select_option(goal['id'])
            page.locator('#quantity-'+goal['actions'][0]['id']).fill('1')
            page.locator('[data-experience-next]').click()
            page.locator('[data-experience-review]').click()
            expect(page.locator('#review-form')).to_be_visible()
            page.locator('#summary').fill('閱讀與整理合成資料')
            fill_followups(page, '繼續閱讀')
            page.get_by_role('button',name='我已核對，確認保存').click()
            page.locator('#celebration').get_by_role('button', name='繼續', exact=True).click()
            page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()
            expect(page.get_by_text('閱讀與整理合成資料',exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_text('閱讀與整理合成資料',exact=True)).to_be_visible()
            state=page.request.get(alpha_url+'/api/state').json()
            assert len(state['experiences'])==1 and state['rewards']['total']==1
            # 觸發真實來源限流，畫面顯示429且不捏造成功。
            # 先關閉原頁，避免歡迎頁啟動時讀到配額準備過程中的暫時 Session。
            page.close()
            context.clear_cookies()
            for _ in range(9):
                response=context.request.post(alpha_url+'/api/auth/guest')
                assert response.ok, response.status
                context.clear_cookies()
            page=context.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(alpha_url)
            dismiss_intro(page)
            with page.expect_response(lambda r:r.request.method=='POST' and '/api/auth/guest?' in r.url) as quota:
                page.get_by_role('button',name='開始我的目標').click()
            assert quota.value.status==429
            expect(page.locator('#notice')).to_contain_text('操作過於頻繁')
            expect(page.locator('#notice')).to_contain_text('分鐘後再試')
            assert not errors
            page.screenshot(path=str(tmp_path/('alpha-quota-'+str(width)+'.png')),full_page=True)
        finally:browser.close()


@pytest.mark.parametrize('alpha_url',[True],indirect=True)
@pytest.mark.parametrize('width',[390,1440])
def test_alpha_prebuilt_login_second_browser_onboarding_and_readback(alpha_url,width):
    """預建帳號使用UI登入，第二裝置回讀；沒有公開註冊入口。"""
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        try:
            first=browser.new_context(viewport={'width':width,'height':844})
            page=first.new_page();page.goto(alpha_url)
            dismiss_intro(page)
            page.get_by_role('link', name='我已經有帳號', exact=True).click()
            page.locator('#username').fill('browser_prebuilt')
            page.locator('#password').fill('synthetic-browser-password')
            page.locator('#account-dialog').get_by_role('button',name='登入我的世界',exact=True).click()
            expect(page.locator('#profile-name')).to_be_visible()
            page.locator('#profile-name').fill('受邀合成人')
            page.locator('#bio').fill('合成測試')
            page.get_by_role('button',name='接著，建立第一個目標').click()
            page.locator('#goal-title').fill('跨裝置的作品')
            page.get_by_role('button',name='下一步').click()
            page.locator('#outcome').fill('合成作品')
            page.locator('#goal-deadline').fill('2026-11-28')
            page.get_by_role('button',name='下一步').click()
            for i,name in enumerate(('閱讀','整理','分享')):
                page.locator('#action-title-'+str(i)).fill(name)
                page.get_by_role('button',name='平日',exact=True).click()
                page.get_by_role('button',name='下一步').click()
            page.get_by_role('button',name='確認設定，').click()
            for _ in range(3):  # 每次動畫結束後才可進入下一階段。
                page.locator('[data-birth-egg]').click()
            page.get_by_role('button', name='走進我的世界').click()
            expect(page.locator('.today-goal > summary').filter(has_text='跨裝置的作品')).to_be_visible()
            second=browser.new_context(viewport={'width':width,'height':844})
            restored=second.new_page();restored.goto(alpha_url)
            dismiss_intro(restored)
            restored.get_by_role('link', name='我已經有帳號', exact=True).click()
            restored.locator('#username').fill('browser_prebuilt')
            restored.locator('#password').fill('synthetic-browser-password')
            restored.locator('#account-dialog').get_by_role('button',name='登入我的世界',exact=True).click()
            expect(restored.locator('.today-goal > summary').filter(has_text='跨裝置的作品')).to_be_visible()
            restored.reload()
            expect(restored.locator('.today-goal > summary').filter(has_text='跨裝置的作品')).to_be_visible()
            restored.locator('#account-button').click()
            expect(restored.get_by_role('button',name='建立帳號，保存世界')).to_have_count(0)
            with restored.expect_response('**/api/auth/logout') as logout:
                restored.get_by_role('button',name='登出',exact=True).click()
            assert logout.value.status == 204
            expect(restored.get_by_role('heading',name='從一顆目標蛋，開始你的故事。')).to_be_visible()
            assert second.request.get(alpha_url+'/api/auth/me').status==401
            assert first.request.get(alpha_url+'/api/auth/me').status==200
        finally:browser.close()


def test_alpha_guest_primary_entry_needs_no_registration(alpha_url):
    """公開Alpha也沿用Guest First入口，不能只在關閉Gate時顯示。"""
    with sync_playwright() as pw:
        browser=pw.chromium.launch();page=browser.new_page();page.goto(alpha_url)
        dismiss_intro(page)
        expect(page.get_by_role('button',name='開始我的目標',exact=True)).to_be_visible()
        browser.close()
