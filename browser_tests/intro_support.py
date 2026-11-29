"""首次進入會先看到產品介紹；既有旅程測試可先跳過再沿用歡迎頁斷言。"""
from playwright.sync_api import expect

WELCOME_HEADING = '從一顆目標蛋，開始你的故事。'


def dismiss_intro(page):
    intro = page.get_by_role('heading', name='你明明做了很多事，卻常常覺得自己沒什麼進步。')
    welcome = page.get_by_role('heading', name=WELCOME_HEADING)
    page.locator('#app .welcome, #app .guide-intro').first.wait_for(state='visible', timeout=15000)
    if intro.is_visible():
        skip = page.locator('[data-guide-skip]')
        skip.wait_for(state='visible')
        skip.click(force=True)
    expect(welcome).to_be_visible()


def open_intro_menu(page):
    more = page.get_by_role('button', name='更多選項')
    if more.count() and more.is_visible() and more.get_attribute('aria-expanded') != 'true':
        more.click()
    menu = page.locator('.intro-menu')
    if menu.get_attribute('open') is None:
        menu.locator('summary').click()
