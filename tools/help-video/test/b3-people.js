// Execute the real scripts against practice responses, without starting a page.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const { brandWord, profiles } = require('../config');
const { screenWords, minimumMs } = require('../captions');
const { cueDuration, revealTarget } = require('../office-cue');
const { loadCase, caseKeys } = require('../scenarios');
const { isoDate, nextWeekday } = require('../people-story');

const rows = require('../../../pb_help_videos/data/catalog.json');
const people = caseKeys().map(loadCase).filter(c => c.meta.set === 9);
const phones = ['4101', '4102'];

// Run 1, in CSS pixels. The full panel reaches the bottom of the picture,
// but the sticky footer starts at 489 and covers the upload button.
function checkUpdateScroll(reveal, start) {
  const innerHeight = profiles.desktop.viewport.height;
  const bars = { '.pbu-fl-top': { bottom: 202 }, '.pbu-fl-nav': { top: 489 } };
  let y = start;
  const panel = {
    clientHeight: innerHeight - 140, scrollHeight: 1250,
    getBoundingClientRect: () => ({ top: 140, bottom: innerHeight }),
    querySelector: selector => ({ getBoundingClientRect: () => bars[selector] }),
    scrollBy({ top, behavior }) {
      assert.equal(behavior, 'instant');
      // The upload card is near the end of the sheet. Scrolling stops
      // before the button reaches the exact middle of the free space.
      y -= Math.min(top, 122);
    },
  };
  const el = { parentElement: panel, closest: s => s === '.pbu-fl-root' ? panel : null,
    getBoundingClientRect: () => ({ top: y, bottom: y + 38 }) };
  const run = fn => vm.runInNewContext('(' + fn + ')(el)', {
    el, innerHeight, document: {}, getComputedStyle: () => ({ overflowY: 'auto' }),
  });
  run(reveal);
  run(revealTarget); // The recorder scrolls again before checking the outline.
  assert.ok(y - 5 >= 202 && y + 38 + 5 <= 489, 'outline between the two bars');
  if (start === 320) assert.equal(y, start, 'leave a clear field still');
}

function practice(guide, lang, stale) {
  const t = (en, vi) => lang === 'en' ? en : vi;
  const text = [], chapters = [], writes = [], values = [];
  const targets = [];
  let file, day, moved = false, applied = false, closed = false, note, name;
  const id = 11, modelName = guide.meta.key;
  const field = selector => ({
    selector, locator: child => field(selector + ' ' + child), filter({ hasText }) { this.hasText = hasText; return this; },
    evaluateAll(fn) {
      assert.equal(selector, 'form.jnb-form.jnb-body input, textarea');
      return fn(Object.values(day).map(value => ({ value: stale ? '' : value })));
    },
    evaluate(fn) {
      assert.ok(this.settled);
      checkUpdateScroll(fn, selector.includes('.pbu-fl-drop') ? 504 : selector === '#pbu-name' ? 170 : 320);
      this.revealed = true;
    },
    nth() { return this; }, first() { return this; }, last() { return this; },
    getAttribute: async () => String(id), waitFor() {}, scrollIntoViewIfNeeded() {}, blur() {},
    count: async () => selector === '.jnb-code' ? 0 : 1,
    fill(value) { values.push(value); this.value = value; },
    inputValue() { return this.value; }, selectOption(value) { this.value = value; },
  });
  const page = { locator: field, getByText: field, url: () => 'http://127.0.0.1:8169/bizapp',
    waitForEvent: async event => {
      assert.equal(event, 'filechooser');
      return { setFiles(data) { file = data; } };
    },
    request: { get: async url => {
      assert.equal(url, 'http://127.0.0.1:8169/web/content/ir.attachment/44/datas');
      return { ok: () => true, body: async () => stale ? Buffer.of(1) : file.buffer };
    } },
  };
  const contract = { row: { id, employee_id: 8, date_end: isoDate(14), employee: 'Lan Nguyen', state: 'open' }, review_id: 22 };
  const trial = { row: { id, review_id: 22, trial_end: isoDate(7) },
    sop: { gate: 'hr', proposal: { verdict: 'pass' }, leadership: false } };
  const invite = { id, can_manage: true, name: 'An Bui', state: 'invited', first_day: nextWeekday(1), link: { mode: 'pass_on' } };
  const change = { employee_id: id, reason_kind: 'promotion', effective_date: nextWeekday(1),
    new_job_title: t('Senior sales representative', 'Nhân viên kinh doanh cấp cao') };
  const staff = [{ id, name: 'Lan Nguyen' }, { id: 12, name: 'Mai Le' }];
  const changes = staff.map((p, i) => ({ emp_id: p.id, field_id: 'f:hr.employee:work_phone', value: phones[i] }));
  const office = {
    settle(target) { target.settled = true; },
    lang, labels: async () => ({ [lang]: t('Continue', 'Tiếp tục') }),
    async action(model, method, act, match) {
      await act();
      const accept = (args = [], kw = {}) => { if (match) assert.ok(match(args, kw), method); };
      switch (method) {
        case 'get_roster_page':
          accept([], { search: 'Lan Nguyen' });
          return { total: 1, rows: [{ id, name: 'Lan Nguyen', state: 'open', bank: false, ready: false, contract_id: 9 }] };
        case 'get_employee_360':
          accept([id]);
          return { profile: { id, manager: 'Minh Tran', contract: { state: 'open', id: 9 }, statutory: { bank: false } },
            categories: [{ code: 'RESUME', id: 3, requires_expiry: false }] };
        case 'get_contract': return contract;
        case 'decision_preview': accept([22, 'extend', Number(values.at(-1))]); return { lines: ['reason', 'dates'] };
        case 'get_person': return trial;
        case 'get_flow': accept([id]); return { person: staff[0] };
        case 'preview': change.reason = values.at(-1); accept([change]); return { ok: true };
        case 'get_one': return invite;
        case 'read_columns':
          assert.equal(file.buffer.toString(), 'Sunrise ID,New phone\r\nSUN031,4101\r\nSUN032,4102\r\n');
          accept([], { filename: file.name }); return { ok: true, rows: 2 };
        case 'review': accept([], { filename: file.name }); return { ok: true, changes };
      }
      writes.push(method);
      switch (method) {
        case 'decide_terminate': accept([22, false]); return { res_model: 'pb.journey.case', res_id: 33 };
        case 'review_recommendation':
          note = values.at(-1); accept([22, 'approve', note]); return { outcome: { verdict: 'pass' } };
        case 'send': accept([change]); return { id: 44, state: 'scheduled' };
        case 'move': accept([id, 13]); moved = true; return { ok: true, undo: {} };
        case 'invite':
          accept([{ name: values[0], phone: values.at(-1), lang: t('en_US', 'vi_VN'), email: '' }]);
          return { id, mode: 'pass_on' };
        case 'set_day':
          accept([id]); day = Object.fromEntries(['day_time', 'day_place', 'day_ask_for', 'day_bring', 'manager_note']
            .map((k, i) => [k, values[i]]));
          return { day };
        case 'vault_upload_batch':
          assert.equal(file.buffer.subarray(0, 5).toString(), '%PDF-');
          assert.match(file.buffer.toString(), /Sample resume/);
          accept([id, 3, [{ issue_date: values.at(-1) }]]); return {};
        case 'apply':
          name = values.at(-1); accept([], { name, changes }); applied = true;
          return { ok: true, written: 2, batch_id: 55 };
        case 'undo':
          assert.ok(applied); accept([], { batch_id: 55 }); closed = true;
          return { ok: true, restored: 2 };
        default: assert.fail(model + '.' + method);
      }
    },
    async call(model, method, args) {
      switch (method) {
        case 'get_contract': return { ...contract, row: { ...contract.row, decision: 'terminate' }, review_state: 'done' };
        case 'read':
          if (model === 'pb.contract.review') return [{ decision: 'terminate', exit_case_id: [33] }];
          if (model === 'pb.journey.case') return [{ employee_id: [8], anchor_date: isoDate(14) }];
          return [{ job_title: 'Sales representative' }];
        case 'get_person': return { row: { ...trial.row, state: 'passed', verdict: 'pass', review_state: 'closed' },
          sop: { gate: 'approved', note } };
        case 'get_change': return { person: staff[0], state: 'scheduled', start_iso: change.effective_date,
          reason: change.reason, rows: [{ new: change.new_job_title }] };
        case 'get_one':
          if (day) return { ...invite, day };
          return { ...invite, name: 'Linh Vu', first_day: nextWeekday(1, 2), job: values[2], country_code: 'VN',
            can_link: true, link: { mode: 'pass_on', sent_at: stale ? 'sent' : '' } };
        case 'get_page': return { total: 1, rows: [{ id }] };
        case 'get_employee_documents': return { documents: [{ category_code: 'RESUME', issue_date: isoDate(-7),
          file_name: file.name, view_url: '/web/content/ir.attachment/44/datas', mimetype: file.mimeType }] };
        case 'get_history': return { batches: [{ id: 55, name, state: 'undone' }] };
        case 'search_read':
          if (args[1].includes('work_phone')) return staff.map((p, i) => ({ ...p,
            work_phone: applied && (!closed || stale) ? phones[i] : false }));
          const team = staff.map(p => ({ ...p, parent_id: moved && !stale && p.id === id ? [13, 'Hoa Pham'] : [7, 'Minh Tran'] }));
          if (modelName === 'office.change-a-manager') team.push({ id: 13, name: 'Hoa Pham', parent_id: false });
          return team;
        default: assert.fail(model + '.' + method);
      }
    },
  };
  return { lang, t, page, office, text, chapters, writes, targets, checks: [],
    step(line, { chapter } = {}) {
      const caption = screenWords(line, lang);
      assert.doesNotMatch(JSON.stringify([caption, chapter]), brandWord);
      assert.doesNotMatch(JSON.stringify(caption), /@|\{ui:/);
      text.push(caption);
      if (chapter) chapters.push(screenWords(chapter, lang));
    },
    tap(target, options) {
      targets.push({ selector: target.selector, ...options });
      assert.doesNotMatch(target.selector, /joining-code|joining-copy|pe-doc-verify/);
      if (modelName === 'office.update-people-from-a-file' && text.length === 2) {
        assert.ok(target.revealed && options.keyboard, 'show the upload button and use Enter without hovering');
      }
    },
    highlight(target, options) {
      targets.push({ selector: target.selector, ...options });
      assert.ok(target.selector && options.park);
      if (target.selector.startsWith('.jnb-notice')) {
        assert.equal(target.selector, '.jnb-notice[role="status"]');
        assert.equal(target.hasText, t('Saved', 'Đã lưu'));
        assert.equal(options.text, true, 'the full banner touches the right edge');
      }
    },
    async check(label, check) { assert.ok(await check(), label); this.checks.push(label); },
  };
}

for (const guide of people) {
  test(guide.meta.key + ' checks both pictures and three caption languages', async () => {
    for (const lang of ['en', 'vi']) {
      const kit = practice(guide, lang, false);
      await guide.run(kit, kit);
      const { targets, text } = kit;
      if (guide.meta.key === 'office.prepare-for-a-joiner') {
        const buttons = targets.filter(t => t.selector.startsWith('.jnb-more'));
        assert.equal(buttons.length, 4);
        assert.ok(buttons.every(t => t.captionTop));
        assert.match(targets.at(-4).selector, /jnb-notice/);
        assert.match(targets.at(-1).selector, /jnb-form.*input/);
        const empty = practice(guide, lang, true);
        await assert.rejects(guide.run(empty, empty), assert.AssertionError);
      }
      if (guide.meta.key === 'office.keep-a-document-on-file') {
        assert.ok(targets.find(t => t.selector.endsWith('.pev-drop')).captionTop);
      }
      if (guide.meta.key === 'office.renew-or-end-a-contract') {
        assert.ok(text.some(line => line.vi.includes('Danh sách việc cần làm khi nghỉ việc')));
        assert.match(targets.at(-1).selector, /ctl-chips .*ok/);
        assert.ok(targets.at(-1).captionTop);
      }
      if (guide.meta.key === 'office.change-a-manager') {
        assert.match(targets.at(-2).selector, /o_notification_buttons button/);
        assert.ok(targets.at(-2).park);
        assert.ok(text.at(-2).en.includes(kit.t('Undo', 'Hoàn tác')));
      }
      assert.equal(kit.checks.length, 1);
      assert.ok(kit.chapters.length >= 3 && kit.chapters.length <= 6);
      assert.equal(new Set(kit.writes).size, kit.writes.length);
      const duration = kit.text.reduce((ms, line, i) => ms + cueDuration(false, i + 1, ms,
        minimumMs(line, lang), guide.meta.readingFloor), 0);
      assert.ok(duration >= 60000 && duration <= 120000, String(duration));
      if (['manager', 'document', 'invite', 'updates'].includes(
        rows.find(r => r.key === guide.meta.key).access.rule)) {
        const stale = practice(guide, lang, true);
        await assert.rejects(guide.run(stale, stale), /Only Lan|readable CV|single invitation|original numbers/);
      }
    }
  });
}

