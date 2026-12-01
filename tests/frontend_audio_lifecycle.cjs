/* 直接執行產品 audio.js；Audio／頁面事件為明示替身，非原生解碼或人工聽審。 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../app/static/audio.js'), 'utf8');
const manifest = {assets: Object.fromEntries([
  ['login', 'music'], ['world', 'music'], ['journal', 'music'], ['memory', 'music'],
  ['ui-tap', 'sound'], ['experience-confirmed', 'sound'], ['first-hatch', 'sound'],
].map(([event, kind]) => [event, {kind, approved: true, url: `/static/audio/${event}${kind === 'music' ? '-ai-v1.m4a' : '.wav'}`,
  ...(kind === 'music' && {loop_seconds: 19, loop_samples: 912000}),
}]))};

function setup(saved = null, {webAudio = false, deferDecode = false, deferResume = false} = {}) {
  const tracks = [], listeners = new Map(), pageListeners = new Map(), writes = [];
  let delayed = false, constructorFailure = false;
  const document = {hidden: false, querySelector: () => null,
    addEventListener: (name, listener) => listeners.set(name, listener)};
  const frames = new Map();
  let frameId = 0;
  const window = {
    addEventListener: (name, listener) => pageListeners.set(name, listener),
    requestAnimationFrame: listener => {frames.set(++frameId, listener); return frameId;},
    cancelAnimationFrame: id => frames.delete(id),
  };
  class Audio {
    constructor(url) {
      if (constructorFailure) throw new Error('synthetic constructor failure');
      this.currentTime = 0; this.duration = 20;
      this.src = url; this.paused = true; this.listeners = new Map(); tracks.push(this);
    }
    play() {
      this.paused = false;
      if (!delayed) return Promise.resolve();
      return new Promise((resolve, reject) => {this.resolve = resolve; this.reject = reject;});
    }
    pause() {this.paused = true;}
    removeAttribute(name) {if (name === 'src') this.src = '';}
    load() {this.paused = true;}
    addEventListener(name, listener) {this.listeners.set(name, listener);}
    removeEventListener(name) {this.listeners.delete(name);}
    emit(name) {this.listeners.get(name)?.();}
  }
  const fetched = [], contexts = [], sources = [], decodes = [], resumes = [], gains = [];
  if (webAudio) window.AudioContext = class {
    constructor() {
      this.currentTime = 0; this.state = 'suspended'; this.destination = {};
      contexts.push(this);
    }
    resume() {
      if (!deferResume) {this.state = 'running'; return Promise.resolve();}
      return new Promise(resolve => resumes.push(() => {this.state = 'running'; resolve();}));
    }
    decodeAudioData(data) {
      const buffer = {url: data, duration: 20, sampleRate: 48000, length: 960000};
      if (!deferDecode) return Promise.resolve(buffer);
      return new Promise(resolve => decodes.push(() => resolve(buffer)));
    }
    createBufferSource() {
      const source = {
        starts: [], stops: [], start(...args) {this.starts.push(args);},
        stop(when) {this.stops.push(when);},
        connect(gain) {this.gain = gain;}, disconnect() {this.disconnected = true;},
      };
      sources.push(source);
      return source;
    }
    createGain() {
      const automation = [];
      const node = {automation, connect() {}, disconnect() {}, gain: {
        cancelScheduledValues: (...args) => automation.push(['cancel', ...args]),
        setValueAtTime: (...args) => automation.push(['set', ...args]),
        linearRampToValueAtTime: (...args) => automation.push(['ramp', ...args]),
      }};
      gains.push(node);
      return node;
    }
  };
  vm.runInNewContext(source, {window, document, Audio, Set, localStorage: {
    getItem: () => JSON.stringify(saved), setItem: (_, value) => writes.push(JSON.parse(value)),
  }, fetch: async url => {
    fetched.push(url);
    return {ok: true, arrayBuffer: async () => url};
  }});
  const api = window.WorldAudio;
  api.configure(manifest);
  return {api, tracks, writes, document, fetched, contexts, sources, decodes, resumes, gains,
    frame: now => {
      const pending = [...frames.values()];
      frames.clear();
      for (const listener of pending) listener(now);
    },
    delay: () => {delayed = true;}, failConstructor: () => {constructorFailure = true;},
    gesture: () => listeners.get('pointerdown')?.({pointerType: 'mouse'}),
    touch: name => listeners.get(name)?.({pointerType: 'touch'}),
    visibility: hidden => {document.hidden = hidden; listeners.get('visibilitychange')?.();},
    page: name => pageListeners.get(name)?.({persisted: true}),
  };
}
const flush = () => new Promise(resolve => setImmediate(resolve));

test('預設不播；已保存偏好在第一次手勢前也不自動播', async () => {
  const fresh = setup(); assert.equal(await fresh.api.play('ui-tap'), false);
  const h = setup({sound: true, music: true}); h.api.route('world');
  assert.equal(h.tracks.length, 0); h.gesture(); await flush();
  assert.equal(h.tracks.length, 1); assert.match(h.tracks[0].src, /world-ai-v1\.m4a$/);
});
test('關閉音效立即停止所有在播音效，音樂不受影響', async () => {
  const h = setup(); h.api.set('music', true); h.gesture(); h.api.set('sound', true);
  await h.api.play('first-hatch'); await h.api.play('ui-tap'); h.api.set('sound', false);
  assert.equal(h.tracks[0].paused, false); assert.ok(h.tracks.slice(1).every(a => a.paused));
});
test('音效 pending 後停用，晚到成功不可留下聲音', async () => {
  const h = setup(); h.api.set('sound', true); h.delay(); const result = h.api.play('ui-tap');
  h.api.set('sound', false); h.tracks[0].paused = false; h.tracks[0].resolve();
  assert.equal(await result, false); assert.equal(h.tracks[0].paused, true);
});
test('音樂 pending 後停用，晚到成功不可留下聲音', async () => {
  const h = setup(); h.delay(); h.gesture(); h.api.set('music', true); const result = h.api.play('login');
  h.api.set('music', false); h.tracks[0].paused = false; h.tracks[0].resolve();
  assert.equal(await result, false); assert.equal(h.tracks[0].paused, true);
});
test('路由切換停止舊 BGM，舊 Promise 不影響新場景', async () => {
  const h = setup(); h.delay(); h.api.set('music', true); h.gesture();
  h.api.route('world'); assert.equal(h.tracks.length, 2); assert.equal(h.tracks[0].paused, true);
  h.tracks[0].paused = false; h.tracks[0].resolve(); await flush();
  assert.equal(h.tracks[0].paused, true); assert.equal(h.tracks[1].paused, false);
  h.tracks[1].resolve(); await flush();
});
test('自動播放拒絕後，下次手勢可重試同場景', async () => {
  const h = setup(); h.delay(); h.api.set('music', true); h.gesture();
  h.tracks[0].reject(new Error('synthetic autoplay rejection')); await flush();
  h.gesture(); assert.equal(h.tracks.length, 2); h.tracks[1].resolve(); await flush();
});
test('重複手勢或路由不建立重疊 BGM', async () => {
  const h = setup(); h.delay(); h.api.set('music', true); h.gesture();
  for (let i = 0; i < 100; i++) {h.gesture(); h.api.route('welcome');}
  assert.equal(h.tracks.length, 1); h.tracks[0].resolve(); await flush();
});
test('背景頁停所有音軌，回前景只恢復目前場景 BGM', async () => {
  const h = setup(); h.api.set('music', true); h.gesture(); h.api.set('sound', true);
  await h.api.play('first-hatch'); h.visibility(true);
  assert.ok(h.tracks.every(a => a.paused)); assert.equal(await h.api.play('ui-tap'), false);
  h.api.route('world'); assert.equal(h.tracks.length, 2); h.visibility(false); await flush();
  assert.equal(h.tracks.length, 3); assert.match(h.tracks[2].src, /world-ai-v1\.m4a$/);
});
test('pagehide 清理，pageshow 不重播音效也不繞過使用者停用', async () => {
  const h = setup(); h.api.set('music', true); h.gesture(); h.api.set('sound', true);
  await h.api.play('first-hatch'); h.page('pagehide'); assert.ok(h.tracks.every(a => a.paused));
  h.api.set('music', false); h.page('pageshow'); assert.equal(h.tracks.length, 2);
});
test('返回頁面只恢復一條 BGM，重複可見事件不重疊', async () => {
  const h = setup(); h.api.set('music', true); h.gesture(); h.api.set('sound', true);
  await h.api.play('first-hatch'); h.visibility(true); h.page('pagehide'); h.api.route('goal-new');
  h.visibility(false); assert.equal(h.tracks.length, 2);
  h.page('pageshow'); h.visibility(false); h.page('pageshow'); await flush();
  assert.equal(h.tracks.length, 3); assert.match(h.tracks[2].src, /world-ai-v1\.m4a$/);
  assert.equal(h.tracks.filter(a => !a.paused).length, 1);
});
test('新場景 BGM 缺失時停止舊場景，保留無聲退路', async () => {
  const h = setup(); h.api.configure({assets: {login: manifest.assets.login}});
  h.api.set('music', true); h.gesture(); await flush();
  h.api.route('world'); assert.equal(h.tracks.length, 1);
  h.frame(0); h.frame(300); assert.equal(h.tracks[0].paused, true);
});
test('素材撤銷立即停止已播與 pending 音軌', async () => {
  const h = setup(); h.api.set('sound', true); h.delay(); const result = h.api.play('ui-tap');
  h.api.configure({assets: {}}); assert.equal(h.tracks[0].paused, true);
  h.tracks[0].resolve(); assert.equal(await result, false);
});
test('非核准、外站與不合法 manifest 不可播放且不拋例外', async () => {
  const h = setup(); h.api.set('sound', true);
  assert.doesNotThrow(() => h.api.configure({assets: {null: null, foreign: {approved: true, kind: 'sound', url: 'https://example.invalid/a.wav'}, bad: {approved: true, kind: 'sound', url: '/static/audio/../secret.wav'}, no: {approved: false, kind: 'sound', url: '/static/audio/a.wav'}}}));
  for (const event of ['null', 'foreign', 'bad', 'no', 'toString']) assert.equal(await h.api.play(event), false);
  assert.equal(h.tracks.length, 0);
});
test('自然結束與媒體錯誤都釋放音訊來源', async () => {
  const h = setup(); h.api.set('sound', true); await h.api.play('ui-tap');
  h.tracks[0].emit('ended'); assert.equal(h.tracks[0].src, '');
  await h.api.play('first-hatch'); h.tracks[1].emit('error'); assert.equal(h.tracks[1].src, '');
});
test('快速連點音效有並發上限，停用後全部釋放', async () => {
  const h = setup(); h.api.set('sound', true);
  for (let i = 0; i < 100; i++) await h.api.play('ui-tap');
  assert.ok(h.tracks.filter(a => !a.paused).length <= 8);
  h.api.set('sound', false); assert.ok(h.tracks.every(a => a.paused && a.src === ''));
});
test('播放／建構失敗不拋到產品操作', async () => {
  const h = setup(); h.api.set('sound', true); h.failConstructor();
  assert.equal(await h.api.play('ui-tap'), false);
});
test('成功回執保留去重，偏好儲存不包含 owner 或回執', async () => {
  const h = setup(); h.api.set('sound', true);
  h.api.feedback('/drafts/synthetic/confirm', 'POST', {experience_id: 'synthetic-receipt'}, 'synthetic-owner');
  h.api.feedback('/drafts/synthetic/confirm', 'POST', {experience_id: 'synthetic-receipt'}, 'synthetic-owner');
  h.api.feedback('/drafts/synthetic/confirm', 'GET', {experience_id: 'different'}, 'synthetic-owner');
  assert.equal(h.tracks.length, 1); assert.deepEqual(h.writes, [{sound: true, music: false}]);
});

test('核准清單指向現存的 v1 音效與 AI v1 音樂', () => {
  const approved = require('../app/static/audio-approved.json').assets;
  for (const event of ['ui-tap', 'draft-saved', 'experience-confirmed', 'first-hatch',
    'goal-completed', 'egg-fine', 'egg-deep', 'login', 'world', 'journal', 'memory']) {
    assert.equal(approved[event].approved, true);
    const version = approved[event].kind === 'music' ? 'ai-v1' : 'v1';
    assert.equal(approved[event].url, `/static/audio/${event}-${version}.m4a`);
    assert.ok(fs.existsSync(path.join(__dirname, '../app', approved[event].url)));
  }
});

test('無 AudioContext 時用原生循環，只有播放及關閉時淡化', async () => {
  const h = setup({music: true});
  assert.equal(await h.api.play('login'), false);
  h.gesture();
  await flush();
  const audio = h.tracks[0];
  assert.equal(audio.loop, true);
  h.frame(0);
  h.frame(900);
  const steady = audio.volume;
  assert.ok(steady > 0);
  audio.currentTime = 19.99;
  h.frame(1000);
  assert.equal(audio.volume, steady);
  audio.currentTime = 0;
  h.frame(1100);
  assert.equal(audio.volume, steady);
  h.api.set('music', false);
  h.frame(1200);
  h.frame(1500);
  assert.equal(audio.paused, true);
  assert.equal(audio.src, '');
  h.gesture();
  assert.equal(h.tracks.length, 1);
});

test('Web Audio 在手勢後啟動，使用指定接點且循環不重排音量', async () => {
  const h = setup({music: true}, {webAudio: true});
  assert.equal(h.contexts.length, 0);
  h.gesture();
  assert.equal(await h.api.play('login'), true);
  const [context] = h.contexts;
  const [source] = h.sources;
  assert.equal(h.tracks.length, 0);
  assert.equal(source.loop, true);
  assert.equal(source.loopStart, 0);
  assert.equal(source.loopEnd, 19);
  assert.deepEqual(source.starts, [[0, 0]]);
  const automation = [...h.gains[0].automation];
  assert.ok(automation.some(([kind, value]) => kind === 'ramp' && value > 0));
  context.currentTime = 19;
  h.frame(19000);
  h.gesture();
  assert.equal(await h.api.play('login'), true);
  assert.equal(h.sources.length, 1);
  assert.deepEqual(h.gains[0].automation, automation);
});

test('保存的音樂偏好在首次放開觸控後啟用', async () => {
  const h = setup({music: true}, {webAudio: true});
  h.touch('pointerdown');
  assert.equal(h.contexts.length, 0);
  h.touch('pointerup');
  assert.equal(await h.api.play('login'), true);
  assert.equal(h.contexts.length, 1);
});

test('Web Audio 換場等新曲完成再交疊淡化，重返場景沿用解碼快取', async () => {
  const h = setup({music: true}, {webAudio: true, deferDecode: true});
  h.gesture();
  await flush();
  h.decodes[0]();
  assert.equal(await h.api.play('login'), true);
  const [context] = h.contexts;
  context.currentTime = 5;
  h.api.route('world');
  await flush();
  const [login] = h.sources;
  assert.deepEqual(login.stops, []);
  h.decodes[1]();
  assert.equal(await h.api.play('world'), true);
  const [out, incoming] = h.gains.map(gain => gain.automation.at(-1));
  assert.deepEqual(out, ['ramp', 0, login.stops[0]]);
  assert.equal(incoming[0], 'ramp');
  assert.ok(incoming[1] > 0);
  assert.equal(incoming[2], out[2]);
  assert.ok(out[2] - 5 >= 1 && out[2] - 5 <= 1.5);
  login.onended();
  assert.equal(login.disconnected, true);
  h.api.route('welcome');
  assert.equal(await h.api.play('login'), true);
  assert.equal(h.contexts.length, 1);
  assert.equal(h.sources.length, 3);
  assert.deepEqual(h.fetched, ['/static/audio/login-ai-v1.m4a', '/static/audio/world-ai-v1.m4a']);
});

test('Web Audio 停用淡出後停止，重新勾選沿用快取與單一 AudioContext', async () => {
  const h = setup({music: true, sound: true}, {webAudio: true});
  h.gesture();
  assert.equal(await h.api.play('login'), true);
  h.contexts[0].currentTime = 3;
  h.api.toggleMaster();
  assert.equal(h.api.preferences.music, false);
  const [source] = h.sources;
  assert.ok(source.stops[0] > 3 && source.stops[0] <= 3.5);
  assert.deepEqual(h.gains[0].automation.at(-1), ['ramp', 0, source.stops[0]]);
  source.onended();
  h.api.toggleMaster();
  assert.equal(h.api.preferences.sound, true);
  assert.equal(h.api.preferences.music, false);
  assert.equal(await h.api.play('login'), false);
  h.api.set('music', true);
  assert.equal(await h.api.play('login'), true);
  assert.equal(h.sources.length, 2);
  assert.equal(h.contexts.length, 1);
  assert.equal(h.fetched.length, 1);
  h.visibility(true);
  assert.equal(h.sources[1].disconnected, true);
  assert.ok(h.sources[1].stops.includes(0));
  h.visibility(false);
  assert.equal(await h.api.play('login'), true);
  h.page('pagehide');
  assert.equal(h.sources[2].disconnected, true);
});

test('Web Audio 在換場途中靜音，交疊的兩首都從目前音量淡出', async () => {
  const h = setup({music: true, sound: true}, {webAudio: true});
  h.gesture();
  assert.equal(await h.api.play('login'), true);
  h.contexts[0].currentTime = 5;
  h.api.route('world');
  assert.equal(await h.api.play('world'), true);
  h.contexts[0].currentTime = 5.3;
  h.api.toggleMaster();
  const [out, incoming] = h.sources;
  assert.ok(out.stops[0] > out.stops[1]);
  assert.equal(out.stops[1], incoming.stops[0]);
  assert.ok(out.stops[1] > 5.3);
  for (const {automation} of h.gains) {
    assert.equal(automation.at(-2)[0], 'set');
    assert.ok(automation.at(-2)[1] > 0);
    assert.deepEqual(automation.at(-1), ['ramp', 0, out.stops[1]]);
  }
});

test('Web Audio 場景與清單已失效時，晚到的解碼不會建立音源', async () => {
  const h = setup({music: true}, {webAudio: true, deferDecode: true});
  h.gesture();
  const login = h.api.play('login');
  await flush();
  h.api.route('world');
  const world = h.api.play('world');
  await flush();
  h.decodes[0]();
  assert.equal(await login, false);
  assert.equal(h.sources.length, 0);
  h.api.configure({assets: {}});
  h.decodes[1]();
  assert.equal(await world, false);
  assert.equal(h.sources.length, 0);
});

test('Web Audio 關閉後晚到的 resume 不會載入歌曲', async () => {
  const h = setup({music: true}, {webAudio: true, deferResume: true});
  h.gesture();
  const pending = h.api.play('login');
  h.api.set('music', false);
  h.resumes[0]();
  assert.equal(await pending, false);
  assert.equal(h.sources.length, 0);
  assert.equal(h.fetched.length, 0);
});
