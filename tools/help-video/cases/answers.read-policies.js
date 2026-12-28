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
    en: 'Tap {ui:More} at the bottom of the screen.',
    vi: 'Chạm {ui:Khác} ở cuối màn hình.',
    id: 'Ketuk {ui:Lainnya} di bagian bawah layar.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);
  await kit.scrollTo(policies);

  await kit.step({
    en: 'Open {ui:Policies} to find the rules your company has shared.',
    vi: 'Mở {ui:Chính sách} để xem những quy định công ty đã chia sẻ.',
    id: 'Buka {ui:Kebijakan} untuk melihat aturan yang dibagikan perusahaan.',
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

  await kit.scrollTo(read);
  await kit.step({
    en: 'Tap {ui:Read} to open the guide.',
    vi: 'Chạm {ui:Đọc} để mở hướng dẫn.',
    id: 'Ketuk {ui:Baca} untuk membuka panduan.',
  });
  // Check the actual link with Lan's session while the recording stays on the card.
  await kit.check('Read returns the inline handbook PDF', async () => {
    const url = new URL(await read.getAttribute('href'), page.url());
    const file = await page.request.get(url.href);
    try {
      const headers = file.headers();
      if (file.status() !== 200 || !/^application\/pdf(?:;|$)/i.test(headers['content-type'] || '') ||
          !/^inline\b/i.test(headers['content-disposition'] || '')) {
        throw new Error(`Expected an inline PDF, saw HTTP ${file.status()} ${headers['content-type']} ${headers['content-disposition']}`);
      }
      return (await file.body()).subarray(0, 5).toString() === '%PDF-';
    } finally {
      await file.dispose();
    }
  });
  await kit.highlight(read, 2500);
}

module.exports = { meta, run };
