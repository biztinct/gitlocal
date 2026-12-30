const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('chase-interview-feedback', 'applicants',
  w("Check and chase interview feedback", "Xem và nhắc gửi nhận xét phỏng vấn", "Periksa dan ingatkan pewawancara untuk memberi penilaian"),
  w(["chase interview feedback", "remind an interviewer"], ["xem nhận xét phỏng vấn", "nhắc gửi đánh giá phỏng vấn"], ["lihat umpan balik wawancara", "ingatkan pewawancara"]));

async function run(kit, { t }) {
  const { at, show, click, act, applicant, read } = scene(kit);
  const person = await applicant('Linh Vu');
  const card = person.scorecards[0], feedback = card.rows[0];
  assert.ok(card.total === 1 && card.in === 0 && feedback.late && feedback.can_remind && !feedback.reminded);
  assert.equal(feedback.who, 'Minh Tran');
  await show('.pbhr-p5-in', w('The interview has one reviewer. No feedback is in yet.',
    'Buổi phỏng vấn có một người đánh giá và chưa có nhận xét.', 'Ada satu penilai dan belum ada masukan.'),
  w('Check missing feedback', 'Xem nhận xét còn thiếu', 'Periksa penilaian yang belum masuk'));
  const row = at('.pbhr-p5-grid tr.is-pending').filter({ hasText: feedback.who });
  await show(row.locator('.pbhr-p5-who b'), w('Minh Tran is the person we need to hear from.',
    'Chúng ta đang chờ ý kiến của Minh Tran.', 'Kita menunggu penilaian dari Minh Tran.'));
  const status = row.locator('.pbhr-p5-wait > span:first-child');
  const before = await status.innerText();
  await show(status, w('The deadline has passed. Check for earlier reminders here.',
    'Đã quá hạn. Xem ở đây đã nhắc lần nào chưa.', 'Batas waktu sudah lewat. Periksa riwayat pengingat di sini.'));
  const result = await act('remind_opinion', () => click(row.locator('.pbhr-p5-wait-acts button').first(),
    w('Choose @ once. Practice email stays off.', 'Chọn @ một lần. Bản thực hành đã tắt email.',
      'Pilih @ sekali. Email latihan dinonaktifkan.'), w('Remind once', 'Nhắc một lần', 'Ingatkan sekali')));
  assert.ok(result.note && !result.link);
  await status.filter({ hasNotText: new RegExp('^' + before + '$') }).waitFor();
  await show(status, w('One reminder is recorded. The feedback is still due.',
    'Đã ghi nhận một lần nhắc. Vẫn đang chờ nhận xét.', 'Satu pengingat tercatat. Penilaian masih ditunggu.'));
  await kit.check('Same reviewer, one reminder and still waiting', async () => {
    const saved = (await read('get_candidate', person.id)).scorecards[0].rows[0];
    return saved.id === feedback.id && saved.reminded === 1 && saved.state === 'pending' && saved.late &&
      (await status.innerText()) !== before;
  });
}
module.exports = { meta, run };
