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
  // The caller must pass this to Kit.start to film sign-in before run().
  recordSignIn: true,
};

async function run(kit) {
  const page = kit.page;
  // pb_me_portal/views/portal_templates.xml:219–222.
  const greeting = page.locator('.pbme-greet > em');
  // pb_me_portal/views/portal_templates.xml:276–283, 616–618.
  // Schedule URL from pb_me_portal/models/pb_me_home.py:777–780.
  const shift = page.locator('[data-pbme-slot="needs"] a[href$="/my/work/schedule"]');
  const shiftCount = shift.locator('.pbme-need-body > b');
  // pb_me_portal/views/portal_templates.xml:432–438.
  const balance = page.locator('[data-pbme-slot="leave"] .pbme-ring-in b');
  // pb_me_portal_website/views/pbme_chrome.xml:59–68.
  const bar = page.locator('nav.o_pbme_appbar');

  await kit.step({
    en: 'Sign in with your email and password. You land on Home.',
    vi: 'Đăng nhập bằng email và mật khẩu. Bạn sẽ vào Trang chủ.',
    id: 'Masuk dengan email dan kata sandi. Anda akan tiba di Beranda.',
  });
  if (!await kit.check('Home greets the signed-in employee', async () =>
    await greeting.isVisible() && people.employee.name.split(' ').includes(await kit.text(greeting)))) return;
  await kit.scrollTo(greeting);

  await kit.step({
    en: 'Look here for things you need to do, like checking your shifts.',
    vi: 'Xem những việc bạn cần làm ở đây, như kiểm tra ca làm.',
    id: 'Lihat tugas Anda di sini, seperti memeriksa jadwal kerja.',
  });
  if (!await kit.check('Home shows five shifts to confirm', async () =>
    /\b5\b/.test(await kit.text(shiftCount)))) return;
  await kit.scrollTo(shift);

  await kit.step({
    en: 'You can also see how many days off you have left.',
    vi: 'Bạn cũng có thể xem mình còn bao nhiêu ngày nghỉ.',
    id: 'Anda juga bisa melihat sisa hari cuti.',
  });
  if (!await kit.check('Home shows 39 days across both leave types', async () =>
    await kit.text(balance) === '39')) return;
  await kit.scrollTo(balance);

  await kit.step({
    en: 'Use the buttons along the bottom to open your other pages.',
    vi: 'Dùng các nút ở cuối màn hình để mở những trang khác.',
    id: 'Gunakan tombol di bagian bawah untuk membuka halaman lain.',
  });
  await kit.highlight(bar);
}

module.exports = { meta, run };
