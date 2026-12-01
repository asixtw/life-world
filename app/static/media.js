'use strict';
/** 素材容器：元件只顯示狀態，麥克風、IndexedDB 與傳輸由此模組管理。 */
const MediaUI = (() => {
  let ctx, active = null, recordingSession = null, pending = Promise.resolve();
  let maxBytes = 5 * 1024 * 1024, available = false;
  const audioTypes = ['audio/wav','audio/x-wav','audio/webm','audio/ogg','audio/mp4','audio/mpeg'];
  const audioExtensions = {m4a:'audio/mp4', mp3:'audio/mpeg', wav:'audio/wav', webm:'audio/webm', ogg:'audio/ogg'};
  const audioAliases = {'audio/x-m4a':'audio/mp4', 'audio/m4a':'audio/mp4',
    'audio/mp3':'audio/mpeg', 'audio/x-mp3':'audio/mpeg', 'audio/wave':'audio/wav', 'audio/vnd.wave':'audio/wav'};
  const photoJobs = new Set();
  const sessions = new Map(), urls = new Set(), requests = new Map();
  const dbPromise = () => new Promise((resolve, reject) => {
    const request = indexedDB.open('lifeworld-media-local', 1);
    request.onupgradeneeded = () => request.result.createObjectStore('workspaces');
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(new Error('本機資料庫被其他分頁鎖定'));
  });
  async function storage(key, value, remove = false) {
    const db = await dbPromise();
    try {
      return await new Promise((resolve, reject) => {
        const tx = db.transaction('workspaces', value !== undefined || remove ? 'readwrite' : 'readonly');
        const store = tx.objectStore('workspaces');
        const request = remove ? store.delete(key) : value === undefined ? store.get(key) : store.put(value, key);
        tx.oncomplete = () => resolve(request.result);
        tx.onerror = () => reject(tx.error);
        tx.onabort = () => reject(tx.error || new Error('本機保存已中斷'));
      });
    } finally { db.close(); }
  }
  function storageStatus(session, message) {
    session.storageMessage = message;
    if (active === session && document.querySelector('#media-storage')) document.querySelector('#media-storage').textContent = message;
  }
  function persist(session = active) {
    if (!session) return Promise.resolve();
    const snapshot = structuredClone({items: session.items, fields: session.fields, serverRevision:session.serverRevision});
    const revision = session.saveRevision = (session.saveRevision || 0) + 1;
    storageStatus(session, '正在保存到此裝置…');
    // 排隊寫入快照，避免較慢的舊請求蓋掉較新的校對文字。
    pending = pending.catch(() => {}).then(() => revision === session.saveRevision ? storage(session.key, snapshot) : undefined).then(() => {
      if (revision === session.saveRevision) {session.storedRevision=revision; storageStatus(session, '已保存在此裝置；尚未同步至其他裝置。');}
    }).catch(() => storageStatus(session, '本機保存失敗，請保持此頁並另行保留素材；重新整理可能遺失。'));
    return pending;
  }
  function capture() {
    if (!active || active.readOnly) return;
    const form = document.querySelector('#record-form');
    if (!form) return;
    window.ExperiencePeopleUI?.persist(form);window.ConnectionsUI?.persistPendingDraftState?.(form);window.PersonSupplementsUI?.persist(form); // 收集動態多人卡片，再由既有Owner scope保存。
    active.fields = [...form.querySelectorAll('input,textarea,select')]
      .filter(node => node.type !== 'file' && !node.closest('#media-panel') && (!node.closest('[data-person-supplements]') || node.id==='experience-person-supplements'))
      .map(node => ({id: node.id, name: node.name, value: node.value, checked: node.checked, type: node.type}));
    persist();
  }
  function restoreFields(session) {
    if (session.readOnly || !session.fields?.length) return;
    const form = document.querySelector('#record-form');
    const selectedGoal = session.fields.find(f => f.name === 'goal_id');
    if (selectedGoal && form) {
      const target = document.querySelector('#goal-id');
      if (target) {target.value = selectedGoal.value; const fields=document.querySelector('#contribution-fields'); if(fields)fields.innerHTML=ctx.contributionFields(ctx.state.world.goals.find(g=>g.id===selectedGoal.value));}
    }
    for (const field of session.fields) {
      const node = field.id ? document.getElementById(field.id) : [...(form?.elements || [])].find(n => n.name === field.name && n.value === field.value);
      if (!node || node.closest('#media-panel')) continue;
      if (field.type === 'checkbox' || field.type === 'radio') node.checked = field.checked;
      else node.value = field.value;
    }
    window.ExperienceValidation?.restore(form);window.ConnectionsUI?.restorePendingDraftState?.(form);window.ExperiencePeopleUI?.restore(form);window.PersonSupplementsUI?.restore(form); // 原文及hidden快照還原後才重建人物卡片。
  }
  function releaseURLs() { for (const url of urls) URL.revokeObjectURL(url); urls.clear(); }
  function fileURL(blob) { const url = URL.createObjectURL(blob); urls.add(url); return url; }
  function controls() {
    // 取得方式與用途分層；圖片/截圖共用選取，名片用途留在素材內設定。
    return `<div class="media-inputs" data-photo-only role="group" aria-label="新增紀錄素材">${[['camera','拍照'],['image','選取照片']].map(([kind,label])=>`<label class="secondary media-file">${label}<input type="file" data-media-file="${kind}" accept="image/*" ${kind==='camera'?'capture="environment"':''} aria-label="${label}"></label>`).join('')}</div>`;
  }
  function voiceImport() {
    const {os} = window.LifeWorldDevice.current();
    const hint = {
      ios: '在「語音備忘錄」點該錄音的「…」→「分享」→「儲存到檔案」，再回來選取。',
      android: '在選檔畫面找「音訊」，或到「檔案管理」的 Recordings／語音錄製資料夾找錄音。',
      desktop: '可拖曳或選取 .m4a、.mp3、.wav 音檔。'
    }[os];
    const accept = [...audioTypes, ...Object.keys(audioAliases), ...Object.keys(audioExtensions).map(ext=>'.'+ext)].join(',');
    return `<div class="media-voice-import" data-voice-only ${os==='desktop'?'data-voice-drop':''} hidden>
      <label class="secondary media-file">匯入現有音檔<input type="file" data-media-file="audio" accept="${accept}" aria-label="匯入現有音檔" aria-describedby="voice-import-hint"></label>
      <p id="voice-import-hint" class="small muted">${hint}</p>
    </div>`;
  }
  function recorderView() {
    const recording = recordingSession?.session === active ? recordingSession : null;
    const running = recording?.recorder?.state === 'recording' && !recording.stopping;
    return `<section class="media-recorder" data-voice-only hidden aria-label="錄音">
      <div class="media-record-actions">
        ${running ? '<button type="button" class="primary" data-media="stop">停止錄音</button>' :
          `<button type="button" class="primary" data-media="start" ${recording?'disabled':''}>開始錄音</button>`}
        ${recording && !recording.stopping ? '<button type="button" class="text-button" data-media="cancel-recording">取消錄音</button>' : ''}
      </div>
      <p id="recorder-status" tabindex="-1" role="status">${ctx.esc(running ? '錄音中' : active.recorderMessage || '錄完就能轉文字。')}</p>
      ${running ? '<span class="media-record-clock" data-record-clock aria-hidden="true"></span>' : ''}
    </section>`;
  }
  function itemView(item) {
    const e = ctx.esc, busy = requests.has(item.id), isCard = item.kind === 'card';
    const recorded = item.kind === 'audio' && item.acquisitionKind === 'recording';
    const label = item.kind === 'audio' ? '上傳並轉文字' : '上傳並辨識文字';
    const source = item.kind === 'audio' ? `<audio controls preload="metadata" src="${fileURL(item.blob)}" aria-label="選擇性試聽錄音"></audio>` : `<img src="${fileURL(item.blob)}" alt="所選${isCard?'名片':'圖片'}的本機預覽">`;
    return `<article class="media-item" data-media-id="${e(item.id)}" data-media-kind="${e(item.kind)}"><h3>${e(item.name)}</h3><p class="small muted">${(item.blob.size/1024).toFixed(1)} KiB · ${e(item.mime)} · ${busy?'正在傳送／辨識，尚未保存正式資料':'原素材僅在此裝置'}</p>${recorded?'':source}${item.kind!=='audio'?`<details data-media-purpose><summary>照片用途（選填）</summary><label class="check-line"><input type="checkbox" data-media-card-purpose ${isCard?'checked':''} ${busy||active.readOnly?'disabled':''}>這是一張名片</label><p class="small muted">用途不會改變原始素材；名片只供人物資料校對，不建立互動或獎勵。</p></details>`:''}${item.purposeMessage?`<p class="small" role="status">${e(item.purposeMessage)}</p>`:''}${isCard?'<p class="callout">名片只供人物資料校對，不會建立見面、經歷或獎勵。</p>':''}<div class="button-row"><button type="button" class="${recorded?'primary':'secondary'}" data-media="recognize" ${busy?'disabled':''}>${label}</button>${busy?'<button type="button" class="secondary" data-media="cancel-upload">取消辨識</button>':''}<button type="button" class="text-button" data-media="remove">移除此素材</button></div>${recorded?source:''}${busy?'<p role="status">正在上傳或等待辨識回應…</p><progress aria-label="上傳與辨識處理中"></progress>':''}${item.error?`<p class="media-error" role="alert">${e(item.error)}</p>`:''}${item.originalText?`<details><summary>查看未修改的辨識原文</summary><pre class="raw-source">${e(item.originalText)}</pre></details>`:''}<details class="media-transcript" ${item.editedText||item.originalText||item.error||busy?'open':''}><summary>手動校對文字／加入經歷（選填）</summary><div class="field"><label for="media-text-${e(item.id)}">校對文字</label><textarea id="media-text-${e(item.id)}" data-media-text maxlength="20000" placeholder="可手動輸入；不覆寫原始素材或辨識原文">${e(item.editedText || '')}</textarea></div><label class="check-line"><input type="checkbox" data-media-checked ${item.checked?'checked':''}>我已核對這段文字</label><button type="button" class="secondary" data-media="${isCard?'copy':'apply'}" ${!item.checked||!item.editedText?.trim()||active.readOnly?'disabled':''}>${isCard?'複製已校對文字':'加入經歷文字'}</button>${active.readOnly?'<p class="small muted">此處保留本機來源。修改正式經歷須回到原草稿核對。</p>':''}</details></article>`;
  }
  function draw() {
    const root = document.querySelector('#media-panel');
    if (!root || !active) return;
    releaseURLs();
    const focused = document.activeElement;
    const focusedRecorder = focused?.closest('.media-recorder');
    root.innerHTML = `<section class="media-panel" aria-label="紀錄素材">
      ${active.readOnly?'':recorderView()}
      <h2>從不同方式留下經歷</h2>
      <p class="small muted" data-photo-only>選取素材不會自動上傳。文字須自行校對；確認前不增加進度或獎勵。</p>
      <p id="media-storage" role="status">${ctx.esc(active.storageMessage || '僅保存在此裝置，尚未同步。')}</p>
      ${active.readOnly?'':controls()}
      <p class="small muted" data-media-policy>${available?'辨識服務已設定；送出後仍需人工校對。':'尚未設定辨識服務，可先保留素材並手動輸入。'}相片原檔可至64 MiB，會先在裝置縮圖至 ${(maxBytes/1024/1024).toFixed(1)} MiB 內再傳送；伺服器不留原圖。音訊 ${(audioMaxBytes/1024/1024).toFixed(1)} MiB。長音訊逐段辨識，額度不足時原素材仍保留。</p>
      <div class="media-items">${active.items.length?active.items.map(itemView).join(''):'<p class="small muted" data-photo-only>此裝置尚無連結素材；其他裝置的素材不會自動出現在這裡。</p>'}</div>
      ${active.readOnly?'':voiceImport()}
    </section>`;
    window.MomentUI?.sync();
    updateRecordingClock();
    if (focusedRecorder && !root.hidden && root.dataset.mediaTab === 'audio') {
      const next = root.querySelector(`[data-media="${focused.dataset.media}"]:enabled`) ||
        root.querySelector('[data-media="stop"], #recorder-status');
      next?.focus({preventScroll:true});
    }
  }
  async function mount({owner, scope, readOnly = false, revision = null}) {
    const key = owner + ':' + scope;
    const session = sessions.get(key) || {key, owner, items: [], fields: [], readOnly};
    session.owner=owner; session.invalidated=false;
    active = session;
    session.readOnly = readOnly;
    sessions.set(key, session);
    await pending;
    if (!session.loaded) {
      try {const saved = await storage(key); if (saved) {session.items=saved.items || []; session.fields=saved.fields || []; session.serverRevision=saved.serverRevision;} session.loaded=true; storageStatus(session,'已保存在此裝置；尚未同步至其他裝置。');}
      catch {storageStatus(session, '本機保存不可用，請保持此頁，重新整理可能遺失素材。');}
    }
    if (active !== session) return;
    // 本機只覆寫同一伺服器版本的未送出表單；新版伺服器原文不能被舊快照蓋掉。
    if (revision !== null && session.serverRevision !== revision) {
      session.fields=[]; session.serverRevision=revision;
      await persist(session);
    }
    if (active !== session) return;
    restoreFields(session);
    draw();
    try {const caps = await ctx.api('/media/capabilities'); if(active!==session)return; maxBytes=caps.max_bytes; audioMaxBytes=caps.audio_max_bytes||maxBytes; available=caps.recognition_available; draw();}
    catch {if(active===session) storageStatus(session,'無法取得辨識能力，素材仍保留在此裝置。');}
  }
  async function renderDrafts(owner) {
    const root=document.querySelector('#media-local-drafts');
    if(!root)return;
    await pending;
    let db;
    try {
      db=await dbPromise();
      const records=await new Promise((resolve,reject)=>{
        const tx=db.transaction('workspaces','readonly'), out=[];
        const request=tx.objectStore('workspaces').openCursor();
        request.onsuccess=()=>{const cursor=request.result; if(!cursor)return; if(String(cursor.key).startsWith(owner+':new:'))out.push({key:cursor.key,value:cursor.value}); cursor.continue();};
        tx.oncomplete=()=>resolve(out); tx.onerror=()=>reject(tx.error);
      });
      if(!root.isConnected||ctx.state.me?.owner_id!==owner)return;
      const drafts=records.filter(r=>r.value.items?.length||r.value.fields?.some(f=>f.name==='raw_text'&&f.value.trim()));
      root.innerHTML=drafts.length?`<section class="card space-bottom"><h2>此裝置尚未整理的草稿</h2><p class="small muted">以下內容尚未存成伺服器經歷草稿，不計進度與獎勵。</p>${drafts.map(r=>`<p><a class="text-button" href="#${ctx.esc(r.key.slice((owner+':new:').length))}">接續素材草稿 · ${r.value.items?.length||0} 個素材</a></p>`).join('')}</section>`:'';
    } catch {if(root.isConnected)root.textContent='此裝置草稿暫時無法讀取；已保存的伺服器經歷不受影響。';}
    finally {db?.close();}
  }
  let audioMaxBytes=5*1024*1024;
  async function preparePhoto(file, maxOutputBytes) {
    // 佐證與經歷共用裝置端壓縮。用瀏覽器依 EXIF 轉正後的尺寸繪製，輸出 JPEG 不再帶原方向標籤。
    if(file.type && !/^image\/(jpeg|png|webp|heic|heif|avif)$/.test(file.type.split(';')[0]))throw new Error('不支援此格式，請選擇手機相片或PNG、JPEG、WebP、HEIC、AVIF圖片。');
    if(!file.size)throw new Error('沒有取得有效照片，請重拍或從相簿選取。');
    if(file.size>64*1024*1024)throw new Error('這張照片太大，請換一張照片。');
    const url=URL.createObjectURL(file),image=new Image();
    try {
      image.src=url;
      try {await image.decode();} catch {throw new Error('此瀏覽器無法開啟這張照片，請選擇另一張照片或拍照後再試。');}
      const w=image.naturalWidth,h=image.naturalHeight;
      if(!w||!h||w*h>100000000)throw new Error('相片尺寸超過裝置處理容量，請使用一般拍照模式。');
      const limit=Math.min(500*1024,maxOutputBytes);
      let edge=Math.min(1600,Math.max(w,h));
      for(let scale=0;scale<4;scale++,edge=Math.round(edge*.75)) {
        const ratio=Math.min(1,edge/Math.max(w,h)),canvas=document.createElement('canvas');
        canvas.width=Math.max(1,Math.round(w*ratio));canvas.height=Math.max(1,Math.round(h*ratio));
        try {
          const context=canvas.getContext('2d',{alpha:false});
          if(!context)throw new Error('裝置暫時無法處理這張照片，請稍後再試。');
          context.fillStyle='#fff';
          context.fillRect(0,0,canvas.width,canvas.height);
          context.drawImage(image,0,0,canvas.width,canvas.height);
          for(const quality of [.82,.68]) {
            const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',quality));
            if(blob?.type==='image/jpeg' && blob.size>0 && blob.size<=limit) {
              const name=(file.name || '手機相片').replace(/\.[^.]*$/,'').slice(0,180) || '手機相片';
              return new File([blob], name+'.jpg', {type:'image/jpeg'});
            }
          }
        } finally {canvas.width=canvas.height=1;}
      }
      throw new Error(photoUploadError(413));
    } finally {URL.revokeObjectURL(url);}
  }
  function photoUploadError(status) {
    return status===413 ? '這張照片還是太大，請換一張或再試一次。' : '';
  }
  async function addFile(file, kind, session = active, recorded = false) {
    if (!session || !file) return;
    const originalName=file.name,originalBytes=file.size;
    if(kind!=='audio') {
      const task=preparePhoto(file,maxBytes);photoJobs.add(task);
      try {file=await task;} finally {photoJobs.delete(task);}
      if(session.invalidated || ctx.state.me?.owner_id!==session.owner)return;
    }
    let mime = file.type.split(';')[0];
    if (kind === 'audio' && !audioTypes.includes(mime)) {
      // 部分選檔器不提供 MIME 或使用別名。伺服器仍會驗證檔案內容。
      const ext = file.name.split('.').pop().toLowerCase();
      if (!mime || mime === 'application/octet-stream') mime = audioExtensions[ext];
      else mime = audioAliases[mime] || mime;
      if (mime && audioTypes.includes(mime)) file = new File([file], file.name, {type:mime});
    }
    if (file.size === 0 || (file.size > (kind==='audio'?audioMaxBytes:maxBytes) && !recorded)) throw new Error('素材為空或超過目前本機單檔傳輸上限。');
    const types = kind==='audio' ? audioTypes : ['image/png','image/jpeg'];
    if (!types.includes(mime)) throw new Error('目前不支援這個檔案格式；請選擇 PNG／JPEG 圖片或支援的音檔。');
    // IndexedDB 保存音訊或整理後的圖片 Blob；object URL 僅供目前畫面，不拿來當永久來源。
    const item = {id:crypto.randomUUID(), kind:kind==='camera'?'image':kind, acquisitionKind:recorded?'recording':kind, name:originalName || file.name || '錄音', uploadName:file.name, originalBytes, mime, blob:file, originalText:'',editedText:'',checked:false};
    if (recorded) session.items.unshift(item);
    else session.items.push(item);
    if (active===session) draw();
    await persist(session);
  }
  function releaseMicrophone(recording) {
    clearInterval(recording.timer);
    const stream = recording.stream;
    recording.stream = null;
    stream?.getTracks().forEach(track => track.stop());
    recording.music?.end();
  }
  function stopRecording(cancel = false, message) {
    const recording = recordingSession;
    if (!recording) return;
    const {session, recorder} = recording;
    // 等待授權時離開等同取消，遲到的授權也必須立即歸還麥克風。
    if (cancel || !recorder) {
      recording.cancelled = true;
      recordingSession = null;
      session.recorderMessage = '已取消錄音，其他文字與素材保留。';
    } else {
      if (recording.stopping) return;
      recording.stopping = true;
      session.recorderMessage = message || '正在保留錄音…';
    }
    try {
      if (recorder && recorder.state !== 'inactive') recorder.stop();
    } catch {
      recording.cancelled = true;
      recordingSession = null;
      session.recorderMessage = '無法完成錄音，請重新錄製。';
    } finally {
      releaseMicrophone(recording);
    }
    if (active === session) draw();
  }
  function updateRecordingClock() {
    const clock = document.querySelector('[data-record-clock]');
    if (!clock || !recordingSession) return;
    const seconds = Math.floor((Date.now() - recordingSession.startedAt) / 1000);
    clock.textContent = [Math.floor(seconds / 60), seconds % 60].map(n=>String(n).padStart(2,'0')).join(':');
  }
  async function startRecording() {
    if (recordingSession) return;
    const session = active;
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      session.recorderMessage = '此環境無法錄音，可匯入音檔或使用文字。';
      draw();
      return;
    }
    const recording = {session, recorder:null, stream:null, timer:null, cancelled:false, stopping:false};
    recording.music = window.WorldAudio?.beginRecording?.();
    recordingSession = recording;
    session.recorderMessage = '等待麥克風權限…';
    draw();
    try {
      const captured = await navigator.mediaDevices.getUserMedia({audio:true});
      recording.stream = captured;
      await recording.music?.ready;
      if (recordingSession !== recording || active !== session) {
        releaseMicrophone(recording);
        return;
      }
      const mime = ['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'].find(type=>MediaRecorder.isTypeSupported(type));
      const recorder = recording.recorder = new MediaRecorder(captured, mime?{mimeType:mime}:undefined);
      const chunks = [];
      let size = 0;
      recorder.addEventListener('dataavailable', event => {
        if (recording.cancelled || !event.data?.size) return;
        chunks.push(event.data);
        size += event.data.size;
        if (recordingSession === recording && size > audioMaxBytes) stopRecording(false, '已達錄音容量，正在保留片段…');
      });
      recorder.addEventListener('stop', async () => {
        // 舊的 stop 事件只能接觸自己的麥克風和草稿。
        releaseMicrophone(recording);
        if (recordingSession === recording) recordingSession = null;
        if (recording.cancelled || session.invalidated || ctx.state.me?.owner_id !== session.owner) return;
        const type = (recorder.mimeType || mime || 'audio/webm').split(';')[0];
        const extension = {'audio/mp4':'m4a','audio/ogg':'ogg'}[type] || 'webm';
        const file = new File(chunks, '錄音-' + Date.now() + '.' + extension, {type});
        session.recorderMessage = '錄音完成，可上傳並轉文字。';
        try { await addFile(file, 'audio', session, true); }
        catch (error) {
          session.recorderMessage = error.message;
          if (active === session && !recordingSession) draw();
        }
      });
      recorder.addEventListener('error', () => {
        if (recordingSession === recording) stopRecording(false, '錄音中斷，正在保留可用片段…');
      });
      recording.music?.silence();
      recorder.start(1000);
      recording.startedAt = Date.now();
      recording.timer = setInterval(updateRecordingClock, 1000);
      draw();
    } catch (error) {
      if (recordingSession !== recording) return;
      releaseMicrophone(recording);
      recordingSession = null;
      session.recorderMessage = error.name === 'NotAllowedError' ? '未取得麥克風權限，可匯入音檔或使用文字。' :
        error.name === 'NotFoundError' ? '找不到麥克風，可匯入音檔或使用文字。' : '無法開始錄音，請檢查麥克風或匯入音檔。';
      draw();
    }
  }
  async function recognizeItem(item) {
    const session=active, controller=new AbortController(), editRevision=item.editRevision || 0;
    if(requests.has(item.id)) return;
    requests.set(item.id,controller); item.error=''; draw();
    try {
      const body=new FormData(); body.append('kind',item.kind); body.append('file',item.blob,item.uploadName||item.name);
      const response=await fetch('/api/media/recognize',{method:'POST',headers:{'X-CSRF-Token':ctx.state.csrf,'Idempotency-Key':crypto.randomUUID()},body,signal:controller.signal,credentials:'same-origin'});
      const data=await response.json().catch(()=>null);
      if(!response.ok) throw new Error(
        (item.kind!=='audio' && photoUploadError(response.status)) || data?.error?.message || '辨識未完成，請保留素材並重試。');
      if(typeof data?.text!=='string'||!data.text.trim()||data.text.length>20000||data.applied!==false) throw new Error('辨識回應不完整，請重試或手動校對。');
      // 移除、取消或返回後的舊回應不得重新插入或覆蓋校對內容。
      if(controller.signal.aborted || !session.items.includes(item)) return;
      item.originalText=data.text; item.receipt=data.source;
      if ((item.editRevision || 0) === editRevision) {item.editedText=data.text; item.checked=false;}
      else item.error='辨識已完成，已保留你等待期間的手動校對；辨識原文可展開查看。';
    } catch(error) {
      if(!controller.signal.aborted && session.items.includes(item)) {
        item.error=error instanceof TypeError ? '目前無法連線，素材仍保留，請稍後再試。' : error.message;
      }
    }
    finally {if(requests.get(item.id)===controller)requests.delete(item.id); await persist(session); if(active===session)draw();}
  }
  function cancelRequests(session=active) {
    for(const item of session?.items||[]) {const controller=requests.get(item.id); if(controller){controller.abort(); requests.delete(item.id); item.error='已取消等待，素材保留；已傳送的工作可能仍在伺服器執行。';}}
  }
  function leave() {
    capture(); cancelRequests();
    stopRecording();
    active=null; releaseURLs();
  }
  async function bindDraft(id) {
    const session=active;
    if(!session) return;
    capture(); await pending;
    if (!session.items.length) {
      // 沒有素材時不依賴 IndexedDB，避免媒體儲存失敗阻擋原本的文字核心流程。
      try {await storage(session.key,undefined,true);}
      catch {ctx.toast('文字草稿已保存至伺服器；本機暫存無法清除，未影響文字保存。');}
      sessions.delete(session.key); active=null; releaseURLs();
      return;
    }
    const nextKey=ctx.state.me.owner_id+':draft:'+id;
    const serverRevision=ctx.state.draft?.revision;
    if(session.key===nextKey) {session.serverRevision=serverRevision; await persist(session); return;}
    const oldKey=session.key;
    // 先確認新位置保存成功，再移除建立時的暫存，失敗不假裝素材已同步。
    try {await storage(nextKey,{items:session.items,fields:session.fields,serverRevision}); await storage(oldKey,undefined,true); sessions.delete(oldKey); session.key=nextKey; session.serverRevision=serverRevision; sessions.set(nextKey,session);}
    catch {throw new Error('文字草稿已到伺服器，但本機素材未完成連結。請保留此頁，勿重複建立草稿。');}
  }
  async function clearDraft(owner, draftId) {
    // 僅用已收到刪除成功收據的精確scope；不得以前綴清除其他草稿或Owner。
    const key=owner+':draft:'+draftId,session=sessions.get(key);
    if(session)session.invalidated=true;
    if(active?.key===key){stopRecording(true);cancelRequests(active);}
    await pending;
    await storage(key,undefined,true);
    sessions.delete(key);
    if(active?.key===key){active=null;releaseURLs();}
  }
  async function clearOwner(owner,{signal}={}) { // 僅在使用者勾選後清本owner本機素材，不刪伺服器或其他owner。
    for(const session of sessions.values())if(session.owner===owner)session.invalidated=true;
    if(active?.owner===owner){stopRecording(true);cancelRequests(active);}
    await pending;
    if(signal?.aborted)throw new Error('本機清理已取消');
    const db=await dbPromise();
    try {
      if(signal?.aborted)throw new Error('本機清理已取消');
      await new Promise((resolve,reject)=>{
        const tx=db.transaction('workspaces','readwrite'),store=tx.objectStore('workspaces');
        const cursor=store.openCursor();
        cursor.onsuccess=()=>{const row=cursor.result;if(!row)return;if(String(row.key).startsWith(owner+':'))row.delete();row.continue();};
        const abort=()=>{try{tx.abort();}catch{}};signal?.addEventListener('abort',abort,{once:true});
        tx.oncomplete=()=>{signal?.removeEventListener('abort',abort);resolve();};tx.onerror=()=>{signal?.removeEventListener('abort',abort);reject(new Error('本機媒體草稿尚未清除；不影響已完成的登出。'));};tx.onabort=tx.onerror;
      });
      for(const key of sessions.keys())if(key.startsWith(owner+':'))sessions.delete(key);
      if(active?.owner===owner){active=null;releaseURLs();}
    } finally {db.close();}
  }
  async function discard() {
    if(!active)return;
    const session=active;
    stopRecording(true); cancelRequests(session); await pending;
    try {await storage(session.key,undefined,true);} catch {throw new Error('本機草稿移除失敗，請重試。');}
    sessions.delete(session.key); active=null; releaseURLs();
  }
  async function keepLocal() {await awaitReady();
    const session=active;
    capture(); await pending;
    if(!session || session.storedRevision!==session.saveRevision) throw new Error('本機保存尚未成功，請保持此頁或另行保留內容。');
  }
  function updateApply(item, root) {
    const action=root.querySelector('[data-media="apply"],[data-media="copy"]');
    if(action)action.disabled=!item.checked||!item.editedText?.trim()||active.readOnly;
  }
  function initialize(value) {
    ctx=value;
    document.addEventListener('dragover', event => {
      const target = event.target.closest('[data-voice-drop]');
      if (target?.closest('[data-media-tab="audio"]') && event.dataTransfer?.types.includes('Files')) {
        event.preventDefault();
        event.dataTransfer.dropEffect = 'copy';
      }
    });
    document.addEventListener('drop', async event => {
      const target = event.target.closest('[data-voice-drop]');
      if (!target?.closest('[data-media-tab="audio"]') || !event.dataTransfer?.files.length) return;
      event.preventDefault();
      if (event.dataTransfer.files.length !== 1) {
        ctx.toast('請一次匯入一個音檔。');
        return;
      }
      try { await addFile(event.dataTransfer.files[0], 'audio'); }
      catch (error) { ctx.toast(error.message); }
    });
    document.addEventListener('input', event=>{
      if(!active)return;
      const root=event.target.closest('[data-media-id]'), item=active.items.find(i=>i.id===root?.dataset.mediaId);
      if(item&&event.target.matches('[data-media-text]')) {item.editedText=event.target.value; item.editRevision=(item.editRevision||0)+1; item.checked=false; root.querySelector('[data-media-checked]').checked=false; updateApply(item,root); persist();}
      else if(event.target.closest('#record-form')&&!event.target.closest('#media-panel')) capture();
    });
    document.addEventListener('change', async event=>{
      try {
        if(event.target.matches('[data-media-file]')) {await addFile(event.target.files[0],event.target.dataset.mediaFile); event.target.value='';}
        else if(active&&event.target.matches('[data-media-card-purpose]')) {
          if(active.readOnly||active.owner!==ctx.state.me?.owner_id)return;
          const session=active,item=session.items.find(i=>i.id===event.target.closest('[data-media-id]').dataset.mediaId);
          if(!item||item.kind==='audio'||requests.has(item.id))return;
          item.kind=event.target.checked?'card':item.acquisitionKind==='screenshot'?'screenshot':'image';
          item.checked=false;item.editRevision=(item.editRevision||0)+1;
          item.purposeMessage='用途已變更，請重新確認文字後再使用；原素材與文字保留。';
          await persist(session);if(active===session)draw();
        }
        else if(active&&event.target.matches('[data-media-checked]')) {const root=event.target.closest('[data-media-id]'),item=active.items.find(i=>i.id===root.dataset.mediaId); item.checked=event.target.checked; updateApply(item,root); await persist();}
        else if(active&&event.target.closest('#record-form'))capture();
      } catch(error){ctx.toast(error.message);}
    });
    document.addEventListener('click',async event=>{
      const target=event.target.closest('[data-media]'); if(!target||!active)return;
      const item=active.items.find(i=>i.id===target.closest('[data-media-id]')?.dataset.mediaId);
      try {
        switch(target.dataset.media) {
          case 'start': await startRecording(); break;
          case 'stop': stopRecording(); break;
          case 'cancel-recording': stopRecording(true); break;
          case 'recognize': if(ctx.state.me?.status==='guest') {ctx.requestLogin();break;} await recognizeItem(item); break;
          case 'cancel-upload': requests.get(item.id)?.abort(); requests.delete(item.id); item.error='已取消等待，素材保留；伺服器已收到的工作不保證撤銷。'; await persist(); draw(); break;
          case 'remove': requests.get(item.id)?.abort(); requests.delete(item.id); active.items=active.items.filter(i=>i!==item); await persist(); draw(); break;
          case 'apply': {
            if(!item.checked||!item.editedText.trim()||active.readOnly)break;
            const raw=document.querySelector('#raw-text'), text=[raw.value,item.editedText].filter(Boolean).join('\n\n');
            if(text.length>20000)throw new Error('合併文字超過 20,000 字，請先精簡內容。');
            raw.value=text; window.MomentUI?.revealText();raw.dispatchEvent(new Event('input',{bubbles:true})); ctx.toast('已加入文字，仍須保存草稿並完成經歷確認。'); break;
          }
          case 'copy': if(item.checked&&!active.readOnly){await navigator.clipboard.writeText(item.editedText); ctx.toast('已複製校對文字；未建立人物或經歷。');} break;
        }
      } catch(error){ctx.toast(error.message);}
    });
    window.addEventListener('pagehide',()=>{capture();cancelRequests();stopRecording();});
    window.addEventListener('beforeunload',event=>{if(recordingSession){event.preventDefault();event.returnValue='';}});
  }
  async function awaitReady(){await Promise.all([...photoJobs]);}
  return {awaitReady,initialize,stopRecording,clearDraft,clearOwner,mount,capture,leave,bindDraft,discard,renderDrafts,keepLocal,preparePhoto,photoUploadError};
})();
