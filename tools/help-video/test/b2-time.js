// Offline screen doubles. No browser, application, recordings or credentials.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { words, scene, nextWeekday, isoDate } = require('../time-story');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration } = require('../office-cue');
const { brandWord } = require('../config');
const { loadCase } = require('../scenarios');

function screen(lang) {
  const labels = { en: 'Reopen', vi: 'Mở lại' };
  const cues = [], checks = [], clicks = [];
  const field = selector => ({
    selector, waitFor: async () => {}, isVisible: async () => true, count: async () => 7,
    locator: child => field(selector + ' ' + child), first() { return this; },
    filter({ has, hasText }) { return field(selector + ' ' + (has || hasText)); },
    async evaluate(fn) { return fn({ scrollIntoView: opts => { kit.scrolled = [selector, opts.block]; } }); },
    getAttribute: async name => name === 'aria-selected' ? 'true' : '',
    async fill(value) { this.value = value; }, async inputValue() { return this.value; },
  });
  const kit = {
    lang, cues, checks, clicks, page: { locator: field, getByText: text => text },
    office: { lang, labels: async () => labels },
    async step(line, { chapter } = {}) {
      const title = screenWords(line, lang);
      assert.doesNotMatch(JSON.stringify([title, chapter]), brandWord);
      if (chapter) screenWords(chapter, lang);
      cues.push({ title, chapter });
    },
    async tap(el, options) { clicks.push(el.selector); this.lastTap = options; },
    async highlight(el, options) { this.lastHighlight = [el.selector, ...(options?.also || []).map(a => a.selector)]; },
    async check(label, check) { assert.ok(await check(), label); checks.push(label); },
  };
  return kit;
}

test('Time tabs use the picture language for all three tracks', async () => {
  for (const lang of ['en', 'vi']) {
    const kit = screen(lang);
    for (const pair of [['Hours grid', 'Bảng giờ làm'], ['Time clocks', 'Máy chấm công'], ['Import', 'Nhập']]) {
      await scene(kit).tab(...pair, words('Choose', 'Chọn', 'Pilih'));
      const label = pair[lang === 'vi' ? 1 : 0];
      assert.ok(kit.clicks.at(-1).endsWith(' ' + label));
      assert.ok(!kit.lastTap.keyboard);
      assert.equal(kit.lastTap.pointAt.selector, kit.clicks.at(-1) + ' .pbtimehub-lens__ic');
      for (const line of Object.values(kit.cues.at(-1).title)) assert.ok(line.includes(label));
    }
  }
});

test('Matching proves the pairing and shows the separate silent clock alert in both languages', async () => {
  const guide = loadCase('office.match-a-clock-number');
  for (const lang of ['en', 'vi']) {
    for (const fault of ['', 'number', 'alert', 'pair']) {
      const kit = screen(lang);
      kit.text = async () => '2';
      kit.office.action = async (model, method, press, match) => {
        assert.deepEqual([model, method], ['pb.clock.lens', 'assign_code']);
        await press();
        assert.ok(match(['7316', 12]));
        return { ok: true, paired: 2 };
      };
      kit.office.call = async (model, method) => {
        if (method === 'get_lens') return { unknown: { total: fault === 'number' ? 1 : 0 },
          attention: { items: [{ kind: fault === 'alert' ? 'clock' : 'silent', text: 'Sunrise' }] } };
        if (method === 'search_people') return [{ id: 12, name: 'Mai Le', active: true, clock: '7316' }];
        assert.deepEqual([model, method], ['pb.clock.punch', 'search_read']);
        return [7, fault === 'pair' ? 8 : 7].map(id => ({ employee_id: [12], attendance_id: [id], state: 'paired' }));
      };
      if (fault) await assert.rejects(guide.run(kit), assert.AssertionError);
      else {
        await guide.run(kit);
        assert.deepEqual(kit.scrolled, ['.pbck-attn.is-act', 'center']);
        assert.deepEqual(kit.lastHighlight, ['.pbck-attn.is-act .pbck-attn__h', '.pbck-attn.is-act .pbck-attn__txt Sunrise']);
        for (const text of Object.values(kit.cues.at(-1).title)) assert.match(text, /Sunrise/);
        assert.equal(kit.checks.length, 1);
      }
    }
  }
});

test('Today holds a final caption on both names after Clear', async () => {
  for (const lang of ['en', 'vi']) {
    const kit = screen(lang);
    const locate = kit.page.locator;
    kit.page.locator = selector => {
      const el = locate(selector);
      if (selector === '.pbtd-tile.is-on') el.count = async () => 0;
      return el;
    };
    kit.office.action = async (model, method, press, match) => {
      await press();
      assert.ok(match([null, isoDate()]));
      return { day: isoDate(), is_today: true, rows: [
        { name: 'Lan Nguyen', is_late: true, shift_start: '08:00', check_in: '08:30', minutes_late: 30 },
        { name: 'Minh Tran', state: 'not_started' },
      ] };
    };
    kit.text = async el => el.selector.includes('latepill') ? '30 min late' : '08:30';
    await loadCase('office.see-who-is-late-today').run(kit);
    assert.equal(kit.clicks.at(-1), '.pbtd-clear');
    assert.deepEqual(kit.lastHighlight, ['.pbtd-prow Lan Nguyen .pbtd-who .n', '.pbtd-prow Minh Tran .pbtd-who .n']);
    assert.ok(kit.checks.length);
  }
});

test('Reopen waits for the selected week, submits one reason and verifies all seven dates', async () => {
  const guide = loadCase('office.reopen-a-locked-week');
  for (const lang of ['en', 'vi']) {
    for (const stale of [false, true]) {
      const kit = screen(lang);
      const dates = Array.from({ length: 7 }, (_, i) => nextWeekday(i + 1, -1));
      const week = locked => ({ days: dates.map(iso => ({ iso, locked })), all_locked: locked,
        can_manage_locks: true, handoff: { regular: 120 } });
      let writes = 0;
      kit.office.action = async (model, method, press, match) => {
        assert.equal(model, 'pb.close');
        await press();
        if (method === 'get_close_data') {
          assert.equal(match([], { week_start: nextWeekday(1, 0) }), false);
          assert.equal(match([], { week_start: dates[0] }), true);
          return week(true);
        }
        assert.equal(method, 'unlock_days');
        assert.equal(match([dates, '']), false);
        assert.equal(match([dates, lang === 'en' ? 'Check a reported clock error' : 'Kiểm tra giờ chấm công được báo sai']), true);
        writes++;
        return { unlocked: dates };
      };
      kit.office.call = async (model, method, args, kw) => {
        assert.deepEqual([model, method, args, kw], ['pb.close', 'get_close_data', [], { week_start: dates[0] }]);
        return week(stale);
      };
      const run = guide.run(kit, { t: (en, vi) => lang === 'en' ? en : vi });
      if (stale) await assert.rejects(run, /seven days are open/);
      else {
        await run;
        assert.equal(kit.checks.length, 1);
        assert.equal(kit.cues.filter(c => c.chapter).length, 3);
        const duration = kit.cues.reduce((ms, cue, i) => ms + cueDuration(false, i + 1, ms,
          minimumMs(cue.title, lang), guide.meta.readingFloor), 0);
        assert.ok(duration >= 60000 && duration <= 120000);
      }
      assert.equal(writes, 1);
    }
  }
});

test('Clock recovery accepts one queued resend and rejects a different date or a duplicate', async () => {
  const guide = loadCase('office.time-clock-stopped');
  for (const lang of ['en', 'vi']) {
    for (const fault of ['', 'date', 'duplicate']) {
      const kit = screen(lang);
      const since = nextWeekday(2, -2);
      kit.text = async () => 'HV-204';
      kit.office.action = async (model, method, press, match) => {
        assert.deepEqual([model, method], ['pb.clock.lens', 'resend_since']);
        await press();
        assert.ok(match([42, since]));
        return { ok: true };
      };
      kit.office.call = async (model, method) => {
        if (method === 'search_count') return fault === 'duplicate' ? 2 : 1;
        assert.equal(method, 'get_lens');
        return { devices: [{ id: 42, serial: 'HV-204', command: { kind: 'resend', state: 'queued',
          since: fault === 'date' ? nextWeekday(2, -1) : since, done_at: false } }] };
      };
      if (fault) await assert.rejects(guide.run(kit), /One resend/);
      else {
        await guide.run(kit);
        assert.equal(kit.checks.length, 1);
        assert.equal(kit.cues.filter(c => c.chapter).length, 3);
      }
    }
  }
});
