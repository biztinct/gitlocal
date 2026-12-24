const fs = require('node:fs');
const path = require('node:path');
const cfg = require('./config');

function recording(key, lang) {
  const file = path.join(cfg.outRoot, key, lang, 'run.json');
  const run = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
  if (run && (run.key !== key || run.lang !== lang)) {
    throw new Error(`Expected ${key}/${lang} at ${file}, saw ${run.key}/${run.lang}`);
  }
  const stem = `${key}.${lang}`;
  return {
    file: `${run?.passed === false ? 'FAILED-' : ''}${stem}.mp4`,
    subs: Object.fromEntries(cfg.subs[lang].map(sub => [sub, `${stem}.${sub}.vtt`])),
    seconds: run?.seconds ?? null, chapters: run?.chapters ?? [], passed: run?.passed ?? null, unchecked: run?.unchecked ?? [],
    recordedAt: run?.recordedAt ?? null, commit: run?.commit ?? null,
  };
}

const catalog = [];
for (const file of fs.readdirSync(path.join(__dirname, 'cases')).sort()) {
  if (!file.endsWith('.js') || file === 'common.js') continue;
  const { key, group, set, role, title, ask, pages } = require('./cases/' + file).meta;
  if (cfg.brandWord.test(JSON.stringify([title, ask]))) {
    throw new Error(`Expected unbranded title and search phrases, saw a forbidden word in ${key}`);
  }
  const langs = Object.fromEntries(Object.keys(cfg.langs).map(lang => [lang, recording(key, lang)]));
  catalog.push({ key, group, set, role, title, ask, pages, langs });
}
fs.mkdirSync(cfg.outRoot, { recursive: true });
fs.writeFileSync(path.join(cfg.outRoot, 'catalog.json'), JSON.stringify(catalog, null, 2) + '\n');
