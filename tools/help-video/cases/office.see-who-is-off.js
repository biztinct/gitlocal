const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('see-who-is-off', 'calendar',
  w("See who is off this month", "Xem ai nghỉ trong tháng này", "Lihat siapa yang cuti bulan ini"),
  w(["who is off this month", "team leave calendar", "who is away this month"],
    ["ai nghỉ tháng này", "lịch nghỉ của nhóm", "xem ai nghỉ phép trong tháng"],
    ["siapa yang cuti bulan ini", "kalender cuti tim", "lihat jadwal cuti karyawan"]));

async function run(kit) {
  const { at, show, tap, tab, named, annual, action } = scene(kit);
  await tab('calendar', w('Find this month', 'Tìm tháng này', 'Cari bulan ini'));
  await at('.pbto-cal .panel-h button.pbto-btn:disabled').waitFor();
  await show('.pbto-cal .cal-month b', w('Check the month above the calendar.',
    'Xem tháng ở phía trên lịch.', 'Periksa bulan di atas kalender.'));
  await show('.pbto-wall .vt button.on', w('The first view includes everyone in your selection.',
    'Ban đầu bạn thấy tất cả nhân viên đã chọn.', 'Awalnya semua orang dalam pilihan Anda terlihat.'));
  const calendar = await action('get_calendar_people', () => tap(at('.pbto-wall .vt button').last(),
    w('Show only people with approved or waiting leave.', 'Chỉ hiện người có đơn đã duyệt hoặc đang chờ.',
      'Tampilkan cuti yang disetujui atau masih menunggu.'),
    w('Read the calendar', 'Đọc lịch', 'Baca kalender')));
  const row = named('.wall-scroll:not(.is-busy) tbody tr');
  await show('.wall .cnt th', w('This row counts people off on each day.',
    'Dòng này đếm số người nghỉ từng ngày.', 'Baris ini menghitung orang yang cuti tiap hari.'));
  await show(row.locator('th'), w('Find Lan Nguyen on the left.',
    'Tìm Lan Nguyen ở bên trái.', 'Cari Lan Nguyen di sebelah kiri.'));
  const person = calendar.rows.find(r => r.employee.name === 'Lan Nguyen');
  const [date, cell] = Object.entries(person.cells).filter(([, c]) => c.leave?.state === 'approved').sort().at(-1);
  const column = Number(date.slice(-2)) - 1;
  await show(row.locator('td.lv:not(.pd)[data-c="' + column + '"]'), w('A solid colour marks an approved day off.',
    'Ô tô màu liền là ngày nghỉ đã duyệt.', 'Warna penuh menandai cuti yang disetujui.'));
  const panel = await action('get_person_panel', () => tap(row.locator('button.who'),
    w('Open Lan’s name to check her requests.', 'Chọn tên Lan để xem các đơn nghỉ.',
      'Pilih nama Lan untuk memeriksa pengajuannya.'), w('Confirm the dates', 'Xác nhận ngày', 'Pastikan tanggal')));
  assert.ok(panel.requests.some(r => r.state === 'validate' && r.type.name === annual));
  const request = named('.pbto-person .sent:has(.st.validate)', annual).first();
  await show(request.locator('.mid'), w('Read the dates and the kind of leave together.',
    'Xem ngày và loại nghỉ trên cùng một dòng.', 'Baca tanggal dan jenis cuti di baris yang sama.'));
  await show(request.locator('.st'), w('This request is approved. You can plan cover for those dates.',
    'Đơn đã duyệt. Bạn có thể sắp xếp người thay.', 'Cuti disetujui. Anda bisa mengatur pengganti.'));
  await kit.check('The selected month and the approved request agree', async () => {
    const shown = panel.requests.find(r => r.type.name === annual && r.state === 'validate');
    return calendar.only_off && calendar.month === require('./common').isoDate().slice(0, 7) &&
      person.employee.id === panel.employee.id && cell.leave.id === shown.id &&
      (await request.innerText()).includes(shown.range);
  });
}

module.exports = { meta, run };
