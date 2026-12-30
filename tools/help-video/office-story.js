const assert = require('node:assert/strict');
const { people } = require('./cases/common');
const { words } = require('./office');

// One cue per action. For a named button the kit reads the label from
// the real control, then uses the picture's wording in all three tracks.
function story(key, screen, title, ask) {
  return { key: 'office.' + key, group: 'Back office', set: 6, role: 'office', shape: 'wide',
    login: people.hr.login, ...screen, title, ask };
}

function workforce(lens, path, ready) {
  return { pages: ['/bizapp/action-pb_workforce', 'Workforce > ' + path], workforceLens: lens, ready };
}

function cues(kit) {
  const { office } = kit;
  const say = async (target, text, chapter, tap = false) => {
    await kit.step(text, { chapter });
    await (tap ? kit.tap(target) : kit.highlight(target));
  };
  const click = async (target, text, chapter, options) => {
    const label = await office.labels(target, {});
    const name = label[office.lang];
    assert.ok(name && name.length < 70, 'Expected a short button label');
    const titles = Object.fromEntries(Object.entries(text).map(([lang, line]) =>
      [lang, line.replace('@', '{ui:' + name + '}')]));
    await kit.step(titles, { chapter });
    await kit.tap(target, options);
  };
  return { say, click };
}

module.exports = { story, workforce, cues, words };
