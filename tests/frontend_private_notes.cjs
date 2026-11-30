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
