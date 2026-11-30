/* 共用安裝導覽。原生提示只由使用者點擊觸發，成功狀態以瀏覽器回報為準。 */
(() => {
  'use strict';
  const key = 'lifeworld:install-hint:v1';
  const device = window.LifeWorldDevice.current;
  const guide = window.LifeWorldInstallGuide;
  const installed = () => installedHere || device().standalone;
  let pending = null, trigger = null, dialog = null, kind, installedHere = false, prompting = false;
  let dismissed = false;

  function refresh() {
    try { dismissed ||= localStorage.getItem(key) === 'later'; } catch {}
    const current = device();
    const quietDesktop = current.os === 'desktop' && !['chrome', 'edge'].includes(current.browser);
    document.querySelectorAll('[data-pwa-nudge]').forEach(el => {
      el.hidden = installed() || dismissed || (quietDesktop && !pending);
    });
    const native = dialog?.querySelector('[data-pwa-native]');
    if (!native) return;
    if (installed() || kind !== guide.route(current) || (!pending && !prompting)) {
      native.replaceChildren();
      native.hidden = true;
      return;
    }
    if (!native.firstElementChild) {
      native.innerHTML = '<button type="button" class="primary pwa-primary" data-pwa-prompt>安裝 App</button>';
    }
    native.hidden = false;
    native.firstElementChild.disabled = prompting;
  }
  function message(text) {
    dialog?.querySelector('[data-pwa-status]').replaceChildren(text);
  }
  function render(nextKind) {
    kind = nextKind;
    const isInstalled = kind === 'installed';
    dialog.innerHTML = `
      <div class="pwa-head">
        <img src="/static/art/mobile-web-v1/icon-192.png" width="56" height="56" alt="Life World 圖示">
        <div><h2 id="pwa-title" tabindex="-1">${isInstalled ? (installedHere ? '已安裝 Life World' : '已從主畫面開啟') : '安裝 Life World'}</h2></div>
        <button type="button" class="text-button" data-pwa-close aria-label="關閉安裝說明">✕</button>
      </div>
      <div class="pwa-body">
        ${isInstalled ? '<p>可以直接從已安裝的 Life World 繼續使用。</p>' : `
          <div data-pwa-native hidden></div>
          <p data-pwa-steps>${guide.steps[kind]}</p>
          <details>
            <summary>其他裝置／瀏覽器的做法</summary>
            <div class="pwa-choices">
              <button type="button" class="secondary" data-pwa-kind="ios-safari">iPhone／iPad Safari</button>
              <button type="button" class="secondary" data-pwa-kind="android-chrome">Android Chrome</button>
              <button type="button" class="secondary" data-pwa-kind="${device().os === 'android' ? 'android-in-app' : 'ios-in-app'}">LINE／IG／FB 內開啟</button>
              <button type="button" class="secondary" data-pwa-kind="desktop-chrome">桌機 Chrome</button>
            </div>
          </details>
          <label for="pwa-url">網站網址</label>
          <input id="pwa-url" readonly>
          <button type="button" class="text-button" data-pwa-copy>複製網址</button>
          <p class="pwa-warning">仍是訪客？切換瀏覽器前，請先確認帳號選單是否可保存世界。尚未開放保存時，先留在原瀏覽器；新瀏覽器或主畫面 App 可能需要重新登入，訪客資料不會自動轉移。</p>
          <p class="pwa-note">使用與保存仍需要網路；安裝不代表離線可用。</p>`}
        <p data-pwa-status role="status"></p>
      </div>
      <div class="pwa-footer">
        ${isInstalled ? '' : '<button type="button" class="secondary" data-pwa-later>稍後再說</button>'}
        <button type="button" class="primary pwa-primary" data-pwa-close>知道了</button>
      </div>`;
    if (!isInstalled) dialog.querySelector('#pwa-url').value = location.origin + '/';
    refresh();
  }
  function open(button) {
    // 不在四步輸入途中自動彈窗，也不蓋住既有帳號／人工核對視窗。
    if (document.querySelector('dialog[open]')) return;
    trigger = button;
    if (!dialog) {
      dialog = document.createElement('dialog');
      dialog.id = 'pwa-install-dialog';
      dialog.setAttribute('aria-labelledby', 'pwa-title');
      document.body.append(dialog);
      dialog.addEventListener('close', () => {
        if (trigger?.isConnected && !trigger.closest('[hidden]')) trigger.focus();
      });
    }
    render(installed() ? 'installed' : guide.route(device()));
    dialog.showModal();
    dialog.querySelector('h2').focus();
  }
  async function promptInstall() {
    const prompt = pending;
    if (!prompt || prompting || installed()) return;
    // 瀏覽器事件只能用一次。始終保留當前裝置的手動步驟，供拒絕或失敗時接續。
    const promptButton = dialog.querySelector('[data-pwa-prompt]');
    const hadFocus = document.activeElement === promptButton;
    pending = null;
    prompting = true;
    refresh();
    try {
      const result = await prompt.prompt();
      if (installed()) return;
      const choice = result?.outcome ? result : await prompt.userChoice;
      if (installed()) return;
      if (choice?.outcome === 'accepted') message('已接受安裝請求，請依瀏覽器完成。尚未收到安裝完成回報。');
      else if (choice?.outcome === 'dismissed') message('你已取消安裝，仍可正常使用網站。');
      else message('目前無法開啟安裝視窗，可以依本頁步驟安裝。');
    } catch {
      if (!installed()) message('目前無法開啟安裝視窗，可以依本頁步驟安裝。');
    } finally {
      prompting = false;
      refresh();
      if (hadFocus && dialog.open && !promptButton.isConnected && document.activeElement === document.body) {
        dialog.querySelector('h2').focus();
      }
    }
  }
  window.addEventListener('beforeinstallprompt', event => {
    if (installed() || typeof event.prompt !== 'function') return;
    event.preventDefault();
    pending = event;
    refresh();
  });
  window.addEventListener('appinstalled', () => {
    installedHere = true;
    pending = null;
    if (dialog?.open) {
      render('installed');
      dialog.querySelector('h2').focus();
      message('瀏覽器已回報完成安裝，可以從主畫面開啟。');
    }
    refresh();
  });
  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-pwa-open],[data-pwa-close],[data-pwa-kind],[data-pwa-prompt],[data-pwa-copy],[data-pwa-later]');
    if (!button) return;
    if (button.hasAttribute('data-pwa-open')) open(button);
    else if (button.hasAttribute('data-pwa-later')) {
      dismissed = true;
      try { localStorage.setItem(key, 'later'); } catch {}
      refresh();
      dialog?.close();
    } else if (button.hasAttribute('data-pwa-close')) dialog?.close();
    else if (button.dataset.pwaKind) {
      render(button.dataset.pwaKind);
      dialog.querySelector('h2').focus();
    } else if (button.hasAttribute('data-pwa-copy')) {
      const input = dialog.querySelector('#pwa-url');
      try {
        await navigator.clipboard.writeText(input.value);
        message('已複製網址，請貼到你要使用的瀏覽器。');
      } catch {
        if (!input.isConnected) return;
        input.select();
        message('請使用系統的複製功能複製已選取的網址。');
      }
    } else if (button.hasAttribute('data-pwa-prompt')) await promptInstall();
  });
  window.matchMedia?.('(display-mode: standalone)')?.addEventListener?.('change', refresh);
  document.addEventListener('lifeworld:intro-finished', refresh);
  document.addEventListener('lifeworld:guide-rendered', refresh);
  refresh();
})();
