const assert = require('node:assert/strict');
const { guide, scene, words: w, isoDate } = require('../people-story');

const meta = guide('decide-a-probation', 'probation', 'Probation', '.prb-name:text-is("Mai Le")',
  w('Decide a probation outcome', 'Quyết định kết quả thử việc', 'Tentukan hasil masa percobaan'),
  w(['decide a probation', 'approve a probation recommendation'], ['duyệt kết quả thử việc', 'xác nhận thử việc'],
    ['setujui hasil masa percobaan', 'putuskan hasil probation']));

async function run(kit, { t }) {
  const { at, show, click, enter, office } = scene(kit);
  const model = 'pb.probation', card = at('.prb-card').filter({ hasText: 'Mai Le' });
  const gate = at('.prb-review-gate'), id = Number(await card.getAttribute('data-desk-id'));
  await show(card.locator('.prb-name'), w('In {ui:Probation}, find Mai Le. Her manager has already made a recommendation.',
    'Trong {ui:Thử việc}, tìm Mai Le. Quản lý đã gửi đề xuất.', 'Di {ui:Probation}, cari Mai Le. Atasannya sudah mengirim rekomendasi.'),
  w('Find the review', 'Tìm đánh giá', 'Cari penilaian'));
  await show(card.locator('.prb-when-d'), w('Check when her probation ends so you can decide in time.',
    'Kiểm tra ngày hết thử việc để quyết định đúng hạn.', 'Periksa kapan masa percobaan berakhir agar keputusan tepat waktu.'));
  const data = await office.action(model, 'get_person', () => click(card.locator('.prb-card-act button.primary'),
    w('Choose @ to read the manager’s assessment.', 'Chọn @ để đọc đánh giá của quản lý.', 'Pilih @ untuk membaca penilaian atasan.')));
  assert.deepEqual([data.row.id, data.row.trial_end, data.sop.gate, data.sop.proposal.verdict, data.sop.leadership],
    [id, isoDate(7), 'hr', 'pass', false]);
  const detail = gate.locator('div > p');
  await show(detail.nth(0), w('The manager recommends confirming Mai in her job.',
    'Quản lý đề xuất nhận Mai vào làm chính thức.', 'Atasan menyarankan agar Mai dinyatakan lulus masa percobaan.'),
  w('Read the reasons', 'Xem lý do', 'Baca alasannya'));
  await show(detail.nth(1), w('Check the strengths. Mai follows up with customers on time.',
    'Xem điểm mạnh. Mai liên hệ lại với khách hàng đúng hẹn.', 'Baca kelebihannya. Mai menindaklanjuti pelanggan tepat waktu.'));
  await show(detail.nth(2), w('Read what she can improve. She should record each call the same day.',
    'Xem điểm cần cải thiện. Mai nên ghi lại từng cuộc gọi ngay trong ngày.',
    'Baca yang perlu diperbaiki. Mai perlu mencatat setiap panggilan pada hari yang sama.'));
  await show(gate.locator('button.ghost'), w('If anything is unclear, explain it in the notes and ask for changes.',
    'Nếu có điểm chưa rõ, hãy ghi chú và yêu cầu chỉnh sửa.', 'Jika ada yang kurang jelas, tulis catatan dan minta perbaikan.'),
  w('Give your decision', 'Đưa ra quyết định', 'Berikan keputusan'));
  const note = t('Agreed. Review call notes with Mai next week.', 'Đồng ý. Tuần sau cùng Mai xem lại ghi chú cuộc gọi.');
  await enter(gate.locator('textarea'), note, w('Here we agree. Add a note about the follow-up next week.',
    'Ở đây ta đồng ý. Ghi việc cần làm tiếp vào tuần sau.', 'Kali ini kita setuju. Catat tindak lanjut minggu depan.'));
  const result = await office.action(model, 'review_recommendation', () => click(gate.locator('button.primary'),
    w('Choose @. This role needs only the HR review.', 'Chọn @. Vị trí này chỉ cần nhân sự duyệt.',
      'Pilih @. Jabatan ini hanya perlu peninjauan HR.')), ([review, decision, text]) =>
    review === data.row.review_id && decision === 'approve' && text === note);
  assert.equal(result.outcome.verdict, 'pass');
  await gate.locator('textarea').waitFor({ state: 'hidden' });
  await show(gate.locator('h3'), w('Check that the outcome is approved. Mai has passed probation.',
    'Kiểm tra kết quả đã được duyệt. Mai đã đạt thử việc.', 'Pastikan hasil disetujui. Mai lulus masa percobaan.'));
  await kit.check('Mai’s review is closed and she passed', async () => {
    const saved = await office.call(model, 'get_person', [id]);
    return saved.sop.gate === 'approved' && saved.sop.note === note && saved.row.state === 'passed'
      && saved.row.review_id === data.row.review_id && saved.row.verdict === 'pass' && saved.row.review_state === 'closed';
  });
}
module.exports = { meta, run };
