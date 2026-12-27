#!/bin/sh
# Use a fresh private folder for each export. Never prune an existing library.
set -eu
if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "Usage: export-media.sh <target directory>" >&2
    exit 2
fi

exec node - "$(dirname "$0")" "$1" <<'NODE'
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const tools = path.resolve(process.argv[2]);
const { employeeCases, languages } = require(path.join(tools, 'export-catalog'));
const { brandWord, outRoot } = require(path.join(tools, 'config'));

function exportMedia() {
  const target = path.resolve(process.argv[3]);
  const repo = fs.realpathSync(path.resolve(tools, '../..'));
  // Resolve existing ancestors before creating anything, including through links.
  let parent = target;
  while (!fs.existsSync(parent)) parent = path.dirname(parent);
  const root = path.resolve(fs.realpathSync(parent), path.relative(parent, target));
  if (root === repo || root.startsWith(repo + path.sep)) {
    throw new Error('Choose a private folder outside the repository.');
  }
  if (fs.existsSync(root) && fs.readdirSync(root).length) {
    throw new Error('Choose an empty folder so old recordings cannot be published.');
  }

  const pairs = [];
  for (const { meta: { key }, langs } of employeeCases()) {
    for (const lang of languages) {
      const info = langs[lang];
      if (!info?.passed || !info.voice?.name) {
        console.warn(`Skipping ${key}/${lang}. A passed recording with speech is needed.`);
        if (lang === 'en') break;
        continue;
      }
      const dir = path.join(outRoot, key, lang);
      const run = JSON.parse(fs.readFileSync(path.join(dir, 'run.json'), 'utf8'));
      if (run.key !== key || run.lang !== lang || run.passed !== true ||
          run.voice?.name !== info.voice.name || run.recordedAt !== info.recordedAt || run.brandHits?.length) {
        throw new Error(`Check the run and refresh the catalogue for ${key}/${lang}.`);
      }
      if (run.unchecked?.length) console.warn(`${key}/${lang} has unchecked steps. Review before publishing.`);
      const video = path.join(dir, `${key}.${lang}.mp4`);
      const captions = path.join(dir, `${key}.${lang}.${lang}.vtt`);
      for (const file of [video, captions]) {
        const stat = fs.lstatSync(file);
        if (!stat.isFile() || !stat.size) throw new Error(`Missing media for ${key}/${lang}.`);
      }
      const text = fs.readFileSync(captions, 'utf8');
      if (!text.startsWith('WEBVTT') || brandWord.test(text)) throw new Error(`Check captions for ${key}/${lang}.`);
      pairs.push({ key, lang, video, captions });
    }
  }
  if (!pairs.length) throw new Error('No recordings with speech are ready.');
  fs.mkdirSync(root, { recursive: true });
  for (const { key, lang, video, captions } of pairs) {
    const dir = path.join(root, key);
    if (lang === 'en') fs.mkdirSync(dir);
    fs.copyFileSync(captions, path.join(dir, lang + '.vtt'), fs.constants.COPYFILE_EXCL);
    fs.copyFileSync(video, path.join(dir, lang + '.mp4'), fs.constants.COPYFILE_EXCL);
  }
  console.log(`Copied ${pairs.length} recordings with captions.`);
}

try {
  exportMedia();
} catch (error) {
  console.error(error.code || error.message);
  process.exitCode = 1;
}
NODE
