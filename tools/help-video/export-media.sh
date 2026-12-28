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
const { employeeCases, languages, recording } = require(path.join(tools, 'export-catalog'));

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

  // Validate every English set before creating any output.
  const files = [];
  for (const { meta: { key }, langs } of employeeCases()) {
    for (const screen of languages) {
      const media = recording(key, screen, langs[screen]);
      for (const file of media.files) files.push({ key, ...file });
    }
  }
  if (!files.length) throw new Error('No recordings with speech are ready.');
  fs.mkdirSync(root, { recursive: true });
  const folders = new Set();
  for (const { key, source, name } of files) {
    const dir = path.join(root, key);
    if (!folders.has(dir)) {
      fs.mkdirSync(dir);
      folders.add(dir);
    }
    fs.copyFileSync(source, path.join(dir, name), fs.constants.COPYFILE_EXCL);
  }
  console.log(`Copied ${files.length} voice and caption files for ${folders.size} guides.`);
}

try {
  exportMedia();
} catch (error) {
  console.error(error.code || error.message);
  process.exitCode = 1;
}
NODE
