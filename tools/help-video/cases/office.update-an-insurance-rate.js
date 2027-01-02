const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('update-an-insurance-rate',
  'pb_statutory.action_pb_statutory', '[data-coach="st-new"]',
  w('Set an insurance rate from a new date', 'Đặt mức đóng bảo hiểm từ ngày mới', 'Atur tarif asuransi mulai tanggal baru'),
  w(['update an insurance rate', 'change social insurance rates', 'set a statutory rate'],
    ['cập nhật mức đóng bảo hiểm', 'đổi tỷ lệ bảo hiểm xã hội', 'sửa mức đóng BHXH'],
    ['ubah tarif asuransi', 'perbarui iuran asuransi sosial', 'atur tarif jaminan sosial']));

async function run(kit) {
  const { at, office, lang, isoDate, show, fill, press, proof } = scene(kit);
  const date = isoDate(30), code = 'DEMO-SI-' + date.replaceAll('-', '');
  const title = w('Sunrise practice rates', 'Mức đóng mẫu Sunrise', 'Tarif contoh Sunrise')[lang];
  await show('.sta-board .pbim-h1', w('Use the approved figures for your company. These are examples.',
    'Dùng mức công ty đã duyệt. Các số ở đây chỉ là ví dụ.', 'Gunakan angka yang disetujui. Angka di sini hanya contoh.'),
  w('Start a new policy', 'Tạo chính sách mới', 'Mulai kebijakan baru'));
  await press('[data-coach="st-new"]');
  const id = at('.pplw-grid2 .pplw-sec').first().locator('input');
  await fill(id.first(), title, w('Give the new policy a clear name.', 'Đặt tên dễ hiểu cho chính sách mới.', 'Beri kebijakan baru nama yang jelas.'));
  await fill(id.nth(1), code, w('Give it a code you have not used before.',
    'Đặt mã chưa từng dùng.', 'Gunakan kode yang belum pernah dipakai.'));
  await fill('[data-coach="st-newpolicy-date"]', date, w('Enter the day the new rates should start.',
    'Nhập ngày bắt đầu áp dụng mức mới.', 'Isi tanggal mulai tarif baru.'),
  w('Set the new rate', 'Đặt mức đóng mới', 'Atur tarif baru'));
  const social = at('.pplw-row2').first().locator('input');
  await show('.pplw-sec:last-child h4', w('Employees are on the left. The company is on the right.',
    'Bên trái là nhân viên. Bên phải là công ty.', 'Bagian karyawan di kiri. Bagian perusahaan di kanan.'));
  const employer = await social.last().inputValue();
  await fill(social.first(), '8.5', w('For this example only, enter eight and a half percent on the left.',
    'Trong ví dụ này, nhập tám phẩy năm phần trăm bên trái.', 'Untuk contoh ini, isi delapan setengah persen di kiri.'));
  await show(social.last(), w('Check the company share and all other rates before continuing.',
    'Kiểm tra phần công ty đóng và các mức khác trước khi tiếp tục.', 'Periksa bagian perusahaan dan semua tarif lainnya.'));
  const answer = await office.action('pb.statutory.wizard', 'create_policy', () => press('.pplw-foot .primary', proof),
    ([v]) => v.effective_date === date && v.code === code && Number(v.si_employee_rate) === 8.5 &&
      Number(v.si_employer_rate) === Number(employer));
  assert.ok(answer.ok && !answer.error && answer.name === title && (answer.applied || answer.pending));
  const result = at('.pplw-result');
  await show(result.locator('h3'), answer.applied
    ? w('The policy was created. Check its name below.', 'Đã tạo chính sách. Kiểm tra tên bên dưới.', 'Kebijakan dibuat. Periksa nama di bawah.')
    : w('This change still needs approval. Keep the reference.',
      'Thay đổi này vẫn cần được duyệt. Hãy giữ mã tham chiếu.', 'Perubahan masih perlu disetujui. Simpan nomor acuannya.'));
  await kit.check('Creation and pending approval have different receipts', async () => {
    const text = await result.innerText();
    return answer.applied ? Boolean(answer.policy_id && text.includes(title)) :
      Boolean(answer.pending && answer.request_id && answer.reference && text.includes(answer.reference) && !answer.policy_id);
  });
}
module.exports = { meta, run };
