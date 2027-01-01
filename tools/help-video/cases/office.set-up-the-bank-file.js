const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('set-up-the-bank-file',
  'pb_pay_delivery.action_pb_bank_layouts', '.pbbl-detail-h',
  w('Set up the bank file format', 'Thiết lập định dạng tệp ngân hàng', 'Atur format berkas bank'),
  w(['set up the bank file', 'edit a bank layout', 'change the bank file format'],
    ['thiết lập tệp ngân hàng', 'sửa mẫu tệp ngân hàng', 'đổi định dạng tệp ngân hàng'],
    ['atur berkas bank', 'ubah tata letak bank', 'edit format file bank']));

async function run(kit) {
  const { at, office, show, fill, press, tap, proof, label } = scene(kit);
  const model = 'pb.bank.layout.studio';
  const original = (await office.call(model, 'get_board', [])).layouts.find(l => l.shipped && l.key === 'generic');
  assert.equal(original.file_type, 'csv');
  const source = at('.pbbl-row').filter({ has: at('.nm:text-is(' + JSON.stringify(original.name) + ')') });
  await show('.pbbl-search', w('Have the bank’s file instructions ready before you start.',
    'Chuẩn bị hướng dẫn định dạng tệp của ngân hàng.', 'Siapkan petunjuk format berkas dari bank.'),
  w('Choose a layout', 'Chọn mẫu', 'Pilih tata letak'));
  await tap(source, w('Choose the basic CSV layout for this example.',
    'Trong ví dụ này, chọn mẫu CSV cơ bản.', 'Pilih tata letak CSV dasar untuk contoh ini.'));
  const heading = at('.pbbl-detail-h h2');
  await office.settle(heading);
  assert.equal(await label(heading), original.name);
  await show('.pbbl-detail-h .sub', w('Check which country and payment file it is for.',
    'Kiểm tra quốc gia và loại tệp thanh toán.', 'Periksa negara dan jenis berkas pembayarannya.'));
  const copy = await office.action(model, 'copy_layout', () => press('.pbbl-detail-h .acts button:first-child',
    w('Edit your copy', 'Sửa bản sao', 'Edit salinan')), ([id]) => id === original.id);
  assert.ok(copy.editable && copy.id !== original.id);
  const file = at('fieldset.pbbl-card:not([disabled]) .pbbl-grid').first();
  const title = 'Sunrise CSV';
  await fill(file.locator('input').first(), title, w('Use a name your payroll team will recognise.',
    'Đặt tên để nhóm tính lương dễ nhận ra.', 'Pilih nama yang mudah dikenali tim penggajian.'));
  await show(file.locator('select').first(), w('Keep CSV for a file with one payment on each line.',
    'Giữ CSV để mỗi dòng là một khoản thanh toán.', 'Gunakan CSV untuk satu pembayaran per baris.'));
  await fill(file.locator('input[maxlength="1"]'), ';', w('Our example uses a semicolon between values.',
    'Ví dụ này dùng dấu chấm phẩy để ngăn cách các giá trị.', 'Contoh ini memakai titik koma sebagai pemisah.'));
  const columns = at('.pbbl-col:not(.head)');
  await fill(columns.first().locator('input[type=text]').first(), 'Row', w('Match the first column heading to the bank’s sample.',
    'Đặt tiêu đề cột đầu theo mẫu của ngân hàng.', 'Samakan judul kolom pertama dengan contoh bank.'));
  await office.action(model, 'save_layout', () => press('.pbbl-detail-h .acts .primary', proof), ([id]) => id === copy.id);
  const saved = await office.call(model, 'get_layout', [copy.id]);
  await show(at('.pbbl-row.on .nm').filter({ hasText: title }), w('The copy appears beside the original. No payment was made.',
    'Bản sao có trong danh sách. Chưa chuyển tiền.', 'Salinan muncul di daftar. Tidak ada uang yang dikirim.'));
  await show(file.locator('input[maxlength="1"]'), w('Check the saved separator. Test the file with your bank before use.',
    'Kiểm tra dấu phân cách đã lưu. Thử tệp với ngân hàng trước khi dùng.', 'Periksa pemisahnya. Uji berkas dengan bank sebelum dipakai.'));
  await kit.check('Saved company copy has the requested format and the original still exists', async () =>
    saved.editable && saved.name === title && saved.file_type === 'csv' && saved.delimiter === ';' &&
    saved.column_rows[0].header === 'Row' && saved.column_rows.length === copy.column_rows.length &&
    saved.copied_from === original.name && await source.count() === 1);
}
module.exports = { meta, run };
