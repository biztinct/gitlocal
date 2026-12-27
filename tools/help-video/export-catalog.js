#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { brandWord, outRoot } = require('./config');
const { caseKeys, loadCase } = require('./scenarios');

const languages = ['en', 'vi', 'id'];
const destination = path.resolve(__dirname, '../../pb_help_videos/data/catalog.json');

// This is also the priority for each page's "Show me how" button. Add new
// employee guides here deliberately instead of falling back to filename order.
const guideOrder = [
  'start.sign-in-and-home',
  'start.put-on-your-phone',
  'leave.ask-for-days-off',
  'leave.see-days-left',
  'leave.ask-for-half-a-day',
  'leave.add-a-document',
  'leave.see-where-your-request-is',
  'leave.withdraw-a-request',
  'leave.holidays-and-who-is-away',
  'pay.open-your-payslip',
  'pay.understand-your-payslip',
  'pay.see-your-tax',
  'time.clock-in-and-out',
  'time.see-and-confirm-shifts',
  'time.read-your-timesheet',
  'time.fix-a-clock-time',
  'time.ask-for-overtime',
  'answers.see-your-requests',
  'answers.ask-hr',
  'answers.read-policies',
];

// Read current case text and parking decisions even when the recording
// predates a wording change. Never export login or run data.
function employeeCases() {
  const keys = new Set(caseKeys());
  const rows = JSON.parse(fs.readFileSync(path.join(outRoot, 'catalog.json'), 'utf8'));
  const cases = [];
  for (const row of rows) {
    const { key } = row;
    if (row.parked || row.role !== 'employee' || !keys.has(key)) continue;
    if (!/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(key)) throw new Error('Invalid video key');
    const { meta } = loadCase(key);
    if (meta.parked || meta.role !== 'employee' || !['phone', 'tall'].includes(meta.shape || row.shape || 'phone')) continue;
    keys.delete(key);
    cases.push({ meta, langs: row.langs });
  }
  return cases;
}

function buildCatalog() {
  return employeeCases().map(({ meta, langs }) => {
    const { key, group, role, pages } = meta;
    if (!group || !pages?.length || !pages.every(p => /^\/my(?:\/[a-z0-9_-]+)*$/.test(p))) {
      throw new Error(`Check the group and pages for ${key}`);
    }
    const order = guideOrder.indexOf(key) + 1;
    if (!order) throw new Error(`Choose a place for ${key} in guideOrder.`);
    const entry = { key, order, group, role, shape: 'tall', pages: [...pages], langs: {} };
    // The Home tour ends by showing where to find other pages under More.
    if (key === 'start.sign-in-and-home' && !pages.includes('/my/more')) entry.pages.push('/my/more');
    for (const lang of languages) {
      const title = meta.title?.[lang];
      const phrases = meta.ask?.[lang];
      if (typeof title !== 'string' || !title.trim() || !Array.isArray(phrases) ||
          !phrases.length || phrases.some(p => typeof p !== 'string' || !p.trim())) {
        throw new Error(`Missing title or search phrases for ${key}/${lang}`);
      }
      const length = langs[lang]?.seconds ?? langs.en?.seconds;
      if (!Number.isFinite(length) || length <= 0) throw new Error(`Missing duration for ${key}/${lang}`);
      entry.langs[lang] = {
        title, seconds: Math.max(1, Math.round(length)), phrases,
      };
    }
    if (brandWord.test(JSON.stringify(entry))) throw new Error('Check the wording in the video catalogue');
    return entry;
  }).sort((a, b) => a.order - b.order);
}

if (require.main === module) {
  const catalog = buildCatalog();
  if (!catalog.length) throw new Error('No employee videos found. Check out/catalog.json first.');
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.writeFileSync(destination, JSON.stringify(catalog, null, 2) + '\n');
  console.log(`Wrote ${catalog.length} videos to pb_help_videos/data/catalog.json`);
}

module.exports = { employeeCases, languages, buildCatalog };
