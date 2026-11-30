"""人物候選需人工選人、補充來源及核對後才會保存。"""
from playwright.sync_api import expect
from test_journey import BASE, page, supplement_source
from test_media_flow import prepare, save_for_review


def test_person_hint_needs_matching_person_and_explicit_confirmation(page):
    prepare(page)
    me = page.request.get(BASE + '/api/auth/me').json()
    headers = {'X-CSRF-Token': me['csrf_token']}
    people = []
    for name in ('合成小林', '合成小陳'):
        response = page.request.post(BASE + '/api/people', headers=headers, data={'name': name})
        assert response.ok, response.text()
        people.append(response.json())
    person, other = people

    def facts(target):
        return page.request.get(BASE + '/api/people/' + target['id'] + '/overview').json()['facts']['food']

    raw = '合成小林說他不吃辣。'
    page.reload()
    page.locator('#raw-text').fill(raw)
    save_for_review(page)
    expect(page.locator('#review-form')).to_be_visible()
    draft = page.request.get(BASE + '/api/state').json()['drafts'][0]
    # 替身回應綁定這份草稿版本，保留正式 UI 的授權及來源防線。
    page.route('**/api/drafts/*/suggest', lambda route: route.fulfill(json={
        'provider': 'gemini', 'model': 'fixture-explicit', 'summary': '合成小林表示不吃辣。',
        'tasks': [], 'people': [{'person_name': person['name'], 'dimension': 'food',
                               'value': '不吃辣', 'evidence_type': 'stated_by_person', 'source_quote': raw}],
        'applied': False, 'source_revision': draft['revision'], 'source_sha256': draft['raw_sha256'],
    }))
    page.locator('[data-review-ai-controls] > summary').click()
    page.locator('[name=draft_ai_mode][value=ai]').check()
    page.get_by_role('button', name='同意並整理', exact=True).click()
    hints = page.locator('#ai-people-panel')
    expect(hints).to_contain_text('合成小林：不吃辣')
    expect(hints).to_contain_text('請返回第三步逐人補充並核對')
    expect(page.locator('[data-experience-preview]')).to_have_count(0)
    assert not facts(person) and not facts(other)
    page.get_by_role('button', name='套用到摘要', exact=True).click()

    page.get_by_role('button', name='返回修改原始草稿', exact=True).click()
    page.locator('[data-experience-next]').click()
    page.locator('[data-experience-next]').click()
    for target in people:
        page.locator('[data-workflow-open]').click()
        page.locator('[data-workflow-pick="' + target['id'] + '"]').click()
        page.locator('[data-workflow-person][data-person-id="' + target['id'] + '"] [data-workflow-role]').select_option('participant')
    card = page.locator('[data-supplement-person="existing:' + person['id'] + '"]')
    card.locator(':scope > summary').click()
    card.locator('[data-supplement-input=dimension]').select_option('food')
    card.locator('[data-supplement-input=value]').fill('不吃辣')
    supplement_source(card)
    card.locator('[data-supplement-input=source_kind]').select_option('raw')
    card.locator('[data-supplement-input=evidence_type]').select_option('stated_by_person')
    card.get_by_text('原文片段與補充說明', exact=True).click()
    card.locator('[data-supplement-input=quote]').fill(raw)
    card.get_by_role('button', name='加入資訊', exact=True).click()
    page.locator('[data-experience-review]').click()
    expect(page.locator('#summary')).to_have_value('合成小林表示不吃辣。')

    preview = page.locator('#experience-person-preview')
    page.locator('[data-experience-preview="existing:' + other['id'] + '"]').click()
    expect(preview.locator('[data-candidate-select]')).to_have_count(0)
    page.get_by_role('button', name='完成檢視', exact=True).click()
    page.locator('[data-experience-preview="existing:' + person['id'] + '"]').click()
    expect(preview.locator('[data-candidate-select]')).not_to_be_checked()
    preview.locator('[data-candidate-select]').check()
    expect(preview.locator('[data-candidate-result]')).to_have_text('確認後會保存')
    page.get_by_role('button', name='完成檢視', exact=True).click()
    assert not facts(person) and not facts(other)
    page.locator('#story-reviewed').check()
    page.get_by_role('button', name='我已核對，確認保存', exact=True).click()
    page.locator('#celebration').get_by_role('button', name='繼續', exact=True).click()
    expect(page.locator('#review-form')).to_have_count(0)
    saved = facts(person)
    assert saved[0]['value'] == '不吃辣' and saved[0]['sources']
    assert not facts(other)
