const assert = require('node:assert/strict');
const { guide, scene, words: w, isoDate } = require('../people-story');

const meta = guide('renew-or-end-a-contract', 'contracts', 'Contracts', '.ctl-name:text-is("Lan Nguyen")',
  w('Renew a contract or let it end', 'Gia hạn hợp đồng hoặc để hết hạn', 'Perpanjang kontrak atau biarkan berakhir'),
  w(['renew a contract', 'end a contract', 'extend a contract'], ['gia hạn hợp đồng', 'để hợp đồng hết hạn'],
    ['perpanjang kontrak', 'akhiri kontrak']));

async function run(kit, { t }) {
  const { at, show, tap, click, enter, office } = scene(kit);
  const card = at('.ctl-card').filter({ hasText: 'Lan Nguyen' });
  const id = Number(await card.getAttribute('data-desk-id'));
  const model = 'pb.contractlife';
  await show(card.locator('.ctl-when-d'), w('In {ui:Contracts}, check when Lan’s agreement ends.',
    'Trong {ui:Hợp đồng}, xem ngày hết hạn của Lan.',
    'Di {ui:Contracts}, periksa tanggal berakhirnya kontrak Lan.'),
  w('Check the agreement', 'Xem hợp đồng', 'Periksa kontrak'));
  const data = await office.action(model, 'get_contract', () => tap(card.locator('.ctl-name'),
    w('Open Lan’s card to see the choices.', 'Mở thẻ của Lan để xem các lựa chọn.', 'Buka kartu Lan untuk melihat pilihannya.')));
  assert.equal(data.row.id, id);
  assert.equal(data.row.date_end, isoDate(14));
  assert.ok(data.review_id && data.row.employee === 'Lan Nguyen' && data.row.state === 'open');
  await show('.ctl-drawer .ctl-term:first-child .ctl-term-v', w('Match the reference with the agreement you reviewed.',
    'Đối chiếu mã với hợp đồng bạn đã xem.', 'Cocokkan nomor dengan kontrak yang Anda tinjau.'));
  await tap('.ctl-choice--extend b', w('For more time on the same terms, choose {ui:Extend it}.',
    'Muốn giữ nguyên điều khoản và kéo dài thời hạn, chọn {ui:Gia hạn}.',
    'Untuk waktu tambahan dengan ketentuan yang sama, pilih {ui:Extend it}.'),
  w('Compare the options', 'So sánh các lựa chọn', 'Bandingkan pilihan'));
  await enter('.ctl-modal .ctl-ta', t('Finish the sales handover.', 'Hoàn tất bàn giao công việc kinh doanh.'),
    w('For an extension, explain what work is left.', 'Nếu gia hạn, hãy giải thích công việc còn lại.',
      'Untuk perpanjangan, jelaskan pekerjaan yang tersisa.'));
  await office.action(model, 'decision_preview', () => enter('.ctl-modal input[type=number]', '3',
    w('Enter the number of extra months. Here we are checking three months.',
      'Nhập số tháng muốn gia hạn. Ở đây ta thử ba tháng.', 'Isi jumlah bulan tambahan. Kita akan memeriksa tiga bulan.')),
  ([review, choice, months]) => review === data.review_id && choice === 'extend' && months === 3);
  await show('.ctl-preview li:nth-child(2)', w('Check the proposed dates. If the manager agrees, a new draft is prepared.',
    'Kiểm tra ngày dự kiến. Nếu quản lý đồng ý, hệ thống sẽ tạo bản nháp mới.',
    'Periksa tanggal usulan. Jika atasan setuju, draf kontrak baru disiapkan.'));
  await show('.ctl-modal-act .primary:enabled', w('Use {ui:Extend it} here to ask the manager. We will leave this example unsent.',
    'Chọn {ui:Gia hạn} ở đây để xin quản lý duyệt. Ta sẽ không gửi ví dụ này.',
    'Pilih {ui:Extend it} di sini untuk meminta persetujuan atasan. Contoh ini tidak akan dikirim.'));
  await click('.ctl-modal-act .ghost', w('Lan’s work ends on time. Choose @ to go back without asking for an extension.',
    'Lan sẽ hoàn thành đúng hạn. Chọn @ để quay lại mà không xin gia hạn.',
    'Pekerjaan Lan selesai tepat waktu. Pilih @ untuk kembali tanpa meminta perpanjangan.'));
  await tap('.ctl-choice--terminate b', w('Choose {ui:Let it end} to keep the agreed end date.',
    'Chọn {ui:Để hết hạn} để giữ ngày đã thống nhất.', 'Pilih {ui:Let it end} untuk mempertahankan tanggal yang disepakati.'),
  w('Record the decision', 'Ghi nhận quyết định', 'Catat keputusan'));
  await show('.ctl-preview li:nth-child(3)', w('Arrange to speak to Lan. This step does not email her.',
    'Hãy hẹn trao đổi với Lan. Bước này không gửi email cho cô ấy.', 'Atur waktu untuk berbicara dengan Lan. Langkah ini tidak mengirim email kepadanya.'));
  const saved = await office.action(model, 'decide_terminate', () => click('.ctl-modal-act .primary',
    w('Choose @ again to open the leaving checklist for the last day.',
      'Chọn lại @ để mở danh sách bàn giao cho ngày cuối.', 'Pilih @ lagi untuk membuka daftar serah terima pada hari terakhir.')),
  ([review]) => review === data.review_id);
  assert.ok(saved.res_model === 'pb.journey.case' && saved.res_id);
  await at('.ctl-choices').waitFor({ state: 'hidden' });
  await show('.ctl-drawer-when', w('Check the decision. The current contract still runs to its original date.',
    'Xem lại quyết định. Hợp đồng hiện tại vẫn có hiệu lực đến ngày cũ.',
    'Periksa keputusan. Kontrak sekarang tetap berlaku sampai tanggal semula.'));
  await kit.check('Same end date and one linked leaving checklist', async () => {
    const again = await office.call(model, 'get_contract', [id]);
    const [review] = await office.call('pb.contract.review', 'read', [[data.review_id], ['decision', 'exit_case_id']]);
    const [exit] = await office.call('pb.journey.case', 'read', [[saved.res_id], ['employee_id', 'anchor_date']]);
    return again.review_state === 'done' && again.row.date_end === data.row.date_end && review.decision === 'terminate'
      && review.exit_case_id[0] === saved.res_id && exit.employee_id[0] === data.row.employee_id && exit.anchor_date === data.row.date_end;
  });
}
module.exports = { meta, run };
