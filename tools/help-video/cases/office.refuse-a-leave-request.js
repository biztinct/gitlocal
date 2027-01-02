const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('refuse-a-leave-request', 'approvals',
  w("Refuse a leave request", "Từ chối đơn nghỉ phép", "Tolak pengajuan cuti"),
  w(["refuse a leave request", "decline leave", "reject a request for time off"],
    ["từ chối đơn xin nghỉ", "bác đơn nghỉ phép", "từ chối nghỉ phép"],
    ["tolak pengajuan cuti", "menolak permintaan cuti", "cara menolak cuti karyawan"]));

async function run(kit) {
  const { at, named, show, click, fill, tap, office, lang } = scene(kit);
  const model = 'pb.approval.inbox';
  const card = named('.pbam-req.is-mine').filter({ hasText: lang === 'vi' ? 'Nghỉ ốm' : 'Sick leave' });
  await show(card.locator('.pbam-reqt'), w('In Approvals, find Lan’s sick leave request.',
    'Trong Phê duyệt, tìm đơn nghỉ ốm của Lan.', 'Di menu persetujuan, cari pengajuan cuti sakit Lan.'),
  w('Check the request', 'Kiểm tra đơn', 'Periksa pengajuan'));
  const id = Number(await card.getAttribute('data-desk-id'));
  const [request] = await office.call('biz.approval.request', 'read', [[id], ['res_model', 'res_id', 'state']]);
  assert.deepEqual([request.res_model, request.state], ['hr.leave', 'pending']);
  await tap(card, w('Open the request assigned to you.',
    'Mở đơn được giao cho bạn.', 'Buka pengajuan yang ditugaskan kepada Anda.'));
  await show('.pbam-drawer .pbam-dh h2', w('Check the person, the kind of leave and the date.',
    'Kiểm tra người xin nghỉ, loại nghỉ và ngày nghỉ.', 'Periksa nama, jenis cuti dan tanggalnya.'));
  const back = at('[data-coach="ai-sendback"]');
  const label = (await office.labels(back, {}))[lang];
  await show(back, w('For a simple correction, use {ui:' + label + '}.',
    'Nếu chỉ cần sửa thông tin, chọn {ui:' + label + '}.', 'Untuk koreksi kecil, pilih {ui:' + label + '}.'),
  w('Explain the decision', 'Giải thích quyết định', 'Jelaskan keputusan'));
  await click('[data-coach="ai-turndown"]', w('If Lan no longer needs this day off, choose @.',
    'Nếu Lan không cần nghỉ nữa, chọn @.', 'Jika Lan tidak lagi perlu cuti, pilih @.'), undefined, { captionTop: true });
  await show('.pbam-modalbox .pbim-note', w('Read the warning. This ends the request.',
    'Đọc cảnh báo. Thao tác này kết thúc đơn.', 'Baca peringatannya. Pengajuan ini akan berakhir.'));
  const note = lang === 'vi' ? 'Lan đã xác nhận không cần nghỉ ngày này.' : 'Lan confirmed she no longer needs this day off.';
  await fill('.pbam-modalbox textarea', note, w('Explain why in words the person who asked will understand.',
    'Ghi lý do rõ ràng để người gửi đơn hiểu.', 'Tuliskan alasan yang mudah dipahami oleh pemohon.'));
  const result = await office.action(model, 'decide', () => click('.pbam-mf .danger',
    w('Choose @ to confirm. The sender gets your reason.', 'Chọn @ để xác nhận. Người gửi sẽ biết lý do.',
      'Pilih @ untuk mengonfirmasi. Pemohon menerima alasannya.'),
    w('Check the outcome', 'Kiểm tra kết quả', 'Periksa hasil')),
  args => args[0] === id && args[2] === 'reject' && args[3] === note);
  assert.equal(result.state, 'rejected');
  const decision = named('.pbam-decisions .pbam-drow', note);
  await show(decision.locator('.pbam-mt'), w('The decision shows who turned it down.',
    'Quyết định cho biết ai đã từ chối.', 'Keputusan ini menunjukkan siapa yang menolak.'));
  await show(decision, w('The reason stays with Lan’s request.',
    'Lý do được lưu cùng đơn của Lan.', 'Alasannya tersimpan bersama pengajuan Lan.'));
  await kit.check('The decision and reason were saved against the same leave request', async () => {
    const saved = await office.call(model, 'get_request', [id]);
    const [leave] = await office.call('hr.leave', 'read', [[request.res_id], ['state']]);
    return saved.state === 'rejected' && leave.state === 'refuse' &&
      saved.decisions.some(d => d.action === 'reject' && d.reason === note) && await decision.isVisible();
  });
}

module.exports = { meta, run };
