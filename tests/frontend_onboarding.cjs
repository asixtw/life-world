const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const {examples, habitTitles} = require('../app/static/onboarding-model.js');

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
