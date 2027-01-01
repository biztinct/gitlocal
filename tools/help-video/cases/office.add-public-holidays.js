const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('add-public-holidays', 'setup',
  w("Add a public holiday", "Thêm ngày lễ", "Tambah hari libur nasional"),
  w(["add a public holiday", "add public holidays", "enter a national holiday"],
    ["thêm ngày lễ", "nhập ngày nghỉ lễ", "tạo ngày lễ"],
    ["tambah hari libur nasional", "masukkan tanggal merah", "buat hari libur umum"]));

async function run(kit) {
  const { at, show, click, tap, fill, lang, office, named } = scene(kit);
  // Keep the spoken button names tied to the picture. Fail the take if
  // the Vietnamese screen has fallen back to an English holiday control.
  const holidayButton = (selector, vi) => lang === 'vi'
    ? at(selector).filter({ hasText: vi }) : at(selector);
  const step = at('[data-coach="ls-rail"] .pbgs-step').nth(4);
  const label = (await office.labels(step.locator('b'), {}))[lang];
  await tap(step, w('In Leave set-up, choose {ui:' + label + '}.', 'Trong Thiết lập nghỉ phép, chọn {ui:' + label + '}.',
    'Di pengaturan cuti, pilih {ui:' + label + '}.'), w('Choose the calendar', 'Chọn lịch', 'Pilih kalender'));
  const country = named('.pblsu-hol', /Vi[eệ]t\s*Nam/i);
  await show(country.locator('.pblsu-hol-h b'), w('Check the country where people work.',
    'Kiểm tra quốc gia nơi nhân viên làm việc.', 'Periksa negara tempat karyawan bekerja.'));
  await click(holidayButton(country.locator('button'), 'Sửa ngày lễ'), w('Choose @ to open its calendar.',
    'Chọn @ để mở lịch.', 'Pilih @ untuk membuka kalender.'));
  const year = require('./common').isoDate().slice(0, 4);
  assert.equal((await at('.pbhd-year.is-on').innerText()).trim(), year);
  await show('.pbhd-year.is-on', w('Check the selected year before adding a date.',
    'Kiểm tra năm đã chọn trước khi thêm ngày.', 'Periksa tahun yang dipilih sebelum menambah tanggal.'));
  await click(holidayButton('.pbto-hol .panel-h button.primary', 'Thêm một ngày'), w('Choose @ for a single holiday.',
    'Chọn @ để nhập thông tin ngày lễ.', 'Pilih @ untuk satu hari libur.'),
  w('Enter the holiday', 'Nhập ngày lễ', 'Isi hari libur'));
  assert.equal(await at('.pbhd-form select').inputValue(), 'public');
  await show('.pbhd-form select', w('Keep the public holiday option for this example.',
    'Trong ví dụ này, giữ lựa chọn ngày lễ.', 'Untuk contoh ini, gunakan hari libur nasional.'));
  const name = lang === 'vi' ? 'Ngày hội cuối năm' : 'Year-end Festival';
  await fill('.pbhd-form input[type=text]', name, w('Enter the name people should see.',
    'Nhập tên sẽ hiển thị trên lịch.', 'Isi nama yang akan terlihat di kalender.'));
  // A Friday late in the year, away from the Wednesday in the base copy.
  const date = new Date(year + '-12-01T00:00:00Z');
  date.setUTCDate(1 + (5 - date.getUTCDay() + 7) % 7);
  const day = date.toISOString().slice(0, 10);
  await fill(at('.pbhd-form input[type=date]').first(), day, w('Enter the first day.',
    'Nhập ngày bắt đầu.', 'Isi tanggal mulai.'));
  const last = at('.pbhd-form input[type=date]').last();
  assert.equal(await last.inputValue(), '');
  await show(last, w('For one day, leave the last date empty.',
    'Nếu chỉ nghỉ một ngày, để trống ngày cuối.', 'Untuk satu hari, kosongkan tanggal akhir.'),
  w('Check the saved date', 'Kiểm tra ngày đã lưu', 'Periksa tanggal tersimpan'));
  await office.action('pb.holidays', 'add', () => click(holidayButton('.pbim-modal__foot button[data-biz-validate]', 'Lưu ngày lễ'),
    w('Choose @ after checking the dates.', 'Kiểm tra ngày đã nhập rồi chọn @.', 'Periksa tanggal lalu pilih @.'),
    undefined, { captionTop: true }), args => args[1] === name && args[2] === day);
  await show(named('.pbto-hol .hl', name), w('Find the new holiday in the list and check the date.',
    'Tìm ngày lễ mới trong danh sách và kiểm tra ngày.', 'Cari hari libur baru dalam daftar dan periksa tanggalnya.'));
  await kit.check('One public holiday appears on the chosen date in Vietnam', async () => {
    const { view } = await office.call('pb.timeoff', 'get_holiday_calendar',
      [{ country: 'VN', include_calendars: true }, Number(year)]);
    return view.holidays.filter(h => h.name === name && h.date === day && h.kind === 'public' && h.days === 1).length === 1;
  });
}

module.exports = { meta, run };
