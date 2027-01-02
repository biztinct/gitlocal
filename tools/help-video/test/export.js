// Offline end-to-end export with dummy media, entirely inside a temporary directory.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { test } = require('node:test');

test('both exports validate the same recordings before writing any files', (t) => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'help-export-'));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const repo = path.join(tmp, 'repo');
  const tools = path.join(repo, 'tools/help-video');
  const out = path.join(tools, 'out');
  fs.mkdirSync(out, { recursive: true });
  for (const file of fs.readdirSync(path.join(__dirname, '..'))) {
    if (file.endsWith('.js') || file === 'cases' || file === 'export-media.sh') {
      fs.cpSync(path.join(__dirname, '..', file), path.join(tools, file), { recursive: true });
    }
  }

  const codes = ['en', 'vi', 'id'];
  const fixture = (key, n4 = false) => {
    const role = key.startsWith('office.') ? 'office' : 'employee';
    const langs = {};
    for (const lang of codes) {
      // Even a stale Indonesian office picture must be ignored.
      const dir = path.join(out, key, lang);
      fs.mkdirSync(dir, { recursive: true });
      const voices = Object.fromEntries(codes.map(code => [code, { name: code }]));
      const run = { key, role, lang, recordedAt: 'sample', seconds: 22, passed: true,
        voices, captions: codes, brandHits: [], login: 'private' };
      if (n4) {
        run.seconds = 85;
        run.chapters = [0, 25, 60].map(start => ({ start, title: { en: 'Check', vi: 'Xem', id: 'Lihat' } }));
      }
      fs.writeFileSync(path.join(dir, 'run.json'), JSON.stringify(run));
      for (const code of codes) {
        const stem = path.join(dir, [key, lang, code].join('.'));
        fs.writeFileSync(stem + '.mp4', 'example');
        fs.writeFileSync(stem + '.vtt', 'WEBVTT\n\n');
      }
      fs.writeFileSync(path.join(dir, key + '.' + lang + '.silent.mp4'), 'private');
      langs[lang] = { ...run, voices: codes };
    }
    return { key, role, langs };
  };
  const rows = ['leave.ask-for-days-off', 'office.approve-leave', 'start.sign-in-and-home'].map(key => fixture(key));
  fs.writeFileSync(path.join(out, 'catalog.json'), JSON.stringify(rows));
  const target = path.join(tmp, 'media');
  const catalog = path.join(repo, 'pb_help_videos/data/catalog.json');
  const media = (dir) => spawnSync('sh', ['export-media.sh', dir], { cwd: tools, encoding: 'utf8' });
  const build = () => spawnSync(process.execPath, ['export-catalog.js'], { cwd: tools, encoding: 'utf8' });
  assert.match(media(path.join(repo, 'bad')).stderr, /outside/);
  const link = path.join(tmp, 'alias');
  fs.symlinkSync(repo, link);
  assert.match(media(path.join(link, 'bad')).stderr, /outside/);

  const key = rows[1].key;
  const caption = path.join(out, key, 'vi', key + '.vi.id.vtt');
  fs.writeFileSync(caption, 'WEBVTT\n\noDoO');
  assert.match(media(target).stderr, /Check captions/);
  assert.match(build().stderr, /Check captions/);
  assert.ok(!fs.existsSync(target) && !fs.existsSync(catalog));
  fs.writeFileSync(caption, 'WEBVTT\n\n');
  const speech = path.join(out, key, 'en', key + '.en.id.mp4');
  fs.unlinkSync(speech);
  assert.match(media(target).stderr, /three voices/);
  assert.ok(!fs.existsSync(target));
  fs.writeFileSync(speech, 'example');
  const result = build();
  assert.equal(result.status, 0, result.stderr);
  const published = JSON.parse(fs.readFileSync(catalog));
  assert.deepEqual(published.map(g => g.role), ['employee', 'employee', 'office']);
  const first = require('../../../pb_help_videos/data/catalog.json')[0];
  assert.equal(published[0].key, 'start.sign-in-and-home');
  assert.equal(published[0].order, 1);
  assert.deepEqual(published[0].pages, first.pages);
  assert.ok(['/my', '/my/home', '/my/wall', '/my/more'].every(page => first.pages.includes(page)));
  assert.deepEqual(published[2].learn, ['wftime']);
  assert.deepEqual(published[2].langs.id.voices, []);
  const update = spawnSync(process.execPath, ['export-catalog.js', '--lessons-only'], { cwd: tools });
  assert.equal(update.status, 0);
  assert.deepEqual(JSON.parse(fs.readFileSync(catalog)), published);
  assert.doesNotMatch(JSON.stringify(published), /private|login|recordedAt/);
  const exported = media(target);
  assert.equal(exported.status, 0, exported.stderr);
  assert.match(media(target).stderr, /empty folder/);
  for (const row of rows) {
    const files = fs.readdirSync(path.join(target, row.key));
    assert.equal(files.length, row.role === 'office' ? 12 : 18);
    for (const name of files) {
      assert.match(name, /^(en|vi|id)\.(en|vi|id)\.(mp4|vtt)$/);
      if (row.role === 'office') assert.ok(!name.startsWith('id.'));
    }
  }

  const run = (...args) => spawnSync(process.execPath, ['export-catalog.js', ...args], { cwd: tools, encoding: 'utf8' });
  const read = () => JSON.parse(fs.readFileSync(catalog));
  assert.equal(run('--prepare-n4').status, 0);
  const prepared = read();
  assert.deepEqual(prepared.slice(0, 3), published);
  const extra = prepared.slice(3);
  assert.equal(extra.length, 6);
  assert.ok(extra.every(item => item.langs.en.seconds === null && !item.langs.vi.voices.length));
  const attempts = extra.map(row => fixture(row.key, true));
  fs.writeFileSync(path.join(out, 'catalog.json'), JSON.stringify(attempts));
  const file = path.join(out, extra[0].key, 'vi', 'run.json');
  const good = JSON.parse(fs.readFileSync(file));
  for (const change of [{ passed: false }, { unchecked: ['result'] }, { chapters: [] }, { seconds: 59 }]) {
    fs.writeFileSync(file, JSON.stringify({ ...good, ...change }));
    assert.notEqual(run('--n4-only').status, 0);
    assert.deepEqual(read(), prepared);
  }
  fs.writeFileSync(file, JSON.stringify(good));
  const subtitle = path.join(path.dirname(file), extra[0].key + '.vi.id.vtt');
  fs.unlinkSync(subtitle);
  const fresh = path.join(tmp, 'six');
  const copy = () => spawnSync('sh', ['export-media.sh', '--n4-only', fresh], { cwd: tools, encoding: 'utf8' });
  assert.notEqual(copy().status, 0);
  assert.ok(!fs.existsSync(fresh));
  assert.notEqual(run('--n4-only').status, 0);
  fs.writeFileSync(subtitle, 'WEBVTT\n\n');
  const result6 = run('--n4-only');
  assert.equal(result6.status, 0, result6.stderr);
  const complete = read();
  assert.deepEqual(complete.slice(0, 3), published);
  assert.ok(complete.slice(3).every(row => row.langs.vi.seconds === 85 && row.langs.en.voices.length === 3));
  assert.equal(run('--prepare-n4').status, 0);
  assert.deepEqual(read(), complete);
  assert.match(copy().stdout, /72 voice and caption files for 6 guides/);

  assert.equal(run('--prepare-b1').status, 0);
  const preparedPay = read();
  assert.deepEqual(preparedPay.slice(0, complete.length), complete);
  const batch = preparedPay.slice(complete.length);
  assert.equal(batch.length, 10);
  assert.ok(batch.every(row => row.langs.en.seconds === null && !row.langs.vi.voices.length));
  const recordings = batch.map(row => fixture(row.key, true));
  fs.writeFileSync(path.join(out, 'catalog.json'), JSON.stringify(recordings.slice(1)));
  assert.notEqual(run('--b1-only').status, 0);
  fs.writeFileSync(path.join(out, 'catalog.json'), JSON.stringify(recordings));
  const firstPay = path.join(out, batch[0].key, 'en', 'run.json');
  const valid = JSON.parse(fs.readFileSync(firstPay));
  fs.writeFileSync(firstPay, JSON.stringify({ ...valid, seconds: 121 }));
  assert.notEqual(run('--b1-only').status, 0);
  assert.deepEqual(read(), preparedPay);
  fs.writeFileSync(firstPay, JSON.stringify(valid));
  const result10 = run('--b1-only');
  assert.equal(result10.status, 0, result10.stderr);
  const final = read();
  assert.deepEqual(final.slice(0, complete.length), complete);
  assert.equal(run('--prepare-n4').status, 0);
  assert.equal(run('--prepare-b1').status, 0);
  assert.deepEqual(read(), final);
  const ten = spawnSync('sh', ['export-media.sh', '--b1-only', path.join(tmp, 'ten')], { cwd: tools, encoding: 'utf8' });
  assert.equal(ten.status, 0, ten.stderr);
  assert.match(ten.stdout, /120 voice and caption files for 10 guides/);

  assert.equal(run('--prepare-b2').status, 0);
  const time = read().slice(final.length);
  assert.equal(time.length, 10);
  assert.ok(time.every(row => row.order > 40 && !row.langs.en.seconds && !row.langs.vi.voices.length));
  const timeRuns = time.map(row => fixture(row.key, true));
  const saveRuns = rows => fs.writeFileSync(path.join(out, 'catalog.json'), JSON.stringify(rows));
  saveRuns(timeRuns.slice(1));
  assert.notEqual(run('--b2-only').status, 0);
  saveRuns(timeRuns);
  const firstTime = path.join(out, time[0].key, 'vi', 'run.json');
  const validated = JSON.parse(fs.readFileSync(firstTime));
  for (const bad of [{ seconds: 59 }, { seconds: 121 }, { passed: false }, { chapters: [] }]) {
    fs.writeFileSync(firstTime, JSON.stringify({ ...validated, ...bad }));
    assert.notEqual(run('--b2-only').status, 0);
    assert.deepEqual(read(), [...final, ...time]);
  }
  fs.writeFileSync(firstTime, JSON.stringify(validated));
  assert.equal(run('--b2-only').status, 0);
  const combined = read();
  assert.deepEqual(combined.slice(0, final.length), final);
  assert.equal(run('--prepare-b2').status, 0);
  assert.deepEqual(read(), combined);
  const mediaTime = spawnSync('sh', ['export-media.sh', '--b2-only', path.join(tmp, 'time')], { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaTime.status, 0, mediaTime.stderr);
  assert.match(mediaTime.stdout, /120 voice and caption files for 10 guides/);

  assert.equal(run('--prepare-b3').status, 0);
  const people = read().slice(combined.length);
  assert.equal(people.length, 10);
  assert.ok(people.every(row => row.order > 50 && !row.langs.vi.seconds && !row.langs.en.voices.length));
  const peopleRuns = people.map(row => fixture(row.key, true));
  saveRuns(peopleRuns.slice(1));
  assert.notEqual(run('--b3-only').status, 0);
  saveRuns(peopleRuns);
  const picture = path.join(out, people[0].key, 'en', 'run.json');
  const original = JSON.parse(fs.readFileSync(picture));
  for (const bad of [{ seconds: 59 }, { seconds: 121 }, { passed: false }, { chapters: [] }, { brandHits: ['bad'] }]) {
    fs.writeFileSync(picture, JSON.stringify({ ...original, ...bad }));
    assert.notEqual(run('--b3-only').status, 0);
    assert.deepEqual(read(), [...combined, ...people]);
  }
  fs.writeFileSync(picture, JSON.stringify(original));
  assert.equal(run('--b3-only').status, 0);
  const all = read();
  assert.deepEqual(all.slice(0, combined.length), combined);
  assert.equal(run('--prepare-b3').status, 0);
  assert.deepEqual(read(), all);
  const mediaPeople = spawnSync('sh', ['export-media.sh', '--b3-only', path.join(tmp, 'people')], { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaPeople.status, 0, mediaPeople.stderr);
  assert.match(mediaPeople.stdout, /120 voice and caption files for 10 guides/);

  assert.equal(run('--prepare-b4').status, 0);
  const preparedHiring = read();
  const hiring = preparedHiring.slice(all.length);
  assert.equal(hiring.length, 10);
  assert.ok(hiring.every(row => row.order > 60 && !row.langs.id.seconds && !row.langs.id.voices.length));
  const runs = hiring.map(row => fixture(row.key, true));
  saveRuns(runs.slice(1));
  assert.notEqual(run('--b4-only').status, 0);
  const id = runs[0].langs.id;
  delete runs[0].langs.id;
  saveRuns(runs);
  assert.notEqual(run('--b4-only').status, 0);
  runs[0].langs.id = id;
  saveRuns(runs);
  const fileHiring = path.join(out, hiring[0].key, 'id', 'run.json');
  const goodHiring = JSON.parse(fs.readFileSync(fileHiring));
  for (const bad of [{ seconds: 59 }, { passed: false }, { unchecked: ['step'] }, { voices: {} },
    { captions: ['en', 'vi'] }, { chapters: [] }, { brandHits: ['bad'] }]) {
    fs.writeFileSync(fileHiring, JSON.stringify({ ...goodHiring, ...bad }));
    assert.notEqual(run('--b4-only').status, 0);
    assert.deepEqual(read(), preparedHiring);
  }
  fs.writeFileSync(fileHiring, JSON.stringify(goodHiring));
  assert.equal(run('--b4-only').status, 0);
  const done = read();
  assert.deepEqual(done.slice(0, all.length), all);
  assert.ok(done.slice(all.length).every(row => row.langs.id.voices.length === 3 && row.langs.id.captions.length === 3));
  assert.equal(run('--prepare-b4').status, 0);
  assert.deepEqual(read(), done);
  const mediaHiring = spawnSync('sh', ['export-media.sh', '--b4-only', path.join(tmp, 'hiring')], { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaHiring.status, 0, mediaHiring.stderr);
  assert.match(mediaHiring.stdout, /180 voice and caption files for 10 guides/);

  assert.equal(run('--prepare-b5').status, 0);
  const draft = read();
  const leave = draft.slice(done.length);
  assert.equal(leave.length, 11);
  assert.equal(leave.at(-1).key, 'office.cancel-approved-leave');
  assert.deepEqual(draft.slice(0, done.length), done);
  assert.ok(leave.every(row => row.order > 70 && row.langs.en.seconds === null));
  const takes = leave.map(row => fixture(row.key, true));
  saveRuns(takes.slice(1));
  assert.notEqual(run('--b5-only').status, 0);
  saveRuns(takes);
  const take = path.join(out, leave[0].key, 'vi', 'run.json');
  const goodLeave = JSON.parse(fs.readFileSync(take));
  for (const bad of [{ passed: false }, { unchecked: ['target'] }, { brandHits: ['bad'] },
    { voices: {} }, { captions: ['vi'] }, { seconds: 121 }, { chapters: [] }]) {
    fs.writeFileSync(take, JSON.stringify({ ...goodLeave, ...bad }));
    assert.notEqual(run('--b5-only').status, 0);
    assert.deepEqual(read(), draft);
  }
  fs.writeFileSync(take, JSON.stringify(goodLeave));
  assert.equal(run('--b5-only').status, 0);
  const finished = read();
  assert.deepEqual(finished.slice(0, done.length), done);
  for (const row of finished.slice(done.length)) {
    assert.deepEqual(row.langs.id.voices, []);
    for (const code of ['en', 'vi']) {
      assert.deepEqual(row.langs[code].voices, codes);
      assert.deepEqual(row.langs[code].captions, codes);
    }
  }
  assert.equal(run('--prepare-b5').status, 0);
  assert.deepEqual(read(), finished);
  const mediaLeave = spawnSync('sh', ['export-media.sh', '--b5-only', path.join(tmp, 'leave')], { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaLeave.status, 0, mediaLeave.stderr);
  assert.match(mediaLeave.stdout, /132 voice and caption files for 11 guides/);

  assert.equal(run('--prepare-b6').status, 0);
  const preparedSetup = read();
  const setup = preparedSetup.slice(finished.length);
  assert.equal(setup.length, 10);
  assert.deepEqual(preparedSetup.slice(0, finished.length), finished);
  assert.ok(setup.every(row => row.order > 81 && !row.langs.vi.seconds));
  const demos = setup.map(row => fixture(row.key, true));
  saveRuns(demos.slice(1));
  assert.notEqual(run('--b6-only').status, 0);
  saveRuns(demos);
  const pathB6 = path.join(out, setup[0].key, 'vi', 'run.json');
  const validSetup = JSON.parse(fs.readFileSync(pathB6));
  for (const bad of [{ seconds: 59 }, { seconds: 121 }, { passed: false }, { unchecked: ['target'] },
    { chapters: [] }, { brandHits: ['bad'] }, { voices: {} }, { captions: ['vi'] }]) {
    fs.writeFileSync(pathB6, JSON.stringify({ ...validSetup, ...bad }));
    assert.notEqual(run('--b6-only').status, 0);
    assert.deepEqual(read(), preparedSetup);
  }
  fs.writeFileSync(pathB6, JSON.stringify(validSetup));
  assert.equal(run('--b6-only').status, 0);
  const completed = read();
  assert.deepEqual(completed.slice(0, finished.length), finished);
  for (const row of completed.slice(finished.length)) {
    assert.deepEqual(row.langs.id.voices, []);
    for (const code of ['en', 'vi']) {
      assert.deepEqual(row.langs[code].voices, codes);
      assert.deepEqual(row.langs[code].captions, codes);
    }
  }
  assert.equal(run('--prepare-b6').status, 0);
  assert.deepEqual(read(), completed);
  const mediaSetup = spawnSync('sh', ['export-media.sh', '--b6-only', path.join(tmp, 'setup')], { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaSetup.status, 0, mediaSetup.stderr);
  assert.match(mediaSetup.stdout, /120 voice and caption files for 10 guides/);

  assert.equal(run('--prepare-b7').status, 0);
  const preparedAcross = read();
  const across = preparedAcross.slice(completed.length);
  assert.equal(across.length, 10);
  assert.deepEqual(preparedAcross.slice(0, completed.length), completed);
  assert.ok(across.every(row => row.order > 91 && !row.langs.en.seconds));
  const examples = across.map(row => fixture(row.key, true));
  saveRuns(examples.slice(1));
  assert.notEqual(run('--b7-only').status, 0);
  saveRuns(examples);
  const vi = path.join(out, across[0].key, 'vi', 'run.json');
  const validAcross = JSON.parse(fs.readFileSync(vi));
  for (const bad of [{ seconds: 59 }, { seconds: 121 }, { passed: false }, { unchecked: ['target'] },
    { chapters: [] }, { brandHits: ['bad'] }, { voices: {} }, { captions: ['vi'] }]) {
    fs.writeFileSync(vi, JSON.stringify({ ...validAcross, ...bad }));
    assert.notEqual(run('--b7-only').status, 0);
    assert.deepEqual(read(), preparedAcross);
  }
  fs.writeFileSync(vi, JSON.stringify(validAcross));
  assert.equal(run('--b7-only').status, 0);
  const finalRows = read();
  assert.deepEqual(finalRows.slice(0, completed.length), completed);
  for (const row of finalRows.slice(completed.length)) {
    assert.deepEqual(row.langs.id.voices, []);
    for (const code of ['en', 'vi']) {
      assert.deepEqual(row.langs[code].voices, codes);
      assert.deepEqual(row.langs[code].captions, codes);
    }
  }
  assert.equal(run('--prepare-b7').status, 0);
  assert.deepEqual(read(), finalRows);
  const mediaAcross = spawnSync('sh', ['export-media.sh', '--b7-only', path.join(tmp, 'across')],
    { cwd: tools, encoding: 'utf8' });
  assert.equal(mediaAcross.status, 0, mediaAcross.stderr);
  assert.match(mediaAcross.stdout, /120 voice and caption files for 10 guides/);
});
