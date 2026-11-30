/* 使用瀏覽器公開訊號分流說明，純函式可在不啟動瀏覽器時測試。 */
window.LifeWorldDevice = (() => {
  'use strict';

  function detect(navigatorLike = {}, matchMedia) {
    const {userAgent = '', userAgentData, maxTouchPoints = 0, standalone} = navigatorLike;
    const platform = userAgentData?.platform || '';
    const brands = userAgentData?.brands?.map(({brand}) => brand).join(' ') || '';
    // iPadOS 的桌面模式會回傳 Mac UA；Android 的桌面模式可能只在 UA-CH 保留平台。
    const ios = /iPhone|iPad|iPod/i.test(userAgent) || /^iOS$/i.test(platform) ||
      (/Macintosh/i.test(userAgent) && maxTouchPoints > 1);
    const os = ios ? 'ios' : /Android/i.test(userAgent) || /^Android$/i.test(platform) ? 'android' : 'desktop';
    // iPad 也可能有 Mobile UA，鍵盤提示須另外辨認手機。
    const isPhone = os === 'ios' ? /iPhone|iPod/i.test(userAgent) :
      os === 'android' && (userAgentData?.mobile === true || /\bMobile\b/i.test(userAgent));
    const isStandalone = standalone === true || matchMedia?.('(display-mode: standalone)')?.matches === true;

    const chromium = /\b(?:Chrome|HeadlessChrome|CriOS|Chromium)\b/i.test(userAgent);
    let browser = 'other';
    if (/Instagram|FBAN|FBAV|FBIOS|FB_IAB|MessengerForiOS|\bLine\/|MicroMessenger|\bGSA\//i.test(userAgent) ||
        (os === 'android' && /;\s*wv\b|Version\/4\.0.*Chrome\//i.test(userAgent))) browser = 'in-app';
    else if (/\b(?:Edge|Edg|EdgA|EdgiOS)\//i.test(userAgent)) browser = 'edge';
    else if (/SamsungBrowser/i.test(userAgent)) browser = 'samsung';
    else if (/\b(?:Firefox|FxiOS)\b/i.test(userAgent)) browser = 'firefox';
    else if (/\b(?:OPiOS|OPR|YaBrowser|Vivaldi)\//i.test(userAgent)) browser = 'other';
    else if (!chromium && /\bSafari\b/i.test(userAgent)) browser = 'safari';
    else if (ios && !chromium && /AppleWebKit/i.test(userAgent)) browser = 'in-app';
    else if (/Microsoft Edge/i.test(brands)) browser = 'edge';
    else if (/Samsung Internet/i.test(brands)) browser = 'samsung';
    else if (chromium || /Google Chrome|Chromium/i.test(brands)) browser = 'chrome';

    return {os, browser, standalone: isStandalone, isPhone};
  }
  function current() {
    return detect(window.navigator, window.matchMedia?.bind(window));
  }
  return Object.freeze({detect, current});
})();
