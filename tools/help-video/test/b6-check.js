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
    'Give a role to %s', 'Give selected roles', 'Take back expired access now', 'Staff', 'Hand my access over'],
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

test('the approval editor translates default names without renaming a saved route or reviewer', async () => {
  const js = read('pb_approval_config/static/src/js/builder.js');
  const labels = js.slice(js.indexOf('    get editingDraftLabel()'), js.indexOf('    get bankRoute()'));
  const rename = js.slice(js.indexOf('    async renameWorkflow('), js.indexOf('    async renameStep('));
  const step = js.match(/    async renameStep\([\s\S]*?\n    \}/)[0];
  const Editor = vm.runInNewContext('(class {\n' + labels + rename + step + '\n})', {
    _t: (text, ...args) => 'translated ' + text.replace(/%s/g, () => args.shift()),
  });
  const editor = new Editor();
  editor.workflow = { process_key: 'payrun', name: 'Pay run approval' };
  editor.steps = [{ key: 's1', title: 'Payroll check' }];
  editor.state = { data: { draft: { revision: 3 }, published: { revision: 2 } } };
  assert.equal(editor.editingDraftLabel, 'translated Editing draft v3');
  assert.equal(editor.compareDraftLabel, 'translated Compare published v2 with draft v3');
  assert.equal(editor.displayName, 'translated Pay run approval');
  assert.equal(editor.stepLabel(editor.steps[0]), 'translated Payroll check');
  await editor.renameWorkflow({ target: { textContent: editor.displayName } });
  await editor.renameStep('s1', { target: { textContent: editor.stepLabel(editor.steps[0]) } });
  assert.equal(editor.workflow.name, 'Pay run approval');
  assert.equal(editor.steps[0].title, 'Payroll check');
  editor.workflow.name = 'Our monthly pay';
  assert.equal(editor.displayName, 'Our monthly pay');
  assert.equal(editor.stepLabel({ title: 'Team lead' }), 'Team lead');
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
