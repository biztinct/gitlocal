// Offline checks for the labels and controls shown in the Set-up guides.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = file => fs.readFileSync(path.resolve(__dirname, '../../..', file), 'utf8');

test('the company toolbar wraps when its 369 px of controls exceed the 330 px available', () => {
  const company = read('pb_settings/static/src/scss/company_profile.scss');
  const help = read('pb_help_videos/static/src/office.scss');
  assert.match(company, /\.pbco-top\s*\{[^}]*display: flex;[^}]*flex-wrap: wrap;/);
  assert.match(company, /@media \(max-width: 899px\)[\s\S]*\.pbco-sp \{ display: none; \}/);
  assert.match(company, /\.pbco-brand \{ flex: 1 1 auto; min-width: 0; \}/);
  assert.match(help, /\.pbco-top,[^)]*\) \.pbim-btn\.pbhvo-hint \{[^}]*flex: none;[^}]*width: 44px;[^}]*height: 44px;[^}]*border-radius: 50%/);
});

const labels = {
  biz_access: ['Access Studio', 'Access category', 'Shared access catalogue', 'Category owners',
    'Give a role to %s', 'Give selected roles', 'Take back expired access now', 'Staff', 'Hand my access over',
    '%s to %s', 'From %s'],
  pb_settings: ['Save changes', 'Saving…', 'not filled in', 'Your logo',
    'Returns are checked against these. A wrong number here is a\n              rejected filing.'],
  pb_approval_config: ['Pay run approval', 'Editing draft v%s', 'Compare published v%s with draft v%s',
    'Payroll check', 'Who sent it?'],
  pb_statutory: ['Cancel', 'Done', 'New insurance policy', 'Insurance policy', 'Insurance policies'],
  pb_formula_studio: ['Open', 'Clone', '1 hint', '%s hints', 'components', 'Payroll configurations', 'Operational schemas'],
};
for (const [module, words] of Object.entries(labels)) test(module + ' loads the Set-up labels in both languages', () => {
  for (const lang of ['vi_VN', 'id_ID']) {
    const po = read(module + '/i18n/' + lang + '.po');
    for (const word of words) {
      const found = po.split(/\n\s*\n/).filter(block => block.includes('\nmsgid ' + JSON.stringify(word) + '\n'));
      assert.equal(found.length, 1, lang + ' ' + word);
      const [block] = found;
      assert.ok(block.includes('#. module: ' + module) && block.includes('#. odoo-javascript') &&
        block.includes('#: code:addons/' + module + '/static/src/'), block);
      const value = JSON.parse(block.match(/^msgstr (".*")$/m)[1]);
      assert.ok(value.trim() && value !== word);
      assert.equal(value.split('%s').length, word.split('%s').length, word);
      if (lang === 'vi_VN') {
        assert.doesNotMatch(value, /Hợp đồng bảo hiểm|Lợi nhuận được kiểm tra|gợi ýs/);
        if (word === 'Clone') assert.equal(value, 'Sao chép');
      }
    }
  }
});

test('approval names save once on blur or Enter and never save untouched translations', async () => {
  const js = read('pb_approval_config/static/src/js/builder.js');
  const xml = read('pb_approval_config/static/src/xml/builder.xml');
  const fields = xml.match(/<[^<]*t-on-keydown="onNameKeydown"[^<]*\/>/g);
  assert.equal(fields.length, 3);
  assert.equal(fields.filter(tag => tag.includes('t-on-blur="renameWorkflow"')).length, 2);
  assert.ok(fields.some(tag => tag.includes('t-on-blur="(ev) => this.renameStep')));
  assert.doesNotMatch(xml, /t-on-change="renameWorkflow"/);
  const labels = js.slice(js.indexOf('    get editingDraftLabel()'), js.indexOf('    get bankRoute()'));
  const rename = js.slice(js.indexOf('    onNameKeydown('), js.indexOf('    async renameStep('));
  const step = js.match(/    async renameStep\([\s\S]*?\n    \}/)[0];
  const Editor = vm.runInNewContext('(class {\n' + labels + rename + step + '\n})', {
    _t: (text, ...args) => 'translated ' + text.replace(/%s/g, () => args.shift()),
  });
  const editor = new Editor();
  editor.workflow = { process_key: 'payrun', name: 'Pay run approval' };
  editor.steps = [{ key: 's1', title: 'Payroll check' }];
  editor.state = { data: { workflow: editor.workflow, draft: { revision: 3 }, published: { revision: 2 } } };
  const saves = [];
  editor.save = async () => saves.push([editor.workflow.name, editor.steps[0].title]);
  editor.edit = async change => { change(); await editor.save(); };
  assert.equal(editor.editingDraftLabel, 'translated Editing draft v3');
  assert.equal(editor.compareDraftLabel, 'translated Compare published v2 with draft v3');
  assert.equal(editor.displayName, 'translated Pay run approval');
  assert.equal(editor.stepLabel(editor.steps[0]), 'translated Payroll check');
  const input = { value: editor.displayName, textContent: '', blur: () => editor.renameWorkflow({ target: input }) };
  await input.blur();
  await editor.renameWorkflow({ target: { textContent: editor.displayName } });
  await editor.renameStep('s1', { target: { textContent: editor.stepLabel(editor.steps[0]) } });
  assert.deepEqual(saves, []);
  assert.equal(editor.workflow.name, 'Pay run approval');
  assert.equal(editor.steps[0].title, 'Payroll check');
  input.value = '  Our monthly pay  ';
  let prevented = 0;
  const enter = { key: 'Enter', currentTarget: input, preventDefault: () => prevented++ };
  editor.onNameKeydown({ ...enter, key: 'a' });
  editor.onNameKeydown({ ...enter, isComposing: true });
  assert.deepEqual(saves, []);
  editor.onNameKeydown(enter);
  assert.equal(prevented, 1);
  assert.deepEqual(saves, [['Our monthly pay', 'Payroll check']]);
  assert.equal(editor.displayName, 'Our monthly pay');
  await input.blur();
  input.value = 'Weekly pay';
  await input.blur();
  await editor.renameWorkflow({ target: { textContent: 'New heading' } });
  await editor.renameStep('s1', { target: { textContent: 'Team lead' } });
  await editor.renameStep('s1', { target: { textContent: 'Team lead' } });
  assert.deepEqual(saves.slice(1), [['Weekly pay', 'Payroll check'], ['New heading', 'Payroll check'],
    ['New heading', 'Team lead']]);
  assert.equal(editor.stepLabel({ title: 'Team lead' }), 'Team lead');
});

test('hand-over cards translate both date formats and keep the list gap below the actions', () => {
  const js = read('biz_access/static/src/js/access_board.js');
  const dates = js.match(/    handoverDates\([\s\S]*?\n    \}/)[0];
  for (const [lang, range, open] of [['vi_VN', '1 đến 7', 'Từ 1'], ['id_ID', '1 sampai 7', 'Mulai 1']]) {
    const po = read('biz_access/i18n/' + lang + '.po');
    const board = vm.runInNewContext('({' + dates + '})', {
      _t: (key, ...args) => {
        const block = po.split(/\n\s*\n/).find(b => b.includes('\nmsgid ' + JSON.stringify(key) + '\n'));
        return JSON.parse(block.match(/^msgstr (".*")$/m)[1]).replace(/%s/g, () => args.shift());
      },
    });
    board.day = date => Number(date.slice(-2));
    assert.equal(board.handoverDates({ date_start: '2027-01-01', date_end: '2027-01-07' }), range);
    assert.equal(board.handoverDates({ date_start: '2027-01-01' }), open);
  }
  assert.match(read('biz_access/static/src/xml/access_board.xml'), /t-esc="handoverDates\(hv\)"/);
  assert.match(read('biz_access/static/src/xml/access_studio.xml'), /class="pbva-studio-actions pbva-handover-bar"/);
  assert.match(read('biz_access/static/src/scss/access_studio.scss'), /\.pbva-handover-bar\s*\{\s*margin-bottom:\s*12px;/);
});

test('button and hint translations are used by the templates', () => {
  const studio = read('pb_formula_studio/static/src/xml/studio.xml');
  assert.match(studio, /t-esc="csHintCount\(c.problem_counts.hint\)"/);
  assert.match(studio, /<t t-else="">Open<\/t>/);
  const js = read('pb_formula_studio/static/src/js/formula_studio.js');
  const body = js.slice(js.indexOf('    csHintCount('), js.indexOf('    csCycleLabel('));
  const { csHintCount } = vm.runInNewContext('({' + body + '})', {
    _t: (text, count) => text === '1 hint' ? '1 gợi ý' : count + ' gợi ý',
  });
  assert.equal(csHintCount(1), '1 gợi ý');
  assert.equal(csHintCount(2), '2 gợi ý');
  assert.match(read('pb_statutory/static/src/xml/statutory_wizards.xml'), />Done<\/t><t t-else="">Cancel<\/t>/);
  assert.match(read('pb_settings/static/src/xml/company_profile.xml'), /<span t-else="">Save changes<\/span>/);
  assert.match(read('biz_access/static/src/xml/access_board.xml'), /state.granting.person \? giveSelectedLabel/);
});
