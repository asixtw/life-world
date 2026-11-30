'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const window = {};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../app/static/device-context.js'), 'utf8'), {window});
const {detect} = window.LifeWorldDevice;
const iphone = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15';
const android = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36';
const mac = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15';

for (const [name, hints, os, browser] of [
  ['iOS Safari', {userAgent: iphone + ' Version/17.6 Mobile/15E148 Safari/604.1'}, 'ios', 'safari'],
  ['iOS Chrome', {userAgent: iphone + ' CriOS/126.0 Mobile/15E148 Safari/604.1'}, 'ios', 'chrome'],
  ['iOS LINE', {userAgent: iphone + ' Mobile/15E148 Safari/604.1 Line/14.0'}, 'ios', 'in-app'],
  ['iOS Instagram', {userAgent: iphone + ' Mobile/15E148 Instagram 334.0.0'}, 'ios', 'in-app'],
  ['iOS WebView', {userAgent: iphone + ' Mobile/15E148'}, 'ios', 'in-app'],
  ['iPad 桌面版 UA', {userAgent: mac + ' Version/17.6 Safari/605.1.15', maxTouchPoints: 5}, 'ios', 'safari'],
  ['Android Chrome', {userAgent: android + ' Chrome/126.0 Mobile Safari/537.36'}, 'android', 'chrome'],
  ['Android 內嵌', {userAgent: android + ' Chrome/126.0 Mobile Safari/537.36 [FBAN/FB4A;]'}, 'android', 'in-app'],
  ['Android WebView', {userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8; wv) Chrome/126.0 Mobile Safari/537.36'}, 'android', 'in-app'],
  ['Android 桌面版 UA 與 UA-CH', {userAgent: 'X11; Linux x86_64', userAgentData: {platform: 'Android', brands: [{brand: 'Google Chrome'}]}}, 'android', 'chrome'],
  ['Android Samsung Internet', {userAgent: android + ' SamsungBrowser/25.0 Chrome/126.0 Mobile Safari/537.36'}, 'android', 'samsung'],
  ['Android Edge', {userAgent: android + ' Chrome/126.0 Mobile Safari/537.36 EdgA/126.0'}, 'android', 'edge'],
  ['Android Firefox', {userAgent: 'Mozilla/5.0 (Android 14; Mobile; rv:126.0) Gecko/126.0 Firefox/126.0'}, 'android', 'firefox'],
  ['桌機 Chrome', {userAgent: mac + ' Chrome/126.0 Safari/537.36'}, 'desktop', 'chrome'],
  ['桌機 Safari', {userAgent: mac + ' Version/17.6 Safari/605.1.15'}, 'desktop', 'safari'],
  ['明確 Safari UA 優先於不一致的 Chromium UA-CH', {userAgent: mac + ' Version/17.6 Safari/605.1.15', userAgentData: {brands: [{brand: 'Chromium'}]}}, 'desktop', 'safari'],
  ['桌機 Edge UA-CH', {userAgent: 'Chrome/126.0 Safari/537.36', userAgentData: {brands: [{brand: 'Chromium'}, {brand: 'Microsoft Edge'}]}}, 'desktop', 'edge'],
  ['桌機 Firefox', {userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0'}, 'desktop', 'firefox'],
  ['未知瀏覽器', {}, 'desktop', 'other'],
]) {
  test(name, () => {
    const device = detect(hints);
    assert.equal(device.os, os);
    assert.equal(device.browser, browser);
    assert.equal(device.standalone, false);
  });
}

test('獨立模式接受 iOS navigator.standalone 與 display-mode', () => {
  assert.equal(detect({standalone: true}).standalone, true);
  assert.equal(detect({}, query => {
    assert.equal(query, '(display-mode: standalone)');
    return {matches: true};
  }).standalone, true);
  assert.equal(detect({standalone: false}, () => ({matches: false})).standalone, false);
});

for (const [name, hints, isPhone] of [
  ['iPhone', {userAgent: iphone}, true],
  ['Android 手機', {userAgent: android + ' Mobile Safari/537.36'}, true],
  ['Android 手機 UA-CH', {userAgentData: {platform: 'Android', mobile: true}}, true],
  ['桌機', {userAgent: mac}, false],
  ['iPad', {userAgent: 'Mozilla/5.0 (iPad) Mobile Safari/604.1'}, false],
  ['iPad 桌面版 UA', {userAgent: mac, maxTouchPoints: 5}, false],
  ['Android 平板', {userAgent: 'Mozilla/5.0 (Linux; Android 14) Chrome/126.0 Safari/537.36'}, false],
]) {
  test(`鍵盤語音提示的手機判定：${name}`, () => {
    assert.equal(detect(hints).isPhone, isPhone);
  });
}
