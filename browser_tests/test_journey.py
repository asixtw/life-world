"""Actual Chromium journeys; run explicitly against an isolated local server."""  # 說明此模組的責任與實作邊界
from datetime import date, datetime, timedelta, timezone  # 依伺服器日期設定未來期限。
import base64  # 解碼虛構的測試圖片
import os  # 讀取資料目錄或測試網址等環境設定
from pathlib import Path  # 以跨平台方式組合檔案路徑
from zoneinfo import ZoneInfo
from uuid import uuid4  # 產生不依賴名稱的唯一識別碼

import pytest  # 使用測試資源、參數化及例外斷言
from playwright.sync_api import sync_playwright, expect  # 以實際 Chromium 操作畫面並等待狀態斷言

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNkaGBgYGBgYmBgYGBgAAAGKgCE5tEtPAAAAABJRU5ErkJggg==')  # 準備供上傳驗收使用的有效虛構圖片
BASE = os.environ.get('LIFEWORLD_TEST_URL', 'http://127.0.0.1:8001')  # 透過實際測試用戶端操作 API 並保留回應
ARTIFACTS = Path(__file__).resolve().parent.parent / 'docs' / 'artifacts' / 'goals' / 'regression'  # 準備手機與桌面驗收截圖的輸出目錄


def server_identity(page, base=BASE):
    response = page.request.get(base + '/api/auth/me')
    assert response.ok, response.text()
    return response.json()


def server_day(page, offset=0, *, base=BASE):
    """測試日期跟隨服務端帳號時區及測試時鐘。"""
    return (date.fromisoformat(server_identity(page, base)['today']) + timedelta(days=offset)).isoformat()


def server_time(page, *, utc=False, base=BASE):
    """同日案例使用伺服器當下，午夜之前也不會填入未來時間。"""
    return identity_time(server_identity(page, base), utc=utc)


def identity_time(me, *, utc=False):
    instant = datetime.fromisoformat(me['server_now'])
    if utc:
        return instant.astimezone(timezone.utc).isoformat()
    return instant.astimezone(ZoneInfo(me['timezone'])).strftime('%Y-%m-%dT%H:%M')


@pytest.fixture  # 註冊可由 pytest 注入並清理的測試資源
def page():  # 啟動隔離 Chromium 視窗並於測試後關閉
    with sync_playwright() as p:  # 以區塊生命週期確保資源在結束時關閉
        browser = p.chromium.launch(headless=True)  # 準備本次實際啟動的 Chromium 瀏覽器
        context = browser.new_context(viewport={'width': 1440, 'height': 1050}, locale='zh-TW')  # 準備不共用 Cookie 的瀏覽器測試環境
        page = context.new_page()  # 準備本次驗收使用的瀏覽器分頁
        page.set_default_timeout(10000)  # 執行此模組的共用工具操作
        yield page  # 提供區塊或測試使用的資源，之後繼續清理
        context.close()  # 關閉已使用完畢的資源
        browser.close()  # 關閉已使用完畢的資源


def create_goal(page, title):  # 逐步確認目標與三個習慣。
    page.locator('#goal-title').fill(title)  # 設定名稱。
    page.get_by_role('button', name='下一步').click()  # 進入成果與期限。
    page.locator('#outcome').fill('完成一個自己的作品，並提供照片佐證。')  # 保留真實結果檢查。
    today = date.fromisoformat(page.request.get(BASE + '/api/auth/me').json()['today'])  # 不依賴測試主機時區。
    page.locator('#goal-deadline').fill((today + timedelta(days=30)).isoformat())  # 明確選擇期限。
    page.get_by_role('button', name='下一步').click()  # 開始習慣。
    for i, (action, unit) in enumerate([('練習', '小時'), ('記錄', '篇'), ('交流', '次')]):  # 三個習慣逐一檢查。
        page.locator('#action-title-' + str(i)).fill(action)  # 輸入名稱。
        page.locator('.gj-quantity > summary').click()  # 展開每次數量設定。
        page.locator('#target-' + str(i)).fill('10')  # 設定每次預期量。
        page.locator('#unit-' + str(i)).fill(unit)  # 設定原情境單位。
        page.get_by_role('button', name='平日', exact=True).click()  # 安排實際日期。
        page.get_by_role('button', name='下一步').click()  # 確認各習慣。
    page.get_by_role('button', name='確認設定，').click()  # 首次或後續挑戰都要最後確認。


def onboarding(page):  # 以真實瀏覽器完成首次旅程並檢查 Lumi 出現時機
    page.goto(BASE)  # 開啟隔離測試網站的指定頁面
    expect(page.get_by_role('heading', name='一次專心完成一個目標')).to_be_visible()  # 等待並核對目前畫面狀態
    # 歡迎頁共用Lumi插畫已核准；它不代表訪客已孵化自己的寵物。
    expect(page.locator('.hero .lumi')).to_have_count(1)
    page.get_by_role('button', name='開始我的目標').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('#start-form')).to_be_visible()
    page.evaluate("location.hash = 'profile'")
    page.locator('#profile-name').fill('測試小光')  # 填入此步驟的虛構表單內容
    page.locator('#bio').fill('以真實的一小步，建立自己的世界。')  # 填入此步驟的虛構表單內容
    page.get_by_role('button', name='接著，建立第一個目標').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('#goal-form')).to_be_visible()  # 等待並核對目前畫面狀態
    expect(page.locator('.lumi')).to_have_count(0)  # 等待並核對目前畫面狀態
    create_goal(page, '第一個作品')  # 在同一交易建立目標、行動並孵化 Lumi
    expect(page.get_by_role('heading', name='目標蛋誕生了。')).to_be_visible()  # 等待並核對目前畫面狀態
    for _ in range(3):  # 每次動畫結束後才可進入下一階段。
        page.locator('[data-birth-egg]').click()
    page.get_by_role('link', name='進入我的世界').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('.today-habits')).to_be_visible()  # 等待並核對目前畫面狀態


def new_record(page):  # 經由紀錄主分頁進入新經歷表單
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()  # 依使用者動線點擊畫面入口
    page.get_by_role('link', name='新的經歷').click()  # 依使用者動線點擊畫面入口


def world_snapshot(page, *, base=BASE):
    """唯讀比對保留完整世界狀態，排除每次回應即時產生的時鐘值。"""
    response = page.request.get(base + '/api/state')
    assert response.ok, response.text()
    world = response.json()
    del world['user']['server_now']
    return world


def fill_followups(page, text):
    """先展開核對頁的選填任務，再模擬使用者輸入。"""
    panel = page.locator('[data-review-tasks]')
    expect(panel).to_be_visible()
    if panel.get_attribute('open') is None:
        panel.locator('summary').click()
    panel.locator('#followups').fill(text)


def test_complete_browser_journey_with_upgrade_preserves_selected_goal_and_contribution(page):  # 驗證：真實瀏覽器完成升級旅程並保留所選目標與貢獻
    errors = []  # 準備瀏覽器執行期間捕獲的 JavaScript 錯誤
    page.on('pageerror', lambda error: errors.append(str(error)))  # 將目前資料加入結果清單
    onboarding(page)  # 以真實瀏覽器完成首次旅程並檢查 Lumi 出現時機
    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()  # 依使用者動線點擊畫面入口
    page.get_by_role('link', name='查看目標').click()  # 新規則要求先結束第一個挑戰。
    page.get_by_role('button', name='結束這次挑戰', exact=True).click()  # 由使用者選擇結束。
    page.locator('#goal-end-confirmed').check()  # 不自動刪除目標。
    page.get_by_role('button', name='確認結束並收藏').click()  # 保留歷史。
    expect(page.get_by_role('heading', name='這段挑戰，已經收藏。')).to_be_visible()  # 等待交易完成。
    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()  # 結束後才能接續。
    page.get_by_role('link', name='新的目標').click()  # 依使用者動線點擊畫面入口
    create_goal(page, '第二個作品')  # 在同一交易建立目標、行動並孵化 Lumi
    expect(page.get_by_role('heading', name='第二個作品')).to_be_visible()  # 等待並核對目前畫面狀態
    goals = page.request.get(BASE + '/api/state').json()['goals']  # 透過實際測試用戶端操作 API 並保留回應
    goal = next(g for g in goals if g['title'] == '第二個作品')  # 準備目前選定的目標資料
    action_id = goal['actions'][0]['id']  # 保存「action_id」供後續驗證或回傳使用
    new_record(page)  # 經由紀錄主分頁進入新經歷表單
    page.locator('#raw-text').fill('這一份原文，需要在升級帳號後完整保留。')
    historical_time = server_day(page, -30) + 'T23:50'
    set_occurred(page, historical_time)
    page.locator('[data-experience-next]').click()
    page.locator('#goal-id').select_option(goal['id'])
    page.locator('#quantity-' + action_id).fill('0.25')
    # 期外數量會阻擋離開第二步，因此在第二步從帳號設定升級。
    page.locator('#account-button').click()
    page.get_by_role('button', name='建立帳號，保存世界').click()
    page.locator('#username').fill('browser_' + uuid4().hex[:12])
    page.locator('#password').fill('browser-test-password-2026')
    page.get_by_role('button', name='建立帳號，繼續原本的操作').click()
    expect(page.locator('#account-dialog')).not_to_be_visible()
    expect(page.locator('#goal-id')).to_be_visible()
    expect(page.locator('#goal-id')).to_have_value(goal['id'])
    expect(page.locator('#quantity-' + action_id)).to_have_value('0.25')
    page.locator('[data-experience-prev]').click()
    expect(page.locator('#raw-text')).to_have_value('這一份原文，需要在升級帳號後完整保留。')
    expect(page.locator('#occurred-at')).to_have_value(historical_time)
    set_occurred(page, server_time(page))
    page.locator('[data-experience-next]').click()
    expect(page.locator('#quantity-' + action_id)).to_have_value('0.25')
    page.locator('[data-experience-next]').click()
    page.get_by_role('button', name='＋ 新增人物', exact=True).click()
    person = page.locator('[data-pending-target]')
    person.locator('[data-target-name]').fill('虛構的同行朋友')
    person.locator('[data-target-role]').select_option('participant')
    page.locator('[data-experience-review]').click()
    page.locator('#story-reviewed').check()
    expect(page.locator('#review-form')).to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#summary').fill('由我確認的四分之一小時練習。')  # 填入此步驟的虛構表單內容
    fill_followups(page, '明天再練習')
    page.get_by_role('button', name='我已核對，確認保存').click()  # 依使用者動線點擊畫面入口
    page.locator('#celebration').get_by_role('button', name='繼續', exact=True).click()
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()
    expect(page.get_by_text('由我確認的四分之一小時練習。', exact=True)).to_be_visible()  # 等待並核對目前畫面狀態
    world = page.request.get(BASE + '/api/state').json()  # 透過實際測試用戶端操作 API 並保留回應
    assert world['rewards']['total'] == 1  # 核對積分帳本符合本案例預期
    assert next(g for g in world['goals'] if g['id'] == goal['id'])['actions'][0]['progress'] == '0.25'  # 斷言真實瀏覽器完成升級旅程並保留所選目標與貢獻的預期結果
    person = next(p for p in world['people'] if p['name'] == '虛構的同行朋友')
    source = page.request.get(BASE + '/api/connections/stories/' + world['experiences'][0]['id'])
    assert source.ok, source.text()
    assert [p['id'] for p in source.json()['participants']] == [person['id']]
    new_record(page)  # 經由紀錄主分頁進入新經歷表單
    expect(page.locator('#raw-text')).to_have_value('')  # 等待並核對目前畫面狀態
    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()  # 依使用者動線點擊畫面入口
    page.locator('a[href="#goal/' + goal['id'] + '"]').click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('button', name='確認完成並收藏成果')).to_be_disabled()  # 等待並核對目前畫面狀態
    page.locator('#evidence-file').set_input_files({'name':'作品.png','mimeType':'image/png','buffer':PNG})  # 執行此模組的共用工具操作
    page.get_by_role('button', name='上傳佐證').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('.photo-grid img')).to_have_count(1)  # 等待並核對目前畫面狀態
    page.locator('[name=confirmed]').check()  # 明確勾選使用者確認欄位
    page.locator('#reflection').fill('已達成自己的作品成果。')  # 填入此步驟的虛構表單內容
    page.get_by_role('button', name='確認完成並收藏成果').click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('heading', name='這段成果，已經收藏。')).to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()  # 依使用者動線點擊畫面入口
    page.get_by_role('link', name='私人筆記／草稿箱', exact=True).click()  # 依使用者動線點擊畫面入口
    page.locator('#note-kind').select_option('simulation')  # 選擇此案例需要的表單選項
    page.locator('#note-title').fill('下一次見面的練習')  # 填入此步驟的虛構表單內容
    page.locator('#note-content').fill('這是模擬，不是真人發言。')  # 填入此步驟的虛構表單內容
    page.get_by_role('button', name='保存私人筆記').click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('heading', name='下一次見面的練習')).to_be_visible()  # 等待並核對目前畫面狀態
    assert page.request.get(BASE + '/api/state').json()['rewards']['total'] == 1  # 核對積分帳本符合本案例預期
    page.locator('#nav').get_by_role('link', name='今天', exact=True).click()  # 依使用者動線點擊畫面入口
    expect(page.locator('.today-habits')).to_be_visible()  # 等待並核對目前畫面狀態
    expect(page.locator('#toast')).not_to_have_class('visible')  # 等待並核對目前畫面狀態
    ARTIFACTS.mkdir(parents=True, exist_ok=True)  # 執行此模組的共用工具操作
    page.screenshot(path=str(ARTIFACTS / 'desktop-world.png'), full_page=True)  # 保存畫面供原圖資訊層級比對
    page.set_viewport_size({'width':390,'height':844})  # 切換驗收用手機或桌面視窗尺寸
    expect(page.locator('.today-habits')).to_be_visible()  # 等待並核對目前畫面狀態
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')  # 斷言真實瀏覽器完成升級旅程並保留所選目標與貢獻的預期結果
    page.screenshot(path=str(ARTIFACTS / 'mobile-world.png'), full_page=True)  # 保存畫面供原圖資訊層級比對
    assert errors == []  # 斷言真實瀏覽器完成升級旅程並保留所選目標與貢獻的預期結果


def test_out_of_period_credit_shows_error_and_can_save_without_credit(page):
    """期外錯誤不丟原文；清除採計量後可保存同一份經歷且只發一次原有獎勵。"""
    onboarding(page)
    goal = page.request.get(BASE + '/api/state').json()['goals'][0]
    action_id = goal['actions'][0]['id']
    new_record(page)
    raw = '這是很久以前的經歷，不是新目標的投入。'
    page.locator('#raw-text').fill(raw)
    historical_day = server_day(page, -30)
    set_occurred(page, historical_day + 'T12:00')
    page.locator('[data-experience-next]').click()
    page.locator('#goal-id').select_option(goal['id'])
    quantity = page.locator('#quantity-' + action_id)
    quantity.fill('0.5')
    page.locator('[data-experience-next]').click()
    expect(page.locator('#experience-step-title')).to_have_text('目標活動數量')
    expect(page.locator('[data-goal-period-status]')).to_contain_text(historical_day)
    expect(page.locator('[data-goal-period-status]')).to_contain_text(goal['start_date'])
    expect(page.locator('[data-goal-period-status]')).to_contain_text('不在目標挑戰期間')
    expect(quantity).to_have_value('0.5')
    assert page.request.get(BASE + '/api/state').json()['experiences'] == []
    page.get_by_role('button', name='保留經歷但不計入目標', exact=True).click()
    page.locator('[data-experience-next]').click()
    page.locator('[data-experience-review]').click()
    expect(page.locator('#summary')).to_have_value(raw)
    page.get_by_role('button', name='我已核對，確認保存').click()
    page.locator('#celebration').get_by_role('button', name='繼續', exact=True).click()
    expect(page.locator('#review-form')).to_have_count(0)
    state = page.request.get(BASE + '/api/state').json()
    assert len(state['experiences']) == 1
    assert state['goals'][0]['actions'][0]['progress'] == '0'
    assert state['rewards']['total'] == 1


def test_saved_draft_survives_refresh_and_logout_login(page):  # 驗證：瀏覽器刷新及登出登入後草稿仍在
    onboarding(page)  # 以真實瀏覽器完成首次旅程並檢查 Lumi 出現時機
    new_record(page)  # 經由紀錄主分頁進入新經歷表單
    page.locator('#raw-text').fill('先保存，稍後再確認。')  # 填入此步驟的虛構表單內容
    page.get_by_role('button', name='保存草稿並離開', exact=True).click()
    expect(page.get_by_role('link', name='繼續核對')).to_be_visible()  # 等待並核對目前畫面狀態
    page.reload()  # 執行此模組的共用工具操作
    expect(page.get_by_role('link', name='繼續核對')).to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#account-button').click()  # 依使用者動線點擊畫面入口
    page.get_by_role('button', name='建立帳號，保存世界').click()  # 依使用者動線點擊畫面入口
    username = 'return_' + uuid4().hex[:12]  # 保存「username」供後續驗證或回傳使用
    page.locator('#username').fill(username)  # 填入此步驟的虛構表單內容
    page.locator('#password').fill('return-password-2026')  # 填入此步驟的虛構表單內容
    page.get_by_role('button', name='建立帳號，繼續原本的操作').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('#account-dialog')).not_to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#account-button').click()  # 依使用者動線點擊畫面入口
    page.get_by_role('button', name='登出', exact=True).click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('link', name='我已經有帳號')).to_be_visible()  # 等待並核對目前畫面狀態
    page.get_by_role('link', name='我已經有帳號', exact=True).click()  # 依使用者動線點擊畫面入口
    page.locator('#username').fill(username)  # 填入此步驟的虛構表單內容
    page.locator('#password').fill('return-password-2026')  # 填入此步驟的虛構表單內容
    page.locator('#login-form').get_by_role('button', name='登入我的世界', exact=True).click()  # 依使用者動線點擊畫面入口
    expect(page.locator('.today-habits')).to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()  # 依使用者動線點擊畫面入口
    page.get_by_role('link', name='繼續核對').click()  # 依使用者動線點擊畫面入口
    page.locator('[data-review-raw] > summary').click()
    expect(page.locator('.raw-source')).to_have_text('先保存，稍後再確認。')  # 等待並核對目前畫面狀態
    assert page.request.get(BASE + '/api/state').json()['rewards']['total'] == 0  # 核對積分帳本符合本案例預期


def test_unsaved_record_can_be_saved_before_navigation(page):  # 驗證：切頁前可先保存未送出的經歷
    onboarding(page)  # 以真實瀏覽器完成首次旅程並檢查 Lumi 出現時機
    new_record(page)  # 經由紀錄主分頁進入新經歷表單
    page.locator('#raw-text').fill('導覽離開前，這段原文需要先保存。')  # 填入此步驟的虛構表單內容
    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('heading', name='離開前，留住這段內容。')).to_be_visible()  # 等待並核對目前畫面狀態
    page.get_by_role('button', name='先存草稿並離開').click()  # 依使用者動線點擊畫面入口
    expect(page.get_by_role('heading', name='目前挑戰')).to_be_visible()  # 等待並核對目前畫面狀態
    page.locator('#nav').get_by_role('link', name='紀錄', exact=True).click()  # 依使用者動線點擊畫面入口
    page.get_by_role('link', name='繼續核對').click()  # 依使用者動線點擊畫面入口
    expect(page.locator('.raw-source')).to_have_text('導覽離開前，這段原文需要先保存。')  # 等待並核對目前畫面狀態


def set_occurred(page,value):
    """R2發生時間採漸進揭露；測試先透過summary展開再填寫。"""
    panel=page.locator('[data-moment-time]')
    if panel.count() and panel.get_attribute('open') is None:panel.locator('summary').first.click()
    page.locator('#occurred-at').fill(value)


def supplement_source(card):
    """透過與使用者相同的入口展開來源，不以force填隱藏欄位。"""
    panel=card.locator('[data-supplement-source]')
    if panel.count() and panel.get_attribute('open') is None:panel.locator('summary').first.click()
