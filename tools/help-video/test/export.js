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
  const rows = ['leave.ask-for-days-off', 'office.approve-leave', 'start.sign-in-and-home'].map((key) => {
    const role = key.startsWith('office.') ? 'office' : 'employee';
    const langs = {};
    for (const lang of codes) {
      // Even a stale Indonesian office picture must be ignored.
      const dir = path.join(out, key, lang);
      fs.mkdirSync(dir, { recursive: true });
      const voices = Object.fromEntries(codes.map(code => [code, { name: code }]));
      const run = { key, role, lang, recordedAt: 'sample', seconds: 22, passed: true,
        voices, captions: codes, brandHits: [], login: 'private' };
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
  });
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
});
