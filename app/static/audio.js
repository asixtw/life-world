/* 先前 design-v1 合成迴圈偏吵、偏電子；改為柔和 kalimba／鐘聲風格的 48 kHz AAC，
 * 音效峰值約 -17 dBFS，背景為輕柔 pad（-22 dBFS）。頂欄一鍵開關預設關閉。
 * 只保存偏好；未核准素材不載入或播放。 */
window.WorldAudio = (() => {
  const key='lifeworld-audio-preferences-v1';
  let preferences={sound:false,music:false}, approved=Object.create(null), background=null, scene='login', unlocked=false, suspended=false;
  const musicVolume = .14, fadeIn = .8, seam = .22, fadeOut = 280;
  let retiring = null;
  const sounds=new Set(); // 僅追蹤本頁音軌；不存任何帳號或交易內容。
  try { const saved=JSON.parse(localStorage.getItem(key)||'null'); if(saved) preferences={sound:saved.sound===true,music:saved.music===true}; } catch (_) { /* 儲存失敗時仍可操作本頁開關。 */ }

  // 停用、離頁和晚到的 play Promise 共用清理，確保聲音不會在取消後復活。
  function release(voice) {
    if(!voice)return;
    voice.stopped=true;
    if (voice.frame != null) window.cancelAnimationFrame(voice.frame);
    if (retiring === voice) retiring = null;
    sounds.delete(voice);
    if(background===voice)background=null;
    try { voice.audio.pause(); } catch (_) { /* 單一音軌失敗不可阻擋其他清理。 */ }
    for(const name of ['ended','error']) {
      try { voice.audio.removeEventListener?.(name,voice.cleanup); } catch (_) { /* 已失效的媒體仍繼續釋放。 */ }
    }
    try { voice.audio.removeAttribute?.('src');voice.audio.load?.(); } catch (_) { /* 無聲退路。 */ }
  }
  function stop(kind) {
    if (!kind || kind === 'music') {
      release(background);
      release(retiring);
    }
    if(!kind||kind==='sound')for(const voice of [...sounds])release(voice);
  }
  // 依播放位置淡化原生循環首尾，避免每次循環累積計時誤差。
  function shapeMusic(voice) {
    const {audio} = voice;
    function frame() {
      if (voice.stopped) return;
      const start = Math.max(0, audio.currentTime) / fadeIn;
      const end = Number.isFinite(audio.duration) ? (audio.duration - audio.currentTime) / seam : 1;
      audio.volume = musicVolume * Math.max(0, Math.min(1, start, end));
      voice.frame = window.requestAnimationFrame(frame);
    }
    frame();
  }
  function fadeBackground() {
    const voice = background;
    release(retiring);
    if (!voice?.started) {
      release(voice);
      return;
    }
    background = null;
    retiring = voice;
    window.cancelAnimationFrame(voice.frame);
    const volume = voice.audio.volume;
    let start;
    function frame(now) {
      if (voice.stopped) return;
      start ??= now;
      const fraction = (now - start) / fadeOut;
      if (fraction >= 1) release(voice);
      else {
        voice.audio.volume = volume * (1 - fraction);
        voice.frame = window.requestAnimationFrame(frame);
      }
    }
    voice.frame = window.requestAnimationFrame(frame);
  }
  function canPlay(asset) {
    return asset?.approved===true&&preferences[asset.kind]&&!suspended&&!document.hidden;
  }
  function resumeMusic() {
    if(unlocked&&preferences.music&&!suspended&&!document.hidden)void play(scene);
  }
  // 兩種偏好獨立；關閉時即使 play 尚未完成也停止該類全部音軌。
  function syncToggle() {
    const button=document.querySelector('#sound-toggle');
    if(!button)return;
    const on=preferences.sound===true;
    button.textContent=on?'🔊':'🔇';
    button.setAttribute('aria-pressed',on?'true':'false');
    button.setAttribute('aria-label',on?'關閉音效':'開啟音效');
    button.title=on?'音效開啟（再點即可關閉）':'音效關閉（點一下開啟）';
  }
  function set(kind,value) {
    if(!['sound','music'].includes(kind))return;
    preferences[kind]=value===true;
    if (!preferences[kind] && kind === 'music') fadeBackground();
    else if (!preferences[kind]) stop(kind);
    else if(kind==='music')resumeMusic();
    try { localStorage.setItem(key,JSON.stringify(preferences)); } catch (_) { /* 偏好儲存不可阻塞產品交易。 */ }
    const host=document.querySelector('#audio-preferences');
    if(host)for(const input of host.querySelectorAll('[data-audio]'))input.checked=preferences[input.dataset.audio];
    syncToggle();
  }
  function toggleMaster() {
    // 一鍵只開音效；背景音樂維持細節選單控制，避免突然響起循環配樂。
    if(preferences.sound){set('sound',false);set('music',false);}
    else {set('sound',true);void play('ui-tap');}
  }
  async function play(event) {
    const asset=approved[event];
    if (!canPlay(asset) || (asset.kind === 'music' && !unlocked)) return false;
    if(asset.kind==='music'&&background?.asset===asset)return background.pending;
    let voice;
    try {
      if (asset.kind === 'music' && background) fadeBackground();
      // 快速連點不建立無上限重疊音效；保留最多八條，先釋放最舊者。
      else if(asset.kind==='sound' && sounds.size>=8)release(sounds.values().next().value);
      const audio=new Audio(asset.url);
      voice={audio,asset,stopped:false,cleanup:null,pending:null};
      voice.cleanup=()=>release(voice);
      audio.volume = asset.kind === 'music' ? 0 : event === 'ui-tap' ? .24 : .34;
      audio.loop=asset.kind==='music';
      for(const name of ['ended','error'])audio.addEventListener?.(name,voice.cleanup);
      if(asset.kind==='music')background=voice;else sounds.add(voice);
      voice.pending=Promise.resolve(audio.play()).then(()=>{
        // 只接受仍有效的同一素材與偏好，過期成功不能蓋過較新的路由。
        if(voice.stopped||approved[event]!==asset||!canPlay(asset)) {release(voice);return false;}
        if (asset.kind === 'music') {
          voice.started = true;
          shapeMusic(voice);
        }
        return true;
      },()=>{release(voice);return false;});
      return await voice.pending;
    } catch (_) {release(voice);return false;} // 拒絕／素材失敗只跳過聲音，不影響保存。
  }
  // 撤銷清單即停止舊音軌；只允許明確核准、同源、固定目錄的素材。
  function configure(manifest) {
    stop();approved=Object.create(null);
    const assets=manifest?.assets;
    for(const [event,asset] of Object.entries(assets&&typeof assets==='object'?assets:{})) {
      if(asset&&asset.approved===true&&['sound','music'].includes(asset.kind)&&typeof asset.url==='string'&&/^\/static\/audio\/[a-z0-9._-]+\.(wav|mp3|ogg|m4a)$/.test(asset.url))approved[event]={...asset};
    }
    resumeMusic(); // 清單晚於第一次手勢抵達時，仍沿用當前場景與使用者偏好。
  }
  function route(path) {
    const next=['welcome','profile','intro','tutorial'].includes(path)?'login':(path==='goal-new'||path.startsWith('start/'))?'goals':'world';
    if (next !== scene && background) fadeBackground();
    scene=next;resumeMusic();
  }
  function unlock() {unlocked=true;resumeMusic();}
  document.addEventListener('pointerdown',unlock);
  document.addEventListener('keydown',unlock);
  document.addEventListener('click', event => {
    if (event.target.closest?.('#sound-toggle')) {toggleMaster();return;}
    const target = event.target.closest?.('#topbar-more, [data-quick-action], [data-user-guide], [data-guide-open]');
    if (target && !target.disabled) void play('ui-tap');
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else resumeMusic();});
  window.addEventListener('pagehide',()=>{suspended=true;stop();});
  window.addEventListener('pageshow',()=>{suspended=false;resumeMusic();});
  const heard=new Set(); // 僅本頁去重，從不持久化Owner／經歷識別碼。
  // 收到成功回執後才回饋，同一經歷的重送不再次播成功音。
  function feedback(path,method,body,owner) {
    if(method!=='POST'||!body)return;
    const event=/^\/drafts\/[^/]+\/confirm$/.test(path)?'experience-confirmed':path==='/experiences/drafts'?'draft-saved':/^\/goals\/[^/]+\/complete$/.test(path)?'goal-completed':null;
    if(!event)return;
    const id=owner+':'+event+':'+(body.experience_id||body.completion_id||body.id||path);
    if(heard.has(id))return;heard.add(id);if(heard.size>256)heard.delete(heard.values().next().value);
    void play(event);
  }
  function mount() {
    const host=document.querySelector('#audio-preferences');if(!host)return;
    host.innerHTML='<summary>聲音設定</summary><div class="audio-panel"><label><input type="checkbox" data-audio="sound"> 音效</label> <label><input type="checkbox" data-audio="music"> 音樂</label><p class="small muted">分別控制音效與背景音樂；設定只保存在這台裝置。</p></div>';
    for(const input of host.querySelectorAll('[data-audio]')) {input.checked=preferences[input.dataset.audio];input.addEventListener('change',()=>set(input.dataset.audio,input.checked));}
    syncToggle();
  }
  document.addEventListener('DOMContentLoaded',()=>{mount();syncToggle();fetch('/static/audio-approved.json').then(r=>r.ok?r.json():{}).then(configure).catch(()=>{});});
  return {set,play,configure,feedback,route,toggleMaster,get preferences(){return {...preferences};}};
})();
