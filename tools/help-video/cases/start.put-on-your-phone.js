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

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/phone_app.xml:19, 48–63, 79–81.
  // The interaction opens this guide on Home for an iPhone user agent.
  const guide = page.locator('#pbme-guide');
  const title = guide.locator('#pbme-guide-title');
  const appName = page.locator('meta[name="apple-mobile-web-app-title"]');
  const instructionList = guide.locator('[data-apple] ol');
  const instructions = instructionList.locator('li:visible');
  const later = guide.locator('[data-later]');
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const more = page.locator('nav.o_pbme_appbar [data-tab="more"]');
  // pb_me_portal_website/views/phone_app.xml:37–44.
  const openGuide = page.locator('[aria-controls="pbme-guide"]');

  // pb_me_portal_website/i18n/{vi_VN,id_ID}.po:59–70.
  const expectedSteps = [
    t('Tap the Share button at the bottom of the screen.',
      'Chạm vào nút Chia sẻ ở cuối màn hình.', 'Ketuk tombol Bagikan di bagian bawah layar.'),
    t('Scroll down and tap Add to Home Screen.',
      'Cuộn xuống và chạm vào Thêm vào MH chính.', 'Gulir ke bawah dan ketuk Tambah ke Layar Utama.'),
    t('Tap Add at the top right.',
      'Chạm vào Thêm ở góc trên bên phải.', 'Ketuk Tambah di kanan atas.'),
  ];

  async function showsIPhoneSteps() {
    await instructions.nth(2).waitFor({ state: 'visible' });
    const lines = (await instructions.allInnerTexts()).map(line => line.replace(/\s+/g, ' ').trim());
    if (lines.length !== expectedSteps.length || lines.some((line, index) => line !== expectedSteps[index])) {
      throw new Error(`Expected the three iPhone instructions in order, saw ${JSON.stringify(lines)}`);
    }
    return true;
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
  await kit.scrollTo(instructionList);

  await kit.step({
    en: 'Tap {ui:Not now} if you want to do it later.',
    vi: 'Chạm {ui:Để sau} nếu bạn muốn làm sau.',
    id: 'Ketuk {ui:Nanti saja} jika Anda ingin melakukannya nanti.',
  });
  await kit.scrollTo(later);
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
    en: 'To find the guide again, tap {ui:More} at the bottom.',
    vi: 'Để tìm lại hướng dẫn, chạm {ui:Khác} ở cuối màn hình.',
    id: 'Untuk menemukan panduan lagi, ketuk {ui:Lainnya} di bagian bawah.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);
  await kit.scrollTo(openGuide);

  await kit.step({
    en: 'Tap {ui:Put on home screen} to open the guide again.',
    vi: 'Chạm {ui:Thêm vào màn hình chính} để mở lại hướng dẫn.',
    id: 'Ketuk {ui:Tambahkan ke layar utama} untuk membuka panduan lagi.',
  });
  await kit.tap(openGuide);
  if (!await kit.check('The same three iPhone instructions are visible again', showsIPhoneSteps)) return;
  await kit.present(instructionList, {
    en: 'Here are the three steps again. Follow them when you are ready.',
    vi: 'Ba bước đã hiện lại. Hãy làm theo khi bạn sẵn sàng.',
    id: 'Ketiga langkah ini muncul lagi. Ikuti saat Anda siap.',
  });
}

module.exports = { meta, run };
