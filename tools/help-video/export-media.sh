#!/bin/sh
# Use a fresh private folder for each export. Never prune an existing library.
set -eu
umask 077
mode=all
if [ "${1-}" = --b4-only ]; then mode=b4; shift; fi
if [ "${1-}" = --b7-only ]; then mode=b7; shift; fi
if [ "${1-}" = --b6-only ]; then mode=b6; shift; fi
if [ "${1-}" = --b5-only ]; then mode=b5; shift; fi
if [ "${1-}" = --b3-only ]; then mode=b3; shift; fi
if [ "${1-}" = --b2-only ]; then mode=b2; shift; fi
if [ "${1-}" = --b1-only ]; then mode=b1; shift; fi
if [ "${1-}" = --n4-only ]; then mode=n4; shift; fi
if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo "Usage: export-media.sh [--n4-only|--b1-only|--b2-only|--b3-only|--b4-only|--b5-only|--b6-only|--b7-only] <target directory>" >&2
    exit 2
fi

exec node - "$(dirname "$0")" "$1" "$mode" <<'NODE'
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const tools = path.resolve(process.argv[2]);
const { buildCatalog, mergeN4, mergeB1, mergeB2, mergeB3, mergeB4, mergeB5, mergeB6, mergeB7 } = require(path.join(tools, 'export-catalog'));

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
  if (process.argv[4] === 'n4') mergeN4([], false, files);
  else if (process.argv[4] === 'b4') mergeB4([], false, files);
  else if (process.argv[4] === 'b7') mergeB7([], false, files);
  else if (process.argv[4] === 'b6') mergeB6([], false, files);
  else if (process.argv[4] === 'b5') mergeB5([], false, files);
  else if (process.argv[4] === 'b3') mergeB3([], false, files);
  else if (process.argv[4] === 'b2') mergeB2([], false, files);
  else if (process.argv[4] === 'b1') mergeB1([], false, files);
  else buildCatalog(files);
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
