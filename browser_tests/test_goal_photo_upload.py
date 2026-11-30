"""以手機尺寸操作真實佐證上傳，合成帶 EXIF 方向的相片。"""
from io import BytesIO
import os
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import expect

from test_journey import BASE, page
from test_today import start_first_goal


def test_phone_photo_is_compressed_uploaded_and_retryable(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    start_first_goal(page)
    expect(page.locator('.today-habits')).to_be_visible()
    goal = page.request.get(BASE + '/api/state').json()['goals'][0]
    page.locator('#nav').get_by_role('link', name='目標', exact=True).click()
    page.locator(f'a[href="#goal/{goal["id"]}"]').click()
    page.get_by_role('button', name='確認完成成果').click()
    upload = page.locator('#upload-form')
    button = upload.locator('button')
    status = upload.get_by_role('status')
    error = upload.get_by_role('alert')
    completion = page.locator('#goal-completion')
    reflection = completion.get_by_label('完成感想（選填）')
    reflection.fill('這段感想要保留。')

    # 以 EXIF 6 模擬直拍相片，左上紅色記號轉正後應出現在右上。
    raw = BytesIO()
    image = Image.effect_noise((3200, 2400), 75).convert('RGB')
    ImageDraw.Draw(image).rectangle((0, 0, 400, 400), fill='#e64b29')
    exif = image.getexif()
    exif[274] = 6
    image.save(raw, 'JPEG', quality=90, exif=exif)
    original = raw.getvalue()
    assert 4_000_000 <= len(original) <= 6_000_000
    file_input = upload.locator('input[type=file]')
    file_input.set_input_files({'name': 'broken.jpeg', 'mimeType': 'image/jpeg', 'buffer': b'invalid'})
    button.click()
    expect(error).to_contain_text('無法開啟這張照片')
    expect(button).to_be_enabled()
    file_input.set_input_files({'name': 'IMG_0672.jpeg', 'mimeType': 'image/jpeg', 'buffer': original})

    path = f'**/api/goals/{goal["id"]}/evidence'
    requests = []
    page.on('request', lambda request: requests.append(request) if request.url.endswith('/evidence') else None)

    def proxy_reject(route):
        expect(status).to_have_text('正在上傳佐證…')
        expect(button).to_be_disabled()
        expect(button).to_have_attribute('aria-busy', 'true')
        # 即使程式重送 submit 事件，仍只送一次，並以 HTML 模擬 proxy 回應。
        upload.dispatch_event('submit')
        route.fulfill(status=413, content_type='text/html', body='<h1>Request Entity Too Large</h1>')

    page.route(path, proxy_reject, times=1)
    button.click()
    expect(error).to_have_text('這張照片還是太大，請換一張或再試一次。')
    expect(button).to_be_enabled()
    assert len(requests) == 1
    assert file_input.evaluate('input => input.files[0].size') == len(original)

    with page.expect_response(lambda response: response.url.endswith('/evidence') and response.request.method == 'POST') as result:
        button.click()
    assert result.value.status == 201, result.value.text()
    evidence = result.value.json()
    assert evidence['mime'] == 'image/jpeg'
    assert 200 * 1024 <= evidence['size'] <= 500 * 1024
    assert len(requests) == 2
    served = page.request.get(BASE + '/api/evidence/' + evidence['id'])
    assert served.ok and len(served.body()) == evidence['size']
    with Image.open(BytesIO(served.body())) as photo:
        # 高雜訊照片可能需要再縮一階以符合檔案大小，同時維持旋轉後比例。
        assert photo.height <= 1600 and photo.width * 4 == photo.height * 3
        assert photo.getexif().get(274, 1) == 1
        r, g, b = photo.getpixel((photo.width * 11 // 12, photo.height // 16))
        assert r > 200 and g < 110 and b < 100
    expect(status).to_have_text('佐證已上傳，可點選照片查看。')
    expect(error).to_be_empty()
    expect(reflection).to_have_value('這段感想要保留。')
    expect(completion.get_by_role('button', name='確認完成並收藏成果')).to_be_enabled()
    completion.get_by_role('img', name='IMG_0672.jpg').evaluate('img => img.decode()')
    if screenshots := os.environ.get('LIFEWORLD_P0_SCREENSHOTS'):
        completion.evaluate('el => el.scrollIntoView({block:"start"})')
        page.screenshot(path=str(Path(screenshots) / 'goal-evidence-uploaded.png'), animations='disabled')

    page.reload()
    expect(completion.get_by_role('img', name='IMG_0672.jpg')).to_be_visible()
