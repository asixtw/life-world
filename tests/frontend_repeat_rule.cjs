const test = require('node:test');
const assert = require('node:assert/strict');
const { expand, matches, restore } = require('../app/static/repeat-rule.js');

test('每週一三五，含起訖日期', () => {
  assert.deepEqual(expand({ kind:'week', weekdays:[0, 2, 4] }, '2027-05-03', '2027-05-10'),
    ['2027-05-03', '2027-05-05', '2027-05-07', '2027-05-10']);
});

test('固定 31 號略過小月', () => {
  assert.deepEqual(expand({ kind:'date', dates:[31] }, '2027-01-01', '2027-04-30'),
    ['2027-01-31', '2027-03-31']);
});

test('最後一天對應平年、閏年與 30 天月份', () => {
  const rule = { kind:'date', dates:['last'] };
  assert.deepEqual(expand(rule, '2027-01-01', '2027-04-30'),
    ['2027-01-31', '2027-02-28', '2027-03-31', '2027-04-30']);
  assert.deepEqual(expand(rule, '2028-02-01', '2028-02-29'), ['2028-02-29']);
});

test('五月第二個週日、沒有第五個週日的月份、最後一個週日', () => {
  const rule = { kind:'ordinal', ordinals:[2], weekdays:[6] };
  assert.deepEqual(expand(rule, '2027-05-01', '2027-05-31'), ['2027-05-09']);
  assert.deepEqual(expand({ ...rule, ordinals:[5] }, '2027-04-01', '2027-04-30'), []);
  assert.deepEqual(expand({ ...rule, ordinals:['last'] }, '2027-04-01', '2027-05-31'),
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

test('保存的每週規則還原排除與加入，重算仍得到同一份日期', () => {
  const start = '2027-05-04', end = '2027-05-17';
  const dates = ['2027-05-03', '2027-05-10', '2027-05-11'];
  const restored = restore({cycle:'week', weekdays:[0], dates}, start, end);
  assert.deepEqual(restored, {dates, weekdays:[0], overrides:{'2027-05-11':true, '2027-05-17':false}});
  assert.deepEqual(expand({kind:'week', weekdays:restored.weekdays}, start, end, restored.overrides),
    dates.filter(value => value >= start));
  assert.deepEqual(restore({cycle:'week', weekdays:[0], dates:[]}, start, end),
    {dates:[], weekdays:[0], overrides:{'2027-05-10':false, '2027-05-17':false}});
  assert.deepEqual(restore({cycle:'month', weekdays:[0], dates:['2027-05-10']}, start, '2027-05-10'),
    {dates:['2027-05-10'], weekdays:[]});
});

const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function loadEditor(state, globals = {}) {
  const directory = path.join(__dirname, '../app/static');
  const scripts = ['schedule-model.js', 'repeat-rule.js', 'goals.js'];
  return vm.runInNewContext(scripts.map(name => fs.readFileSync(path.join(directory, name), 'utf8'))
    .join('\n') + '\nGoalsUI', {document:{addEventListener() {}}, state, esc:String, ...globals});
}

test('獨立載入行事曆時仍會跳脫標題文字與無障礙名稱', () => {
  const { calendar } = loadEditor(undefined, {esc:undefined});
  const habit = {title:`<b>&"'</b>`, weekdays:[], dates:[]};
  const html = calendar(habit, 0, '2027-05-01', '2027-05-03');
  const title = '&lt;b&gt;&amp;&quot;&#39;&lt;/b&gt;・重複規則';
  assert.ok(html.includes(`aria-label="${title}"`));
  assert.ok(html.includes(`<h3>${title}</h3>`));
});

test('編輯器重開時只預覽已存日期，新月規則用原 API 欄位輸出', () => {
  const { calendar, changeCalendar } = loadEditor();
  const habit = {cycle:'month', weekdays:[0], dates:['2027-01-31', '2027-03-31']};
  const start = '2027-01-01', end = '2027-04-30';
  const draw = () => calendar(habit, 0, start, end);
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  assert.match(draw(), /目前依已存日期安排・<span class="gj-period-count">到 4\/30 共 2 次/);
  assert.match(draw(), /● 已安排　○ 未安排　\+ 額外加入　✕ 手動排除/);
  assert.match(draw(), /data-date="2027-01-31"[^>]*aria-pressed="true"/);
  assert.doesNotMatch(draw(), /data-gj="weekday"[^>]*aria-pressed="true"/);
  assert.match(draw(), /data-gj="cycle-month"[^>]*aria-pressed="true"/);
  assert.doesNotMatch(draw(), /data-gj="month-(date|ordinal)"[^>]*aria-pressed="true"/);
  click('month-ordinal');
  click('ordinal', {day:'2'});
  assert.match(draw(), /到 4\/30 共 2 次/);
  click('month-date');
  assert.match(draw(), /到 4\/30 共 2 次/);
  click('fixed-date', {day:'31'});
  click('next-period');
  assert.match(draw(), /這個月沒有 31 號，已略過/);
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

test('每週星期複選與取消，摘要使用安排迄日與次數', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-12-13', end = '2027-12-31';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const click = day => changeCalendar({dataset:{gj:'weekday', day}}, habit, start, end);
  for (const day of ['4', '0', '2']) click(day);
  assert.match(calendar(habit, 0, start, end), /每週 一、三、五・<span class="gj-period-count">到 12\/31 共 9 次/);
  click('2');
  assert.deepEqual(Array.from(habit.weekdays), [0, 4]);
  assert.equal(habit.dates.length, 6);
});

test('切到每月尚未選齊時，摘要提示目前子規則並保留日期', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-11-01', end = '2027-11-30';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const click = (gj, day) => changeCalendar({dataset:{gj, day}}, habit, start, end);
  const summary = () => calendar(habit, 0, start, end).match(/role="status">([^<]+)<span class="gj-period-count">([^<]+)/).slice(1);

  click('cycle-month');
  assert.deepEqual(summary(), ['每月：請選固定日期・', '到 11/30 共 0 次']);
  click('fixed-date', '1');
  click('fixed-date', '15');
  assert.deepEqual(summary(), ['每月 1、15 號・', '到 11/30 共 2 次']);

  click('month-ordinal');
  click('ordinal', '2');
  assert.deepEqual(summary(), ['每月：請選第幾個與星期・', '到 11/30 共 2 次']);
  assert.deepEqual(Array.from(habit.dates), ['2027-11-01', '2027-11-15']);

  click('cycle-week');
  assert.deepEqual(summary(), ['每週：請選星期幾・', '到 11/30 共 2 次']);
  assert.deepEqual(Array.from(habit.dates), ['2027-11-01', '2027-11-15']);
});

test('每月固定日複選、取消、小月略過與預覽摘要', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-02-01', end = '2027-02-28';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const click = (gj, day) => changeCalendar({dataset:{gj, day}}, habit, start, end);
  const draw = () => calendar(habit, 0, start, end);
  click('cycle-month');
  click('fixed-date', '15');
  click('fixed-date', '1');
  assert.deepEqual(Array.from(habit.dates), ['2027-02-01', '2027-02-15']);
  assert.match(draw(), /每月 1、15 號・<span class="gj-period-count">到 2\/28 共 2 次/);
  assert.match(draw(), /實際安排預覽<\/h4>[\s\S]*gj-month-title/);
  assert.match(draw(), /data-gj="fixed-date"[^>]*data-day="1" aria-pressed="true"/);
  click('fixed-date', '1');
  assert.match(draw(), /data-gj="fixed-date"[^>]*data-day="1" aria-pressed="false"/);
  click('fixed-date', '31');
  assert.deepEqual(Array.from(habit.dates), ['2027-02-15']);
  assert.equal(matches(habit.repeatEditor.baseRule, '2027-02-28'), false);
  click('fixed-date', '30');
  assert.match(draw(), /這個月沒有 30、31 號，已略過。/);
  click('fixed-date', '30');
  click('fixed-date', '31');
  click('fixed-date', 'last');
  assert.deepEqual(Array.from(habit.dates), ['2027-02-15', '2027-02-28']);
  assert.equal(matches(habit.repeatEditor.baseRule, '2027-02-28'), true);
  assert.match(draw(), /每月 15 號、最後一天・<span class="gj-period-count">到 2\/28 共 2 次/);
  click('fixed-date', 'last');
  assert.deepEqual(Array.from(habit.dates), ['2027-02-15']);
  click('fixed-date', '15');
  assert.equal(habit.repeatEditor.rule.kind, 'date');
  assert.deepEqual(Array.from(habit.repeatEditor.rule.dates), []);
  assert.deepEqual(Array.from(habit.dates), []);
});

test('每月順位與星期複選的笛卡兒積及取消', () => {
  const {calendar, changeCalendar, weeklyEditor} = loadEditor();
  const start = '2027-12-01', end = '2027-12-31';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  const click = (gj, day) => changeCalendar({dataset:{gj, day}}, habit, start, end);
  click('cycle-month');
  click('month-ordinal');
  click('ordinal', '3');
  click('ordinal', '1');
  assert.deepEqual(habit.dates, []);
  click('ordinal-weekday', '1');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-07', '2027-12-21']);
  assert.match(calendar(habit, 0, start, end), /每月第 1、3 個週二・<span class="gj-period-count">到 12\/31 共 2 次/);
  click('ordinal-weekday', '3');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-02', '2027-12-07', '2027-12-16', '2027-12-21']);
  assert.match(calendar(habit, 0, start, end), /每月第 1、3 個週二、週四・/);
  assert.equal(matches(habit.repeatEditor.baseRule, '2027-12-16'), true);
  assert.equal(matches(habit.repeatEditor.baseRule, '2027-12-09'), false);
  click('ordinal', '1');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-16', '2027-12-21']);
  click('ordinal-weekday', '3');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-21']);
  click('ordinal', 'last');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-21', '2027-12-28']);
  click('ordinal', 'last');
  click('ordinal-weekday', '1');
  assert.deepEqual(Array.from(habit.dates), ['2027-12-21']);
  assert.match(calendar(habit, 0, start, end), /data-gj="ordinal-weekday"[^>]*data-day="1" aria-pressed="false"/);
  assert.deepEqual(Array.from(habit.weekdays), []);
});

test('舊版月規則草稿轉換選項，保留手動安排', () => {
  const {calendar, changeCalendar} = loadEditor();
  const start = '2027-05-01', end = '2027-05-31';
  const date = '2027-05-10';
  for (const rule of [{kind:'date', date:15}, {kind:'ordinal', ordinal:2, weekday:6}]) {
    const habit = {cycle:'month', weekdays:[], dates:[date],
      repeatEditor:{rule, baseRule:rule, weekly:[], savedDates:null, overrides:{[date]:true}}};
    const html = calendar(habit, 0, start, end);
    assert.match(html, rule.kind === 'date' ? /每月 15 號・/ : /每月第 2 個週日・/);
    assert.deepEqual(habit.dates, [date]);
    changeCalendar({dataset:{gj:'toggle-day', date}}, habit, start, end);
    assert.deepEqual(Array.from(habit.dates), [rule.kind === 'date' ? '2027-05-15' : '2027-05-09']);
  }
});

test('每週延長補日期，保留過去、原例外與連續延長之間的手動排除', () => {
  const {calendar, changeCalendar, extendRepeatEditor} = loadEditor();
  const habit = {cycle:'week', weekdays:[0], dates:['2027-04-26', '2027-05-02']};
  const start = '2027-05-01';
  let end = '2027-05-10';
  const draw = () => calendar(habit, 0, start, end, 'review');
  extendRepeatEditor(habit, start, end, '2027-05-03');
  assert.match(draw(), /data-gj="cycle-week"[^>]*aria-pressed="true"/);
  assert.match(draw(), /data-gj="weekday"[^>]*data-day="0" aria-pressed="true"/);
  assert.match(draw(), /data-date="2027-05-03"[^>]*aria-pressed="false"[^>]*>.*>✕</);
  assert.match(draw(), /data-date="2027-05-02"[^>]*aria-pressed="true"[^>]*>.*>\+</);
  assert.match(draw(), /data-date="2027-05-10"[^>]*aria-pressed="true"[^>]*>.*>●</);
  assert.deepEqual(Array.from(habit.dates), ['2027-04-26', '2027-05-02', '2027-05-10']);
  changeCalendar({dataset:{gj:'toggle-day', date:'2027-05-10'}}, habit, start, end, true);
  end = '2027-05-17';
  extendRepeatEditor(habit, start, end, '2027-05-03');
  assert.match(draw(), /data-date="2027-05-10"[^>]*aria-pressed="false"[^>]*>.*>✕</);
  assert.match(draw(), /data-date="2027-05-17"[^>]*aria-pressed="true"[^>]*>.*>●</);
  assert.deepEqual(Array.from(habit.dates), ['2027-04-26', '2027-05-02', '2027-05-17']);
  assert.equal(habit.cycle, 'week');
  assert.deepEqual(habit.weekdays, [0]);
});

test('無舊截止日的補齊以最後有效保存日期為界，沒有日期就套用整段週規則', () => {
  const {calendar, extendRepeatEditor} = loadEditor();
  const start = '2027-05-01', end = '2027-05-17';
  const habit = {cycle:'week', weekdays:[0], dates:['2027-04-26', '2027-05-04']};
  extendRepeatEditor(habit, start, end);
  const html = calendar(habit, 0, start, end, 'review');
  assert.match(html, /data-date="2027-05-03"[^>]*aria-pressed="false"[^>]*>.*>✕</);
  assert.match(html, /data-date="2027-05-04"[^>]*aria-pressed="true"[^>]*>.*>\+</);
  assert.deepEqual(Array.from(habit.dates), ['2027-04-26', '2027-05-04', '2027-05-10', '2027-05-17']);
  const empty = {cycle:'week', weekdays:[0], dates:[]};
  extendRepeatEditor(empty, start, end);
  assert.deepEqual(Array.from(empty.dates), ['2027-05-03', '2027-05-10', '2027-05-17']);
});

for (const cycle of ['month', 'week']) {
  test(`延長無可用週規則的 ${cycle} 資料時保留日期並提示自行點選`, () => {
    const {calendar, extendRepeatEditor} = loadEditor();
    const habit = {cycle, weekdays:[], dates:['2027-04-30']};
    extendRepeatEditor(habit, '2027-04-01', '2027-05-31', '2027-04-30');
    const html = calendar(habit, 0, '2027-04-01', '2027-05-31', 'review');
    assert.match(html, /class="callout"[^>]*>新增期間沒有自動安排，新日期請自己點選。/);
    assert.match(html, /目前依已存日期安排/);
    assert.match(html, new RegExp(`data-gj="cycle-month"[^>]*aria-pressed="${cycle === 'month'}"`));
    assert.doesNotMatch(html, /data-gj="month-(date|ordinal)"[^>]*aria-pressed="true"/);
    assert.deepEqual(Array.from(habit.dates), ['2027-04-30']);
  });
}

test('重開每週編輯器立即顯示例外，還原單日只更新今天起的日期', () => {
  const {calendar, changeCalendar} = loadEditor();
  const start = '2027-05-04', end = '2027-05-17';
  const dates = ['2027-05-03', '2027-05-10', '2027-05-11'];
  const habit = {cycle:'week', weekdays:[0], dates:[...dates]};
  const html = calendar(habit, 0, start, end, 'review');
  assert.equal(habit.repeatEditor.savedDates, null);
  assert.deepEqual({...habit.repeatEditor.overrides}, {'2027-05-11':true, '2027-05-17':false});
  assert.match(html, /每週 一・<span class="gj-period-count">到 5\/17 共 3 次/);
  assert.match(html, /data-gj="cycle-week"[^>]*aria-pressed="true"/);
  assert.match(html, /data-gj="weekday"[^>]*data-day="0" aria-pressed="true"/);
  assert.match(html, /data-date="2027-05-10"[^>]*aria-pressed="true"[^>]*>.*>●</);
  assert.match(html, /data-date="2027-05-11"[^>]*aria-pressed="true"[^>]*>.*>\+</);
  assert.match(html, /data-date="2027-05-17"[^>]*aria-pressed="false"[^>]*>.*>✕</);
  assert.deepEqual(Array.from(habit.dates), dates);
  changeCalendar({dataset:{gj:'toggle-day', date:'2027-05-03'}}, habit, start, end, true);
  assert.deepEqual(Array.from(habit.dates), dates);
  changeCalendar({dataset:{gj:'toggle-day', date:'2027-05-17'}}, habit, start, end, true);
  assert.deepEqual(Array.from(habit.dates), [...dates, '2027-05-17']);
});

for (const [label, weekdays, action] of [
  ['平日', [0,1,2,3,4], 'weekdays'], ['每天', [0,1,2,3,4,5,6], 'daily'],
]) {
  test('重開還原快捷選取：' + label, () => {
    const {calendar} = loadEditor();
    const habit = {cycle:'week', weekdays, dates:['2027-05-03']};
    const html = calendar(habit, 0, '2027-05-01', '2027-05-10');
    assert.match(html, new RegExp('data-gj="' + action + '"[^>]*aria-pressed="true"'));
    assert.ok(html.includes(label + '・'));
  });
}

test('只有已存日期的舊資料，套用週快捷與星期須確認並清除原例外', () => {
  const {calendar, changeCalendar} = loadEditor();
  const start = '2027-05-01', end = '2027-05-10';
  const habit = {dates:['2027-05-03']};
  const draw = () => calendar(habit, 0, start, end);
  const click = (gj, attrs = {}) => changeCalendar({dataset:{gj, ...attrs}}, habit, start, end);
  assert.doesNotMatch(draw(), /data-gj="cycle-week"[^>]*aria-pressed="true"/);
  click('cycle-month');
  assert.match(draw(), /每月：請選固定日期・<span class="gj-period-count">到 5\/10 共 1 次/);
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

test('每天和平日共用摘要與快捷選取狀態', () => {
  const {calendar, changeCalendar, weeklyEditor, repeatRhythm} = loadEditor();
  const start = '2027-05-01', end = '2027-05-10';
  const habit = {cycle:'week', weekdays:[], dates:[], repeatEditor:weeklyEditor([])};
  for (const [action, other, label] of [['daily', 'weekdays', '每天'], ['weekdays', 'daily', '平日']]) {
    changeCalendar({dataset:{gj:action}}, habit, start, end);
    const markup = calendar(habit, 0, start, end);
    assert.match(markup, new RegExp(`data-gj="${action}"[^>]*aria-pressed="true">${label}`));
    assert.match(markup, new RegExp(`data-gj="${other}"[^>]*aria-pressed="false"`));
    assert.match(markup, new RegExp(`role="status">${label}・`));
    assert.equal(repeatRhythm(habit), `${label}・${habit.dates.length} 天`);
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
  assert.match(calendar(habit, 0, start, end), /每天・<span class="gj-period-count">到 5\/10 共 10 次/);
});

for (const [entry, reflection, monthlyDate] of [
  ['schedule', '', 'last'],
  ['schedule', '只修改回顧備註', 31],
  ['extend', '', 'last'],
  ['setup', '', 'last'],
]) {
  test(`重開後儲存保留每週與兩種每月規則的手動例外（${entry}${reflection ? '，僅改備註' : ''}）`, async () => {
    const start = '2027-01-01', deadline = '2027-04-30';
    const rules = [
      {kind:'week', weekdays:[0]},
      {kind:'date', dates:[monthlyDate]},
      {kind:'ordinal', ordinals:[2], weekdays:[6]},
    ];
    const savedDates = rules.map(rule => {
      const excluded = expand(rule, start, deadline).find(day => day >= '2027-02-01');
      assert.ok(excluded);
      return expand(rule, start, deadline, {[excluded]:false, '2027-04-29':true});
    });
    const goal = {
      id:'saved-goal', title:'既有目標', status:entry === 'setup' ? 'needs_setup' : 'active', revision:3, start_date:start,
      deadline:entry === 'setup' ? null : deadline, today:'2027-02-01', schedule_timezone:'Asia/Taipei',
      actions:rules.map((rule, i) => ({
        id:`habit-${i}`, title:`習慣 ${i + 1}`, unit:'次', per_occurrence:'1',
        cycle:rule.kind === 'week' ? 'week' : 'month', weekdays:rule.kind === 'week' ? rule.weekdays : [],
        dates:[...savedDates[i]],
      })),
    };
    const events = {};
    let markup, submitted, pendingRender;
    const ui = loadEditor({me:{repeat_rule_editor:true}, route:'goal/saved-goal'}, {
      document:{addEventListener(name, fn) { events[name] = fn; }},
      $:() => null, busyControl:() => () => {}, heading:() => '', link:() => '',
      api:async (route, options) => {
        if (route === '/goals/saved-goal') return goal;
        assert.equal(route, '/goals/saved-goal/review');
        submitted = JSON.parse(JSON.stringify(options.body));
        return goal;
      },
      // 透過實際點擊處理器、回顧表單繪製與提交，攔截送往 API 的內容。
      render:options => {
        pendingRender = options.knownGoal ? Promise.resolve() :
          ui.detail(goal.id, true).then(html => { markup = html; });
        return pendingRender;
      },
      showError:error => { throw error; },
      FormData:class { constructor(form) { return form.fields; } },
      requestId:() => 'synthetic-review', storeGoal() {}, toast() {},
    });
    await events.click({target:{closest:() => ({dataset:{gj:entry}})}});
    assert.match(markup, /id="goal-review-form"/);
    const end = entry === 'schedule' ? deadline : '2027-06-30';
    if (entry !== 'schedule') {
      events.change({target:{id:'review-deadline', value:end}});
      await pendingRender;
    }
    assert.match(markup, /目前依已存日期安排/);
    if (reflection) {
      events.input({target:{id:'review-reflection', value:reflection, dataset:{}, closest:() => null}});
    }
    await ui.submit({id:'goal-review-form', matches:() => false,
      fields:new Map([['confirmed', 'on'], ['reflection', reflection]])});
    assert.equal(submitted.decision, entry);
    assert.equal(submitted.deadline, end);
    assert.equal(submitted.reflection, reflection);
    const expected = entry === 'schedule' ? savedDates : [
      [...savedDates[0], ...expand(rules[0], '2027-05-01', end)], ...savedDates.slice(1),
    ];
    assert.deepEqual(submitted.schedules.map(habit => habit.dates), expected);
    assert.deepEqual(submitted.schedules.map(({cycle, weekdays}) => [cycle, weekdays]),
      [['week', [0]], ['month', []], ['month', []]]);
  });
}

test('共用編輯器以習慣名稱識別安排，截止日與次數置於同一個 span', () => {
  const {calendar} = loadEditor();
  const habit = {title:'背 20 個單字', dates:['2027-05-03'], cycle:'week', weekdays:[0]};
  const draw = (mode, action = habit) => calendar(action, 0, '2027-05-03', '2027-05-03', 'start', mode);
  assert.match(draw('schedule'), /<h3>背 20 個單字・重複規則<\/h3>/);
  assert.match(draw('schedule'), /<span class="gj-period-count">到 5\/3 共 1 次<\/span>/);
  assert.match(draw('rest'), /<h3>休息日重複規則<\/h3>/);
  assert.match(draw('rest'), /<span class="gj-period-count">到 5\/3 共 1 次休息<\/span>/);
  assert.match(draw('schedule', {...habit, title:' '}), /<h3>重複規則<\/h3>/);
  assert.match(fs.readFileSync(path.join(__dirname, '../app/static/goals.css'), 'utf8'),
    /\.gj-period-count\s*\{[^}]*white-space:\s*nowrap/);
});

for (const enabled of [true, false]) {
  test(`首次設定與六步精靈共用旗標控制的排程（${enabled ? '開啟' : '關閉或非白名單'}）`, async () => {
    const start = '2027-05-01', deadline = '2027-07-30';
    const listeners = {};
    const fields = {'#start-title':{}, '#start-form button.primary':{}};
    const panel = {dataset:{startCalendar:'0'}, querySelector:() => null, closest:() => null};
    const form = {id:'goal-form'};
    const d = {step:2, title:'合成目標', outcome:'合成成果', deadline, actions:[0,1,2].map(i => ({
      title:`習慣 ${i + 1}`, unit:'次', per_occurrence:'1', cycle:'week', weekdays:[], dates:[],
    }))};
    let route, sent;
    const afterSubmit = [];
    const context = vm.createContext({
      state:{me:{owner_id:'synthetic', today:start, repeat_rule_editor:enabled, lumi_hatched:true}},
      document:{
        addEventListener(name, fn) { (listeners[name] ??= []).push(fn); },
        querySelectorAll:() => [], querySelector:() => null,
      },
      window:{scrollTo() {}}, esc:String, link:() => '', heading:() => '',
      $:selector => fields[selector], localStorage:{getItem:() => JSON.stringify(d), setItem() {}, removeItem() {}},
      navigate(value) { route = value; }, showError(error) { throw error; },
      render:async () => {}, requestId:() => 'synthetic-create', storeGoal() {}, BirthUI:{prepare() {}},
      setTimeout(callback) { afterSubmit.push(callback); },
      api:async (url, options) => {
        assert.equal(url, '/goals');
        sent = JSON.parse(JSON.stringify(options.body.actions));
        return {id:'synthetic-goal'};
      },
    });
    const files = ['schedule-model.js', 'repeat-rule.js', 'goals.js', 'onboarding-model.js', 'onboarding.js'];
    vm.runInContext(files.map(name => fs.readFileSync(path.join(__dirname, '../app/static', name), 'utf8')).join('\n'), context);
    const ui = vm.runInContext('({start:OnboardingUI, wizard:GoalsUI})', context);
    for (const action of d.actions) action.repeatEditor = ui.wizard.weeklyEditor([]);

    const startClick = async (dataset) => {
      const button = {dataset, matches:selector => ({
        '[data-start-example]':'startExample', '[data-start-days]':'startDays',
      }[selector] in dataset), closest:() => panel};
      await listeners.click[1]({target:{closest:() => button}});
    };
    await startClick({startExample:'0'});
    await startClick({startDays:'90'});
    assert.equal(route, 'start/habits');
    const first = ui.start.view(route);
    const wizard = ui.wizard.form();
    if (!enabled) {
      assert.match(first, /調整天數/);
      assert.doesNotMatch(first, /重複規則/);
      listeners.toggle[0]({target:{open:true, matches:() => false, querySelector:() => panel}});
      for (const html of [panel.innerHTML, wizard]) {
        assert.match(html, /按月檢視/);
        assert.match(html, /按週檢視/);
        assert.doesNotMatch(html, /重複規則/);
      }
      return;
    }
    assert.match(first, /每天做這三件事/);
    assert.equal([...first.matchAll(/每天・91 天/g)].length, 3);
    assert.doesNotMatch(first, /class="gj-calendar"|<details[^>]* open/);
    assert.match(wizard, /<h3>習慣 1・重複規則<\/h3>/);
    assert.match(wizard, />每週<\/button>/);
    assert.match(wizard, />每月<\/button>/);
    assert.doesNotMatch(first + wizard, /調整天數|按月檢視|按週檢視/);
    const defaultInputs = ['背 20 個單字', '聽力 1 回', '做 10 題閱讀'].map(value => ({value}));
    await ui.start.submit({id:'start-form', dataset:{step:'3'}, querySelectorAll:() => defaultInputs});
    assert.deepEqual(sent.map(action => action.dates), Array(3).fill(Array.from(ui.wizard.allDays(start, deadline))));
    sent = undefined;

    for (const gj of ['clear', 'confirm-calendar']) {
      await startClick({gj, mode:'start', index:'0'});
    }
    let focused = false;
    const week = {disabled:true, isConnected:true, focus() { focused = !this.disabled; }};
    // 模擬共用提交監聽先停用按鈕，顯示驗證錯誤後才恢復。
    const invalidForm = {id:'start-form', dataset:{step:'3'},
      querySelectorAll:() => d.actions.map(({title}) => ({value:title})),
      querySelector(selector) {
        assert.equal(selector, '[data-start-calendar="0"]');
        return {firstChild:true, closest:() => ({matches:() => true}), querySelector(control) {
          assert.equal(control, '[data-gj="cycle-week"]');
          return week;
        }};
      }};
    await assert.rejects(ui.start.submit(invalidForm), /請為習慣 1 至少安排一天。/);
    assert.equal(focused, false);
    assert.equal(sent, undefined);
    week.disabled = false;
    for (const callback of afterSubmit) callback();
    assert.equal(focused, true);

    const cases = [
      {rule:{kind:'week', weekdays:[0,1,2,3,4]}, actions:[{gj:'weekdays'}], excluded:'2027-05-03'},
      {rule:{kind:'date', dates:[15,'last']}, actions:[{gj:'cycle-month'}, {gj:'fixed-date', day:'15'}, {gj:'fixed-date', day:'last'}], excluded:'2027-05-15'},
      {rule:{kind:'ordinal', ordinals:[2,3], weekdays:[6]},
        actions:[{gj:'cycle-month'}, {gj:'month-ordinal'}, {gj:'ordinal', day:'2'},
          {gj:'ordinal', day:'3'}, {gj:'ordinal-weekday', day:'6'}],
        excluded:'2027-05-09'},
    ];
    const expected = cases.map(({rule, excluded}) =>
      expand(rule, start, deadline, {'2027-05-01':true, [excluded]:false}));
    const commands = ({actions, excluded}) =>
      [...actions, {gj:'toggle-day', date:'2027-05-01'}, {gj:'toggle-day', date:excluded},
        {gj:'clear'}, {gj:'cancel-calendar'}];

    for (const [index, item] of cases.entries()) {
      panel.dataset.startCalendar = String(index);
      for (const command of commands(item)) {
        await startClick({...command, mode:'start', index:String(index)});
        if (command.gj === 'clear') assert.match(panel.innerHTML, /這會清空這段安排/);
      }
    }
    await ui.start.submit({id:'start-form', dataset:{step:'3'},
      querySelectorAll:() => d.actions.map(({title}) => ({value:title}))});
    assert.deepEqual(sent.map(action => action.dates), expected);

    fields['#goal-form'] = form;
    for (const [index, item] of cases.entries()) {
      fields[`#action-title-${index}`] = {value:d.actions[index].title};
      fields[`#unit-${index}`] = {value:'次'};
      fields[`#target-${index}`] = {value:'1'};
      for (const command of commands(item)) {
        await listeners.click[0]({target:{closest:() => ({dataset:{...command, mode:'wizard', index:String(index)}})}});
        if (command.gj === 'clear') assert.match(ui.wizard.form(), /這會清空這段安排/);
      }
      await ui.wizard.submit(form);
    }
    await ui.wizard.submit(form);
    assert.deepEqual(sent.map(action => action.dates), expected);
    assert.deepEqual(sent.map(({cycle, weekdays}) => [cycle, weekdays]),
      [['week', [0,1,2,3,4]], ['month', []], ['month', []]]);
  });
}

test('舊曆變更後切回新編輯器，依已存星期與最新日期還原排除', () => {
  const state = {me:{repeat_rule_editor:false}};
  const {calendar, changeCalendar, weeklyEditor} = loadEditor(state);
  const start = '2027-05-03', end = '2027-05-10';
  const habit = {cycle:'week', weekdays:[0], dates:[start, end], repeatEditor:weeklyEditor([0])};
  changeCalendar({dataset:{gj:'toggle-day', date:end}}, habit, start, end);
  state.me.repeat_rule_editor = true;

  assert.match(calendar(habit, 0, start, end), /每週 一・/);
  assert.equal(habit.repeatEditor.overrides[end], false);
  assert.deepEqual(Array.from(habit.dates), [start]);
});
