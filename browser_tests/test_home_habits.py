"""首頁摘要與主流程驗證；不使用正式帳號或資料。"""
import pytest
from playwright.sync_api import expect
from test_dashboard import seed
from test_journey import page, BASE

@pytest.mark.parametrize('width',[320,390,1440])
def test_home_rows_and_context(page,width,tmp_path):
    page.set_viewport_size({'width':width,'height':900})
    goal,_,_=seed(page)
    page.goto(BASE+'/#world')
    rows=page.locator('.home-habit-row')
    expect(rows).to_have_count(3)
    expect(rows.first).to_contain_text('1.25/1')
    expect(rows.first).to_contain_text('✓ 已完成')
    expect(page.get_by_text('累積積分 · 開發規則',exact=True)).to_have_count(0)
    task = page.get_by_label('繼續整理作品', exact=True)
    expect(task).to_have_count(1)
    assert task.bounding_box()['y'] > rows.last.bounding_box()['y']
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(tmp_path/f'home-{width}.png'),full_page=True)
    # 此資料已完成所有當日活動，主要入口接到同一個挑戰。
    page.get_by_role('link', name='查看目前挑戰', exact=True).click()
    expect(page).to_have_url(BASE + '/#goal/' + goal['id'])
    expect(page.get_by_role('region', name='目標儀表板')).to_be_visible()
    page.goto(BASE+'/#world')
    page.locator('.today-goal summary').click()
    page.get_by_role('link', name='查看目標', exact=True).click()
    expect(page.get_by_role('region',name='目標儀表板')).to_be_visible()

def test_home_error_keeps_lumi_and_retry(page):
    seed(page,False)
    page.goto('about:blank')  # 由新文件驗證啟動讀取失敗。
    page.route('**/api/state',lambda r:r.abort())
    page.goto(BASE+'/#world')
    expect(page.get_by_text('暫時無法讀取最新資料，請重試。')).to_be_visible()
    expect(page.locator('.home-lumi')).to_be_visible()
    expect(page.locator('.home-habit-row')).to_have_count(0)
    page.unroute('**/api/state')
    page.get_by_role('button',name='重新讀取',exact=True).click()
    expect(page.locator('.home-habit-row')).to_have_count(3)

from test_flow_wireframe import wireframe_url

@pytest.mark.parametrize('width',[390,1440])
def test_prototype_home_uses_shared_rows(page,wireframe_url,width,tmp_path):
    page.set_viewport_size({'width':width,'height':900})
    page.goto(wireframe_url)
    page.get_by_role('button',name='載入虛構示例',exact=True).click()
    expect(page.locator('.home-habit-row')).to_have_count(3)
    expect(page.get_by_text('虛構示例資料 · 排程只代表打算做')).to_be_visible()
    page.screenshot(path=str(tmp_path/f'prototype-home-{width}.png'),full_page=True)
    page.locator('.home-habit-row').first.click()
    expect(page.get_by_role('heading',name='三個重要習慣',exact=True)).to_be_visible()

@pytest.mark.parametrize('variant,label', [
    ('awaiting_review', '查看並回顧'), ('needs_setup', '查看設定'),
    ('empty', '開始一個新目標'), ('incomplete', '查看設定'), ('multiple', '整理目標'),
])
def test_home_degraded_states_are_read_only(page,variant,label):
    seed(page, with_record=variant == 'empty')
    writes=[]
    def snapshot(route):
        response=route.fetch()
        body=response.json()
        if variant=='empty':body['goals']=[]
        elif variant=='incomplete':body['goals'][0]['actions']=body['goals'][0]['actions'][:2]
        elif variant=='multiple':body['goals'].append({**body['goals'][0], 'id': 'other-goal', 'status': 'needs_setup'})
        else:body['goals'][0]['status']=variant
        route.fulfill(response=response,json=body)
    page.route('**/api/state',snapshot)
    page.on('request',lambda r:writes.append(r.url) if '/api/' in r.url and r.method not in ['GET','HEAD'] else None)
    page.goto(BASE+'/#world')
    expect(page.locator('.today-page a.primary')).to_have_text(label)
    expect(page.locator('.home-habit-row')).to_have_count(0)
    expect(page.get_by_text('今天 0/3', exact=True)).to_have_count(0)
    if variant == 'empty':
        expect(page.get_by_label('繼續整理作品', exact=True)).to_be_visible()
    if variant == 'incomplete':
        expect(page.get_by_text('今天的安排暫無法確認。', exact=True)).to_be_visible()
    assert writes==[]
