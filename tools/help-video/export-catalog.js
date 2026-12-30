#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { brandWord, outRoot } = require('./config');
const { caseKeys, loadCase, screenLanguages } = require('./scenarios');

const languages = ['en', 'vi', 'id'];
const destination = path.resolve(__dirname, '../../pb_help_videos/data/catalog.json');

// Only publish stable screen identifiers, never recorder selectors or accounts.
// Workforce declares its tab groups in the client. The drift test compares
// these with the actual tab definitions, including any additions or removals.
const office = {
  'office.run-a-pay-run': {
    learn: ['runpayroll', 'payruns'],
    group: 'Payroll', screen: { tag: 'pb_pay_hub', lens: 'runs' },
    access: { menu: 'pb_payhub.item_pay_run', rule: 'runs' },
  },
  'office.add-an-employee': {
    learn: ['employees'],
    group: 'People', screen: { tag: 'pb_new_hire_studio' },
    access: { menu: 'pb_people_hub.item_people', rule: 'hire' },
  },
  'office.approve-leave': {
    learn: ['wftime'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'timeoff', tab: 'overview' },
    access: { menu: 'pb_mission.item_workforce', rule: 'leave',
      groups: ['hr_holidays.group_hr_holidays_user', 'hr.group_hr_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
  'office.close-the-time': {
    learn: ['wfclose'],
    group: 'Workforce', screen: { tag: 'pb_workforce', lens: 'close' },
    access: { menu: 'pb_mission.item_workforce', rule: 'close',
      groups: ['hr_attendance.group_hr_attendance_manager', 'om_hr_payroll.group_hr_payroll_manager'] },
  },
};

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
  ...Object.keys(office),
];

// Read current case text and parking decisions even when the recording
// predates a wording change. Never export login or run data.
function guideCases() {
  const keys = new Set(caseKeys());
  const rows = JSON.parse(fs.readFileSync(path.join(outRoot, 'catalog.json'), 'utf8'));
  const cases = [];
  for (const row of rows) {
    const { key } = row;
    if (row.parked || !['employee', 'office'].includes(row.role) || !keys.has(key)) continue;
    if (!/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(key)) throw new Error('Invalid video key');
    const { meta } = loadCase(key);
    if (meta.parked || meta.role !== row.role) continue;
    if (meta.role === 'office') {
      if (!office[key] || meta.shape !== 'wide') throw new Error(`Check the office screen for ${key}`);
    } else if (!['phone', 'tall'].includes(meta.shape || row.shape || 'phone')) continue;
    keys.delete(key);
    cases.push({ meta, langs: row.langs });
  }
  return cases;
}

// Both exports must describe the same files. Never infer a successful voice
// from an MP4 left by an older run or publish the silent master.
function recording(key, screen, info) {
  const dir = path.join(outRoot, key, screen);
  const result = { voices: [], captions: [], files: [] };
  const listed = (items, lang) => Array.isArray(items) ? items.includes(lang) : !!items?.[lang];
  if (info?.passed === true) {
    for (const folder of [path.join(outRoot, key), dir]) {
      if (!fs.lstatSync(folder).isDirectory()) throw new Error('Check the recording folder.');
    }
    const run = JSON.parse(fs.readFileSync(path.join(dir, 'run.json'), 'utf8'));
    if (run.key !== key || run.lang !== screen || run.passed !== true ||
        run.recordedAt !== info.recordedAt || run.brandHits?.length) {
      throw new Error(`Check the run and refresh the catalogue for ${key}/${screen}.`);
    }
    if (run.unchecked?.length) console.warn(`${key}/${screen} has unchecked steps. Review before publishing.`);
    for (const lang of languages) {
      for (const [kind, ext] of [['voices', 'mp4'], ['captions', 'vtt']]) {
        if (!listed(info[kind], lang) || !listed(run[kind], lang)) continue;
        if (kind === 'voices') {
          const voice = run.voices[lang];
          if (!voice.name || voice.overruns?.length) continue;
          if (info.voices[lang]?.name && info.voices[lang].name !== voice.name) {
            throw new Error(`Refresh the voice list for ${key}/${screen}.`);
          }
        }
        const name = `${screen}.${lang}.${ext}`;
        const source = path.join(dir, `${key}.${name}`);
        const stat = fs.lstatSync(source, { throwIfNoEntry: false });
        if (!stat?.isFile() || !stat.size) continue;
        if (ext === 'vtt') {
          const text = fs.readFileSync(source, 'utf8');
          if (!text.startsWith('WEBVTT') || brandWord.test(text)) {
            throw new Error(`Check captions for ${key}/${screen}/${lang}.`);
          }
        }
        result[kind].push(lang);
        result.files.push({ source, name });
      }
    }
  }
  if (screen === 'en' && (result.voices.length !== languages.length || result.captions.length !== languages.length)) {
    throw new Error(`English screens need all three voices and all three caption files for ${key}.`);
  }
  // A caption file on its own has no matching picture to play.
  return result.voices.length ? result : { voices: [], captions: [], files: [] };
}

function buildCatalog(files = []) {
  return guideCases().map(({ meta, langs }) => {
    const { key, group, role, pages } = meta;
    if (role === 'employee' && (!group || !pages?.length || !pages.every(p => /^\/my(?:\/[a-z0-9_-]+)*$/.test(p)))) {
      throw new Error(`Check the group and pages for ${key}`);
    }
    const order = guideOrder.indexOf(key) + 1;
    if (!order) throw new Error(`Choose a place for ${key} in guideOrder.`);
    const entry = role === 'office'
      ? { key, order, role, shape: 'wide', ...office[key], langs: {} }
      : { key, order, group, role, shape: 'tall', pages: [...pages], langs: {} };
    const screens = screenLanguages(meta);
    // The Home tour ends by showing where to find other pages under More.
    if (key === 'start.sign-in-and-home' && !pages.includes('/my/more')) entry.pages.push('/my/more');
    for (const lang of languages) {
      const title = meta.title?.[lang];
      const phrases = meta.ask?.[lang];
      if (typeof title !== 'string' || !title.trim() || !Array.isArray(phrases) ||
          !phrases.length || phrases.some(p => typeof p !== 'string' || !p.trim())) {
        throw new Error(`Missing title or search phrases for ${key}/${lang}`);
      }
      const picture = screens.includes(lang) ? lang : 'en';
      const length = langs[picture]?.seconds ?? langs.en?.seconds;
      if (!Number.isFinite(length) || length <= 0) throw new Error(`Missing duration for ${key}/${lang}`);
      const media = recording(key, lang, screens.includes(lang) ? langs[lang] : null);
      for (const file of media.files) files.push({ key, ...file });
      const { voices, captions } = media;
      entry.langs[lang] = {
        title, seconds: Math.max(1, Math.round(length)), phrases, voices, captions,
      };
    }
    if (brandWord.test(JSON.stringify(entry))) throw new Error('Check the wording in the video catalogue');
    return entry;
  }).sort((a, b) => a.order - b.order);
}

// A lesson-only update needs no private recording directory. Preserve published
// media details verbatim and refuse to change screens or access in this mode.
function refreshLessons(rows) {
  const assert = require('node:assert/strict');
  return rows.map(row => {
    if (row.role !== 'office') return row;
    const { learn, ...screen } = office[row.key];
    const { key, order, role, shape, langs, learn: previous, ...published } = row;
    assert.deepEqual(screen, published);
    return { key, order, role, shape, ...office[key], langs };
  });
}

if (require.main === module) {
  const catalog = process.argv[2] === '--lessons-only'
    ? refreshLessons(JSON.parse(fs.readFileSync(destination, 'utf8'))) : buildCatalog();
  if (!catalog.length) throw new Error('No videos found. Check out/catalog.json first.');
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.writeFileSync(destination, JSON.stringify(catalog, null, 2) + '\n');
  console.log(`Wrote ${catalog.length} videos to pb_help_videos/data/catalog.json`);
}

module.exports = { guideCases, languages, recording, buildCatalog };
