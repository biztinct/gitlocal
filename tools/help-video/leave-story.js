const assert = require('node:assert/strict');
const { story, workforce, words: w, cues } = require('./office-story');
const { revealTarget } = require('./office-cue');

function guide(key, tab, title, ask) {
  const studio = tab === 'setup' || tab === 'policies';
  const screen = studio ? {
    pages: [tab === 'setup' ? '/bizapp/leave-set-up' : '/bizapp/leave-policies',
      (tab === 'setup' ? 'Workforce > Settings > Leave set-up > ' : 'Leave policies > ') + title.en],
    ready: tab === 'setup' ? '.pblk-head-actions button.primary' : '.pblp-home button.pbgs-btn--pri',
  } : tab === 'approvals' ? workforce('approvals', 'Approvals', '.pbam-req.is-mine >> nth=0')
    : workforce('timeoff', 'Time Off > ' + tab, '#pbto-tab-overview.on');
  return story(key, { ...screen, set: 11, variant: 'main', browser: { serviceWorkers: 'block' },
    readyTimeout: 60000, readingFloor: 4500, prepare: studio || tab === 'approvals' ? undefined : foldQueue }, title, ask);
}

async function foldQueue(office) {
  const at = s => office.page.locator(s);
  const toggle = at('[data-coach="wf-leave-filters"] button.pbf-toggle');
  await toggle.waitFor();
  if (await toggle.getAttribute('aria-expanded') === 'true') {
    await toggle.press('Enter');
    await at('[data-coach="wf-leave-filters"] button.pbf-toggle[aria-expanded="false"]').waitFor();
    await toggle.blur();
  }
  const fold = at('[data-coach="wf-needs"] button.pbms-dock__x');
  if (await fold.isVisible()) {
    await fold.press('Enter');
    await at('[data-coach="wf-needs"].is-collapsed').waitFor();
  }
}

function scene(kit) {
  const { page, office } = kit;
  const lang = office.lang;
  const at = s => typeof s === 'string' ? page.locator(s) : s;
  const annual = w('Annual leave', 'Nghỉ phép năm', 'Cuti tahunan')[lang];
  const lan = 'Lan Nguyen';
  const named = (selector, name = lan) => at(selector).filter({ hasText: name });
  const show = async (s, text, chapter, opts) => {
    const target = at(s);
    await target.waitFor({ state: 'visible' });
    await target.scrollIntoViewIfNeeded();
    await kit.step(text, { chapter });
    await kit.highlight(target, { park: true, ...opts });
  };
  const tap = async (s, text, chapter, opts) => {
    await kit.step(text, { chapter });
    await kit.tap(at(s), { keyboard: true, ...opts });
  };
  const click = (s, text, chapter, opts) => cues(kit).click(at(s), text, chapter, { keyboard: true, ...opts });
  const tab = async (key, chapter) => {
    const id = '#pbto-tab-' + key;
    await click(id, w('In Time Off, choose @.', 'Trong Nghỉ phép, chọn @.', 'Di menu cuti, pilih @.'), chapter);
    await at(id + '.on').waitFor();
  };
  // Enter through the input itself. Keyboard focus on the surrounding
  // dotted term can bring up a Learn card in front of the recording.
  const fill = async (s, value, text, chapter, { keepFocus = false } = {}) => {
    const field = at(s);
    await field.waitFor();
    await field.scrollIntoViewIfNeeded();
    await field.evaluate(revealTarget);
    await office.settle(field);
    const position = await kit.moveOfficePointer(field);
    assert.ok(position, 'No clear point inside the editor');
    await field.click({ position });
    await kit.moveOfficePointer(field, { beside: true });
    await field.fill(value);
    if (!keepFocus) await field.blur();
    await field.evaluate(revealTarget);
    assert.equal(await field.inputValue(), value);
    if (text) await show(field, text, chapter);
  };
  const choose = async (s, label) => {
    const field = at(s);
    await field.selectOption({ label });
    await field.blur();
    await field.evaluate(revealTarget);
    assert.equal((await field.locator('option:checked').textContent()).trim(), label);
  };
  const action = (method, fn, match) => office.action('pb.timeoff', method, fn, match);
  const records = async () => {
    await tab('records', w('Find the record', 'Tìm sổ nghỉ phép', 'Cari catatan'));
    const kind = '.recs .panel-h select';
    await choose(kind, annual);
    await show(kind, w('Choose annual leave. Each kind has its own figures.',
      'Chọn nghỉ phép năm. Mỗi loại có số liệu riêng.', 'Pilih cuti tahunan. Setiap jenis punya catatan sendiri.'));
    await at('.recs .bal-scroll:not(.is-busy) tr.click').first().waitFor();
  };
  return { at, annual, lan, lang, named, show, tap, click, tab, fill, choose, action, office, records };
}

module.exports = { guide, scene, assert, w };
