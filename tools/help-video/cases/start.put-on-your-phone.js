const { people } = require('./common');

const meta = {
  browser: { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1' },
  key: 'start.put-on-your-phone', group: 'Start here', set: 1, role: 'employee',
  title: {
    en: 'Put Payobook on your phone',
    vi: 'Thêm Payobook vào điện thoại',
    id: 'Tambahkan Payobook ke ponsel',
  },
  ask: {
    en: ['put Payobook on my phone', 'install Payobook'],
    vi: ['thêm Payobook vào điện thoại', 'cài Payobook'],
    id: ['tambahkan Payobook ke ponsel', 'pasang Payobook'],
  },
  pages: ['/my/home', '/my/more'], login: people.employee.login,
};

async function run(kit) {
  const page = kit.page;
  // pb_me_portal_website/views/phone_app.xml:19, 48–63, 79–81.
  // The interaction opens this guide on Home for an iPhone user agent.
  const guide = page.locator('#pbme-guide');
  const title = guide.locator('#pbme-guide-title');
  const appName = page.locator('meta[name="apple-mobile-web-app-title"]');
  const instructions = guide.locator('[data-apple] li:visible');
  const later = guide.locator('[data-later]');
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const more = page.locator('nav.o_pbme_appbar [data-tab="more"]');
  // pb_me_portal_website/views/phone_app.xml:37–44.
  const openGuide = page.locator('[aria-controls="pbme-guide"]');

  async function showsIPhoneSteps() {
    await instructions.nth(2).waitFor({ state: 'visible' });
    return await instructions.count() === 3;
  }

  await kit.step({
    en: 'On an iPhone, this guide can appear when you sign in.',
    vi: 'Trên iPhone, hướng dẫn này có thể hiện ra khi bạn đăng nhập.',
    id: 'Di iPhone, panduan ini bisa muncul saat Anda masuk.',
  });
  await guide.waitFor({ state: 'visible' });

  await kit.step({
    en: 'Follow these steps to add the app to your home screen.',
    vi: 'Làm theo các bước này để thêm ứng dụng vào màn hình chính.',
    id: 'Ikuti langkah ini untuk menambahkan aplikasi ke layar utama.',
  });
  if (!await kit.check('Guide names the app from the page metadata and shows all three iPhone steps', async () => {
    const name = (await appName.getAttribute('content'))?.trim();
    const heading = await kit.text(title);
    if (!name || !heading.includes(name)) {
      throw new Error(`Expected the app title "${name}" in the guide, saw "${heading}"`);
    }
    return showsIPhoneSteps();
  })) return;
  await kit.scrollTo(instructions.last());

  await kit.step({
    en: 'Tap Not now if you want to do it later.',
    vi: 'Chạm Để sau nếu bạn muốn làm sau.',
    id: 'Ketuk Nanti saja jika Anda ingin melakukannya nanti.',
  });
  await kit.tap(later);
  if (!await kit.check('Dismissing the guide saves a future reminder without marking it added', async () => {
    await guide.waitFor({ state: 'hidden' });
    return page.evaluate(() => {
      // pb_me_portal_website/static/src/interactions/phone_app.js:5, 159–162.
      const choice = JSON.parse(localStorage.getItem('pb.me.install') || '{}');
      return choice.count === 1 && choice.until > Date.now() && !choice.added;
    });
  })) return;

  await kit.step({
    en: 'You can find the guide again in More.',
    vi: 'Bạn có thể mở lại hướng dẫn trong mục Khác.',
    id: 'Anda bisa menemukan panduan ini lagi di Lainnya.',
  });
  await kit.tap(more);
  await openGuide.waitFor({ state: 'visible' });

  await kit.step({
    en: 'Tap Put on home screen to open the guide again.',
    vi: 'Chạm Thêm vào màn hình chính để mở lại hướng dẫn.',
    id: 'Ketuk Tambahkan ke layar utama untuk membuka panduan lagi.',
  });
  await kit.tap(openGuide);
  await kit.check('The same three iPhone instructions are visible again', showsIPhoneSteps);
}

module.exports = { meta, run };
