const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {test} = require('node:test');
const {runInNewContext} = require('node:vm');

const audioPath = resolve(__dirname, '../app/static/audio.js');
const music = name => ({
  approved: true,
  kind: 'music',
  url: `/static/audio/${name}-ai-v1.m4a`,
  loop_seconds: 12,
});

// 用隔離的音訊時鐘觀察實際請求、淡化及錄音前清理。
function fixture() {
  const requests = [], voices = [];
  const handlers = new Map();
  const redirects = new Map();
  const document = {
    hidden:false, querySelector:() => null,
    addEventListener:(name, event) => handlers.set(name, event),
  };
  class TestAudioContext {
    state = 'running';
    currentTime = 2;
    decodeAudioData = bytes => Promise.resolve({sampleRate:48000, length:800000, bytes});
    createBufferSource() {
      const source = {connect() {}, disconnect() {}, start() {}, stop(at) {this.stopAt = at;}};
      voices.push(source);
      return source;
    }
    createGain() {
      return {connect() {}, disconnect() {}, gain:{cancelScheduledValues() {}, setValueAtTime() {}, linearRampToValueAtTime() {}}};
    }
  }
  class TestAudio {
    addEventListener() {}
    removeEventListener() {}
    play() {return Promise.resolve();}
    pause() {}
  }
  const window = {AudioContext:TestAudioContext, addEventListener() {}, setTimeout(fn) {queueMicrotask(fn);}};
  const fetch = url => {
    requests.push(url);
    return redirects.get(url) ?? Promise.resolve({ok:true, arrayBuffer:() => Promise.resolve(url)});
  };
  runInNewContext(readFileSync(audioPath, 'utf8'), {
    window, document, fetch, Audio:TestAudio, localStorage:{getItem:() => null, setItem() {}},
  });
  const player = window.WorldAudio;
  player.configure({assets: {
    login: music('login'),
    world: music('world'),
    journal: music('journal'),
    memory: music('memory'),
    'ui-tap': {approved: true, kind: 'sound', url: '/static/audio/ui-tap-v1.m4a'},
  }});
  handlers.get('keydown')();
  return {player, requests, voices, redirects, document, handlers};
}
const flush = () => new Promise(resolve => setImmediate(resolve));

test('四種場景以實際路由及目標狀態選曲，重複路由沿用音軌', async () => {
  const {player, requests, voices} = fixture();
  player.set('music', true); await flush();
  const cases = [
    ['welcome','login'],['login','login'],['profile','login'],['intro','login'],['tutorial','login'],['birth','login'],['start/bio','login'],
    ['start/goal','world'],['start/deadline','world'],['start/habits','world'],
    ['world','world'],['goal-new','world'],['goal/abc','world','active'],
    ['record','journal'],['review/id','journal'],['private-notes','journal'],['history','journal'],['media-sources/id','journal'],
    ['people','memory'],['theater','memory'],['connections','memory'],['persons/a','memory'],['source/a/b','memory'],
    ['goal/a','memory','completed'],['goal/b','memory','awaiting_review'],['goal/c','world','ended'],
  ];
  for (const [path,track,status] of cases) {
    player.route(path,status); await flush();
    assert.equal(voices.at(-1).buffer.bytes, music(track).url, path);
    assert.equal(voices.at(-1).loopEnd, 12);
  }
  assert.deepEqual(requests, ['login', 'world', 'journal', 'memory'].map(name => music(name).url));
  const count = voices.length;
  player.route('goals'); await flush();
  assert.equal(voices.length, count);
});

test('錄音前淡出並停止音源，保留音效偏好且舊結束事件不能喚回音樂', async () => {
  const {player, voices} = fixture();
  player.route('record'); player.set('music', true); player.set('sound', true); await flush();
  const firstVoice = voices.at(-1);
  const first = player.beginRecording();
  assert.ok(Math.abs(firstVoice.stopAt - 2.28) < 1e-9);
  await first.ready;
  first.silence(); assert.equal(firstVoice.stopAt,0);
  assert.equal(await player.play('ui-tap'), true);
  player.route('people'); await flush(); assert.equal(voices.length,1);
  const second = player.beginRecording(); first.end(); await flush(); assert.equal(voices.length,1);
  second.end(); await flush(); assert.equal(voices.at(-1).buffer.bytes,music('memory').url);
  const third = player.beginRecording(); player.set('music',false); third.end(); await flush();
  assert.equal(voices.length,2);
});

test('錄音或隱藏頁面會取消等待中的解碼，回到前景仍等待錄音結束', async () => {
  const {player, voices, document, redirects, handlers} = fixture();
  let finishFetch;
  redirects.set(music('journal').url, new Promise(resolve => {finishFetch = resolve;}));
  player.route('record'); player.set('music',true);
  const recording = player.beginRecording();
  finishFetch({ok:true,arrayBuffer:() => Promise.resolve(music('journal').url)});
  await flush(); assert.equal(voices.length,0);
  document.hidden = true; handlers.get('visibilitychange')();
  recording.end(); await flush(); assert.equal(voices.length,0);
  document.hidden = false; handlers.get('visibilitychange')();
  await flush(); assert.equal(voices.length,1);
});
