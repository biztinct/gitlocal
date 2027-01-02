const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('download-leave-records', 'records',
  w("Download leave records", "Tải sổ nghỉ phép", "Unduh catatan cuti"),
  w(["download leave records", "export leave balances", "download a leave report"],
    ["tải sổ nghỉ phép", "xuất báo cáo nghỉ phép", "tải bảng ngày phép"],
    ["unduh catatan cuti", "ekspor laporan cuti", "unduh saldo cuti tim"]));

async function run(kit) {
  const { downloaded } = require('../pay-story');
  const { at, show, click, records, action, named } = scene(kit);
  await records();
  await show('.recs .yr b', w('Check the year. Use the arrows to change it.',
    'Kiểm tra năm. Dùng mũi tên để đổi năm.', 'Periksa tahun. Gunakan panah untuk menggantinya.'));
  await show('.recs .seg button.on', w('Start with one line per employee.',
    'Bắt đầu với một dòng cho mỗi nhân viên.', 'Mulai dengan satu baris per karyawan.'),
  w('Review both sheets', 'Xem hai trang tính', 'Periksa kedua lembar'));
  await show(named('.recs tr.click th.emp'), w('Find Lan in the yearly totals.',
    'Tìm Lan trong bảng tổng kết năm.', 'Cari Lan di ringkasan tahunan.'));
  await click(at('.recs .seg button').last(), w('Choose @ for the changes behind the totals.',
    'Chọn @ để xem từng thay đổi.', 'Pilih @ untuk melihat rincian perubahan.'));
  const entry = named('.recs .bal-scroll:not(.is-busy) table.entries tbody tr').first();
  await show(entry.locator('.what'), w('Each line explains what changed on that date.',
    'Mỗi dòng giải thích thay đổi vào ngày đó.', 'Setiap baris menjelaskan perubahan pada tanggal itu.'));
  await show(entry.locator('td.r').first(), w('Check how many days the entry covers.',
    'Xem số ngày của mục này.', 'Periksa jumlah hari dalam catatan ini.'),
  w('Save the file', 'Lưu tệp', 'Simpan berkas'));
  let verified = false;
  await downloaded(kit.page, () => action('download_records', () => click(at('.recs .panel-h > button').last(),
    w('Choose @ to save both sheets in one file.', 'Chọn @ để lưu hai trang tính vào một tệp.',
      'Pilih @ untuk menyimpan kedua lembar dalam satu berkas.'))), (name, bytes, file) => {
    assert.ok(file.ok && !file.truncated && file.rows > 0 && file.entries > 0);
    assert.equal(name, file.filename);
    assert.match(name, /^leave-records-.*\.xlsx$/);
    assert.equal(bytes.subarray(0, 2).toString(), 'PK');
    verified = bytes.equals(Buffer.from(file.file_b64, 'base64'));
    assert.ok(verified);
  });
  await show(entry.locator('th.emp'), w('The file includes these staff records. Keep it private.',
    'Tệp chứa thông tin nhân viên này. Hãy giữ kín.', 'Berkas memuat data staf ini. Jaga kerahasiaannya.'));
  await kit.check('Both sheets downloaded and Lan appears in this year’s entries', async () =>
    verified && await entry.isVisible() &&
      (await at('.recs .yr b').innerText()).includes(require('./common').isoDate().slice(0, 4)));
}

module.exports = { meta, run };
