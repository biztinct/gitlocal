// The server merges the module template into each language file. A Python
// reference alone keeps a label readable on the server but out of the browser.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const sources = {
  pb_approval_config: {
    'js/builder.js': ['Pay run approval', 'Editing draft v%s', 'Compare published v%s with draft v%s', 'Payroll check'],
    'xml/builder.xml': ['Who sent it?'],
  },
  pb_settings: {
    'js/company_profile.js': ['not filled in'],
    'xml/company_profile.xml': ['Save changes', 'Saving…', 'Your logo'],
  },
};

for (const [module, files] of Object.entries(sources)) {
  test(module + ' keeps the screen references when merging translations', () => {
    const file = path.resolve(__dirname, '../../..', module, 'i18n', module + '.pot');
    const blocks = fs.readFileSync(file, 'utf8').split(/\n\s*\n/);
    for (const [source, labels] of Object.entries(files)) {
      for (const label of labels) {
        const found = blocks.filter(block => block.includes('\nmsgid ' + JSON.stringify(label) + '\n'));
        assert.equal(found.length, 1, label);
        const lines = found[0].split('\n');
        assert.ok(lines.includes('#. module: ' + module), label);
        assert.ok(lines.includes('#. odoo-javascript'), label);
        assert.ok(lines.some(line => line.startsWith('#: code:addons/' + module + '/static/src/' + source + ':')), label);
        if (label === 'Payroll check') {
          assert.ok(lines.includes('#. odoo-python'));
          assert.ok(lines.some(line => line.startsWith('#: code:addons/pb_approval_config/models/matrix_facade.py:')));
        }
      }
    }
  });
}
