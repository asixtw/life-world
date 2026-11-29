'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.join(__dirname, '..', 'app', 'static');
const today = require(path.join(root, 'today.js'));
global.TodayUI = today;
global.window = {};
global.document = {addEventListener() {}};
require(path.join(root, 'experience_quantity.js'));
global.QuantityUI = window.QuantityUI;
const celebrationPath = path.join(root, 'celebrate.js');
const celebration = require(celebrationPath);

const goal = {id: 'goal-1', actions: [{id: 'a', title: '閱讀'}, {id: 'b', title: '整理'}, {id: 'c', title: '分享'}]};
const world = {
  today_done_action_ids: ['a', 'a', 'c', 'other-goal'],
  streak: {current: 1},
  goals: [goal],
  experiences: [{id: 'experience-1', goal_id: 'goal-1',
    contributions: [{action_id: 'a', quantity: '0.250000'}]}],
};
const receipt = {experience_id: 'experience-1'};
assert.equal(today.completed(goal, world), 2);
assert.equal(today.completed(goal, {}), 0);
assert.equal(today.completed(null, world), 0);
assert.deepEqual(today.repairCopy('2026-01-07', 4), {
  message: '1/7 沒有紀錄。3 天內補記，可以保住 4 天連續。',
  button: '補記 1/7',
});
assert.deepEqual(celebration.copy(world, receipt, goal), {
  title: '第一天！', detail: '閱讀 +0.25 · 今天 2/3',
});
assert.deepEqual(celebration.copy({...world, streak: {current: 3}, goals: []}, receipt, goal), {
  title: '連續 3 天', detail: '今天 2/3',
});
const pending = {...world, goals: [{...goal, pending_contributions: [
  {experience_id: 'experience-1', action_id: 'b', quantity: '0.5'},
]}]};
assert.equal(celebration.copy(pending, receipt, goal).detail, '閱讀 +0.25 · 整理 +0.5 · 今天 2/3');

const values = new Map();
const storage = {getItem: key => values.get(key), setItem: (key, value) => values.set(key, value)};
assert.equal(celebration.claimDisplay('reward-1', storage), true);
assert.equal(celebration.claimDisplay('reward-1', storage), false);
delete require.cache[require.resolve(celebrationPath)];
assert.equal(require(celebrationPath).claimDisplay('reward-1', storage), false);
assert.equal(celebration.claimDisplay('reward-2', storage), true);
assert.equal(celebration.claimDisplay(null, storage), false);


global.mapHomeHabitOverview = require(path.join(root, 'home-habits.js')).mapHomeHabitOverview;
global.GoalsUI = {open: item => item.status === 'active'};
global.BirthUI = {pending: () => false, homeView: (_owner, portrait, message) => portrait + message};
global.esc = String;
global.link = (route, title) => `<a href="#${route}">${title}</a>`;
const home = today.view({
  ...world,
  lumi: {mood: 'missing_you', message: '好幾天沒見了，我在這裡等你。記一筆就好。'},
  streak: {...world.streak, freezes_left: 1, repairable_dates: ['2026-12-01'],
    repairable_streaks: {'2026-12-01': 4}},
  goals: [{...goal, status: 'active', title: '目標',
    actions: goal.actions.map(action => ({...action, progress: '0.25', target: '4', unit: '次'}))}],
}, 'owner-1');
assert.match(home, /今天 2\/3/);
assert.match(home, /today-lumi--missing_you/);
assert.match(home, /你可以暫時離開，但你的世界永遠歡迎你回來。/);
assert.match(home, /\/static\/art\/room-v1\/room-furnished-v1[.]webp/);
assert.match(home, /\/static\/art\/design-v1\/lumi-quiet-512[.]png/);
assert.match(today.portrait('calm'), /lumi-idle-512[.]png/);
assert.match(today.portrait('happy'), /lumi-welcome-512[.]png/);
assert.match(today.portrait('celebrate'), /lumi-celebrate-512[.]png/);
const firstVisit = {
  ...world,
  goals: [{...goal, status: 'active', actions: goal.actions.map(action => ({...action, target: '4'}))}],
  streak: {current: 0, last_record_date: null, repairable_dates: []},
  today_done_action_ids: [],
  experiences: [],
};
const firstTip = /點一下完成今天的第一次紀錄/;
assert.match(today.view(firstVisit, 'owner-1'), firstTip);
assert.doesNotMatch(today.view({...firstVisit, experiences: world.experiences}, 'owner-1'), firstTip);
assert.match(home, /data-quick-action="b"/);
assert.equal([...home.matchAll(/✓ 已完成/g)].length, 2);
assert.match(home, /12\/1 沒有紀錄。3 天內補記，可以保住 4 天連續。/);
assert.match(home, /#record\?goal=goal-1&repair=2026-12-01/);

for (const [current, lastRecordDate, label, showFreezes] of [
  [0, null, '今天開始第 1 天', false],
  [0, '2026-11-24', '今天重新開始第 1 天', true],
  [3, '2026-11-29', '🔥 連續 3 天', true],
]) {
  const html = today.view({...world, streak: {
    current, last_record_date: lastRecordDate, freezes_left: 2, repairable_dates: [],
  }}, 'owner-1');
  assert.ok(html.includes('<strong>' + label + '</strong>'));
  assert.equal(html.includes('aria-label="凍結'), showFreezes);
}

const input = {};
const error = {};
const form = {
  querySelector: selector => ({
    '[data-quick-fields]': {}, '[data-quantity-input]': input,
    '.primary': {}, '[data-quick-cancel]': {}, '[data-quick-error]': error,
  })[selector],
  elements: {note: {value: ''}},
};
const sheet = {querySelector: () => form, showModal() {}};
document.querySelector = () => sheet;
global.state = {me: {owner_id: 'owner-1'}, world: {
  goals: [{...goal, status: 'active', actions: [{id: 'a', title: '閱讀', unit: '次'}]}],
}};
today.open({dataset: {goal: goal.id, quickAction: 'a'}});
assert.match(sheet.innerHTML, /閱讀，做完了？/);
assert.match(sheet.innerHTML, /<label[^>]*>數量<\/label>/);
assert.doesNotMatch(sheet.innerHTML, /由你確認本次貢獻|空白或 0 不累計|通常填整數/);
assert.match(QuantityUI.fields(state.world.goals[0], [], esc), /通常填整數/);

global.ExperienceValidation = {quantity: () => ''};
input.validity = {badInput: false};
const submitEvent = {preventDefault() {}, stopPropagation() {}};
(async () => {
  for (const value of ['', '0']) {
    input.value = value;
    await form.onsubmit(submitEvent);
    assert.equal(error.textContent, '請輸入大於 0 的數量。');
  }
})().catch(failure => {
  console.error(failure);
  process.exitCode = 1;
});
