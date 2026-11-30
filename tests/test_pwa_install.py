"""安裝引導不等於真實手機已完成安裝；純分流測試不呼叫網路。"""
import json,subprocess
from pathlib import Path
import os,shutil
import pytest
ROOT=Path(__file__).resolve().parents[1]
NODE=os.environ.get('LIFEWORLD_NODE') or shutil.which('node')

@pytest.mark.parametrize('env,kind,expected', [
    ({'userAgent': 'iPhone Safari'}, 'ios-safari', '底部的「分享」'),
    ({'userAgent': 'iPhone CriOS/130.0 Safari'}, 'ios-other', '右上／右下'),
    ({'userAgent': 'iPhone Instagram'}, 'ios-in-app', '先在 Safari 開啟'),
    ({'userAgent': 'Android Chrome'}, 'android-chrome', '「安裝並建立捷徑」'),
    ({'userAgent': 'Android SamsungBrowser/25.0 Chrome'}, 'android-samsung', '「新增頁面至」'),
    ({'userAgent': 'Android Firefox/130.0'}, 'android-firefox', '「⋮」→「安裝」'),
    ({'userAgent': 'Android EdgA/130.0'}, 'android-other', '「安裝應用程式」'),
    ({'userAgent': 'Android FBAN/FB4A'}, 'android-in-app', '先用 Chrome 開啟'),
    ({'userAgent': 'Macintosh Safari', 'maxTouchPoints': 5}, 'ios-safari', '「加入主畫面」'),
    ({'userAgent': 'Windows Chrome'}, 'desktop-chrome', '將頁面安裝為應用程式'),
    ({'userAgent': 'Windows Chrome Edg/130.0'}, 'desktop-edge', '將此網站安裝成應用程式'),
    ({'userAgent': 'Macintosh Safari'}, 'desktop-safari', '加入 Dock'),
    ({'userAgent': 'Windows Firefox'}, 'desktop-firefox', '書籤'),
    ({'userAgent': 'unknown browser'}, 'desktop-other', '書籤'),
])
def test_installation_route(env, kind, expected):
    code = 'global.window={};' + '\n'.join((ROOT / f'app/static/{name}.js').read_text()
                                        for name in ('device-context', 'pwa-install-model'))
    code += f'''
const device = window.LifeWorldDevice.detect({json.dumps(env)});
const guide = window.LifeWorldInstallGuide;
const kind = guide.route(device);
process.stdout.write(JSON.stringify([kind, guide.steps[kind]]));'''
    result = json.loads(subprocess.check_output([str(NODE), '-e', code], text=True))
    assert result[0] == kind
    assert expected in result[1]


def test_both_onboarding_and_product_have_manifest_and_shared_help(client):
    for url in ['/']:
        r=client.get(url)
        assert r.status_code==200
        assert '/static/device-context.js' in r.text
        assert '/static/pwa-install.js' in r.text
        assert '/static/mobile-manifest-v1.webmanifest' in r.text
        assert 'data-pwa-open' in r.text
    assert not client.cookies
