const test = require('node:test');
const assert = require('node:assert/strict');
const { expand, restore } = require('../app/static/repeat-rule.js');

test('每週一三五，含起訖日期', () => {
  assert.deepEqual(expand({ kind:'week', weekdays:[0, 2, 4] }, '2027-05-03', '2027-05-10'),
    ['2027-05-03', '2027-05-05', '2027-05-07', '2027-05-10']);
});

test('固定 31 號略過小月', () => {
  assert.deepEqual(expand({ kind:'date', date:31 }, '2027-01-01', '2027-04-30'),
    ['2027-01-31', '2027-03-31']);
});

test('最後一天對應平年、閏年與 30 天月份', () => {
  const rule = { kind:'date', date:'last' };
  assert.deepEqual(expand(rule, '2027-01-01', '2027-04-30'),
    ['2027-01-31', '2027-02-28', '2027-03-31', '2027-04-30']);
  assert.deepEqual(expand(rule, '2028-02-01', '2028-02-29'), ['2028-02-29']);
});

test('五月第二個週日、沒有第五個週日的月份、最後一個週日', () => {
  const rule = { kind:'ordinal', ordinal:2, weekday:6 };
  assert.deepEqual(expand(rule, '2027-05-01', '2027-05-31'), ['2027-05-09']);
  assert.deepEqual(expand({ ...rule, ordinal:5 }, '2027-04-01', '2027-04-30'), []);
  assert.deepEqual(expand({ ...rule, ordinal:'last' }, '2027-04-01', '2027-05-31'),
    ['2027-04-25', '2027-05-30']);
});

test('手動排除、加入與忽略期間外的例外', () => {
  assert.deepEqual(expand({ kind:'week', weekdays:[0] }, '2027-05-01', '2027-05-14',
    { '2027-05-03':false, '2027-05-04':true, '2027-05-15':true }),
  ['2027-05-04', '2027-05-10']);
});

test('舊星期資料可展開，保存日期優先且只在完整相符時推斷週規律', () => {
  const start = '2027-05-01', end = '2027-05-15';
  const dates = ['2027-05-03', '2027-05-10'];
  assert.deepEqual(restore({ weekdays:[0] }, start, end), { dates, weekdays:[0] });
  assert.deepEqual(restore({ dates }, start, end), { dates, weekdays:[0] });
  assert.deepEqual(restore({ dates:dates.slice(0, 1), weekdays:[0] }, start, end),
    { dates:dates.slice(0, 1), weekdays:[] });
  assert.deepEqual(restore({ dates, weekdays:[4] }, start, end), { dates, weekdays:[0] });
  assert.deepEqual(restore({ dates, weekdays:[0] }, start, '2099-05-15'), { dates, weekdays:[] });
  assert.deepEqual(restore({ weekdays:[0, 2] }, '2027-05-03', '2027-05-03'),
    { dates:['2027-05-03'], weekdays:[0, 2] });
  assert.deepEqual(restore({ dates:[], weekdays:[0] }, start, end), { dates:[], weekdays:[] });
});

const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function loadEditor(state) {
  const directory = path.join(__dirname, '../app/static');
  const scripts = ['schedule-model.js', 'repeat-rule.js', 'goals.js'];
  return vm.runInNewContext(scripts.map(name => fs.readFileSync(path.join(directory, name), 'utf8'))
    .join('\n') + '\nGoalsUI', {document:{addEventListener() {}}, state, esc:String});
}

test('編輯器重開時只預覽已存日期，新月規則用原 API 欄位輸出', () => {
  const { calendar, changeCalendar } = loadEditor();
  const habit = {cycle:'month', weekdays:[0], dates:['2027-01-31', '2027-03-31']};
  const start = '2027-01-01', end = '2027-04-30';
  const draw = () => calendar(habit, 0, start, end);
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  assert.match(draw(), /目前依已存日期安排 · 整段期間安排 2 天/);
  assert.match(draw(), /● 已安排　○ 未安排　\+ 額外加入　✕ 手動排除/);
  assert.match(draw(), /data-date="2027-01-31"[^>]*aria-pressed="true"/);
  assert.doesNotMatch(draw(), /data-gj="weekday"[^>]*aria-pressed="true"/);
  assert.match(draw(), /data-gj="cycle-month"[^>]*aria-pressed="true"/);
  assert.doesNotMatch(draw(), /data-gj="month-(date|ordinal)"[^>]*aria-pressed="true"/);
  click('month-ordinal');
  click('ordinal', {day:'2'});
  assert.match(draw(), /整段期間安排 2 天/);
  click('month-date');
  assert.match(draw(), /整段期間安排 2 天/);
  click('fixed-date', {day:'31'});
  click('next-period');
  assert.match(draw(), /這個月沒有 31 號，不會安排/);
  click('toggle-day', {date:'2027-02-28'});
  assert.match(draw(), /data-date="2027-02-28"[^>]*額外加入[^>]*aria-pressed="true"[^>]*><span>28<\/span><small aria-hidden="true">\+<\/small>/);
  assert.deepEqual(Array.from(habit.dates), ['2027-01-31', '2027-02-28', '2027-03-31']);
  assert.deepEqual(Array.from(habit.weekdays), []);
  assert.equal(habit.cycle, 'month');
  click('toggle-day', {date:'2027-02-28'});
  assert.deepEqual(Array.from(habit.dates), ['2027-01-31', '2027-03-31']);
  click('cycle-week');
  click('weekday', {day:'0'});
  assert.equal(habit.cycle, 'week');
  assert.deepEqual(Array.from(habit.weekdays), [0]);
});

test('延長顯示原日期且只修改今天起的安排，休息日沿用相同元件', () => {
  const { calendar, changeCalendar } = loadEditor();
  const habit = {cycle:'week', weekdays:[0], dates:['2027-04-26', '2027-05-03']};
  const end = '2027-05-31';
  const original = calendar(habit, 0, '2027-04-26', '2027-05-03', 'review');
  assert.match(original, /每週 一/);
  assert.match(original, /data-gj="cycle-week"[^>]*aria-pressed="true"/);
  assert.match(original, /data-gj="weekday"[^>]*data-day="0" aria-pressed="true"/);
  const draw = () => calendar(habit, 0, '2027-05-01', end, 'review', 'rest');
  assert.match(draw(), /休息日重複規則/);
  assert.match(draw(), /目前依已存日期安排 · 整段期間休息 2 天/);
  assert.doesNotMatch(draw(), /data-gj="cycle-(week|month)"[^>]*aria-pressed="true"/);
  assert.match(draw(), /● 休息　○ 非休息　\+ 額外加入　✕ 手動排除/);
  assert.match(draw(), /data-date="2027-05-03"[^>]*aria-description="休息"[^>]*><span>3<\/span><small aria-hidden="true">●<\/small>/);
  assert.match(draw(), /data-date="2027-05-10"[^>]*aria-description="非休息"[^>]*aria-pressed="false"[^>]*><span>10<\/span><small aria-hidden="true">○<\/small>/);
  changeCalendar({dataset:{gj:'toggle-day', date:'2027-05-03'}}, habit, '2027-05-01', end, true);
  assert.deepEqual(Array.from(habit.dates), ['2027-04-26']);
  assert.match(draw(), /data-date="2027-05-03"[^>]*aria-description="手動排除，再點一次還原"[^>]*><span>3<\/span><small aria-hidden="true">✕<\/small>/);
});

test('無法還原的日期，週快捷與星期需確認且確認後清除原例外', () => {
  const {calendar, changeCalendar} = loadEditor();
  const start = '2027-05-01', end = '2027-05-10';
  const habit = {cycle:'week', weekdays:[0], dates:['2027-05-03']};
  const draw = () => calendar(habit, 0, start, end);
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  assert.doesNotMatch(draw(), /data-gj="cycle-week"[^>]*aria-pressed="true"/);
  click('cycle-month');
  assert.match(draw(), /目前依已存日期安排 · 整段期間安排 1 天/);
  click('cycle-week');
  click('weekdays');
  assert.match(draw(), /會重算今天起的安排，原例外不保留/);
  assert.deepEqual(Array.from(habit.dates), ['2027-05-03']);
  click('cancel-calendar');
  click('toggle-day', {date:'2027-05-08'});
  click('weekday', {day:'0'});
  assert.deepEqual(Array.from(habit.dates), ['2027-05-03', '2027-05-08']);
  click('confirm-calendar');
  assert.deepEqual(Array.from(habit.dates), ['2027-05-03', '2027-05-10']);
});

test('新月規則完成時重比對例外，清除須確認', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-05-01', end = '2027-05-10';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const draw = () => calendar(habit, 0, start, end);
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  click('toggle-day', {date:'2027-05-09'});
  click('cycle-month');
  click('month-ordinal');
  click('ordinal-weekday', {day:'6'});
  assert.match(draw(), /data-date="2027-05-09"[^>]*額外加入/);
  click('ordinal', {day:'2'});
  assert.match(draw(), /data-date="2027-05-09"[^>]*aria-description="已安排"/);
  click('clear');
  assert.match(draw(), /清空這段/);
  assert.deepEqual(Array.from(habit.dates), ['2027-05-09']);
  click('confirm-calendar');
  assert.deepEqual(Array.from(habit.dates), []);
});

test('旗標關閉或欄位缺少時沿用舊編輯器，切換檢視保留日期', () => {
  for (const me of [{repeat_rule_editor:false}, {}]) {
    const {calendar, changeCalendar} = loadEditor({me});
    const start = '2027-05-01', end = '2027-05-10';
    const habit = {cycle:'week', weekdays:[0], dates:['2027-05-03']};
    assert.match(calendar(habit, 0, start, end), /按週檢視/);
    changeCalendar({dataset:{gj:'cycle-month'}}, habit, start, end);
    assert.match(calendar(habit, 0, start, end), /aria-pressed="true">按月檢視/);
    assert.deepEqual(habit.dates, ['2027-05-03']);
  }
});

test('同次編輯切回已套用過的完整週規則，恢復該週快選', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-05-01', end = '2027-05-10';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  click('daily');
  click('cycle-month');
  click('fixed-date', {day:'3'});
  assert.deepEqual(Array.from(habit.dates), ['2027-05-03']);
  click('cycle-week');
  assert.match(calendar(habit, 0, start, end), /每週 一、二、三、四、五、六、日 · 整段期間安排 10 天/);
});
