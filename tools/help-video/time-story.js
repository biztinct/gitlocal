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
    const tabs = '[data-coach="wf-time"] [role=tab]';
    const label = page.getByText(name, { exact: true });
    const button = at(tabs).filter({ has: label });
    // Keyboard focus and hovering the label both open Learn. Outline the
    // whole tab, but move to and click its icon through the safe pointer route.
    await tap(button, words('In Time, open {ui:' + en + '}.', 'Trong Chấm công, mở {ui:' + vi + '}.',
      'Di Time, buka {ui:' + en + '}.'), chapter, { pointAt: button.locator('.pbtimehub-lens__ic') });
    await at(tabs + '.is-on').filter({ has: label }).waitFor();
  };
  return { show, tap, click, enter, tab, at, office };
}

module.exports = { timeGuide, scene, words, nextWeekday, isoDate };
