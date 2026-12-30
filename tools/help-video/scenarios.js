const fs = require('node:fs');
const path = require('node:path');
const cfg = require('./config');

function caseKeys() {
  return fs.readdirSync(path.join(__dirname, 'cases'))
    .filter(file => file.endsWith('.js') && file !== 'common.js')
    .map(file => file.slice(0, -3)).sort();
}

function loadCase(key) {
  const scenario = require(`./cases/${key}.js`);
  const { meta } = scenario;
  if (meta?.key !== key) throw new Error(`Expected case key ${key}, saw ${meta?.key}`);
  for (const lang of Object.keys(cfg.langs)) {
    if (!meta.title?.[lang]?.trim() || !Array.isArray(meta.ask?.[lang]) || !meta.ask[lang].length) {
      throw new Error(`Expected a title and search phrases in ${lang} for ${key}, found missing text`);
    }
  }
  if (cfg.brandWord.test(JSON.stringify([meta.title, meta.ask]))) {
    throw new Error(`Expected unbranded title and search phrases, saw a forbidden word in ${key}`);
  }
  return scenario;
}

// Screen choice is independent of voice and subtitle choice.
function screenLanguages(meta, requested = 'all') {
  const screens = meta.shape === 'wide' && meta.set !== 10 ? ['en', 'vi'] : cfg.languages;
  return screens.filter(lang => requested === 'all' || lang === requested);
}

module.exports = { caseKeys, loadCase, screenLanguages };
