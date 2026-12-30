const assert = require('node:assert/strict');
const { story, workforce, words, cues } = require('./office-story');
const { nextWeekday, isoDate } = require('./cases/common');

function timeGuide(key, lens, path, ready, title, ask) {
  return story(key, { ...workforce(lens, path, ready), set: 8, variant: 'main',
    readyTimeout: 60000, readingFloor: 3800 }, title, ask);
}

function scene(kit) {
  const { page, office, lang } = kit;
  const at = selector => typeof selector === 'string' ? page.locator(selector) : selector;
  const show = async (selector, line, chapter, options) => {
    await kit.step(line, { chapter });
    await kit.highlight(at(selector), options);
  };
  const tap = async (selector, line, chapter, options) => {
    await kit.step(line, { chapter });
    await kit.tap(at(selector), options);
  };
  const click = (selector, ...args) => cues(kit).click(at(selector), ...args);
  const enter = async (selector, value, line, chapter) => {
    const field = at(selector);
    await field.fill(value);
    assert.equal(await field.inputValue(), value);
    await show(field, line, chapter);
  };
  const tab = async (en, vi, chapter) => {
    const name = lang === 'vi' ? vi : en;
    const button = at('[data-coach="wf-time"] [role=tab]').filter({ has: page.getByText(name, { exact: true }) });
    await tap(button, words('In Time, open {ui:' + en + '}.', 'Trong Chấm công, mở {ui:' + vi + '}.',
      'Di Time, buka {ui:' + en + '}.'), chapter, { keyboard: true });
    assert.equal(await button.getAttribute('aria-selected'), 'true');
  };
  return { show, tap, click, enter, tab, at, office };
}

module.exports = { timeGuide, scene, words, nextWeekday, isoDate };
