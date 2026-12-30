// Exercise each script and its saved-result checks without a browser, app, voice or database.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { caseKeys, loadCase, screenLanguages } = require('../scenarios');
const { brandWord, languages } = require('../config');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration, revealTarget } = require('../office-cue');
const { isoDate, nextWeekday, people } = require('../cases/common');
const rows = require('../../../pb_help_videos/data/catalog.json');
const cases = caseKeys().map(loadCase).filter(c => c.meta.set === 10);
assert.equal(cases.length, 10);

test('A wrapped stage passes the outline check only when the whole cell is clear', () => {
  const element = (left, top, right, bottom) => ({
    isConnected: true, checkVisibility: () => true,
    getBoundingClientRect: () => ({ left, top, right, bottom, width: right - left, height: bottom - top }),
    contains(node) { return node === this; },
  });
  const cell = element(745, 402, 850, 460), span = element(757, 414, 837, 448);
  cell.contains = node => node === cell || node === span;
  let covered = false;
  const document = {
    createElement: () => ({ style: {} }),
    elementFromPoint(x, y) {
      if (covered && y === 431) return {};
      // Two inline boxes. The gap and the padding belong to the table cell.
      const line = (y >= 414 && y <= 429) || (y >= 433 && y <= 448);
      return line && x >= 757 && x <= 837 ? span : cell;
    },
  };
  const source = require('node:fs').readFileSync(require.resolve('../office-cue'), 'utf8');
  const outline = require('node:vm').runInNewContext(source + '\nmakeOutline', {
    document, innerWidth: 1280, innerHeight: 720, module: {}, require: () => ({}),
  });
  assert.throws(outline(span, {}).measure, /clipped or covered/);
  const frame = outline(cell, {});
  assert.doesNotThrow(frame.measure);
  covered = true;
  assert.throws(frame.measure, /clipped or covered/);
});

async function exercise({ meta, run }, lang, stale) {
  const t = (en, vi, id) => ({ en, vi, id })[lang];
  const key = meta.key;
  const send = key.endsWith('send-an-offer'), request = key.endsWith('hiring-request');
  const role = send ? t('Sales adviser', 'Tư vấn bán hàng', 'Penasihat penjualan')
    : t('Sales assistant', 'Trợ lý kinh doanh', 'Asisten penjualan');
  const name = key.includes('feedback') ? 'Linh Vu' : key.includes('add-a-') ? 'Vy Dao'
    : key.includes('joined') ? 'Ha Vo' : 'An Bui';
  const offer = { id: 9, candidate: 'Nam Do', start_date: nextWeekday(1, 2), monthly_total: 18000000,
    state: 'hr_ok', state_label: 'Approved', has_letter: true, decision: 'pending' };
  const job = { id: 2, title: role, journey: { offer, chips: [{ key: 'offer' }] } };
  const review = { id: 5, late: true, reminded: 0, state: 'pending', who: 'Minh Tran', can_remind: true };
  const initial = t('Applications received', 'Hồ sơ đã nhận', 'Lamaran masuk');
  const person = { id: 3, name, role, stage_key: 'screening', stage: initial, active: true,
    can_move: true, requisition_id: job.id, scorecards: [{ total: 1, in: 0, rows: [review] }],
    joining: { offer_id: 10, can_act: true, state: 'signed', expected: isoDate(), expected_long: 'Today' } };
  const panel = live => ({ has_job: true, on_page: live, rows: [{ kind: 'careers', live,
    link: '/job', state_label: live ? 'Published' : 'Unpublished' }] });
  const values = {}, chapters = [], steps = [], actions = [];
  let stage = person.stage, changed = false, last, checked = 0, elapsed = 0;
  let scrolled, settled, routed, clicked;
  const target = s => ({
    selector: s,
    evaluate(fn) { assert.equal(fn, revealTarget); scrolled = this; },
    click({position}) {
      assert.equal(routed, this);
      assert.deepEqual(position, {x: 40, y: 12});
      clicked = this;
    },
    locator: child => target(s + ' ' + child), filter() { return this; }, first() { return this; },
    last() { return this; }, nth() { return this; }, waitFor() {}, count: () => 0,
    isVisible: () => s.includes('pbor-person') ? request && lang === 'vi'
      : s.startsWith('button#pbor') ? request && lang === 'id' : true,
    isChecked: () => false, press() { assert.ok(!request); },
    fill(value) {
      if (request) assert.equal(clicked, this, 'Keyboard focus would open Learn on ' + s);
      values[s] = value;
    }, blur() {}, selectOption(value) { values[s] = value; },
    inputValue: () => values[s] || (s.includes('p6-dialog') ? isoDate() : ''),
    getAttribute: k => k === 'href' ? '/job' : 'vn',
    innerText() {
      if (s.includes('option:checked')) return t('Sales', 'Kinh doanh', 'Penjualan');
      if (s.includes('pbhr-p9-stage')) return initial.replace(/ (\S+)$/, '\n$1');
      if (s.includes('p5-wait')) return changed ? 'late · reminded once' : 'late';
      if (s.includes('cd-sub')) return stage;
      if (s.includes('ivcard')) return 'An Bui Hanoi Minh Tran 10:00';
      return role;
    },
  });
  const office = {
    settle(el) { assert.equal(el, scrolled); settled = el; },
    lang, labels: async el => ({ [lang]: el.selector.includes('pbhr-p5-wait-acts')
      ? t('Remind', 'Nhắc', 'Ingatkan') : t('Continue', 'Tiếp tục', 'Lanjutkan') }),
    async action(model, method, press, match) {
      await press();
      if (method === 'get_requisition') return job;
      if (method === 'get_candidate') return person;
      if (method !== 'act') {
        assert.equal(model, 'pb.hiring.role.studio');
        assert.equal(method, request ? 'send_request' : 'open');
        return { id: 40, ok: true, title: stale ? 'Different job' : values['#pbor-f-title'],
          request_state: 'agreed', headline: 'Agreed', request_label: 'Requested' };
      }
      const verb = ['journey_stage', 'remind_opinion', 'schedule', 'send_offer', 'p7_publish', 'confirm_joined']
        .find(v => match([v]));
      actions.push(verb);
      changed = true;
      switch (verb) {
        case 'journey_stage': return { moved: [{ id: 3, from_key: person.stage_key,
          to_key: key.includes('turn-a-') ? 'cv_reject' : 'shortlist' }] };
        case 'remind_opinion': return { note: 'Recorded' };
        case 'schedule': return { id: 7 };
        case 'send_offer': return { id: offer.id, state: 'sent' };
        case 'p7_publish': return { id: job.id };
        case 'confirm_joined': return { employee_id: 12, case_id: 23 };
        default: assert.fail('Unexpected action');
      }
    },
    async call(model, method, [id]) {
      assert.equal(model, 'pb.hiring');
      assert.equal(id, method === 'get_candidate' ? person.id : job.id);
      if (method === 'get_publish_panel') return panel(changed && !stale);
      if (method === 'get_requisition') {
        const day = nextWeekday(2);
        return { journey: { offer: { ...offer, state: stale ? 'hr_ok' : 'sent', state_label: 'Sent' } },
          board: { interviews: [{ id: 7, applicant_id: stale ? 0 : person.id, mode: 'in_person',
            start: day + ' 03:00:00', stop: day + ' 03:45:00', panel: ['Minh Tran'], location: 'Hanoi' }] } };
      }
      assert.equal(method, 'get_candidate');
      if (stale) return person;
      const closed = key.includes('turn-a-');
      stage = closed ? 'Closed' : 'Shortlist';
      return { ...person, family: closed ? 'closed' : 'open', stage, stage_key: closed ? 'cv_reject' : 'shortlist',
        reason: values['.pbhr-dialog:has(.pbhr-outcomes) textarea'], email: 'vy@sunrise.example', phone: '0000000000',
        joining: { offer_id: 10, employee_id: 12, case_id: 23, state: 'joined', joined_on: isoDate(), joined_words: 'Today' },
        scorecards: [{ rows: [{ ...review, reminded: 1 }] }] };
    },
  };
  await run({ meta, office, lang, page: { locator: target },
  moveOfficePointer(el, options) {
    assert.ok(request, 'The recruiter path must stay unchanged');
    assert.equal(settled, el);
    if (options?.beside) { assert.equal(clicked, el); return; }
    routed = el;
    return {x: 40, y: 12};
  },
  step(text, { chapter }) {
    const cue = screenWords(text, lang);
    if (chapter) chapters.push(screenWords(chapter, lang));
    steps.push(cue);
    elapsed += cueDuration(false, steps.length, elapsed, minimumMs(cue, lang), meta.readingFloor);
  }, tap(el, options) {
    if (request && /pbgs-nav|pbor-open /.test(el.selector)) assert.equal(options.keyboard, false);
    if (el.selector.includes('.pbhr-no')) assert.ok(options.keyboard && options.captionTop);
    last = 'press';
  }, highlight(el, options) {
    if (key.endsWith('turn-a-candidate-down') && el.selector.includes('input[type=checkbox]')) {
      assert.ok(options.captionTop);
    }
    if (meta.hub.lens === 'applicants' && steps.length === 3) {
      assert.equal(el.selector, '.pbhr-p9-tr td:has(.pbhr-p9-stage)');
    }
    last = 'proof';
  },
  async check(label, fn) { checked++; assert.ok(await fn(), label); } }, { t, lang });
  assert.equal(checked, 1);
  if (key.endsWith('chase-interview-feedback')) {
    assert.equal(steps[7].en, 'Choose ' + t('Remind', 'Nhắc', 'Ingatkan') + '. Practice email stays off.');
  }
  assert.equal(last, 'proof');
  assert.ok(actions.length <= 1);
  assert.equal(brandWord.test(JSON.stringify([steps, chapters, values])), false);
  assert.ok(chapters.length >= 3 && chapters.length <= 6);
  assert.ok(elapsed >= 60000 && elapsed < 105000, key + ' planned reading time ' + elapsed);
}

for (const guide of cases) test(guide.meta.key + ' has three pictures, chapters and visible proof', async () => {
  const { meta } = guide;
  const row = rows.find(r => r.key === meta.key);
  assert.equal(meta.shape, 'wide');
  assert.equal(meta.role, 'office');
  assert.equal(meta.group, 'Back office');
  assert.equal(meta.variant, 'main');
  assert.equal(meta.login, (meta.key.endsWith('hiring-request') ? people.manager : people.hr).login);
  assert.equal(row.screen.tag, 'pb_hiring_hub');
  assert.equal(row.screen.lens, meta.hub.lens);
  assert.deepEqual(screenLanguages(meta), languages);
  for (const lang of languages) {
    assert.equal(row.langs[lang].title, meta.title[lang]);
    assert.deepEqual(row.langs[lang].phrases, meta.ask[lang]);
    await exercise(guide, lang, false);
    await assert.rejects(exercise(guide, lang, true), assert.AssertionError);
  }
});
