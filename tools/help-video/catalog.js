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
  const prefix = run?.passed === false ? 'FAILED-' : '';
  const present = name => {
    if (!run || failedOffice) return false;
    const stat = fs.statSync(path.join(root, key, lang, name), { throwIfNoEntry: false });
    return stat?.isFile() && stat.size > 0;
  };
  // Only advertise tracks from this recording that still exist on disk.
  // Older runs have a single, unsuffixed movie and no caption list.
  const files = {}, subs = {};
  for (const language of cfg.languages) {
    const movie = `${prefix}${stem}.${language}.mp4`;
    const subtitle = `${stem}.${language}.vtt`;
    if (run?.voices?.[language]?.name && present(movie)) files[language] = movie;
    if ((!run?.captions || run.captions.includes(language)) && present(subtitle)) subs[language] = subtitle;
  }
  const legacy = `${prefix}${stem}.mp4`;
  if (!run?.voices && run?.voice?.name && present(legacy)) files[lang] = legacy;
  const voices = Object.keys(files);
  const preferred = files[lang] ? lang : files.en ? 'en' : voices[0];
  return {
    voices, captions: Object.keys(subs), files, subs,
    file: files[preferred] ?? null,
    silent: present(`${stem}.silent.mp4`) ? `${stem}.silent.mp4` : null,
    voice: run?.voices?.[preferred] ?? run?.voice ?? null,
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
