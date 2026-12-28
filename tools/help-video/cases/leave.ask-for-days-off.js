const { people, tabs, nextWeekday } = require('./common');

const meta = {
  key: 'leave.ask-for-days-off', group: 'Leave', set: 1, role: 'employee',
  title: {
    en: 'Ask for one or more days off',
    vi: 'Xin nghỉ một hoặc nhiều ngày',
    id: 'Mengajukan cuti satu hari atau lebih',
  },
  ask: {
    en: ['ask for leave', 'day off', 'request time off', 'holiday'],
    vi: ['xin nghỉ phép', 'nghỉ phép', 'xin nghỉ'],
    id: ['cuti', 'ajukan cuti', 'izin'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  const from = nextWeekday(1, 2);
  const to = nextWeekday(3, 2);
  const balance = 9;
  // seed/seed.py:63–65, 413–418 translates the practice leave type in each language.
  const annual = t(/^Annual leave$/i, /^Nghỉ phép năm$/i, /^Cuti tahunan$/i);
  const form = page.locator('form[data-pbew-leave-form]');

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom of the screen.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah layar.',
  });
  await kit.tap(tabs(page).leave);
  await form.waitFor();

  await kit.step({
    en: 'Here you see how many days you have left.',
    vi: 'Ở đây bạn thấy mình còn bao nhiêu ngày nghỉ.',
    id: 'Di sini Anda melihat sisa hari cuti Anda.',
  });
  const card = page.locator('.pbme-tile').filter({ has: page.locator('.pbme-tile-l').filter({ hasText: annual }) });
  const hasBalance = await kit.check('Annual leave balance', async () => {
    if (await card.count() !== 1) {
      throw new Error(`Expected one annual leave card, saw ${await page.locator('.pbme-tile-l').allInnerTexts()}`);
    }
    await kit.scrollTo(card);
    const text = await kit.text(card.locator('.pbme-tile-v'));
    const number = text.match(/-?\d+(?:[.,]\d+)?/)?.[0];
    if (Number(number?.replace(',', '.')) !== balance) throw new Error(`Expected ${balance} days, saw "${text}"`);
    return true;
  });
  if (!hasBalance) return;
  await kit.hold(3000);

  await kit.step({
    en: 'Go to {ui:Request time off}. Choose the type of leave.',
    vi: 'Đến phần {ui:Xin nghỉ phép}. Chọn loại nghỉ.',
    id: 'Buka {ui:Ajukan cuti}. Pilih jenis cuti.',
  });
  await kit.scrollTo(page.locator('#pbew-ask > .pbme-card-title'));
  const kind = form.locator('label:has(input[name="type_id"])').filter({
    has: page.locator('.pbew-kc-n').filter({ hasText: annual }),
  });
  if (await kind.count() !== 1) {
    throw new Error(`Expected one annual leave choice, saw ${await form.locator('.pbew-kc-n').allInnerTexts()}`);
  }
  await kit.tap(kind);
  if (!await kind.locator('[data-pbew-type]').isChecked()) {
    throw new Error(`Expected annual leave selected, saw ${await form.locator('label:has([data-pbew-type]:checked) .pbew-kc-n').allInnerTexts()}`);
  }
  await kit.hold(1200);

  await kit.step({
    en: 'Choose your first day and your last day.',
    vi: 'Chọn ngày đầu và ngày cuối.',
    id: 'Pilih hari pertama dan hari terakhir.',
  });
  await kit.setDate(form.locator('[name="date_from"]'), from);
  await kit.hold(1000);
  // The first date also fills the last day. Ignore that earlier one-day preview.
  const preview = page.waitForResponse(response => {
    if (!new URL(response.url()).pathname.endsWith('/my/work/leave/preview')) return false;
    const params = response.request().postDataJSON()?.params;
    return params?.date_from === from && params.date_to === to;
  }).catch(() => null);
  await kit.setDate(form.locator('[name="date_to"]'), to);
  await kit.hold(1200);

  await kit.step({
    en: 'Check how many days you will have left after this request.',
    vi: 'Xem số ngày còn lại sau đơn này.',
    id: 'Periksa sisa hari Anda setelah permintaan ini.',
  });
  const ready = await kit.check('Days left after three days off', async () => {
    const response = await preview;
    const panel = form.locator('[data-pbew-preview]:not(.is-stale)');
    const value = panel.locator('b[data-pbew-v="left_after"]');
    if (response?.ok()) {
      await value.or(panel.locator('[data-pbew-err]:visible')).first().waitFor({ timeout: 4000 }).catch(() => {});
    }
    if (!response?.ok() || !await value.isVisible()) {
      const detail = await form.locator('[data-pbew-preview]').allInnerTexts();
      throw new Error(`Expected preview for ${from} to ${to} with ${balance - 3} left, saw ${response?.status() ?? 'no reply'}: ${detail}`);
    }
    await kit.scrollTo(panel.locator('.pbew-big:has([data-pbew-v="left_after"])'));
    const text = await kit.text(value);
    if (text !== String(balance - 3)) throw new Error(`Expected ${balance - 3} days after ${from} to ${to}, saw "${text}"`);
    if (await form.locator('[data-pbew-send]').isDisabled()) {
      throw new Error(`Expected Send for approval enabled, saw disabled. Preview: ${await kit.text(panel)}`);
    }
    return true;
  });
  if (!ready) return;
  await kit.hold(3500);

  await kit.step({
    en: 'Tap {ui:Send for approval}.',
    vi: 'Chạm {ui:Gửi duyệt}.',
    id: 'Ketuk {ui:Kirim untuk persetujuan}.',
  });
  const sent = page.waitForEvent('framenavigated', frame => frame === page.mainFrame()).catch(() => null);
  await kit.tap(form.locator('[data-pbew-send]'));
  if (!await sent) throw new Error(`Expected a page after sending, still saw ${new URL(page.url()).pathname}`);
  await page.waitForLoadState('domcontentloaded');

  await kit.step({
    en: 'Done. Your request is under {ui:My requests}, waiting for approval.',
    vi: 'Xong. Đơn của bạn nằm trong {ui:Đơn của tôi}, đang chờ duyệt.',
    id: 'Selesai. Pengajuan cuti Anda ada di {ui:Pengajuan saya} dan menunggu persetujuan.',
  });
  await kit.check('Dates and waiting state in My requests', async () => {
    const rows = page.locator('.pbew-lvlist [data-pbew-leave]');
    const row = rows.filter({ has: page.locator('.pbew-lv-when').filter({ hasText: from }).filter({ hasText: to }) })
      .filter({ has: page.locator('.pbew-lv-type').filter({ hasText: annual }) });
    if (await row.count() !== 1 || !await row.locator('.pbme-badge--confirm').isVisible()) {
      throw new Error(`Expected annual leave ${from} to ${to} waiting for approval, saw ${JSON.stringify(await rows.allInnerTexts())}`);
    }
    await kit.scrollTo(row);
    const state = await kit.text(row.locator('.pbme-badge--confirm'));
    const waiting = t('Waiting approval', 'Chờ duyệt', 'Menunggu persetujuan');
    if (state.toLowerCase() !== waiting.toLowerCase()) {
      throw new Error(`Expected "${waiting}" on ${from} to ${to}, saw "${state}"`);
    }
    return true;
  });
  await kit.check('Still on My Leave', async () => {
    const actual = new URL(page.url()).pathname;
    if (!/^\/(?:(?:vi|id)\/)?my\/work\/leave\/?$/.test(actual)) throw new Error(`Expected /my/work/leave, saw ${actual}`);
    return true;
  });
  await kit.hold(4000);
}

module.exports = { meta, run };
