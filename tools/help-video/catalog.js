const fs = require('node:fs');
const path = require('node:path');
const cfg = require('./config');
const { caseKeys, loadCase } = require('./scenarios');

function recording(root, key, lang) {
  const file = path.join(root, key, lang, 'run.json');
  const run = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
  if (run && (run.key !== key || run.lang !== lang)) {
    throw new Error(`Expected ${key}/${lang} at ${file}, saw ${run.key}/${run.lang}`);
  }
  const failedOffice = run?.shape === 'wide' && !run.passed;
  const stem = `${key}.${lang}`;
  return {
    file: failedOffice ? null : `${run?.passed === false ? 'FAILED-' : ''}${stem}.mp4`,
    silent: !failedOffice && run?.voice ? `${stem}.silent.mp4` : null,
    voice: run?.voice ?? null,
    subs: failedOffice ? {} : Object.fromEntries(cfg.subs[lang].map(sub => [sub, `${stem}.${sub}.vtt`])),
    seconds: run?.seconds ?? null, chapters: run?.chapters ?? [], passed: run?.passed ?? null, unchecked: run?.unchecked ?? [],
    recordedAt: run?.recordedAt ?? null, commit: run?.commit ?? null,
  };
}

function writeCatalog(root = cfg.outRoot) {
  const catalog = caseKeys().map(key => {
    const { group, set, role, shape = 'phone', title, ask, pages, parked = null } = loadCase(key).meta;
    const langs = Object.fromEntries(Object.keys(cfg.langs).map(lang => [lang, recording(root, key, lang)]));
    return { key, group, set, role, shape, title, ask, pages, parked, langs };
  });
  fs.mkdirSync(root, { recursive: true });
  fs.writeFileSync(path.join(root, 'catalog.json'), JSON.stringify(catalog, null, 2) + '\n');
}

if (require.main === module) writeCatalog();
module.exports = { writeCatalog };
