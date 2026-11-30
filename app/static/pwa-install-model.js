/* 安裝選項依目前瀏覽器提供。手動指引也是原生視窗無法開啟時的備用路徑。 */
window.LifeWorldInstallGuide = (() => {
  'use strict';

  const steps = Object.freeze({
    'ios-safari': '在 Safari 點底部的「分享」（方框向上箭頭）→「加入主畫面」→「新增」。若工具列在上方，從上方的分享或「⋯」選單進入。',
    'ios-other': '點網址列旁或右上／右下的「分享」→「加入主畫面」。若沒有這個選項，請在 Safari 開啟，再點「分享」→「加入主畫面」。',
    'ios-in-app': '在 LINE、IG、FB 等 App 內，點「⋯」或「分享」，先在 Safari 開啟，再點「分享」→「加入主畫面」。找不到開啟選項時，可以複製網址到 Safari。',
    'android-chrome': '在 Android Chrome 點網址列旁的「⋮」→「安裝並建立捷徑」或「加到主畫面」，再點「安裝」。',
    'android-firefox': '在 Android Firefox 點「⋮」→「安裝」，再依畫面加入主畫面。',
    'android-samsung': '在 Samsung Internet 點「≡」→「新增頁面至」→「主畫面」。若選單顯示「安裝應用程式」，也可以點它。',
    'android-other': '在 Android 瀏覽器點選單「⋮」或「≡」，找「加入主畫面」或「安裝應用程式」。',
    'android-in-app': '在 LINE、IG、FB 等 App 內，點「⋯」先用 Chrome 開啟，再點 Chrome 的「⋮」→「安裝並建立捷徑」或「加到主畫面」。找不到開啟選項時，可以複製網址到 Chrome。',
    'desktop-chrome': '點 Chrome 網址列的安裝圖示，或點右上「⋮」→「投放、儲存及分享」→「將頁面安裝為應用程式」。',
    'desktop-edge': '點 Edge 網址列的安裝圖示，或點右上「⋯」→「更多工具」→「應用程式」→「將此網站安裝成應用程式」。',
    'desktop-safari': 'macOS Sonoma 14 以上可點 Safari 的「檔案」或「分享」→「加入 Dock」。也可以加入書籤。',
    'desktop-firefox': '如果 Firefox 網址列有「新增至工作列」圖示，可用它安裝。也可以把 Life World 加入書籤。',
    'desktop-other': '你可以將 Life World 加入書籤，或在有安裝選項的瀏覽器中開啟。'
  });

  function route({os, browser}) {
    if (browser === 'in-app' && os !== 'desktop') return os + '-in-app';
    if (os === 'ios') return browser === 'safari' ? 'ios-safari' : 'ios-other';
    if (os === 'android') {
      return ['chrome', 'firefox', 'samsung'].includes(browser) ? 'android-' + browser : 'android-other';
    }
    return ['chrome', 'edge', 'safari', 'firefox'].includes(browser) ? 'desktop-' + browser : 'desktop-other';
  }

  return Object.freeze({route, steps});
})();
