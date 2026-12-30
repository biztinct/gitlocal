const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('send-an-offer', 'roles',
  w("Send an approved offer", "Gửi thư mời nhận việc đã duyệt", "Kirim tawaran kerja yang disetujui"),
  w(["send an offer", "send a job offer", "make an offer"], ["gửi thư mời nhận việc", "gửi đề nghị làm việc"], ["kirim tawaran kerja", "kirim surat penawaran"]));

async function run(kit, { t }) {
  const { at, show, click, tap, act, role, read } = scene(kit);
  const job = await role(true);
  const { offer, chips, offer_block_reason: blocked } = job.journey;
  assert.ok(!blocked && !offer.send_question && offer.has_letter && offer.state === 'hr_ok' && !offer.money_locked);
  assert.equal(offer.candidate, 'Nam Do');
  assert.equal(offer.start_date, require('./common').nextWeekday(1, 2));
  assert.equal(offer.monthly_total, 18000000);
  await click('.pbhr-role-tabs [data-help=offers]', w('Choose @ to see the offer for this role.',
    'Chọn @ để xem đề nghị cho vị trí này.', 'Pilih @ untuk melihat tawaran posisi ini.'));
  await show(at('.pbhr-sec .pbhr-cur').filter({ hasText: offer.candidate }),
    w('Check that Nam Do is the intended recipient.', 'Kiểm tra đúng người nhận là Nam Do.', 'Pastikan penerimanya Nam Do.'));
  const index = chips.findIndex(c => c.key === 'offer');
  assert.ok(index >= 0);
  await tap(at('.pbhr-path-chip').nth(index), w('Open the offer amount and letter details.',
    'Mở chi tiết mức lương và thư mời.', 'Buka rincian gaji dan surat penawaran.'),
  w('Review before sending', 'Kiểm tra trước khi gửi', 'Periksa sebelum mengirim'), { keyboard: true });
  const status = at('.pbhr-offer-head .pbim-badge');
  await show(status.filter({ hasText: offer.state_label }), w('Check that the offer has been approved.',
    'Kiểm tra thư mời đã được duyệt.', 'Pastikan tawaran sudah disetujui.'));
  await show('.pbhr-offer-n', w('Check the monthly amount against the agreement.',
    'Đối chiếu mức lương tháng với thỏa thuận.', 'Cocokkan gaji bulanan dengan kesepakatan.'));
  await show(at('.pbhr-offer-sub').filter({ hasText: offer.start_date }), w('Check the planned start date too.',
    'Kiểm tra cả ngày dự kiến đi làm.', 'Periksa juga tanggal mulai kerja.'));
  const send = at('.pbhr-panel-foot button.primary').filter({ hasText: t('Send it to them', 'Gửi cho họ', 'Kirim ke kandidat') });
  const result = await act('send_offer', () => click(send, w('Choose @. Email is off in this practice account.',
    'Chọn @. Tài khoản thực hành đã tắt email.', 'Pilih @. Email akun latihan dinonaktifkan.'),
  w('Check the status', 'Xem trạng thái', 'Periksa status'), { captionTop: true }));
  const saved = (await read('get_requisition', job.id)).journey.offer;
  assert.equal(saved.state, 'sent');
  await show(status.filter({ hasText: saved.state_label }), w('The offer is marked as sent. No practice email was delivered.',
    'Thư được đánh dấu đã gửi. Bản thực hành không gửi email.', 'Tawaran ditandai terkirim. Tidak ada email latihan yang dikirim.'));
  await kit.check('Same offer marked sent and awaiting a decision', async () =>
    saved.id === offer.id && result.id === offer.id && result.state === saved.state && saved.decision === 'pending' &&
    saved.has_letter && saved.monthly_total === offer.monthly_total && saved.start_date === offer.start_date);
}
module.exports = { meta, run };
