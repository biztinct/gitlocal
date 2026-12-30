const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('upload-a-punch-file', 'time', 'Time > Import',
  '[data-coach="wf-time"]', words('Upload a punch file',
    'Nhập tệp chấm công từ máy', 'Unggah file absensi mesin'),
  words(['upload a punch file', 'import punches'],
    ['nhập tệp chấm công', 'nhập lượt chấm'],
    ['unggah file absensi', 'impor data absensi']));

async function run(kit) {
  const { at, tab, show, tap, click, office } = scene(kit);
  const day = nextWeekday(2, -2);
  const log = ['08', '17'].map((h, i) => '     8042\t' + day + ' ' + h + ':00:00\t' + i + '\t1\t0\t0\n').join('');
  const file = { name: 'attlog.dat', mimeType: 'text/plain', buffer: Buffer.from(log) };
  await tab('Import', 'Nhập', words('Choose the file type', 'Chọn loại tệp', 'Pilih jenis berkas'));
  const mode = at('.pbaf-mode').nth(1);
  await tap(mode.locator('.ml'), words('Choose {ui:Time-clock punches} for a file from a machine.',
    'Chọn {ui:Lượt chấm từ máy chấm công} cho tệp từ máy.', 'Pilih {ui:Time-clock punches} untuk berkas dari mesin.'));
  await kit.page.waitForFunction(() => document.querySelectorAll('.pbaf-mode')[1]?.getAttribute('aria-checked') === 'true');
  await show('.pbaf-drop .s', words('Each row needs the clock number and the time of the punch.',
    'Mỗi dòng cần số trên máy và thời điểm chấm công.', 'Setiap baris memerlukan nomor dan waktu absen.'));
  const [chooser] = await Promise.all([kit.page.waitForEvent('filechooser'), click('.pbaf-drop label',
    words('Click @ and pick the log from the clock.', 'Bấm @ và chọn tệp của máy.',
      'Klik @ lalu pilih catatan dari mesin.'), words('Check the file', 'Kiểm tra tệp', 'Periksa berkas'),
    { captionTop: true })]);
  const model = 'pb.attendance.flow';
  const parsed = await office.action(model, 'import_parse', () => chooser.setFiles(file),
    ([, name, kind]) => name === file.name && kind === 'punches');
  assert.ok(parsed.ready && !parsed.truncated && parsed.format === 'attlog');
  const p = parsed.preview;
  assert.deepEqual([p.date_from, p.date_to, p.punches, p.people, p.new, p.on_record, p.repeats, p.bad, p.unknown_count],
    [day, day, 2, 1, 2, 0, 0, 0, 0]);
  await show('.pbaf-pp .pp-meta', words('Check the file name and day before adding anything.',
    'Kiểm tra tên tệp và ngày trước khi thêm.', 'Periksa nama berkas dan tanggal sebelum menambahkan data.'));
  await show(at('.pbaf-pp .pp-hero .pp-big').first(), words('Here we have two punches for one person on one day.',
    'Có hai lượt chấm của một người trong một ngày.', 'Ada dua catatan untuk satu orang pada satu hari.'));
  await show('.pbaf-pp .pp-facts', words('Both are new. Check for repeated or unreadable rows.',
    'Cả hai đều mới. Kiểm tra dòng trùng hoặc không đọc được.', 'Keduanya baru. Periksa baris ganda atau yang tidak terbaca.'));
  await show('.pbaf-pp .pp-ok', words('The number matches an employee.', 'Số trên máy đã khớp với nhân viên.',
    'Nomor sudah cocok dengan karyawan.'), words('Add the punches', 'Thêm lượt chấm', 'Tambahkan catatan'));
  const result = await office.action(model, 'import_commit', () => click('.pbaf-pp button.primary',
    words('Choose @ once.', 'Chọn @ một lần.', 'Pilih @ sekali.')), ([, name,, kind]) => name === file.name && kind === 'punches');
  assert.deepEqual([result.created, result.duplicates, result.unknown_count, result.bad], [2, 0, 0, 0]);
  await show('.pbaf-pp-done > .t', words('Two punches were saved. Allow time for them to pair.',
    'Đã lưu hai lượt chấm. Hãy chờ hệ thống ghép giờ vào và ra.',
    'Dua catatan tersimpan. Tunggu sampai jam masuk dan pulang dipasangkan.'));
  await kit.check('Only the two taps in this file were added', async () => {
    assert.ok(result.batch_id);
    const rows = await office.call('pb.clock.punch', 'search_read', [[['import_batch_id', '=', result.batch_id]]],
      { fields: ['user_code', 'punch_local'], order: 'punch_local' });
    assert.deepEqual(rows.map(r => [r.user_code, r.punch_local]), ['08', '17'].map(h => ['8042', day + ' ' + h + ':00:00']));
    return true;
  });
}
module.exports = { meta, run };
