const { people, tabs } = require('./common');

const meta = {
  key: 'pay.understand-your-payslip', group: 'Pay', set: 1, role: 'employee',
  title: { en: 'Understand your payslip', vi: 'Hiểu phiếu lương của bạn', id: 'Memahami slip gaji Anda' },
  ask: {
    en: ['what is on my payslip', 'what was taken out', 'understand my net pay'],
    vi: ['phiếu lương có gì', 'các khoản bị trừ', 'hiểu lương thực nhận'],
    id: ['isi slip gaji', 'potongan gaji', 'arti gaji bersih'],
  },
  pages: ['/my/payslips'], login: people.employee.login,
};

async function showAmount(kit, value, expected) {
  await kit.scrollTo(value);
  const text = await kit.text(value);
  if (text.replace(/[^\d-]/g, '') !== expected) {
    throw new Error(`Expected ${expected} dong, saw "${text}"`);
  }
  return true;
}

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py:260.
  const payslips = tabs(page).payslips;
  // pb_me_portal/views/portal_templates.xml:344–346, 782–813.
  const show = page.locator('[data-pbme-pay-page] button.pbme-amount-toggle').filter({
    has: page.locator('.pbme-amount-show:visible'),
  });
  const view = page.locator('.pbme-pay-card').first().locator('a[href*="/my/payslips/"]:not([href*="report_type="])');

  await kit.step({
    en: 'Tap {ui:Payslips} at the bottom of the screen.',
    vi: 'Chạm {ui:Phiếu lương} ở cuối màn hình.',
    id: 'Ketuk {ui:Slip gaji} di bagian bawah layar.',
  });
  await kit.scrollTo(payslips);
  await kit.tap(payslips);

  await kit.step({
    en: 'Tap {ui:Show amounts} to see the money on your payslip.',
    vi: 'Chạm {ui:Hiện số tiền} để xem các khoản trên phiếu lương.',
    id: 'Ketuk {ui:Tampilkan jumlah} untuk melihat angka pada slip gaji.',
  });
  await kit.scrollTo(show);
  await kit.tap(show);

  await kit.step({
    en: 'Tap {ui:View payslip} on the latest payslip.',
    vi: 'Chạm {ui:Xem} trên phiếu lương mới nhất.',
    id: 'Ketuk {ui:Lihat} pada slip gaji terbaru.',
  });
  await kit.scrollTo(view);
  if (!await kit.check('Latest payslip has the translated View payslip action', async () =>
    await kit.text(view) === t('View payslip', 'Xem', 'Lihat'))) return;
  await kit.tap(view);

  // pb_me_portal/views/portal_templates.xml:845–861. The seed names the basic row and its category alike.
  const basic = page.locator('.pbme-lines .pbme-line--BASIC .pbme-amount-real');
  const deductions = page.locator('.pbme-lines .pbme-line--DED .pbme-amount-real');
  const net = page.locator('.pbme-netcard-v .pbme-amount-real');

  await kit.step({
    en: 'Start with {ui:Basic salary}. You can also see extra payments like {ui:Lunch allowance}.',
    vi: 'Xem {ui:Lương cơ bản} trước. Ở đây còn có các khoản như {ui:Phụ cấp ăn trưa}.',
    id: 'Lihat dulu {ui:Gaji pokok}. Di sini juga ada {ui:Tunjangan makan siang}.',
  });
  if (!await kit.check('Basic salary and lunch allowance match the screen language', async () => {
    const names = (await page.locator('.pbme-lines tbody tr td:first-child').allInnerTexts()).map(s => s.trim());
    return names.includes(t('Basic salary', 'Lương cơ bản', 'Gaji pokok')) &&
      names.includes(t('Lunch allowance', 'Phụ cấp ăn trưa', 'Tunjangan makan siang'));
  })) return;
  if (!await kit.check('Basic salary is eighteen million dong', () => showAmount(kit, basic, '18000000'))) return;

  await kit.step({
    en: 'Amounts with a minus sign are taken out of your pay. Tax and insurance are examples.',
    vi: 'Các khoản có dấu trừ được khấu trừ vào lương. Ví dụ như thuế và bảo hiểm.',
    id: 'Angka dengan tanda minus dipotong dari gaji. Contohnya pajak dan iuran asuransi.',
  });
  if (!await kit.check('Tax and insurance are deductions', async () => {
    const amounts = (await deductions.allInnerTexts()).map(text => text.replace(/[^\d-]/g, ''));
    if (JSON.stringify(amounts.sort()) !== JSON.stringify(['-1440000', '-180000', '-270000', '-421500'])) {
      throw new Error(`Unexpected deductions: ${amounts}`);
    }
    await kit.scrollTo(deductions.last());
    return true;
  })) return;

  await kit.step({
    en: '{ui:Net pay} is what you take home after those deductions.',
    vi: '{ui:Lương thực nhận} là số tiền bạn nhận sau khi trừ các khoản đó.',
    id: '{ui:Gaji bersih} adalah jumlah yang Anda terima setelah potongan.',
  });
  await kit.check('Net pay matches the seeded amount', () => showAmount(kit, net, '16718500'));
}

module.exports = { meta, run };
