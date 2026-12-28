const { people, tabs } = require('./common');

const meta = {
  key: 'pay.open-your-payslip', group: 'Pay', set: 1, role: 'employee',
  title: {
    en: 'Open and download your payslip',
    vi: 'Mở và tải phiếu lương',
    id: 'Membuka dan mengunduh slip gaji',
  },
  ask: {
    en: ['open my payslip', 'download my payslip', 'show my pay'],
    vi: ['xem phiếu lương', 'tải phiếu lương', 'xem lương thực nhận'],
    id: ['lihat slip gaji', 'unduh slip gaji', 'lihat gaji bersih'],
  },
  pages: ['/my/payslips'], login: people.employee.login,
};

async function checkAmount(kit, amount, expected) {
  await amount.waitFor({ timeout: 4000 });
  const text = await kit.text(amount);
  // VND uses whole amounts. The locale supplies grouping and currency marks.
  if (text.replace(/[^\d-]/g, '') !== expected) {
    throw new Error(`Expected ${expected} VND, saw "${text}"`);
  }
}

async function run(kit, { t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–62, tab URL from
  // pb_me_portal/models/pb_me_home.py:260.
  const payslips = tabs(page).payslips;
  // pb_me_portal/views/portal_templates.xml:344–346, 782, 800, 809, 812.
  const cards = page.locator('[data-pbme-pay-page] .pbme-pay-card');
  const newest = cards.first();
  const netAmount = newest.locator('[data-pbme-amount] .pbme-amount-real');
  // pb_me_portal/static/src/interactions/pay_amounts.js:48–63 controls visibility.
  const show = page.locator('[data-pbme-pay-page] button.pbme-amount-toggle').filter({
    has: page.locator('.pbme-amount-show:visible'),
  });
  const view = newest.locator('a[href*="/my/payslips/"]:not([href*="report_type="])');

  await kit.step({
    en: 'Tap {ui:Payslips} at the bottom of the screen.',
    vi: 'Chạm {ui:Phiếu lương} ở cuối màn hình.',
    id: 'Ketuk {ui:Slip gaji} di bagian bawah layar.',
  });
  await kit.scrollTo(payslips);
  await kit.tap(payslips);
  if (!await kit.check('Three payslips in the list', async () => {
    await newest.waitFor({ timeout: 4000 });
    const count = await cards.count();
    if (count !== 3) throw new Error(`Expected three payslips, saw ${count}`);
    const badges = await cards.locator('.pbme-pay-top .pbme-badge--done').allInnerTexts();
    return badges.length === 3 && badges.every(text => text.trim() === t('Done', 'Đã xong', 'Selesai'));
  })) return;

  // pb_me_portal/i18n/{vi_VN,id_ID}.po: Payslips, Show amounts, View payslip, Net pay, Download PDF.
  await kit.step({
    en: 'On a phone your pay is hidden. Tap {ui:Show amounts} to see it.',
    vi: 'Trên điện thoại, số tiền được ẩn. Chạm {ui:Hiện số tiền} để xem.',
    id: 'Di ponsel, jumlah gaji disembunyikan. Ketuk {ui:Tampilkan jumlah} untuk melihatnya.',
  });
  if (!await kit.check('Phone starts with the newest net amount hidden', async () => {
    await show.waitFor({ timeout: 4000 });
    return !await netAmount.isVisible();
  })) return;
  await kit.scrollTo(show);
  // The second sentence names the button while amounts are still hidden.
  await kit.highlight(show, 1500);
  await kit.tap(show);
  if (!await kit.check('Newest payslip shows the seeded net pay', async () => {
    await checkAmount(kit, netAmount, '16718500');
    await kit.scrollTo(netAmount);
    return true;
  })) return;

  await kit.step({
    en: 'Tap {ui:View payslip} to open the payslip for that month.',
    vi: 'Chạm {ui:Xem} ở tháng bạn muốn mở.',
    id: 'Ketuk {ui:Lihat} pada bulan yang ingin Anda buka.',
  });
  await kit.scrollTo(view);
  if (!await kit.check('Latest payslip has the translated View payslip action', async () =>
    await kit.text(view) === t('View payslip', 'Xem', 'Lihat'))) return;
  await kit.tap(view);

  await kit.step({
    en: 'Here you see what you earned, what was taken off, and your net pay.',
    vi: 'Ở đây bạn thấy các khoản được trả, các khoản bị trừ và Lương thực nhận.',
    id: 'Di sini Anda melihat penghasilan, potongan, dan Gaji bersih.',
  });
  // pb_me_portal/views/portal_templates.xml:845–851, 858–861. The row class uses the category code.
  const basic = page.locator('.pbme-lines .pbme-line--BASIC');
  const detailNet = page.locator('.pbme-netcard-v[data-pbme-amount] .pbme-amount-real');
  if (!await kit.check('Payslip detail shows basic salary and net pay', async () => {
    await checkAmount(kit, basic.locator('[data-pbme-amount] .pbme-amount-real'), '18000000');
    await checkAmount(kit, detailNet, '16718500');
    await kit.scrollTo(basic);
    await kit.scrollTo(detailNet);
    return true;
  })) return;

  await kit.step({
    en: 'Tap {ui:Download PDF} to save a copy.',
    vi: 'Chạm {ui:Tải xuống bản PDF} để lưu một bản.',
    id: 'Ketuk {ui:Unduh PDF} untuk menyimpan salinannya.',
  });
  // pb_me_portal/views/portal_templates.xml:858, 864. Show the control and fetch its URL in
  // the signed-in session so the recording stays on the payslip.
  const pdf = page.locator('.pbme-detail-side a[href*="report_type=pdf"]');
  await kit.scrollTo(pdf);
  await kit.highlight(pdf, 2000);
  const pdfLabel = 'Payslip PDF responds with HTTP 200 and PDF content';
  const url = new URL(await pdf.getAttribute('href'), page.url());
  const response = await page.request.get(url.href, { timeout: 12000 });
  const status = response.status();
  const type = response.headers()['content-type'] ?? '';
  await response.dispose();
  if (process.env.HV_NO_PDF_MAKER === '1' && status === 422) {
    // A machine without the PDF maker answers 422. This is recorded as unchecked, never as a pass.
    kit.skip(pdfLabel, 'no PDF maker on this machine');
  } else {
    await kit.check(pdfLabel, async () => {
      if (status !== 200 || !/^application\/pdf(?:\s*;|$)/i.test(type)) {
        throw new Error(`Expected HTTP 200 application/pdf, saw ${status} ${type}`);
      }
      return true;
    });
  }
}

module.exports = { meta, run };
