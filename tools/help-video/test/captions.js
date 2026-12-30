const assert = require('node:assert/strict');
const { minimumMs, screenWords, vtt } = require('../captions');
const { Kit } = require('../kit');
const { overruns } = require('../voice');

const short = { en: 'Tap Leave.', vi: 'Chạm Nghỉ phép.', id: 'Ketuk Leave.' };
const long = { en: 'A'.repeat(45), vi: 'ế'.repeat(46), id: 'B'.repeat(75) };
assert.equal(minimumMs(short, 'en'), 2500);
assert.equal(minimumMs(long, 'en'), 5000);
assert.equal(minimumMs(long, 'vi'), 5000);
assert.throws(() => minimumMs({ en: short.en, id: short.id }, 'id'), /vi caption/);
assert.equal(minimumMs(short, 'id', 3200), 3600);
assert.equal(minimumMs(long, 'id', 3200), 5000);
const marked = { en: 'Open {ui:Leave}. Tap {ui:Send for approval}.',
  vi: 'Mở {ui:Nghỉ phép}. Chạm {ui:Gửi duyệt}.', id: 'Buka {ui:Cuti}. Ketuk {ui:Kirim untuk persetujuan}.' };
assert.equal(screenWords(marked, 'en').vi, 'Mở Leave. Chạm Send for approval.');
assert.equal(screenWords(marked, 'vi').id, 'Buka Nghỉ phép. Ketuk Gửi duyệt.');
assert.equal(screenWords(marked, 'id').en, 'Open Cuti. Tap Kirim untuk persetujuan.');
assert.deepEqual(screenWords(short, 'vi'), short);
assert.throws(() => screenWords({ ...marked, vi: 'Mở {ui:Nghỉ phép}.' }, 'en'), /Mismatched/);
assert.throws(() => minimumMs({ en: 'Missing translations' }, 'vi'), /vi caption/);
console.log('PASS 2.5 second floor, longest enabled subtitle, rounding up and missing translations');

const chapters = [{ start: 0, title: short }, { start: 59.9999, title: { vi: 'A & B < C' } }];
const settings = 'line:88% position:50% align:center size:90%';
assert.equal(vtt(chapters, 63.125, 'vi'), [
  'WEBVTT', '', '00:00:00.000 --> 00:01:00.000 ' + settings, short.vi, '',
  '00:01:00.000 --> 00:01:03.125 ' + settings, 'A &amp; B &lt; C', '',
].join('\n'));
console.log('PASS WebVTT cue boundaries, final duration, placement, Vietnamese and escaping');
const moved = vtt([{ start: 1, end: 5, title: short, captionTop: true }, { start: 7, title: short }], 10, 'en');
assert.match(moved, /00:00:01.000 --> 00:00:05.000 line:10%/);
assert.match(moved, /00:00:07.000 --> 00:00:10.000 line:88%/);
for (const amp of ['&', '&amp;']) {
  const cues = [{ start: 0, end: 5, title: { en: 'Lock week ' + amp + ' send to payroll' } },
    { start: 9, title: { en: 'Week locked' } }];
  const result = vtt(cues, 14, 'en');
  assert.match(result, /Lock week &amp; send to payroll/);
  assert.doesNotMatch(result, /&amp;amp;/);
  assert.match(result, /00:00:00.000 --> 00:00:05.000/);
  assert.equal(overruns(cues, [5151, 2000], 14).length, 1, 'loading time cannot cover late speech');
}

async function pacing() {
  const kit = new Kit({ key: 'dry' }, { lang: 'en' });
  const realNow = Date.now;
  let now = kit.started = 1000;
  const waits = [];
  kit.narration = { measure: async () => 0 };
  kit.hold = async ms => { waits.push(ms); now += ms; };
  kit.brandCheck = kit._screenLanguage = async () => {};
  try {
    Date.now = () => now;
    await kit.step(short);
    now += 750;
    await kit.step(long);
    now += 5100;
    await kit.step(short);
    await kit.endStep();
    assert.deepEqual(waits, [1750, 2500]);
    assert.deepEqual(kit.chapters.map(chapter => chapter.start), [0, 2.5, 7.6]);
  } finally {
    Date.now = realNow;
  }
  console.log('PASS next step and final step wait only for the remaining reading time');
}

async function spokenPacing() {
  const kit = new Kit({ key: 'dry' }, { lang: 'id' });
  const realNow = Date.now;
  let now = kit.started = 1000;
  const waits = [];
  kit.hold = async ms => { waits.push(ms); now += ms; };
  kit.brandCheck = kit._screenLanguage = async () => {};
  kit.narration = {
    async measure(text) {
      assert.deepEqual(text, short);
      now += 100;
      return 3600;
    },
  };
  try {
    Date.now = () => now;
    await kit.step(short);
    now += 900;
    await kit.step(short);
    now += 4500;
    await kit.step(short);
    await kit.endStep();
    assert.deepEqual(waits, [3000, 3900]);
    assert.deepEqual(kit.chapters.map(chapter => chapter.start), [0, 4, 8.6]);
  } finally {
    Date.now = realNow;
  }
  console.log('PASS Indonesian speech plus 400 ms, including work already done and the last step');
}

const timed = [{ start: 0.02 }, { start: 2.52 }, { start: 5.02 }];
assert.deepEqual(overruns(timed, [2650, 2000, 2650], 7.52), []);
assert.deepEqual(overruns(timed, [2651, 2500, 2800], 7.52), [
  { cue: 1, slot: 2.5, spoken: 2.651, over: 0.151 },
  { cue: 3, slot: 2.5, spoken: 2.8, over: 0.3 },
]);
console.log('PASS 150 ms allowed, 151 ms rejected, final slot measured to video end');

async function visiblePhoneCue() {
  const kit = new Kit({ key: 'dry' }, { lang: 'vi' });
  const realNow = Date.now;
  let now = kit.started = 1000, covered = false, marked = false;
  const times = [];
  kit.hold = async ms => { now += ms; };
  kit.brandCheck = kit._screenLanguage = async () => {};
  kit.narration = { measure: async () => 3600 };
  const button = {
    isConnected: true, closest: () => null, contains: node => node === button,
    scrollIntoView: () => { now += 600; },
    getBoundingClientRect: () => ({ left: 10, right: 110, top: 700, bottom: 750, width: 100, height: 50 }),
    animate: () => { marked = true; return { cancel: () => { marked = false; } }; },
  };
  const target = {
    waitFor: async () => {},
    evaluateHandle: async create => {
      const context = {
        innerHeight: 844, innerWidth: 390, performance: { now: () => now },
        document: {
          querySelector: () => ({ getBoundingClientRect: () => ({ top: covered ? 740 : 780, height: 64 }) }),
          elementFromPoint: () => button,
        },
        setTimeout: (cb, ms) => { now += ms; cb(); },
        getComputedStyle: () => {
          times.push(now);
          return { outlineColor: marked ? 'rgb(232, 89, 12)' : 'transparent' };
        },
      };
      const handle = await require('node:vm').runInNewContext('(' + create + ')', context)(button);
      return { evaluate: async fn => fn(handle), dispose: async () => {} };
    },
  };
  try {
    Date.now = () => now;
    await kit.step(short);
    await kit.present(target, short);
    assert.equal(kit.cues[0].end, 4);
    assert.equal(kit.cues[1].start, 4.6);
    assert.equal(kit.cues[1].end, 8.6);
    assert.deepEqual(times, [5600, 7000, 9000, 9600]);
    assert.equal(marked, false);
    covered = true;
    await assert.rejects(kit.present(target, short), /clipped or covered/);
    assert.equal(kit.cues.length, 2);
  } finally {
    Date.now = realNow;
  }
  console.log('PASS phone outline at start, 35%, 85% and end, with covered Send rejected');
}

pacing().then(spokenPacing).then(visiblePhoneCue).catch(error => { console.error(error); process.exitCode = 1; });
