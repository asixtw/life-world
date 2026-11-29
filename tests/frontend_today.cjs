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
global.BirthUI = {homeView: (_owner, portrait, _hasRecord, message) => portrait + message};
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
assert.match(home, /好幾天沒見了，我在這裡等你。記一筆就好。/);
assert.match(home, /data-quick-action="b"/);
assert.equal([...home.matchAll(/✓ 已完成/g)].length, 2);
assert.match(home, /12\/1 沒有紀錄。3 天內補記，可以保住 4 天連續。/);
assert.match(home, /#record\?goal=goal-1&repair=2026-12-01/);
