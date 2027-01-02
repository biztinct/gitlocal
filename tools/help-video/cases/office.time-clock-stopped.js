const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('time-clock-stopped', 'time', 'Time > Time clocks',
  '[data-coach="wf-time"]', words('Ask a time clock to resend punches',
    'Yêu cầu máy chấm công gửi lại lượt chấm', 'Minta mesin absensi mengirim ulang data'),
  words(['time clock stopped sending', 'resend punches'],
    ['máy chấm công ngừng gửi', 'gửi lại lượt chấm'],
    ['mesin absensi berhenti mengirim', 'kirim ulang data absensi']));

async function run(kit) {
  const { at, office, tab, show, tap, click, enter } = scene(kit);
  const since = nextWeekday(2, -2);
  await tab('Time clocks', 'Máy chấm công', words('Check the machine', 'Kiểm tra máy', 'Periksa mesin'));
  const machine = at('.pbck-dev:has(.pbck-dev__name:text-is("Sunrise"))');
  await show(machine.locator('.pbck-dev__name'), words('Find the machine by name and location.',
    'Tìm máy theo tên và vị trí.', 'Cari mesin berdasarkan nama dan lokasi.'));
  await show(machine.locator('.pbck-dev__row'), words('Check when the last punch came in. None arrived today.',
    'Xem lần chấm cuối. Hôm nay chưa nhận lượt nào.', 'Periksa catatan terakhir. Hari ini belum ada yang masuk.'));
  const status = machine.locator('.pbck-dev__line.is-grey:has(.dot)');
  await show(status, words('The clock has stopped reporting. Check its power and network connection.',
    'Máy đã ngừng gửi dữ liệu. Kiểm tra điện và kết nối mạng.', 'Mesin berhenti mengirim data. Periksa listrik dan jaringan.'));
  await tap(machine.locator('.pbck-dev__more'), words('Open the three dots on this machine.',
    'Mở nút ba chấm trên máy này.', 'Buka menu tiga titik pada mesin ini.'),
  words('Request missing punches', 'Yêu cầu gửi lại', 'Minta catatan yang hilang'));
  assert.equal(await kit.text(at('.pbck-menu__meta b').first()), 'HV-204');
  await click(at('.pbck-menu__opt').first(), words('Choose @ to request the missing records.',
    'Chọn @ để lấy lại các lượt chấm còn thiếu.', 'Pilih @ untuk meminta catatan yang hilang.'));
  await enter('.pbck-menu input[type=date]', since, words('Enter the first day with missing punches.',
    'Nhập ngày đầu tiên thiếu lượt chấm.', 'Masukkan tanggal pertama yang catatannya hilang.'));
  await show('.pbck-menu__s', words('A punch already on file will only count once.',
    'Lượt chấm đã có chỉ được tính một lần.', 'Catatan yang sudah ada hanya dihitung sekali.'));
  const result = await office.action('pb.clock.lens', 'resend_since', () => click('.pbck-menu button.primary',
    words('Choose @ once.', 'Chọn @ một lần.', 'Pilih @ sekali.'),
    words('Check the response', 'Kiểm tra phản hồi', 'Periksa tanggapan')), ([, date]) => date === since);
  assert.ok(result.ok);
  await at('.pbck-menu').waitFor({ state: 'hidden' });
  await show(machine.locator('.pbck-dev__line.is-busy'), words('The request is waiting. Check for new punches when the clock reconnects.',
    'Yêu cầu đang chờ. Khi máy kết nối lại, kiểm tra lượt chấm mới.',
    'Permintaan masih menunggu. Periksa catatan baru saat mesin terhubung kembali.'));
  await kit.check('One resend is queued for the right machine and date', async () => {
    const lens = await office.call('pb.clock.lens', 'get_lens', []);
    const device = lens.devices.find(d => d.serial === 'HV-204');
    const c = device.command;
    return c.kind === 'resend' && c.state === 'queued' && c.since === since && !c.done_at &&
      await office.call('pb.clock.command', 'search_count', [[['device_id', '=', device.id], ['kind', '=', 'resend']]]) === 1;
  });
}
module.exports = { meta, run };
