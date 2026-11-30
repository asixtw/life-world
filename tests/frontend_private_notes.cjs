const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = readFileSync(path.join(__dirname, '../app/static/app.js'), 'utf8');

test('舊網址進入私人筆記並保留同一人物的返回位置', () => {
  const appRoute = source.slice(source.indexOf('function resolveNotesRoute('), source.indexOf('function notesView('));
  const replacements = [];
  const resolve = vm.runInNewContext(`${appRoute}\nresolveNotesRoute`, {
    URLSearchParams,
    history: {replaceState: (_state, _title, hash) => replacements.push(hash)},
  });
  assert.equal(resolve('notes'), 'private-notes');
  assert.equal(resolve('notes?person='), 'private-notes');
  assert.equal(resolve('theater/p?mode=review&return=person%2Fp%3Ftab%3Dhistory'),
    'private-notes?return=person%2Fp%3Ftab%3Dhistory&person=p');
  assert.equal(resolve('private-notes'), 'private-notes');
  assert.equal(resolve('birth'), 'birth');
  assert.deepEqual(replacements, ['#private-notes', '#private-notes', '#private-notes?return=person%2Fp%3Ftab%3Dhistory&person=p']);
});

test('正常與暫停服務的歡迎頁均移除舊功能名稱', () => {
  const welcomeSource = source.slice(source.indexOf('function welcomeView('), source.indexOf('function profileView('));
  const state = {capabilities: {public_gate_closed: false}};
  const welcome = vm.runInNewContext(`${welcomeSource}\nwelcomeView`, {
    state, button: (_action, label) => label, lumi: () => '',
  });
  assert.doesNotMatch(welcome(), /人物劇場|小劇場|草稿箱/);
  state.capabilities.public_gate_closed = true;
  assert.doesNotMatch(welcome(), /人物劇場|小劇場|草稿箱/);
});

test('共用筆記頁顯示寫作提示、人物範圍及舊筆記操作', () => {
  const view = source.slice(source.indexOf('const notePrompts ='), source.indexOf('function updateNoteDirty('));
  const notesView = vm.runInNewContext(`${view}\nnotesView`, {
    state: {world: {
      people: [{id:'p', name:'小書'}],
      notes: [{id:'n', person_id:'p', kind:'message', title:'舊標題', content:'原文', source_experience_ids:['x']}],
    }},
    heading: (title, subtitle) => title + subtitle,
    time: () => '時間', link: (_route,label) => label, empty: text => text, esc: String,
  });
  const html = notesView(new URLSearchParams('person=p'));
  assert.match(html, /不是每件事都需要有答案。有時候，先寫下來就好。/);
  assert.match(html, /關於〈小書〉的私人筆記/);
  assert.match(html, /想到什麼就寫下來…/);
  assert.match(html, /留下這段想法/);
  assert.deepEqual([...html.matchAll(/data-prompt="\d">([^<]+)/g)].map(match => match[1]),
    ['最近卡住的事', '想對某人說的話', '還沒成形的念頭']);
  assert.match(html, /舊標題/);
  assert.match(html, /引用 1 筆來源/);
  assert.match(html, />編輯<.*\n.*>刪除</);
  assert.doesNotMatch(html, /設成(?:目標)/);
});
