/* 只保存裝置偏好，並從核准清單載入音訊。背景音樂依素材樣本邊界循環。 */
window.WorldAudio = (() => {
  const key='lifeworld-audio-preferences-v1';
  let preferences={sound:false,music:false}, approved=Object.create(null), scene='login', unlocked=false, suspended=false;
  const musicVolume = .14, fadeIn = .8, fadeOut = .28, crossfade = 1.2;
  let context, background, pendingMusic, recordingTicket;
  const buffers = new Map();
  const retiring = new Set();
  const sounds=new Set(); // 僅追蹤本頁音軌；不存任何帳號或交易內容。
  try { const saved=JSON.parse(localStorage.getItem(key)||'null'); if(saved) preferences={sound:saved.sound===true,music:saved.music===true}; } catch (_) { /* 儲存失敗時仍可操作本頁開關。 */ }

  // 停用、離頁和晚到的播放結果共用清理，確保取消後不會復活。
  function release(voice, ended = false) {
    if (!voice) return;
    voice.stopped = true;
    if (voice.frame != null) window.cancelAnimationFrame(voice.frame);
    retiring.delete(voice);
    if (background === voice) background = null;
    sounds.delete(voice);
    if (voice.source) {
      voice.source.onended = null;
      if (!ended) {
        try { voice.source.stop(0); } catch (_) { /* 音源可能尚未 start。 */ }
      }
      voice.source.disconnect();
      voice.gain?.disconnect();
    }
    if (!voice.audio) return;
    try { voice.audio.pause(); } catch (_) { /* 單一音軌失敗不可阻擋其他清理。 */ }
    for (const name of ['ended', 'error']) voice.audio.removeEventListener?.(name, voice.cleanup);
    try { voice.audio.removeAttribute?.('src'); voice.audio.load?.(); } catch (_) { /* 無聲退路。 */ }
  }

  function cancelMusicRequest() {
    const request = pendingMusic;
    pendingMusic = null;
    release(request?.voice);
  }

  function stopMusic() {
    cancelMusicRequest();
    release(background);
    for (const voice of retiring) release(voice);
  }

  function stop() {
    stopMusic();
    for (const voice of [...sounds]) release(voice);
  }

  function fade(voice, target, seconds, now) {
    if (voice.source) {
      const gain = voice.gain.gain;
      // 換場可能打斷淡入。用原排程推算接續處的音量，避免重新設值時跳變。
      const previous = voice.ramp;
      const progress = previous ? Math.min(1, Math.max(0, (now - previous.start) / previous.seconds)) : 0;
      const from = previous ? previous.from + progress * (previous.to - previous.from) : 0;
      gain.cancelScheduledValues(now);
      gain.setValueAtTime(from, now);
      gain.linearRampToValueAtTime(target, now + seconds);
      voice.ramp = {from, to: target, start: now, seconds};
      if (target === 0) voice.source.stop(now + seconds);
      return;
    }
    // 原生播放器只在切換時調音量；循環播放期間沒有逐幀處理。
    if (voice.frame != null) window.cancelAnimationFrame(voice.frame);
    const from = voice.audio.volume;
    let start;
    function frame(time) {
      if (voice.stopped) return;
      start ??= time;
      const progress = Math.min(1, (time - start) / (seconds * 1000));
      voice.audio.volume = from + progress * (target - from);
      if (progress < 1) voice.frame = window.requestAnimationFrame(frame);
      else if (target === 0) release(voice);
    }
    voice.frame = window.requestAnimationFrame(frame);
  }

  function fadeBackground(seconds, now = context?.currentTime) {
    if (!background) return;
    const voice = background;
    background = null;
    retiring.add(voice);
    fade(voice, 0, seconds, now);
  }

  function quietMusic() {
    cancelMusicRequest();
    if (context && context.state !== 'running') {
      release(background);
      for (const voice of retiring) release(voice);
      return;
    }
    const now = context?.currentTime;
    // 靜音可縮短進行中的換場淡出，已接近停止的音軌維持原排程。
    for (const voice of retiring) {
      if (!voice.source || voice.ramp.start + voice.ramp.seconds > now + fadeOut) {
        fade(voice, 0, fadeOut, now);
      }
    }
    fadeBackground(fadeOut, now);
  }

  function beginRecording() {
    const ticket = {};
    recordingTicket = ticket;
    // 授權視窗開啟時開始淡出。錄音前等淡出完成，再釋放殘留音源。
    const ready = background || retiring.size
      ? new Promise(resolve => window.setTimeout(resolve, Math.ceil(fadeOut * 1000)))
      : Promise.resolve();
    quietMusic();
    return {
      ready,
      silence() {
        if (recordingTicket === ticket) stopMusic();
      },
      end() {
        // 舊錄音的停止回呼不能解除新錄音的靜音。
        if (recordingTicket !== ticket) return;
        recordingTicket = null;
        resumeMusic();
      },
    };
  }

  function canPlay(asset) {
    if (asset?.kind === 'music' && recordingTicket) return false;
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
    const changed = preferences[kind] !== (value === true);
    preferences[kind]=value===true;
    if (kind === 'music') {
      if (preferences.music) resumeMusic();
      else if (changed) quietMusic();
    } else if (!preferences.sound) {
      for (const voice of [...sounds]) release(voice);
    }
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
  function mediaVoice(asset, volume) {
    const audio = new Audio(asset.url);
    const voice = {audio, asset};
    voice.cleanup = () => release(voice);
    audio.volume = volume;
    audio.loop = asset.kind === 'music';
    for (const name of ['ended', 'error']) audio.addEventListener?.(name, voice.cleanup);
    return voice;
  }

  function getContext() {
    if (context !== undefined) return context;
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    try { context = AudioContext ? new AudioContext() : null; }
    catch (_) { context = null; }
    return context;
  }

  function loadBuffer(asset, clock) {
    if (!buffers.has(asset.url)) {
      const pending = fetch(asset.url, {redirect: 'error'}).then(response => {
        if (!response.ok) throw new Error('BGM request failed');
        return response.arrayBuffer();
      }).then(data => clock.decodeAudioData(data));
      buffers.set(asset.url, pending);
      // 載入失敗可在下次手勢重試，失效清單的請求不可刪除新清單的快取。
      void pending.catch(() => {
        if (buffers.get(asset.url) === pending) buffers.delete(asset.url);
      });
    }
    return buffers.get(asset.url);
  }

  function startBuffer(voice, clock, buffer) {
    const {asset} = voice;
    // AAC 的 edit list 處理編碼起始延遲；尾端一律依核准長度裁切。
    // decodeAudioData 可能依裝置取樣率重取樣，循環接點對齊解碼後的樣本。
    const rate = buffer.sampleRate;
    const start = Math.round((asset.loop_start_seconds ?? 0) * rate);
    const end = asset.loop_seconds == null ? buffer.length : start + Math.round(asset.loop_seconds * rate);
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start || end > buffer.length + 1) {
      throw new Error('Invalid BGM loop bounds');
    }
    const source = voice.source = clock.createBufferSource();
    const gain = voice.gain = clock.createGain();
    gain.gain.value = 0;
    source.buffer = buffer;
    source.loop = true;
    source.loopStart = start / rate;
    source.loopEnd = Math.min(end, buffer.length) / rate;
    source.onended = () => release(voice, true);
    source.connect(gain);
    gain.connect(clock.destination);
    source.start(0, source.loopStart);
  }

  function playMusic(event, asset) {
    if (pendingMusic?.asset === asset) return pendingMusic.pending;
    cancelMusicRequest();
    if (background?.asset === asset) return true;

    const request = {asset};
    pendingMusic = request;
    const stillWanted = () => pendingMusic === request && approved[event] === asset && canPlay(asset);
    request.pending = (async () => {
      try {
        const clock = getContext();
        if (clock) {
          if (clock.state !== 'running') await clock.resume();
          if (!stillWanted()) return false;
          const buffer = await loadBuffer(asset, clock);
          if (!stillWanted()) return false;
          request.voice = {asset};
          startBuffer(request.voice, clock, buffer);
        } else {
          request.voice = mediaVoice(asset, 0);
          await request.voice.audio.play();
          if (!stillWanted() || request.voice.stopped) {
            release(request.voice);
            return false;
          }
        }

        // 保留舊曲至新曲可播，再以同一個音訊時鐘排程交疊淡化。
        const duration = background ? crossfade : fadeIn;
        const now = clock?.currentTime;
        fadeBackground(duration, now);
        background = request.voice;
        fade(background, musicVolume, duration, now);
        return true;
      } catch (_) {
        release(request.voice);
        if (stillWanted()) fadeBackground(fadeOut);
        return false;
      } finally {
        if (pendingMusic === request) pendingMusic = null;
      }
    })();
    return request.pending;
  }

  async function play(event) {
    const asset = approved[event];
    if (!canPlay(asset)) return false;
    if (asset.kind === 'music') return unlocked ? playMusic(event, asset) : false;
    let voice;
    try {
      // 快速連點不建立無上限重疊音效；保留最多八條，先釋放最舊者。
      if (sounds.size >= 8) release(sounds.values().next().value);
      voice = mediaVoice(asset, event === 'ui-tap' ? .24 : .34);
      sounds.add(voice);
      await voice.audio.play();
      if (voice.stopped || approved[event] !== asset || !canPlay(asset)) {
        release(voice);
        return false;
      }
      return true;
    } catch (_) { release(voice); return false; } // 播放失敗不影響產品交易。
  }

  // 撤銷清單即停止舊音軌；只允許明確核准、同源、固定目錄的素材。
  function configure(manifest) {
    stop();buffers.clear();approved=Object.create(null);
    const assets=manifest?.assets;
    for(const [event,asset] of Object.entries(assets&&typeof assets==='object'?assets:{})) {
      if(asset&&asset.approved===true&&['sound','music'].includes(asset.kind)&&typeof asset.url==='string'&&asset.url===asset.url.trim()&&/^\/static\/audio\/[a-z0-9._-]+\.(wav|mp3|ogg|m4a)$/.test(asset.url))approved[event]={...asset};
    }
    resumeMusic(); // 清單晚於第一次手勢抵達時，仍沿用當前場景與使用者偏好。
  }
  function sceneFor(path, goalStatus) {
    const page = path.split('/')[0];
    if (['record', 'review', 'history', 'private-notes', 'media-sources'].includes(page)) return 'journal';
    if (['people', 'connections', 'person', 'persons', 'persons-new', 'persons-edit', 'source', 'theater'].includes(page)) return 'memory';
    if (page === 'goal' && ['awaiting_review', 'completed'].includes(goalStatus)) return 'memory';
    if (page === 'start') return ['start/goal', 'start/deadline', 'start/habits'].includes(path) ? 'world' : 'login';
    return ['welcome', 'login', 'profile', 'intro', 'tutorial', 'birth'].includes(page) ? 'login' : 'world';
  }

  function route(path, goalStatus) {
    scene = sceneFor(path, goalStatus);
    if (!canPlay(approved[scene])) {
      cancelMusicRequest();
      fadeBackground(fadeOut);
    }
    resumeMusic();
  }
  function unlock() {
    unlocked = true;
    // 裝置中斷或手勢較晚生效時，以目前手勢喚回已有的時鐘。
    if (context && (background || pendingMusic) && preferences.music && !suspended &&
        !document.hidden && context.state !== 'running') void context.resume().catch(() => {});
    resumeMusic();
  }
  document.addEventListener('pointerdown', event => {
    if (event.pointerType === 'mouse') unlock();
  });
  // 觸控與手寫筆的使用者啟用在放開時才生效。
  document.addEventListener('pointerup', event => {
    if (event.pointerType !== 'mouse') unlock();
  });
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
    for (const input of host.querySelectorAll('[data-audio]')) {
      input.checked = preferences[input.dataset.audio];
      input.addEventListener('change', event => {
        if (event.isTrusted && input.dataset.audio === 'music' && input.checked) unlocked = true;
        set(input.dataset.audio, input.checked);
      });
    }
    syncToggle();
  }
  document.addEventListener('DOMContentLoaded',()=>{mount();syncToggle();fetch('/static/audio-approved.json').then(r=>r.ok?r.json():{}).then(configure).catch(()=>{});});
  return {set,play,configure,feedback,route,beginRecording,toggleMaster,get preferences(){return {...preferences};}};
})();
