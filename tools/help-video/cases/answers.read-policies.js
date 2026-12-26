const { people, tabs } = require('./common');

const meta = {
  key: 'answers.read-policies', group: 'Get an answer', set: 1, role: 'employee',
  title: {
    en: 'Read the company policies',
    vi: 'Đọc chính sách công ty',
    id: 'Baca kebijakan perusahaan',
  },
  ask: {
    en: ['read company policies', 'find company rules'],
    vi: ['đọc chính sách công ty', 'xem nội quy công ty'],
    id: ['baca kebijakan perusahaan', 'cari aturan perusahaan'],
  },
  pages: ['/my/more', '/my/policies'], login: people.employee.login,
};

async function run(kit) {
  const page = kit.page;
  const policyTitle = 'Staff handbook';
  // pb_me_portal_website/views/pbme_chrome.xml:59–68, pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_me_portal/views/portal_templates.xml:31, 185–198 wraps the link from
  // pb_me_payai/views/portal_templates.xml:126–134.
  const policies = page.locator('.pbme-more [data-pbme-group] a[href$="/my/policies"]');
  // pb_me_payai/views/portal_templates.xml:166–183.
  const card = page.locator(`.pbpo-card[data-pbpo-title="${policyTitle.toLowerCase()}"]`);
  const title = card.locator('h2.pbpo-title');
  const preview = card.locator('.pbpo-preview');
  // File URL from pb_me_payai/controllers/policies.py:86–88.
  const read = card.locator('a[target="_blank"][href*="/my/policies/"][href$="/file"]');

  await kit.step({
    en: 'Tap More at the bottom of the screen.',
    vi: 'Chạm Khác ở cuối màn hình.',
    id: 'Ketuk Lainnya di bagian bawah layar.',
  });
  await kit.tap(more);

  await kit.step({
    en: 'Open Policies to find the rules your company has shared.',
    vi: 'Mở Chính sách để xem những quy định công ty đã chia sẻ.',
    id: 'Buka Kebijakan untuk melihat aturan yang dibagikan perusahaan.',
  });
  await kit.tap(policies);
  if (!await kit.check('Lan sees the published staff handbook', async () => {
    await card.waitFor({ state: 'visible' });
    await title.waitFor({ state: 'visible' });
    const heading = await kit.text(title);
    if (heading !== policyTitle) throw new Error(`Expected "${policyTitle}", saw "${heading}"`);
    return true;
  })) return;

  await kit.step({
    en: 'Find the guide you need. The short preview shows what it is about.',
    vi: 'Tìm hướng dẫn bạn cần. Đoạn xem trước cho biết nội dung chính.',
    id: 'Cari panduan yang Anda perlukan. Lihat ringkasannya untuk tahu isinya.',
  });
  if (!await kit.check('The handbook preview includes the seeded rule', async () => {
    await preview.waitFor({ state: 'visible' });
    return (await kit.text(preview)).includes('Tell your manager before you swap a shift.');
  })) return;
  await kit.scrollTo(card);

  await kit.step({
    en: 'Tap Read on the guide you want to open.',
    vi: 'Chạm Đọc trên hướng dẫn bạn muốn mở.',
    id: 'Ketuk Baca pada panduan yang ingin Anda buka.',
  });
  const filePath = new URL(await read.getAttribute('href'), page.url()).pathname;
  const response = page.context().waitForEvent('response', {
    predicate: result => new URL(result.url()).pathname.endsWith(filePath) && ![301, 302, 303, 307, 308].includes(result.status()),
    timeout: 6000,
  }).catch(() => null);
  const popup = page.waitForEvent('popup', { timeout: 6000 }).catch(() => null);
  await kit.tap(read);

  await kit.step({
    en: 'The full guide opens in a new tab.',
    vi: 'Toàn bộ hướng dẫn sẽ mở trong một thẻ mới.',
    id: 'Panduan lengkap terbuka di tab baru.',
  });
  await kit.check('Read opens a new tab and gets the inline handbook PDF', async () => {
    const [file, tab] = await Promise.all([response, popup]);
    return Boolean(tab && file?.status() === 200 &&
      /^application\/pdf(?:;|$)/i.test(file.headers()['content-type'] || '') &&
      /^inline\b/i.test(file.headers()['content-disposition'] || ''));
  });
}

module.exports = { meta, run };
