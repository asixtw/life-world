'use strict';
// 孵化是呈現互動，不呼叫 API、不改帳號、目標、進度或積分。
window.BirthUI = (() => {
  const mounted=new WeakSet(); // 同一 DOM 只綁一次；重複渲染協調不應重播孵化或重複移焦。
  const labels=['輕觸目標蛋，出現細裂痕','再輕觸一次，裂痕慢慢擴大','最後輕觸一次，迎接 Lumi'];
  const homePrompt = '點一下，叫醒 Lumi';
  const homeIntro = '我是 Lumi。先完成今天第一件事吧。';
  const homeHatches = new Map();
  const hatchKey = owner => 'lifeworld:home-hatch:'+owner;
  function homeStatus(owner) {
    if (homeHatches.has(owner)) return homeHatches.get(owner);
    try {return localStorage.getItem(hatchKey(owner));} catch {return null;}
  }
  function setHomeStatus(owner,status) {
    homeHatches.set(owner,status);
    try {localStorage.setItem(hatchKey(owner),status);} catch {}
  }
  function prepareHome(owner) {
    if (!homeStatus(owner)) setHomeStatus(owner,'pending');
  }
  function clearHome(owner) {
    homeHatches.delete(owner);
    localStorage.removeItem(hatchKey(owner));
  }
  function eggMarkup(label) {
    return `<button type="button" class="birth-egg has-art" data-birth-egg aria-label="${label}"><img class="egg-layer egg-rest" data-egg-art src="/static/art/egg-rest.png" alt=""><img class="egg-layer egg-fine" data-egg-art src="/static/art/egg-fine.png" alt=""><img class="egg-layer egg-deep" data-egg-art src="/static/art/egg-deep.png" alt=""><img class="egg-layer egg-open" data-egg-art src="/static/art/egg-open.png" alt=""><span class="birth-crack birth-crack-one" aria-hidden="true"></span><span class="birth-crack birth-crack-two" aria-hidden="true"></span></button>`;
  }
  function homeView(owner,character,hasRecord,message) {
    const status = homeStatus(owner);
    if (status === 'pending') {
      return `<div data-birth data-home-birth data-stage="0"><div class="hero-copy"><h2>Lumi</h2><p data-birth-status tabindex="-1" role="status">${homePrompt}</p>${message?`<p>${message}</p>`:''}</div>
        <div class="birth-scene">${eggMarkup(homePrompt)}<div data-birth-lumi hidden>${character}</div></div></div>`;
    }
    return `<div class="hero-copy"><h2>Lumi</h2><p>${status==='done'&&!hasRecord?homeIntro:message||'照自己的步調，慢慢前進。'}</p>${status==='done'&&!hasRecord&&message?`<p>${message}</p>`:''}</div>${character}`;
  }
  function view(character) {
    return `<div class="narrow" data-birth data-stage="0"><section class="hero"><div class="hero-copy"><div class="eyebrow">A NEW BEGINNING</div><h1>目標蛋誕生了。</h1><p>每次輕觸，讓裂痕慢慢展開；第三次，迎接 Lumi。</p><p data-birth-status role="status" aria-live="polite">準備好了，就輕觸目標蛋。</p><a href="#world" class="primary" data-birth-enter hidden>進入我的世界 →</a></div><div class="birth-scene">${eggMarkup(labels[0])}<div data-birth-lumi hidden>${character}</div></div></section></div>`;
  }
  function mount(owner) {
    const root=document.querySelector('[data-birth]');if(!root||mounted.has(root))return;
    mounted.add(root);
    const egg=root.querySelector('[data-birth-egg]'), status=root.querySelector('[data-birth-status]');
    const home = root.dataset.homeBirth !== undefined;
    let stage=0, locked=false;
    egg.addEventListener('click',()=>{
      // 鎖定到動畫完成；原生 button 同時支援 Enter、Space 與觸控。
      if(locked||stage===3)return;
      locked=true;egg.disabled=true;stage=home?3:stage+1;
      // 保留 owner 的本機孵化確認，重整或切頁不再播放。
      if (home) setHomeStatus(owner,'done');
      root.dataset.stage=String(stage);
      status.textContent=['','第一道細裂痕慢慢出現。','裂痕慢慢擴大。','蛋殼慢慢打開，Lumi 就要出現。'][stage];
      const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const reveal = ()=>{
        if(!root.isConnected)return;
        if(stage===3){
          root.querySelector('[data-birth-lumi]').hidden=false;
          window.WorldAudio?.play('first-hatch');
          if (home) {
            egg.hidden=true;
            status.textContent=homeIntro;
            status.focus({preventScroll:true});
            return;
          }
          if (owner && homeStatus(owner)==='pending') setHomeStatus(owner,'done');
          const enter=root.querySelector('[data-birth-enter]');enter.hidden=false;
          status.textContent='你好，我是 Lumi。從現在起，我們一起慢慢走。';enter.focus();
        } else {locked=false;egg.disabled=false;egg.setAttribute('aria-label',labels[stage]);status.textContent+=' 準備好後，再輕觸一次。';}
      };
      if (home && reduced) reveal();
      else window.setTimeout(reveal,reduced?400:1400);
    });
  }
  return {view,mount,homeView,prepareHome,clearHome};
})();
