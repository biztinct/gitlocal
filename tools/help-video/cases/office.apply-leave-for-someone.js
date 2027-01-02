const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('apply-leave-for-someone', 'overview',
  w("Apply for leave for an employee", "Đăng ký nghỉ thay cho nhân viên", "Ajukan cuti untuk karyawan"),
  w(["apply for leave for someone", "put in leave for an employee", "file leave on behalf of an employee"],
    ["xin nghỉ phép thay cho nhân viên", "đăng ký nghỉ thay", "nhập đơn nghỉ cho nhân viên"],
    ["ajukan cuti untuk karyawan", "mengajukan cuti atas nama staf", "buat pengajuan cuti untuk orang lain"]));

async function run(kit) {
  const { at, show, tap, click, fill, annual, action, lan } = scene(kit);
  const day = require('./common').nextWeekday(4);
  await click('.pbto-hero button.primary', w('In Time Off, choose @ to help a colleague.',
    'Trong Nghỉ phép, chọn @ để giúp đồng nghiệp.', 'Di menu cuti, pilih @ untuk membantu rekan.'),
  w('Choose the employee', 'Chọn nhân viên', 'Pilih karyawan'));
  const search = '.emp-pick input';
  await fill(search, 'Lan', w('Start typing the employee’s name.',
    'Nhập tên nhân viên.', 'Ketik nama karyawan.'), undefined, { keepFocus: true });
  // Keep the pointer off the label. Enter accepts the highlighted person
  // through the combobox, even on a practice copy with older field help.
  const active = at(`.emp-opt[aria-selected="true"]:has(.nm:text-is("${lan}"))`);
  await show(active, w('Check Lan Nguyen’s department, then press Enter.',
    'Kiểm tra phòng ban của Lan Nguyen rồi nhấn Enter.', 'Periksa bagian Lan Nguyen, lalu tekan Enter.'));
  await active.waitFor();
  await at(search + ':focus').press('Enter');
  const kind = at(`.kc button:has(.kn:text-is("${annual}"))`);
  await kind.waitFor();
  assert.equal(await at(search).inputValue(), lan);
  await tap(kind, w('Choose annual leave. Check the days available.',
    'Chọn nghỉ phép năm và xem số ngày còn lại.', 'Pilih cuti tahunan dan periksa sisanya.'),
  w('Check the dates', 'Kiểm tra ngày', 'Periksa tanggal'), { keyboard: false, pointAt: kind.locator('.dot') });
  await kit.office.settle(kind);
  assert.equal(await kind.getAttribute('aria-checked'), 'true');
  const dates = at('.ap-form input[type=date]');
  await fill(dates.first(), day, w('Enter the first day Lan wants off.',
    'Nhập ngày đầu tiên Lan muốn nghỉ.', 'Isi hari pertama cuti Lan.'));
  assert.equal(await dates.last().inputValue(), day);
  await show(dates.last(), w('For one day, the end date is the same.',
    'Nghỉ một ngày thì ngày kết thúc cũng là ngày đó.', 'Untuk satu hari, tanggal akhir sama.'));
  await show('.ap-stack:not(.stale) .big', w('Read how much leave would remain after this request.',
    'Xem số ngày phép sẽ còn lại sau đơn này.', 'Lihat sisa cuti setelah pengajuan ini.'),
  w('Send and check', 'Gửi và kiểm tra', 'Kirim dan periksa'));
  const result = await action('apply_on_behalf', () => click('.pbto-apply .m-f button.primary:enabled',
    w('Choose @ to send the request for review.', 'Chọn @ để gửi đơn chờ duyệt.', 'Pilih @ untuk mengirim pengajuan.'),
    undefined, { keyboard: false, captionTop: true }), args => args[2] === day && args[3] === day);
  assert.ok(result.ok && result.state === 'confirm');
  const row = at(`.q-card:has(.nm:text-is("${lan}")):has(.tchip:text-is("${annual}"))`);
  await show(row.locator('.r2 .span'), w('Check the date on Lan’s new request.',
    'Kiểm tra ngày trên đơn mới của Lan.', 'Periksa tanggal pada pengajuan baru Lan.'));
  await show(row.locator('.r2 .st'), w('The request is waiting. A reviewer still needs to decide.',
    'Đơn đang chờ người duyệt quyết định.', 'Pengajuan masih menunggu keputusan.'));
  await kit.check('Lan has a one-day request awaiting a decision', async () => {
    const [leave] = await kit.office.call('hr.leave', 'read', [[result.id],
      ['employee_id', 'request_date_from', 'request_date_to', 'number_of_days', 'state']]);
    return leave.employee_id[1] === 'Lan Nguyen' && leave.state === 'confirm' && leave.number_of_days === 1 &&
      leave.request_date_from === day && leave.request_date_to === day && await row.isVisible();
  });
}

module.exports = { meta, run };
