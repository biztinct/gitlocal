const assert = require('node:assert/strict');
const { story, cues, words } = require('./office-story');
const { isoDate, nextWeekday } = require('./cases/common');

function guide(key, lens, path, ready, title, ask) {
  return story(key, { set: 9, variant: 'main', hub: { key: 'people', lens },
    pages: ['/bizapp/action-pb_people_hub', 'People > ' + path],
    ready, readyTimeout: 60000, readingFloor: 4200 }, title, ask);
}

const roster = '[data-coach="pe-roster"] .ppl-card[data-desk-id]';
const chart = '.pboc-search input';
const side = '.pboc-side';
function scene(kit) {
  const { page, office } = kit;
  const at = s => typeof s === 'string' ? page.locator(s) : s;
  // Explanations never hover a help term. Let the normal kit scroll each
  // drawer and measure both samples, including after a translated reflow.
  const show = async (s, line, chapter) => {
    await kit.step(line, { chapter });
    await kit.highlight(at(s), { park: true });
  };
  const tap = async (s, line, chapter, options) => {
    await kit.step(line, { chapter });
    await kit.tap(at(s), options);
  };
  const click = (s, ...args) => cues(kit).click(at(s), ...args);
  const enter = async (s, value, line, chapter) => {
    const field = at(s);
    await field.fill(value);
    await field.blur();
    assert.equal(await field.inputValue(), value);
    await show(field, line, chapter);
  };
  const person = name => at(roster).filter({ has: page.getByText(name, { exact: true }) });
  const jump = async (name, chapter) => {
    await at(chart).fill(name);
    const result = at('.pboc-sugg button').filter({ hasText: name });
    await result.waitFor();
    await show(chart, words('In {ui:Org chart}, search for ' + name + '.',
      'Trong {ui:Sơ đồ tổ chức}, tìm ' + name + '.', 'Di {ui:Org chart}, cari ' + name + '.'), chapter);
    await tap(result, words('Check the job and team before picking the name.',
      'Kiểm tra chức danh và nhóm trước khi chọn tên.', 'Periksa jabatan dan tim sebelum memilih nama.'),
    undefined, { pointAt: result.locator('.pboc-av') });
    await at(side + ' .prof .nm').filter({ hasText: name }).waitFor();
  };
  return { at, show, tap, click, enter, person, jump, office };
}

module.exports = { guide, scene, words, isoDate, nextWeekday, roster, chart, side };
