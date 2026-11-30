const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {examples, habitTitles, habitSchedule} = require('../app/static/onboarding-model.js');

// 直接載入目標與首次設定共用的日曆運算。
const source = fs.readFileSync(path.join(__dirname, '../app/static/goals.js'), 'utf8');
const dates = vm.runInNewContext(source + '\nGoalsUI', {document: {addEventListener() {}}});

test('六個範例各自帶入規格的三個習慣', () => {
  const expected = {
    '多益 800': ['背 20 個單字', '聽力 1 回', '做 10 題閱讀'],
    '日檢 N2': ['背 20 個單字', '文法 1 課', '聽力 10 分鐘'],
    '半馬完賽': ['跑步或快走 20 分鐘', '伸展 10 分鐘', '11 點前睡覺'],
    '減重 5 公斤': ['記錄今天吃了什麼', '走路 8000 步', '不喝含糖飲料'],
    '完成作品集': ['做 30 分鐘作品', '看 1 個參考案例', '寫下明天要做的一步'],
    '每週運動 3 次': ['運動 20 分鐘', '伸展 10 分鐘', '準備明天的運動衣'],
  };
  assert.deepEqual(examples, Object.keys(expected));
  for (const title of examples) {
    const habits = habitTitles(title, title);
    assert.deepEqual(habits, expected[title]);
    habits[0] = '自己的安排';
    assert.deepEqual(habitTitles(title, title), expected[title]);
  }
});

test('自填文字按自填範本產生習慣', () => {
  assert.deepEqual(habitTitles('日檢 N2', null), [
    '花 10 分鐘做 日檢 N2', '記下今天的進度', '為明天準備一件事',
  ]);
});

test('期限按日曆日跨年、閏日與夏令時間，排程包含起訖日', () => {
  assert.equal(dates.add('2023-12-31', 60), '2024-02-29');
  assert.equal(dates.add('2024-02-29', 90), '2024-05-29');
  assert.equal(dates.add('2026-03-07', 30), '2026-04-06');
  assert.deepEqual(Array.from(dates.allDays('2024-02-28', '2024-03-01')), [
    '2024-02-28', '2024-02-29', '2024-03-01',
  ]);
  assert.deepEqual(Array.from(dates.allDays('2024-02-29', '2024-02-29')), ['2024-02-29']);
  assert.throws(() => dates.allDays('2024-02-29', '2099-02-28'), /超過可編輯日期數/);
});

test('訪客保存摘要收合完整風險說明，並依登入能力顯示原文', () => {
  const app = fs.readFileSync(path.join(__dirname, '../app/static/app.js'), 'utf8');
  const fn = app.match(/function guestSaveNotice\(\).*?\n}/s)[0];
  for (const google of [false, true]) {
    const notice = {};
    const state = {me: {status: 'guest'}, capabilities: {google_login_available: google}};
    vm.runInNewContext(fn + ';guestSaveNotice();', {state, $: () => notice});
    assert.match(notice.innerHTML, /<details[^>]*>\s*<summary>已保存在這個瀏覽器。.*了解更多.*<\/summary>/);
    assert.match(notice.innerHTML, /清除Cookie或工作階段到期後可能無法取回/);
    assert.match(notice.innerHTML, google ? /可使用 Google 帳號保存世界/ : /目前未開放 Google 保存世界/);
  }
});

test('紀錄頁僅對目前帳號的待清理草稿顯示重試，清完後移除', async () => {
  const app = fs.readFileSync(path.join(__dirname, '../app/static/app.js'), 'utf8');
  const drafts = fs.readFileSync(path.join(__dirname, '../app/static/drafts.js'), 'utf8');
  const heading = app.match(/^function heading\(.*$/m)[0];
  const history = app.match(/function historyView\(\).*?\n}/s)[0];
  let saved = JSON.stringify([{owner: 'other-owner', id: 'other-draft'}]);
  const cleared = [];
  const state = {me: {owner_id: 'current-owner'}, world: {drafts: [], experiences: []}};
  const localStorage = {getItem: () => saved, setItem: (_key, value) => {saved = value;}};
  const MediaUI = {clearDraft: async (...args) => {cleared.push(args);}};
  const context = vm.createContext({window: {}, state, localStorage, MediaUI, URLSearchParams,
    location: {hash: '#history'}, esc: String, button: (action, label) => `<button data-action="${action}">${label}</button>`, link: (_route, label) => label, empty: String});
  vm.runInContext(drafts + ';const DraftsUI = window.DraftsUI; DraftsUI.initialize({state, toast() {}});'
    + heading + '\n' + history, context);
  const retry = /data-action="retry-draft-media-cleanup"/;
  const view = () => vm.runInContext('historyView()', context);
  assert.doesNotMatch(view(), retry);
  assert.doesNotMatch(view(), /YOUR LITTLE UNIVERSE/);
  saved = JSON.stringify([...JSON.parse(saved), {owner: 'current-owner', id: 'current-draft'}]);
  assert.match(view(), retry);
  const target = {removed: false, remove() {this.removed = true;}};
  await context.window.DraftsUI.handleClick('retry-draft-media-cleanup', target);
  assert.deepEqual(cleared, [['current-owner', 'current-draft']]);
  assert.equal(target.removed, true);
  assert.doesNotMatch(view(), retry);
});


test('每週運動只安排期間內的週一、三、五，其他範例維持每天', () => {
  const days = Array.from(dates.allDays('2026-10-29', '2026-11-04'));
  assert.deepEqual(habitSchedule('每週運動 3 次', days), {
    cycle:'week', weekdays:[0,2,4], dates:['2026-10-30','2026-11-02','2026-11-04'],
  });
  assert.deepEqual(habitSchedule('多益 800', days), {
    cycle:'month', weekdays:[0,1,2,3,4,5,6], dates:days,
  });
});

test('埋點跨重新載入保留落地時間，忽略其他 owner 和重複確認', async () => {
  const source = fs.readFileSync(path.join(__dirname, '../app/static/onboarding-metrics.js'), 'utf8');
  const calls = [];
  let saved;
  let now = 1000;
  function load() {
    return vm.runInNewContext(source + '\nwindow.OnboardingMetrics', {
      window:{},
      Date:{now:()=>now}, AbortSignal, crypto:{randomUUID:()=> 'session'},
      sessionStorage:{getItem:()=>saved ?? null, setItem:(_key,value)=>{saved=value;}},
      fetch:async (_url, options) => {
        calls.push(JSON.parse(options.body));
        if (calls.length === 1) throw new Error('offline');
        return {ok:true};
      },
    });
  }
  const initial = load();
  initial.landing();
  initial.start('owner', 'csrf');
  await new Promise(setImmediate);
  const restored = load();
  restored.firstConfirmed('different-owner', 'csrf');
  now = 31000;
  restored.firstConfirmed('owner', 'csrf');
  restored.firstConfirmed('owner', 'csrf');
  await new Promise(setImmediate);
  assert.deepEqual(calls, [
    {event:'landing', session_id:'session'},
    {event:'start', session_id:'session'},
    {event:'first_confirmed', session_id:'session', elapsed_ms:30000},
  ]);
});
