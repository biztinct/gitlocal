const { people } = require('./common');

const meta = {
  key: 'start.sign-in-and-home', group: 'Start here', set: 1, role: 'employee',
  title: {
    en: 'Sign in and look around your Home page',
    vi: 'Đăng nhập và xem Trang chủ',
    id: 'Masuk dan lihat Beranda',
  },
  ask: {
    en: ['how do I sign in', 'what is on my home page'],
    vi: ['đăng nhập thế nào', 'trang chủ có gì'],
    id: ['bagaimana cara masuk', 'apa yang ada di beranda'],
  },
  pages: ['/my/home'], login: people.employee.login,
  recordSignIn: true,
  intro: {
    en: 'Sign in with your email and password.',
    vi: 'Đăng nhập bằng email và mật khẩu của bạn.',
    id: 'Masuk dengan email dan kata sandi Anda.',
  },
};

async function run(kit, { lang, t }) {
  const page = kit.page;
  // Vietnamese keeps the full display name. The other greetings use the first name.
  const expectedName = lang === 'vi' ? people.employee.name : 'Lan';
  // pb_me_portal/views/portal_templates.xml:219–222.
  const greeting = page.locator('.pbme-greet > em');
  // pb_me_portal/views/portal_templates.xml:276–283, 616–618.
  // Schedule URL from pb_me_portal/models/pb_me_home.py:777–780.
  const shift = page.locator('[data-pbme-slot="needs"] a[href$="/my/work/schedule"]');
  const shiftCount = shift.locator('.pbme-need-body > b');
  // pb_me_portal/views/portal_templates.xml:432–438.
  const leave = page.locator('[data-pbme-slot="leave"]');
  const leaveRing = leave.locator('.pbme-ring');
  const balance = leaveRing.locator('.pbme-ring-in b');
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const moreIcon = page.locator('nav.o_pbme_appbar [data-tab="more"] .o_pbme_pill');

  await kit.step({
    en: 'This is {ui:Home}. Check your name at the top.',
    vi: 'Đây là {ui:Trang chủ}. Kiểm tra tên của bạn ở trên cùng.',
    id: 'Ini {ui:Beranda}. Periksa nama Anda di bagian atas.',
  });
  if (!await kit.check('Home greets the signed-in employee', async () => {
    await greeting.waitFor({ state: 'visible' });
    const actual = await kit.text(greeting);
    if (actual !== expectedName) throw new Error(`Expected "${expectedName}" in the greeting, saw "${actual}"`);
    return true;
  })) return;
  await kit.scrollTo(greeting);

  await kit.step({
    en: 'Look here for things you need to do, like checking your shifts.',
    vi: 'Xem những việc bạn cần làm ở đây, như kiểm tra ca làm.',
    id: 'Lihat tugas Anda di sini, seperti memeriksa jadwal kerja.',
  });
  if (!await kit.check('Home shows five shifts to confirm', async () =>
    /\b5\b/.test(await kit.text(shiftCount)))) return;
  await kit.scrollTo(shift);

  await kit.endStep();
  await kit.scrollTo(leaveRing);
  await kit.step({
    en: 'You can also see how many annual leave days you have left.',
    vi: 'Bạn cũng có thể xem mình còn bao nhiêu ngày nghỉ phép năm.',
    id: 'Anda juga bisa melihat sisa hari cuti tahunan.',
  });
  if (!await kit.check('Home shows 9 of 12 annual leave days left', async () => {
    const kind = (await leave.locator('#pbme-leave-h').textContent()).trim();
    const allocation = await kit.text(leave.locator('.pbme-leave-cap'));
    return kind === t('Annual leave', 'Nghỉ phép năm', 'Cuti tahunan')
      && await kit.text(balance) === '9' && /\b12\b/.test(allocation);
  })) return;
  await kit.highlight(leaveRing, 1300);

  await kit.step({
    en: 'You can find other pages under {ui:More} at the bottom.',
    vi: 'Bạn có thể tìm các trang khác trong mục {ui:Khác} ở cuối màn hình.',
    id: 'Temukan halaman lain di menu {ui:Lainnya} di bagian bawah.',
  });
  await kit.scrollTo(moreIcon);
}

module.exports = { meta, run };
