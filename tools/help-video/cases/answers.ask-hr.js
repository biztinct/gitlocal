const { people, tabs } = require('./common');

const meta = {
  key: 'answers.ask-hr', group: 'Get an answer', set: 1, role: 'employee',
  title: {
    en: 'Ask HR a question and read the reply',
    vi: 'Gửi câu hỏi cho Nhân sự và đọc câu trả lời',
    id: 'Ajukan pertanyaan ke HR dan baca jawabannya',
  },
  ask: {
    en: ['ask HR a question', 'read my HR reply'],
    vi: ['hỏi nhân sự', 'đọc câu trả lời của nhân sự'],
    id: ['tanya HR', 'baca jawaban HR'],
  },
  pages: ['/my/more', '/my/ask-hr', '/my/ask-hr/new'], login: people.employee.login,
};

async function run(kit, { lang, t }) {
  const sample = require('../seed/samples.json')[lang];
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–68, pb_me_portal/models/pb_me_home.py:275.
  const more = tabs(page).more;
  // pb_me_portal/views/portal_templates.xml:31, 185–198 wraps the link from
  // pb_ask_hr/views/portal_templates.xml:29–36.
  const tile = page.locator('.pbme-more [data-pbme-group] a[href$="/my/ask-hr"]');
  // pb_ask_hr/views/portal_templates.xml:130–133, 194–195, 215–232.
  // Hero wrapper from pb_me_portal/views/portal_templates.xml:763–772.
  const newQuestion = page.locator('.pbah .pbme-hero a[href$="/my/ask-hr/new"]');
  const form = page.locator('form[data-pbah-form][action$="/my/ask-hr/new"]');
  const subject = form.locator('[name="subject"]');
  const details = form.locator('textarea[name="text"]');
  const send = form.locator('[data-pbah-submit]');
  // pb_ask_hr/views/portal_templates.xml:67–70, 279–280.
  const confirmation = page.locator('.pbah-page .pbah-toast');
  // pb_ask_hr/views/portal_templates.xml:46–53, 260–270, 281–299, 362.
  const sentTitle = page.locator('.pbah-head .pbah-h1');
  const sentState = page.locator('.pbah-head .pbah-pill--new, .pbah-head .pbah-pill--with_hr');
  const question = page.locator('.pbah-thread .pbah-msg.is-me .pbah-bubble').first();
  const allQuestions = page.locator('.pbah-back[href$="/my/ask-hr"]');
  const answerState = page.locator('.pbah-head .pbah-pill--answered');
  const answer = page.locator('.pbah-thread .pbah-msg.is-hr .pbah-bubble');
  // pb_ask_hr/views/portal_templates.xml:154–164, 46–53.
  const answeredRow = page.locator('[data-pbah-rows] .pbah-row:has(.pbah-pill--answered)');

  const questionTitle = t('My shifts', 'Ca làm của tôi', 'Jadwal kerja saya');
  const questionBody = t('Where can I see them?', 'Tôi xem ở đâu?', 'Di mana saya bisa melihatnya?');

  await kit.step({
    en: 'Tap {ui:More}, then open {ui:Ask HR}. Tap {ui:Ask HR} at the top.',
    vi: 'Chạm {ui:Khác}, rồi mở {ui:Hỏi Nhân sự}. Chạm {ui:Hỏi Nhân sự} ở trên.',
    id: 'Ketuk {ui:Lainnya}, lalu buka {ui:Tanya HR}. Ketuk {ui:Tanya HR} di atas.',
  });
  await kit.scrollTo(more);
  await kit.tap(more);
  await kit.scrollTo(tile);
  await kit.tap(tile);
  await newQuestion.waitFor({ state: 'visible' });

  await kit.scrollTo(newQuestion);
  await kit.finishCaption();
  await kit.tap(newQuestion);
  await kit.fill(subject, questionTitle);
  await kit.fill(details, questionBody);
  await kit.present(details.locator('..'), {
    en: 'Enter a subject. Write your question in {ui:Details (optional)}.',
    vi: 'Nhập tiêu đề. Viết câu hỏi vào ô {ui:Chi tiết (không bắt buộc)}.',
    id: 'Isi subjek. Tulis pertanyaan di {ui:Rincian (opsional)}.',
  });
  if (!await kit.check('Both fields show the complete question before sending', async () =>
    await kit.value(subject) === questionTitle && await kit.value(details) === questionBody)) return;
  await kit.hold(700);

  await kit.step({
    en: 'Tap {ui:Send to HR}. You can check your question here.',
    vi: 'Chạm {ui:Gửi cho Nhân sự}. Bạn có thể xem lại câu hỏi ở đây.',
    id: 'Ketuk {ui:Kirim ke HR}. Anda bisa memeriksa pertanyaan Anda di sini.',
  });
  await kit.scrollTo(send);
  await kit.tap(send);
  if (!await kit.check('The sent question keeps its subject and details and is with HR', async () => {
    await sentState.waitFor({ state: 'visible' });
    return await kit.text(sentTitle) === questionTitle && await kit.text(question) === questionBody;
  })) return;
  // The confirmation covers the link until its exit animation ends.
  await confirmation.waitFor({ state: 'hidden' });
  await kit.scrollTo(allQuestions);
  await kit.step({
    en: 'Tap {ui:All my questions} to return to the list.',
    vi: 'Chạm {ui:Tất cả câu hỏi của tôi} để về danh sách.',
    id: 'Ketuk {ui:Semua pertanyaan saya} untuk kembali ke daftar.',
  });
  await kit.tap(allQuestions);
  await answeredRow.waitFor({ state: 'visible' });
  await page.waitForLoadState('load');
  await kit.scrollTo(answeredRow);

  await kit.step({
    en: 'Open an earlier question to read the reply from HR.',
    vi: 'Mở một câu hỏi trước đó để đọc câu trả lời của Nhân sự.',
    id: 'Buka pertanyaan sebelumnya untuk membaca jawaban HR.',
  });
  await kit.tap(answeredRow);
  if (await kit.check('The earlier question shows the saved answer from HR', async () => {
    await answerState.waitFor({ state: 'visible' });
    return await kit.text(sentTitle) === sample.question && await kit.text(question) === sample.details &&
      await kit.text(answer) === sample.answer;
  })) {
    await kit.scrollTo(answer);
    await kit.hold(1200);
  }
}

module.exports = { meta, run };
