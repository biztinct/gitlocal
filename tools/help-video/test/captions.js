const assert = require('node:assert/strict');
const { minimumMs, vtt } = require('../captions');
const { Kit } = require('../kit');

const short = { en: 'Tap Leave.', vi: 'Chạm Nghỉ phép.', id: 'Ketuk Leave.' };
const long = { en: 'A'.repeat(45), vi: 'ế'.repeat(46), id: 'B'.repeat(75) };
assert.equal(minimumMs(short, 'en'), 2500);
assert.equal(minimumMs(long, 'en'), 5000);
assert.equal(minimumMs(long, 'vi'), 3067);
assert.throws(() => minimumMs({ en: 'Missing translations' }, 'vi'), /vi caption/);
console.log('PASS 2.5 second floor, longest enabled subtitle, rounding up and missing translations');

const chapters = [{ start: 0, title: short }, { start: 59.9999, title: { vi: 'A & B < C' } }];
const settings = 'line:88% position:50% align:center size:90%';
assert.equal(vtt(chapters, 63.125, 'vi'), [
  'WEBVTT', '', '00:00:00.000 --> 00:01:00.000 ' + settings, short.vi, '',
  '00:01:00.000 --> 00:01:03.125 ' + settings, 'A &amp; B &lt; C', '',
].join('\n'));
console.log('PASS WebVTT cue boundaries, final duration, placement, Vietnamese and escaping');

async function pacing() {
  const kit = new Kit({ key: 'dry' }, { lang: 'en' });
  const realNow = Date.now;
  let now = kit.started = 1000;
  const waits = [];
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

pacing().catch(error => { console.error(error); process.exitCode = 1; });
