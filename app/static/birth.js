'use strict';
// 孵化只改本機呈現，第一個目標仍由伺服器確認。
window.BirthUI = (() => {
  const mounted = new WeakSet();
  const unsaved = new Map();
  const steps = ['pending', '1', '2', 'revealed', 'done'];
  // 沿用 PR #30 已寫入的鍵與裂痕階段，讓原本在首頁孵蛋的人接著完成。
  const hatchKey = owner => 'lifeworld:home-hatch:' + owner;
  const prompt = '每次輕觸，讓裂痕慢慢展開；第三次，迎接 Lumi。';
  const greeting = '你好，我是 Lumi。從現在起，我們一起慢慢走。';
  const labels = ['輕觸目標蛋，出現細裂痕', '再輕觸一次，裂痕慢慢擴大', '最後輕觸一次，迎接 Lumi'];
  const messages = ['還要輕觸 3 次', '細裂浮現，還要輕觸 2 次', '裂痕加深，還要輕觸 1 次', '蛋殼打開了，Lumi 就要出現。'];

  function statusFor(owner) {
    if (unsaved.has(owner)) return unsaved.get(owner);
    try {return localStorage.getItem(hatchKey(owner));} catch {return null;}
  }

  function save(owner, status) {
    // 另一個分頁可能已走得更遠，晚到的動畫不可把進度退回去。
    if (!owner || steps.indexOf(statusFor(owner)) >= steps.indexOf(status)) return;
    try {
      localStorage.setItem(hatchKey(owner), status);
      unsaved.delete(owner);
    } catch {unsaved.set(owner, status);}
  }

  function clear(owner) {
    unsaved.delete(owner);
    localStorage.removeItem(hatchKey(owner));
  }

  function pending(owner) {
    const step = steps.indexOf(statusFor(owner));
    return step >= 0 && step < steps.indexOf('done');
  }

  function view(character, owner) {
    const stage = Math.min(3, Math.max(0, steps.indexOf(statusFor(owner))));
    const revealed = stage === 3;
    const layers = ['rest', 'fine', 'deep', 'open'].map(layer =>
      `<img class="egg-layer egg-${layer}" data-egg-art src="/static/art/design-v1/egg-${layer}-512.png" alt="">`).join('');
    return `<section class="birth-stage" data-birth data-stage="${stage}" data-revealed="${revealed}" aria-labelledby="birth-title">
      <header class="birth-copy">
        <h1 id="birth-title" tabindex="-1">${revealed ? 'Lumi 誕生了。' : '目標蛋誕生了。'}</h1>
        <p class="birth-prompt" aria-live="polite">${revealed ? greeting : prompt}</p>
      </header>
      <div class="birth-scene">
        <button type="button" class="birth-egg has-art" data-birth-egg aria-label="${labels[stage] || labels[2]}" ${revealed ? 'hidden' : ''}>
          ${layers}<span class="birth-crack birth-crack-one" aria-hidden="true"></span><span class="birth-crack birth-crack-two" aria-hidden="true"></span>
        </button>
        <div data-birth-lumi ${revealed ? '' : 'hidden'}>${character}</div>
        <div class="birth-particles" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>
      </div>
      <div class="birth-actions">
        <div data-birth-progress ${revealed ? 'hidden' : ''}>
          <div class="birth-steps" aria-hidden="true"><span></span><span></span><span></span></div>
          <p data-birth-status role="status">${messages[stage]}</p>
        </div>
        <button type="button" class="primary birth-enter" data-birth-enter ${revealed ? '' : 'hidden'}>走進我的世界 <span aria-hidden="true">→</span></button>
      </div>
    </section>`;
  }

  function mount(owner, onEnter) {
    const root = document.querySelector('[data-birth]');
    if (!root || mounted.has(root)) return;
    mounted.add(root);
    const egg = root.querySelector('[data-birth-egg]');
    const enter = root.querySelector('[data-birth-enter]');
    const status = root.querySelector('[data-birth-status]');
    let stage = Number(root.dataset.stage);
    let locked = false;

    enter.addEventListener('click', () => {
      if (root.dataset.revealed !== 'true') return;
      save(owner, 'done');
      onEnter?.();
    });

    egg.addEventListener('click', () => {
      if (locked || stage === 3) return;
      const focused = document.activeElement === egg;
      locked = egg.disabled = true;
      stage++;
      root.dataset.stage = String(stage);
      status.textContent = messages[stage];
      if (stage < 3) {
        save(owner, String(stage));
        window.WorldAudio?.play?.(stage === 1 ? 'egg-fine' : 'egg-deep');
      } else {
        root.dataset.animateHatch = '';
      }

      const delay = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 250 : 650;
      window.setTimeout(() => {
        if (!root.isConnected) return;
        if (stage < 3) {
          locked = egg.disabled = false;
          egg.setAttribute('aria-label', labels[stage]);
          if (focused && document.activeElement === document.body) egg.focus({preventScroll:true});
          return;
        }
        // 揭曉前重整回到第二道裂痕。看過 Lumi 後重整則保留進世界的按鈕。
        save(owner, 'revealed');
        root.dataset.revealed = 'true';
        egg.hidden = true;
        root.querySelector('[data-birth-lumi]').hidden = false;
        root.querySelector('#birth-title').textContent = 'Lumi 誕生了。';
        root.querySelector('.birth-prompt').textContent = greeting;
        root.querySelector('[data-birth-progress]').hidden = true;
        enter.hidden = false;
        enter.focus({preventScroll:true});
        window.WorldAudio?.play?.('first-hatch');
      }, delay);
    });
  }

  return {view, mount, pending, prepare: owner => save(owner, 'pending'), clear};
})();
