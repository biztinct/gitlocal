const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('set-up-shifts-and-working-weeks',
  'pb_workforce_setup.action_setup_studio', '.pbws .pbgs-step >> nth=0',
  w('Set up a shift for a working week', 'Tạo ca cho tuần làm việc', 'Buat sif untuk minggu kerja'),
  w(['add a shift template', 'set up a shift', 'create a new shift'],
    ['thêm mẫu ca', 'thiết lập ca làm việc', 'tạo ca mới'],
    ['tambah templat sif', 'atur sif baru', 'buat sif baru']));

async function run(kit) {
  const { at, office, lang, show, fill, tap, press, proof } = scene(kit);
  await tap(at('.pbws .pbgs-step').first(), w('Start with shifts, the first step in Workforce setup.',
    'Bắt đầu ở bước một, phần ca làm việc.', 'Buka langkah pertama untuk mengatur sif.'),
  w('Start a shift', 'Tạo ca', 'Mulai membuat sif'));
  await show('.pbws-q h1', w('Add a new shift to keep existing hours unchanged.',
    'Thêm ca mới để giữ nguyên giờ của các ca cũ.', 'Tambah sif baru agar jam sif lama tetap sama.'));
  await press(at('.pbws-starters button, .pbws-starters-c button').first());
  const row = at('.pbws-shift[data-shift="new"]');
  const title = w('Sunrise packing', 'Đóng gói Sunrise', 'Pengemasan Sunrise')[lang];
  await fill(row.locator('.pbws-f--name input'), title, w('Give the shift a name the team will recognise.',
    'Đặt tên ca để mọi người dễ nhận ra.', 'Beri nama sif yang mudah dikenali tim.'),
  w('Set the hours', 'Đặt giờ làm', 'Atur jam'));
  const times = row.locator('input[type=time]');
  await fill(times.first(), '07:00', w('This team starts at seven in the morning.',
    'Nhóm này bắt đầu lúc bảy giờ sáng.', 'Tim ini mulai pukul tujuh pagi.'));
  await fill(times.last(), '15:30', w('Set the finish to half past three in the afternoon.',
    'Đặt giờ kết thúc là ba giờ rưỡi chiều.', 'Atur jam selesai menjadi pukul setengah empat sore.'));
  await fill(row.locator('.pbws-f-brk'), '30', w('Allow thirty minutes for an unpaid break.',
    'Đặt giờ nghỉ không lương là ba mươi phút.', 'Masukkan tiga puluh menit istirahat tanpa upah.'));
  const result = await office.action('pb.workforce.setup', 'save_shift',
    () => press(row.locator('.pbws-btn--pri'), proof), ([v, id]) => v.name === title && !id);
  const saved = at('.pbws-shift[data-shift="' + result.id + '"]');
  await show(saved.locator('.pbws-nm-t'), w('Check the saved name and hours.',
    'Kiểm tra tên ca và giờ đã lưu.', 'Periksa nama dan jam yang tersimpan.'));
  await show(saved.locator('.pbws-sum'), w('That leaves eight paid hours. You can now use this shift in a week.',
    'Còn tám giờ tính lương. Giờ bạn có thể dùng ca này trong tuần.', 'Ada delapan jam dibayar. Sif siap dipakai dalam minggu kerja.'));
  await kit.check('One new shift, eight hours, no one assigned', async () => {
    const rows = (await office.call('pb.workforce.setup', 'load', [])).shifts.filter(r => r.name === title);
    assert.equal(rows.length, 1);
    const [s] = rows;
    return s.id === result.id && s.start === '07:00' && s.end === '15:30' && s.break_minutes === 30 &&
      s.paid_minutes === 480 && !s.used_weeks && !s.used_roster && (await saved.locator('b').first().innerText()) === title;
  });
}
module.exports = { meta, run };
