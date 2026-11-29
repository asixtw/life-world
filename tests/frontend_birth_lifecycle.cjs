/* 對實際 birth.js 操作確定性 DOM／計時替身；不冒充瀏覽器畫面驗收。 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../app/static/birth.js'), 'utf8');

function setup(reduced = false, home = false, saved = new Map()) {
  const callbacks = [], timers = [], sounds = [];
  const egg = {disabled: false, attributes: {}, addEventListener: (_, fn) => callbacks.push(fn), setAttribute(name, value) {this.attributes[name] = value;}};
  const status = {textContent: '', focus() {}}, lumi = {hidden: true}, enter = {hidden: true, focused: 0, focus() {this.focused++;}};
  const children = {'[data-birth-egg]': egg, '[data-birth-status]': status, '[data-birth-lumi]': lumi, '[data-birth-enter]': enter};
  if (home) delete children['[data-birth-enter]'];
  children['.hero-copy h2'] = {};
  children['.birth-prompt'] = {};
  const stage = saved.get('lifeworld:home-hatch:synthetic-owner');
  const root = {dataset: {stage: ['1', '2'].includes(stage) ? stage : '0'}, isConnected: true, querySelector: name => children[name]};
  const window = {matchMedia: () => ({matches: reduced}), setTimeout: (fn, ms) => {timers.push({fn, ms});}, WorldAudio: {play: event => sounds.push(event)}};
  const localStorage = {getItem: key => saved.get(key), setItem: (key,value) => saved.set(key,value)};
  vm.runInNewContext(source, {window, localStorage, document: {querySelector: () => root}, fetch: () => {throw new Error('孵化不得呼叫 API');}});
  window.BirthUI.mount('synthetic-owner');
  return {api: window.BirthUI, root, egg, status, lumi, enter, timers, sounds,
    click: () => callbacks.forEach(fn => fn()),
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

test('首頁三段孵化可接續，完成後不重播，標記依 owner 隔離', () => {
  const saved = new Map();
  const h = setup(true, true, saved);
  const owner = 'synthetic-owner';
  const message = '今天也一起完成一件事吧。';
  h.api.prepareHome(owner);
  assert.match(h.api.homeView(owner, '<span>Lumi</span>', message), /data-stage="0"/);
  h.click();
  assert.equal(h.lumi.hidden, true);
  assert.deepEqual(h.sounds, ['egg-fine']);
  const reloaded = setup(true, true, saved);
  assert.match(reloaded.api.homeView(owner, '<span>Lumi</span>', message), /data-stage="1"/);
  assert.match(reloaded.api.view('<span>Lumi</span>', owner), /data-stage="1"/);
  reloaded.click(); reloaded.tick(); reloaded.click();
  assert.equal(saved.get('lifeworld:home-hatch:' + owner), '2');
  assert.equal(reloaded.lumi.hidden, true);
  reloaded.tick();
  assert.equal(reloaded.lumi.hidden, false);
  assert.equal(reloaded.egg.hidden, true);
  assert.equal(reloaded.status.textContent, '你好，我是 Lumi。從現在起，我們一起慢慢走。');
  assert.deepEqual(reloaded.sounds, ['egg-deep', 'first-hatch']);
  const hatched = setup(true, true, saved).api.homeView(owner, '<span>Lumi</span>', message);
  assert.match(hatched, /<p>今天也一起完成一件事吧。<\/p>/);
  assert.doesNotMatch(hatched, /data-birth-egg/);
  assert.doesNotMatch(h.api.homeView('another-owner', '<span>Lumi</span>', message), /data-birth-egg/);
});
