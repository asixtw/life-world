'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const path = require('node:path');
const root = path.join(__dirname, '..', 'app', 'static');
const today = require(path.join(root, 'today.js'));
const celebrationPath = path.join(root, 'celebrate.js');
const celebration = require(celebrationPath);
const storage = new Map();
global.window = {localStorage: {
  getItem: key => storage.get(key),
  setItem: (key, value) => storage.set(key, value),
}};
global.document = {addEventListener() {}};
require(path.join(root, 'experience_quantity.js'));
global.QuantityUI = window.QuantityUI;
global.TodayUI = today;
global.CelebrationUI = celebration;
global.mapHomeHabitOverview = require(path.join(root, 'home-habits.js')).mapHomeHabitOverview;
global.GoalsUI = {open: item => ['active', 'awaiting_review', 'needs_setup'].includes(item.status)};
global.esc = value => String(value ?? '');
global.link = (route, title) => `<a href="#${route}">${title}</a>`;

const date = '2026-12-01';
const nextDate = '2026-12-02';
const goal = {
  id: 'goal-1', title: '目標', status: 'active', today: date, start_date: date,
  deadline: nextDate, schedule_timezone: 'Asia/Taipei',
  actions: [{id: 'a', title: '閱讀'}, {id: 'b', title: '整理'}, {id: 'c', title: '分享'}]
    .map(action => ({...action, dates: [date, nextDate], progress: '0.25', target: '4', unit: '次'})),
};
const experience = {
  id: 'experience-1', goal_id: goal.id, occurred_at: '2026-11-30T16:05:00Z',
  contributions: [{action_id: 'a', quantity: '0.250000'}],
};
const world = {
  user: {timezone: 'America/Los_Angeles', today: '2026-11-30'},
  today_done_action_ids: ['b', 'other-goal'],
  streak: {current: 1, freezes_left: 1, repairable_dates: [], last_record_date: '2026-11-30'},
  tasks: [], drafts: [], goals: [goal], experiences: [experience],
};
const receipt = {experience_id: experience.id};
const withDates = dates => ({...goal, actions: goal.actions.map((action, index) => ({
  ...action, dates: dates[index],
}))});

test('首頁只用目標時區的已採計經歷及當日排程，重複投入只記一項', () => {
  const scheduled = withDates([[date], [date], [nextDate]]);
  const snapshot = {...world, goals: [scheduled], experiences: [
    experience,
    {...experience, id: 'duplicate', contributions: [{action_id: 'a'}, {action_id: 'c'}]},
    {...experience, id: 'earlier-in-goal-zone', occurred_at: '2026-11-30T15:59:00Z',
      contributions: [{action_id: 'b'}]},
    {...experience, id: 'uncredited', contributions: []},
  ]};
  const progress = today.dailyProgress(scheduled, snapshot);
  assert.equal(progress.label, '今天 1/2');
  assert.equal(progress.allDone, false);
  const home = today.view(snapshot);
  assert.equal([...home.matchAll(/✓ 已完成/g)].length, 1);
  assert.match(home, /data-quick-action="b"/);
  assert.doesNotMatch(home, /分享|data-quick-action="a"/);
  const allDone = today.view({...snapshot, goals: [withDates([[date], [nextDate], [nextDate]])]});
  assert.match(allDone, /今天 1\/1/);
  assert.match(allDone, /查看目前挑戰/);
});

test('有效零排程、缺排程與讀取失敗使用不同首頁狀態', () => {
  const noSchedule = today.view({...world, goals: [withDates([[nextDate], [nextDate], [nextDate]])]});
  assert.match(noSchedule, /今天沒有安排/);
  assert.doesNotMatch(noSchedule, /0\/3|做完了|查看目前挑戰/);
  const incomplete = today.view({...world, goals: [withDates([[date], null, [date]])]});
  assert.match(incomplete, /今天的安排暫無法確認/);
  assert.doesNotMatch(incomplete, /0\/3|做完了|今天沒有安排/);
  for (const unavailable of [null, {...world, goals: [{...goal, status: 'unknown'}]}, {...world, goals: undefined}]) {
    assert.match(today.view(unavailable), /重新讀取/);
    assert.doesNotMatch(today.view(unavailable), /開始一個新目標|記錄生活/);
  }
  assert.match(today.view(null, '', true), /正在讀取你的世界/);
});

test('多目標、待補設定與到期優先，久未回來仍保留同一主要操作', () => {
  const awaiting = {...goal, status: 'awaiting_review', id: 'awaiting'};
  const setup = {...goal, status: 'needs_setup', id: 'setup'};
  const returned = {...world, lumi: {mood: 'missing_you'}};
  for (const [goals, label] of [
    [[goal, awaiting, setup], '整理目標'], [[setup], '查看設定'], [[awaiting], '查看並回顧'],
  ]) {
    const home = today.view({...returned, goals}, '合成使用者');
    assert.match(home, new RegExp(label));
    assert.match(home, /today-lumi--missing_you|你可以暫時離開，但你的世界永遠歡迎你回來。/);
    assert.doesNotMatch(home, /0\/3|開始一個新目標|data-birth|data-hatch-wait/);
  }
  assert.match(today.view(returned), /你可以暫時離開，但你的世界永遠歡迎你回來。/);
  assert.match(today.view(returned), /\/static\/art\/room-v1\/room-furnished-v1[.]webp/);
  assert.match(today.view(returned), /\/static\/art\/design-v1\/lumi-quiet-512[.]png/);
  assert.match(today.portrait('calm'), /lumi-idle-512[.]png/);
  assert.match(today.portrait('happy'), /lumi-welcome-512[.]png/);
  assert.match(today.portrait('celebrate'), /lumi-celebrate-512[.]png/);
});

test('首頁只推薦最新成果，回顧完即顯示無目標入口及收合補記', () => {
  const older = {...goal, id: 'older', status: 'completed', completed_at: '2026-11-16T12:00:00Z'};
  const newer = {...goal, id: 'newer', status: 'completed', completed_at: '2026-11-20T12:00:00Z'};
  const archived = {
    ...world, goals: [older, newer], streak: {...world.streak, repairable_dates: [date],
      repairable_streaks: {[date]: 4}},
  };
  assert.match(today.view(archived, '', false, 'owner-1'), /#goal\/newer\?review=1">回顧這段成果/);
  assert.match(today.view({...archived, goals: [...archived.goals, goal]}, '', false, 'owner-1'), /記錄其他進度/);
  celebration.finishCompletionReview('owner-1', newer);
  const home = today.view(archived, '', false, 'owner-1');
  assert.match(home, /#goal-new">開始一個新目標/);
  assert.match(home, /#record"><strong>記錄生活/);
  assert.match(home, /#private-notes"><strong>私人筆記/);
  assert.match(home, /<details class="today-status">[\s\S]+連續紀錄詳情[\s\S]+#record\?repair=2026-12-01[\s\S]+<\/details>/);
  assert.match(home, /12\/1 沒有紀錄。3 天內補記，可以保住 4 天連續。/);
  assert.doesNotMatch(home, /回顧這段成果|0\/3/);
  assert.match(today.view(archived, '', false, 'owner-2'), /回顧這段成果/);
  assert.deepEqual(today.repairCopy('2026-01-07', 4), {
    message: '1/7 沒有紀錄。3 天內補記，可以保住 4 天連續。', button: '補記 1/7',
  });
});

test('完成回顧及動畫以回執 ID 隔離並跨重新載入保存', () => {
  const completed = {...goal, status: 'completed', completed_at: '2026-12-01T00:00:00+00:00'};
  const completedReceipt = {
    completion_id: 'completion-1', goal_id: completed.id, confirmed_at: '2026-12-01T00:00:00Z',
  };
  assert.equal(celebration.claimCompletionAnimation('owner-1', completed), false);
  celebration.rememberCompletion('owner-1', completedReceipt);
  assert.equal(celebration.claimCompletionAnimation('owner-1', completed), true);
  assert.equal(celebration.isCompletionReviewed('owner-1', completed), false);
  celebration.finishCompletionReview('owner-1', completed);
  delete require.cache[require.resolve(celebrationPath)];
  const reloaded = require(celebrationPath);
  reloaded.rememberCompletion('owner-1', completedReceipt);
  assert.equal(reloaded.claimCompletionAnimation('owner-1', completed), false);
  assert.equal(reloaded.isCompletionReviewed('owner-1', completed), true);
  assert.equal(reloaded.isCompletionReviewed('owner-2', completed), false);
  const next = {...completed, id: 'goal-2'};
  reloaded.rememberCompletion('owner-1', {...completedReceipt, goal_id: next.id, completion_id: 'completion-2'});
  assert.equal(reloaded.claimCompletionAnimation('owner-1', next), true);
  assert.equal(reloaded.isCompletionReviewed('owner-1', next), false);
});

test('經歷慶祝使用同一今日口徑，保留部分採計與待採計文案', () => {
  assert.deepEqual(celebration.copy(world, receipt, goal), {
    title: '第一天！', detail: '閱讀 +0.25 · 今天 1/3',
  });
  assert.deepEqual(celebration.copy({...world, streak: {current: 3}, goals: []}, receipt, null), {
    title: '連續 3 天', detail: '',
  });
  const pending = {...world, goals: [{...goal, pending_contributions: [
    {experience_id: experience.id, action_id: 'b', quantity: '0.5'},
  ]}]};
  assert.equal(celebration.copy(pending, receipt, goal).detail, '閱讀 +0.25 · 整理 +0.5 · 今天 1/3');
  assert.equal(celebration.copy(world, receipt, withDates([[nextDate], [nextDate], [nextDate]])).detail,
    '閱讀 +0.25 · 今天沒有安排');
  assert.equal(celebration.claimDisplay('reward-1', window.localStorage), true);
  assert.equal(celebration.claimDisplay('reward-1', window.localStorage), false);
  assert.equal(require(celebrationPath).claimDisplay('reward-1', window.localStorage), false);
  assert.equal(celebration.claimDisplay('reward-2', window.localStorage), true);
  assert.equal(celebration.claimDisplay(null, window.localStorage), false);
});

test('首次快速記錄提示與連續紀錄文案仍依正式經歷更新', () => {
  const firstVisit = {...world, streak: {...world.streak, current: 0, last_record_date: null}, experiences: []};
  const firstTip = /點一下完成今天的第一次紀錄/;
  assert.match(today.view(firstVisit), firstTip);
  assert.doesNotMatch(today.view({...firstVisit, experiences: [experience]}), firstTip);
  for (const [current, lastDate, label] of [
    [0, null, '今天開始第 1 天'], [0, '2026-11-24', '今天重新開始第 1 天'], [3, date, '🔥 連續 3 天'],
  ]) {
    const html = today.view({...world, streak: {...world.streak, current, last_record_date: lastDate}});
    assert.ok(html.includes('<strong>' + label + '</strong>'));
    assert.match(html, /連續紀錄詳情/);
  }
});

test('快速記錄沿用預填數量提示並拒絕空白或零', async () => {
  const input = {validity: {badInput: false}};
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
  global.state = {me: {owner_id: 'owner-1'}, world: {...world, experiences: []}};
  today.open({dataset: {goal: goal.id, quickAction: 'a'}});
  assert.match(sheet.innerHTML, /閱讀，做完了？/);
  assert.match(sheet.innerHTML, /<label[^>]*>數量<\/label>/);
  assert.doesNotMatch(sheet.innerHTML, /由你確認本次貢獻|空白或 0 不累計|通常填整數/);
  assert.match(QuantityUI.fields(goal, [], esc), /通常填整數/);
  global.ExperienceValidation = {quantity: () => ''};
  const submitEvent = {preventDefault() {}, stopPropagation() {}};
  for (const value of ['', '0']) {
    input.value = value;
    await form.onsubmit(submitEvent);
    assert.equal(error.textContent, '請輸入大於 0 的數量。');
  }
});
