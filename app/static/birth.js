'use strict';
// 孵化進度只保存在本機，第一個目標仍由伺服器確認。
window.BirthUI = (() => {
  const mounted = new WeakSet();
  const progress = new Map();
  const hatchKey = owner => 'lifeworld:home-hatch:' + owner;
  const prompt = '每次輕觸，讓裂痕慢慢展開；第三次，迎接 Lumi。';
  const greeting = '你好，我是 Lumi。從現在起，我們一起慢慢走。';
  const labels = ['輕觸目標蛋，出現細裂痕', '再輕觸一次，裂痕慢慢擴大', '最後輕觸一次，迎接 Lumi'];
  const messages = ['準備好了，就輕觸目標蛋。', '第一道細裂痕慢慢出現。', '裂痕慢慢擴大。', '蛋殼慢慢打開，Lumi 就要出現。'];
  function homeStatus(owner) {
    if (progress.has(owner)) return progress.get(owner);
    try {return localStorage.getItem(hatchKey(owner));} catch {return null;}
  }
  function save(owner, status) {
    if (!owner) return;
    progress.set(owner, status);
    try {localStorage.setItem(hatchKey(owner), status);} catch {}
  }
  function prepareHome(owner) {
    if (!homeStatus(owner)) save(owner, 'pending');
  }
  function clearHome(owner) {
    progress.delete(owner);
    localStorage.removeItem(hatchKey(owner));
  }
  function stageFor(status) {
    return status === '1' ? 1 : status === '2' ? 2 : 0;
  }
  function scene(stage, character) {
    const layers = ['rest', 'fine', 'deep', 'open'].map(layer =>
      `<img class="egg-layer egg-${layer}" data-egg-art src="/static/art/design-v1/egg-${layer}-512.png" alt="">`).join('');
    return `<div class="birth-scene"><button type="button" class="birth-egg has-art" data-birth-egg aria-label="${labels[stage]}">${layers}<span class="birth-crack birth-crack-one" aria-hidden="true"></span><span class="birth-crack birth-crack-two" aria-hidden="true"></span></button><div data-birth-lumi hidden>${character}</div></div>`;
  }
  function statusLine(stage) {
    return `<p data-birth-status tabindex="-1" role="status" aria-live="polite">${messages[stage]}</p>`;
  }
  function pending(owner) {
    const status = homeStatus(owner);
    return !!status && status !== 'done';
  }
  function homeView(owner, character, message, hatchCharacter = character) {
    if (pending(owner)) {
      const stage = stageFor(homeStatus(owner));
      return `<div data-birth data-home-birth data-stage="${stage}"><div class="hero-copy"><h2>目標蛋誕生了。</h2><p class="birth-prompt">${prompt}</p>${statusLine(stage)}</div>${scene(stage, hatchCharacter)}</div>`;
    }
    return `<div class="hero-copy"><h2>Lumi</h2><p>${message || '照自己的步調，慢慢前進。'}</p></div>${character}`;
  }
  function view(character, owner) {
    const enter = `<a href="#world" class="primary" data-birth-enter`;
    if (homeStatus(owner) === 'done') {
      return `<div class="narrow"><section class="hero"><div class="hero-copy"><h1>Lumi</h1><p>${greeting}</p>${enter}>進入我的世界 →</a></div><div class="birth-scene">${character}</div></section></div>`;
    }
    const stage = stageFor(homeStatus(owner));
    return `<div class="narrow" data-birth data-stage="${stage}"><section class="hero"><div class="hero-copy"><h1>目標蛋誕生了。</h1><p class="birth-prompt">${prompt}</p>${statusLine(stage)}${enter} hidden>進入我的世界 →</a></div>${scene(stage, character)}</section></div>`;
  }
  function mount(owner, onRevealed) {
    const root = document.querySelector('[data-birth]');
    if (!root || mounted.has(root)) return;
    mounted.add(root);
    const egg = root.querySelector('[data-birth-egg]');
    const status = root.querySelector('[data-birth-status]');
    let stage = Number(root.dataset.stage);
    let locked = false;
    egg.addEventListener('click', () => {
      if (locked || stage === 3) return;
      const focused = document.activeElement === egg;
      locked = egg.disabled = true;
      stage++;
      root.dataset.stage = String(stage);
      status.textContent = messages[stage];
      if (stage < 3) save(owner, String(stage));
      const delay = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 250 : 650;
      window.setTimeout(() => {
        if (!root.isConnected) return;
        if (stage < 3) {
          locked = egg.disabled = false;
          egg.setAttribute('aria-label', labels[stage]);
          if (focused && document.activeElement === document.body) egg.focus({preventScroll:true});
          return;
        }
        // 第三下動畫未完成前保留第二道裂痕，重整仍能親手迎接 Lumi。
        save(owner, 'done');
        egg.hidden = true;
        root.querySelector('[data-birth-lumi]').hidden = false;
        status.textContent = greeting;
        const enter = root.querySelector('[data-birth-enter]');
        if (enter) {
          enter.hidden = false;
          enter.focus();
        } else {
          root.querySelector('.hero-copy h2').textContent = 'Lumi';
          root.querySelector('.birth-prompt').hidden = true;
          status.focus({preventScroll:true});
        }
        onRevealed?.();
        window.WorldAudio?.play?.('first-hatch');
      }, delay);
      if (stage < 3) window.WorldAudio?.play?.(stage === 1 ? 'egg-fine' : 'egg-deep');
    });
  }
  return {view, mount, homeView, pending, prepareHome, clearHome};
})();
