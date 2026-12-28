const { people } = require('./common');

const meta = {
  browser: { userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36', permissions: ['notifications'], channel: 'chromium' },
  key: 'start.turn-on-alerts', group: 'Start here', set: 1, role: 'employee',
  parked: 'needs a real push service; the practice copy has none',
  title: {
    en: 'Turn on alerts',
    vi: 'Bật thông báo',
    id: 'Aktifkan pemberitahuan',
  },
  ask: {
    en: ['turn on alerts', 'get alerts on my phone'],
    vi: ['bật thông báo', 'nhận thông báo trên điện thoại'],
    id: ['aktifkan pemberitahuan', 'terima pemberitahuan di ponsel'],
  },
  pages: ['/my/alerts'], login: people.employee.login,
};

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:101–106.
  const bell = page.locator('a.o_pbme_bell[href$="/my/alerts"]');
  // pb_me_portal/views/alerts.xml:19–26, 32–35.
  // pb_me_portal_website/static/src/interactions/alerts.js:69–81 disables buttons during setup.
  const enable = page.locator('[data-mode="offer"] [data-enable]:enabled');
  const state = page.locator('[data-mode="on"] strong[data-phone]');
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const more = page.locator('nav.o_pbme_appbar [data-tab="more"]');
  // pb_me_portal_website/views/phone_app.xml:27–34.
  const on = page.locator('[data-alert-status] [data-on]');

  // The install guide opens by itself on a phone and covers Home (phone_app.xml). Close it off camera first.
  const later = page.locator('[data-later]');
  await later.waitFor({ state: 'visible', timeout: 4000 }).then(() => later.click(), () => {});

  await kit.step({
    en: 'Tap the bell at the top to see your alerts.',
    vi: 'Chạm vào hình chuông ở trên để xem thông báo.',
    id: 'Ketuk ikon lonceng di bagian atas untuk melihat pemberitahuan.',
  });
  await kit.scrollTo(bell);
  await kit.tap(bell);
  await enable.waitFor({ state: 'visible' });

  await kit.step({
    en: 'Tap {ui:Turn on}. If your phone asks for permission, allow it.',
    vi: 'Chạm {ui:Bật}. Nếu điện thoại hỏi quyền gửi thông báo, hãy cho phép.',
    id: 'Ketuk {ui:Aktifkan}. Jika ponsel meminta izin, izinkan.',
  });
  await kit.scrollTo(enable);
  await kit.tap(enable);
  if (!await kit.check('The phone shows that alerts are on', async () => {
    await state.waitFor({ state: 'visible' });
    return await kit.text(state) === t('Alerts are on for this phone',
      'Đã bật thông báo trên điện thoại này', 'Pemberitahuan aktif di ponsel ini');
  })) return;

  await kit.step({
    en: 'You can check this setting again in {ui:More}.',
    vi: 'Bạn có thể kiểm tra lại trong mục {ui:Khác}.',
    id: 'Anda bisa memeriksanya lagi di {ui:Lainnya}.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({
    en: 'Here you can see that alerts are on for this phone.',
    vi: 'Ở đây bạn thấy thông báo đã bật trên điện thoại này.',
    id: 'Di sini Anda bisa melihat bahwa pemberitahuan aktif di ponsel ini.',
  });
  await kit.check('More confirms the subscription after navigation', async () => {
    await on.waitFor({ state: 'visible' });
    await kit.scrollTo(on);
    return await kit.text(on) === t('On', 'Bật', 'Aktif');
  });
}

module.exports = { meta, run };
