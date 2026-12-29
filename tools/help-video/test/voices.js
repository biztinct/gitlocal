// Offline. Use a temporary picture and timed silent audio fixtures so these
// checks also run on machines without the Mac voices or a practice site.
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const ffmpeg = require('ffmpeg-static');
const cfg = require('../config');
const { Kit } = require('../kit');
const { Narration, videoSeconds } = require('../voice');
const { loadCase } = require('../scenarios');
const { writeCatalog } = require('../catalog');
const { parseOptions } = require('../run');

const key = 'leave.ask-for-days-off';
const { meta } = loadCase(key);
const langs = ['en', 'vi', 'id'];
const title = { en: 'Tap {ui:Leave}.', vi: 'Chạm {ui:Nghỉ phép}.', id: 'Ketuk {ui:Cuti}.' };
const names = { en: 'Samantha', vi: 'Linh', id: 'Damayanti' };
const audioMs = { en: 800, vi: 3600, id: 1800 };
const ff = (...args) => execFileSync(ffmpeg, ['-v', 'error', '-y', ...args]);
const picture = file => ff('-i', file, '-map', '0:v:0', '-c:v', 'copy', '-f', 'data', '-');

function options() {
  assert.deepEqual(parseOptions([key]).voices, langs);
  const one = parseOptions([key, '--lang', 'en', '--voices', 'id']);
  assert.equal(one.lang, 'en');
  assert.deepEqual(one.voices, ['id']);
  assert.deepEqual(parseOptions(['all', '--lang', 'all', '--voices', 'vi,en']).voices, ['vi', 'en']);
  for (const bad of ['', 'en,en', 'id,', 'en,xx', 'all']) {
    assert.throws(() => parseOptions([key, '--voices', bad]), /voices/);
  }
}

function catalog(root) {
  writeCatalog(root);
  const entries = JSON.parse(fs.readFileSync(path.join(root, 'catalog.json')));
  return entries.find(item => item.key === key).langs;
}

async function fixture(root, { voices, late = false, screen = 'en' } = {}) {
  const outDir = path.join(root, key, screen);
  fs.mkdirSync(outDir, { recursive: true });
  const kit = new Kit(meta, { lang: screen, voices, outDir });
  kit.framesDir = fs.mkdtempSync(path.join(outDir, '.test-'));
  kit.narration = new Narration(kit.voices, kit.framesDir);
  const spoken = {};
  for (const track of kit.narration.tracks) {
    track.synthesize = async (text, file) => {
      spoken[track.lang] = text;
      const ms = audioMs[track.lang];
      ff('-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-t', String(ms / 1000), file);
      return ms;
    };
  }
  kit._encode = seconds => {
    const file = path.join(kit.framesDir, 'video.mp4');
    ff('-f', 'lavfi', '-i', 'testsrc2=size=96x54:rate=25', '-t', String(seconds), '-c:v', 'libx264', file);
    return file;
  };
  kit.page = { isClosed: () => false };
  kit.cdp = { send: async () => {} };
  kit.brandCheck = kit._screenLanguage = async () => {};
  const now = Date.now;
  let ms = kit.started = now();
  Date.now = () => ms;
  kit.hold = async duration => { ms += duration; };
  try {
    await kit.step(title);
    assert.equal(kit.until - kit.started, kit.voices.includes('vi') ? 4000 : 2500);
    const label = { en: 'Leave', vi: 'Nghỉ phép', id: 'Cuti' }[screen];
    assert.equal(spoken.id, 'Ketuk ' + label + '.');
    if (kit.voices.includes('vi')) assert.equal(spoken.vi, 'Chạm ' + label + '.');
    await kit.endStep();
    // Deliberately shorten one slot to check that a non-screen voice can fail.
    if (late) kit.cues[0].end = 3.449;
    await kit.check('Fixture complete', async () => true);
    return await kit.finish();
  } finally {
    Date.now = now;
  }
}

async function test() {
  options();
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'hv-voices-'));
  try {
    const dir = path.join(root, key, 'en');
    const file = suffix => path.join(dir, key + '.en.' + suffix);
    const run = await fixture(root);
    assert.ok(run.passed);
    assert.deepEqual(run.captions, langs);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, 'run.json'))), run);
    const silent = file('silent.mp4');
    assert.equal(videoSeconds(silent), 4);
    const timeline = [];
    for (const lang of langs) {
      assert.deepEqual(run.voices[lang], { name: names[lang], overruns: [] });
      const movie = file(lang + '.mp4');
      assert.equal(videoSeconds(movie), 4);
      assert.deepEqual(picture(movie), picture(silent));
      assert.ok(ff('-i', movie, '-map', '0:a:0', '-f', 's16le', '-').length > 0);
      const vtt = fs.readFileSync(file(lang + '.vtt'), 'utf8');
      timeline.push(vtt.split('\n')[2]);
      assert.match(vtt, /Leave\./);
      assert.doesNotMatch(vtt, /\{ui:/);
    }
    assert.equal(new Set(timeline).size, 1);
    assert.match(timeline[0], /00:00:00.000 --> 00:00:04.000/);
    assert.equal(fs.readdirSync(dir).length, 8);
    const { en, vi } = catalog(root);
    assert.deepEqual(en.voices, langs);
    assert.deepEqual(en.captions, langs);
    assert.equal(en.files.id, key + '.en.id.mp4');
    assert.equal(en.subs.vi, key + '.en.vi.vtt');
    assert.equal(vi, undefined, 'unrecorded screen');
    const report = path.join(dir, 'run.json');
    const recorded = JSON.parse(fs.readFileSync(report));
    assert.equal(en.seconds, recorded.seconds);
    fs.writeFileSync(report, JSON.stringify({ ...recorded, seconds: 97.25 }));
    assert.equal(catalog(root).en.seconds, 97.25, 'A new recording replaces the previous length');
    fs.writeFileSync(report, JSON.stringify(recorded));
    const movie = fs.readFileSync(file('en.mp4'));
    for (const voice of langs) fs.rmSync(file(voice + '.mp4'));
    assert.equal(catalog(root).en, undefined, 'captions and a silent master alone cannot be played');
    for (const voice of langs) fs.writeFileSync(file(voice + '.mp4'), movie);
    fs.rmSync(file('vi.mp4'));
    fs.rmSync(file('id.vtt'));
    assert.deepEqual(catalog(root).en.voices, ['en', 'id']);
    assert.deepEqual(catalog(root).en.captions, ['en', 'vi']);
    const one = await fixture(root, { voices: ['id'] });
    assert.ok(one.passed);
    assert.deepEqual(Object.keys(one.voices), ['id']);
    assert.deepEqual(catalog(root).en.captions, langs);
    assert.deepEqual(catalog(root).en.voices, ['id']);
    assert.ok(!fs.existsSync(file('en.mp4')));
    for (const screen of ['vi', 'id']) {
      assert.ok((await fixture(root, { screen })).passed);
      const entry = catalog(root)[screen];
      assert.deepEqual(entry.voices, langs);
      assert.deepEqual(entry.captions, langs);
      assert.equal(entry.files.en, key + '.' + screen + '.en.mp4');
      assert.equal(entry.subs.id, key + '.' + screen + '.id.vtt');
      const text = fs.readFileSync(path.join(root, key, screen, entry.subs.en), 'utf8');
      assert.ok(text.includes(screen === 'vi' ? 'Tap Nghỉ phép.' : 'Tap Cuti.'));
    }
    const messages = [];
    const previous = console.error;
    let late;
    try {
      console.error = message => messages.push(message);
      late = await fixture(root, { late: true });
    } finally {
      console.error = previous;
    }
    assert.equal(messages.length, 1);
    assert.match(messages[0], /Speech in vi/);
    assert.equal(late.passed, false);
    assert.equal(catalog(root).en, undefined, 'failed run');
    assert.deepEqual(late.voices.en.overruns, []);
    assert.deepEqual(late.voices.id.overruns, []);
    assert.equal(late.voices.vi.overruns[0].over, 0.151);
    assert.ok(!fs.existsSync(file('id.mp4')));
    assert.ok(fs.existsSync(path.join(dir, 'FAILED-' + key + '.en.id.mp4')));
    console.log('PASS voice selection, longest hold, copied picture, equal lengths, names, captions, catalog, retries and overruns');
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

test().catch(error => { console.error(error); process.exitCode = 1; });
