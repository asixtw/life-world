/* 對實際 birth.js 操作確定性 DOM／計時替身；不冒充瀏覽器畫面驗收。 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../app/static/birth.js'), 'utf8');

const owner = 'synthetic-owner';
const key = 'lifeworld:home-hatch:' + owner;

function setup(reduced = false, saved = new Map()) {
  const eggClicks = [], enterClicks = [], timers = [], sounds = [];
  const egg = {disabled: false, addEventListener: (_, fn) => eggClicks.push(fn), setAttribute() {}};
  const status = {}, greeting = {}, lumi = {hidden: true};
  const enter = {hidden: true, focused: 0, focus() {this.focused++;},
    addEventListener: (_, fn) => enterClicks.push(fn)};
  const children = {'[data-birth-egg]': egg, '[data-birth-status]': status, '[data-birth-lumi]': lumi,
    '[data-birth-enter]': enter, '#birth-title': {}, '.birth-prompt': greeting, '[data-birth-progress]': {}};
  const stored = saved.get(key);
  const stage = {1: '1', 2: '2', revealed: '3', done: '3'}[stored] ?? '0';
  const root = {dataset: {stage, revealed: String(stage === '3')}, isConnected: true, querySelector: name => children[name]};
  const window = {matchMedia: () => ({matches: reduced}), setTimeout: (fn, ms) => {timers.push({fn, ms});}, WorldAudio: {play: event => sounds.push(event)}};
  const localStorage = {getItem: key => saved.get(key), setItem: (key,value) => saved.set(key,value)};
  vm.runInNewContext(source, {window, localStorage, document: {querySelector: () => root}, fetch: () => {throw new Error('孵化不得呼叫 API');}});
  window.BirthUI.mount(owner);
  return {api: window.BirthUI, root, egg, greeting, lumi, enter, timers, sounds,
    click: () => eggClicks.forEach(fn => fn()),
    enterWorld: () => enterClicks.forEach(fn => fn()),
    tick: () => timers.shift()?.fn(),
  };
}

for (const reduced of [false, true]) test(`三次明確輸入、動畫鎖與最終聲音：reduced=${reduced}`, () => {
  const h = setup(reduced);
  for (let stage = 1; stage <= 3; stage++) {
    h.click(); assert.equal(h.root.dataset.stage, String(stage)); assert.equal(h.egg.disabled, true);
    for (let i = 0; i < 100; i++) h.click();
    assert.equal(h.root.dataset.stage, String(stage)); assert.equal(h.timers.length, 1);
    assert.equal(h.timers[0].ms, reduced ? 250 : 650); assert.equal(h.enter.hidden, true);
    assert.deepEqual(h.sounds, ['egg-fine', 'egg-deep'].slice(0, stage)); h.tick();
    if (stage < 3) {assert.equal(h.egg.disabled, false); assert.equal(h.lumi.hidden, true);}
  }
  assert.equal(h.enter.hidden, false); assert.equal(h.lumi.hidden, false); assert.equal(h.enter.focused, 1);
  assert.deepEqual(h.sounds, ['egg-fine', 'egg-deep', 'first-hatch']); h.click(); assert.equal(h.timers.length, 0);
});
test('相同 DOM 重複 mount 不重綁、不重複播孵化聲或移動焦點', () => {
  const h = setup(); h.api.mount(); h.api.mount();
  for (let stage = 1; stage <= 3; stage++) {h.click(); assert.equal(h.timers.length, 1); h.tick();}
  assert.deepEqual(h.sounds, ['egg-fine', 'egg-deep', 'first-hatch']); assert.equal(h.enter.focused, 1);
  h.api.mount(); h.click(); assert.equal(h.timers.length, 0);
});
test('離開孵化頁後，舊計時器不可揭露、移焦或播放', () => {
  const h = setup(); h.click(); h.tick(); h.click(); h.tick(); h.click();
  h.root.isConnected = false; h.tick();
  assert.equal(h.enter.hidden, true); assert.equal(h.lumi.hidden, true);
  assert.equal(h.enter.focused, 0); assert.deepEqual(h.sounds, ['egg-fine', 'egg-deep']);
});
test('既有顯示保留可讀狀態、三階段按鈕與美術 fallback 標記', () => {
  const h = setup(); const html = h.api.view('<span>合成 Lumi</span>');
  assert.doesNotMatch(html, /A NEW BEGINNING/);
  assert.match(html, /aria-live="polite"/); assert.match(html, /type="button"/);
  assert.match(html, /data-birth-enter hidden/); assert.match(html, /data-birth-lumi hidden/);
  for (const stage of ['rest', 'fine', 'deep', 'open']) assert.match(html, new RegExp(`/static/art/design-v1/egg-${stage}-512[.]png`));
  assert.equal((html.match(/data-egg-art/g) || []).length, 4);
});

test('獨立孵化可接續，走進世界才標完成，進度依 owner 隔離', () => {
  const saved = new Map();
  const h = setup(true, saved);
  h.api.prepare(owner);
  assert.match(h.api.view('<span>Lumi</span>', owner), /data-stage="0"/);
  assert.equal(h.api.pending(owner), true);
  assert.equal(h.api.pending('another-owner'), false);
  h.enterWorld();
  assert.equal(saved.get(key), 'pending');
  h.click();
  assert.equal(h.lumi.hidden, true);
  assert.deepEqual(h.sounds, ['egg-fine']);
  const reloaded = setup(true, saved);
  assert.match(reloaded.api.view('<span>Lumi</span>', owner), /data-stage="1"/);
  reloaded.click(); reloaded.tick(); reloaded.click();
  assert.equal(saved.get(key), '2');
  assert.equal(reloaded.lumi.hidden, true);
  reloaded.tick();
  assert.equal(reloaded.lumi.hidden, false);
  assert.equal(reloaded.egg.hidden, true);
  assert.equal(reloaded.greeting.textContent, '你好，我是 Lumi。從現在起，我們一起慢慢走。');
  assert.deepEqual(reloaded.sounds, ['egg-deep', 'first-hatch']);
  assert.equal(saved.get(key), 'revealed');
  const hatched = setup(true, saved);
  const html = hatched.api.view('<span>Lumi</span>', owner);
  assert.match(html, /data-stage="3" data-revealed="true"/);
  assert.doesNotMatch(html, /data-birth-enter hidden|data-birth-lumi hidden/);
  assert.deepEqual(hatched.sounds, []);
  assert.equal(hatched.api.pending(owner), true);
  hatched.enterWorld();
  assert.equal(saved.get(key), 'done');
  assert.equal(hatched.api.pending(owner), false);
  // 已開啟的舊分頁仍可能觸發輸入，不能覆寫另一頁已完成的狀態。
  reloaded.api.prepare(owner);
  assert.equal(saved.get(key), 'done');
});
