const assert = require('node:assert/strict');
const { guide, scene, words: w, roster, nextWeekday } = require('../people-story');

const meta = guide('promote-or-move-someone', 'employees', 'Employees > Change job', roster + ':has-text("Lan Nguyen")',
  w('Promote someone from a chosen date', 'Thăng chức cho nhân viên từ ngày đã chọn', 'Promosikan karyawan mulai tanggal pilihan'),
  w(['promote someone', 'move someone to a new job'], ['thăng chức cho nhân viên', 'chuyển vị trí công việc'],
    ['promosikan karyawan', 'pindah jabatan']));

async function run(kit, { t }) {
  const { at, show, tap, click, enter, office, person } = scene(kit);
  const model = 'pb.job.change.board', date = nextWeekday(1);
  const title = t('Senior sales representative', 'Nhân viên kinh doanh cấp cao');
  const reason = t('Lan now leads customer visits.', 'Lan phụ trách các buổi gặp khách hàng.');
  const lan = person('Lan Nguyen'), id = Number(await lan.getAttribute('data-desk-id'));
  await tap(lan.locator('.nm'), w('Open Lan Nguyen in {ui:Employees}. She is taking on a more senior role.',
    'Trong {ui:Nhân viên}, mở hồ sơ Lan Nguyen. Lan sắp đảm nhận vị trí cao hơn.',
    'Buka Lan Nguyen di {ui:Employees}. Ia akan naik jabatan.'), w('Open the job change', 'Mở thay đổi công việc', 'Buka perubahan jabatan'));
  const flow = await office.action(model, 'get_flow', () => tap('.pev-head-side .pbjc-door',
    w('Choose the {ui:Change job} icon in her profile.', 'Chọn biểu tượng {ui:Đổi công việc} trên hồ sơ.',
      'Pilih ikon {ui:Change job} di profilnya.'), undefined, { keyboard: true }), ([emp]) => emp === id);
  assert.equal(flow.person.name, 'Lan Nguyen');
  await show('.pbjc-kind.on', w('Check that {ui:Promotion} is selected. A transfer has its own choice.',
    'Kiểm tra đã chọn {ui:Thăng chức}. Điều chuyển có lựa chọn riêng.',
    'Pastikan {ui:Promotion} dipilih. Ada pilihan lain untuk mutasi.'));
  assert.equal(await at('.pbjc-section.on').count(), 1);
  await click('.pbjc-actions button.primary', w('Only her job title changes. Leave pay and team alone and choose @.',
    'Chỉ đổi chức danh. Giữ nguyên lương và nhóm rồi chọn @.', 'Hanya jabatannya yang berubah. Biarkan gaji dan tim, lalu pilih @.'),
  w('Describe the promotion', 'Ghi chức danh mới', 'Jelaskan promosi'));
  await enter('input.pbjc-in[type=text]', title, w('Enter Lan’s new title. She will be a senior sales representative.',
    'Nhập chức danh mới của Lan là nhân viên kinh doanh cấp cao.', 'Masukkan jabatan baru Lan, staf penjualan senior.'));
  await click('.pbjc-actions button.primary', w('Choose @ to set the date and give a reason.',
    'Chọn @ để ghi ngày và lý do.', 'Pilih @ untuk menentukan tanggal dan alasan.'));
  await enter('input.pbjc-in[type=date]', date, w('Use the agreed start date. Lan starts next Monday.',
    'Nhập ngày đã thống nhất. Lan bắt đầu vào thứ Hai tuần tới.', 'Pakai tanggal yang disepakati. Lan mulai Senin depan.'));
  const preview = await office.action(model, 'preview', () => enter('.pbjc-ta', reason,
    w('Explain the new responsibility. Lan will lead customer visits.',
      'Nêu trách nhiệm mới. Lan sẽ phụ trách các buổi gặp khách hàng.', 'Jelaskan tanggung jawab baru. Lan akan memimpin kunjungan pelanggan.')),
  ([v]) => v.employee_id === id && v.reason === reason && v.effective_date === date && v.new_job_title === title);
  assert.ok(preview.ok);
  const answer = await office.action(model, 'send', () => click('.pbjc-actions button.primary:enabled',
    w('Check the change, then choose @. Here the company allows automatic approval.',
      'Kiểm tra rồi chọn @. Công ty này cho phép duyệt tự động.', 'Periksa lalu pilih @. Perusahaan ini mengizinkan persetujuan otomatis.'),
  w('Check the start date', 'Kiểm tra ngày áp dụng', 'Periksa tanggal mulai')),
  ([v]) => v.employee_id === id && v.reason_kind === 'promotion' && !v.change_pay && !v.new_department_id);
  assert.equal(answer.state, 'scheduled');
  await show('.pbjc-banner.is-blue b', w('Check the saved date. Lan keeps her current title until then.',
    'Kiểm tra ngày đã lưu. Lan giữ chức danh hiện tại cho đến ngày đó.',
    'Periksa tanggal tersimpan. Jabatan Lan tetap sama hingga hari itu.'));
  await kit.check('Only the new title is scheduled for Lan', async () => {
    const saved = await office.call(model, 'get_change', [answer.id]);
    const [emp] = await office.call('hr.employee', 'read', [[id], ['job_title']]);
    return saved.person.id === id && saved.state === 'scheduled' && saved.start_iso === date
      && saved.reason === reason && saved.rows.some(row => row.new === title) && emp.job_title === 'Sales representative';
  });
}
module.exports = { meta, run };
