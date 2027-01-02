const { guide, assert, w } = require('../across-story');

module.exports = guide('see-who-changed-something', 'compliance', 'audit', '.pbau-search__in',
  w('See who changed a record', 'Xem ai đã sửa hồ sơ', 'Lihat siapa yang mengubah data'),
  w(['see who changed something', 'check the audit trail', 'view change history'],
    ['xem ai đã thay đổi', 'xem lịch sử chỉnh sửa', 'kiểm tra nhật ký thay đổi'],
    ['lihat siapa yang mengubah data', 'cek riwayat perubahan', 'lihat jejak audit']),
  { 1: w('Find the history', 'Tìm lịch sử', 'Cari riwayat'),
    4: w('Find the change', 'Tìm thay đổi', 'Cari perubahan'),
    8: w('Check who and when', 'Xem ai sửa và lúc nào', 'Periksa siapa dan kapan') }, [
    w('Start with the count of events recorded today.', 'Xem số sự kiện được ghi lại hôm nay.', 'Lihat jumlah kejadian yang dicatat hari ini.'),
    w('Check the sources of the records you can see.', 'Xem nguồn của những bản ghi bạn được phép xem.', 'Periksa sumber catatan yang dapat Anda lihat.'),
    w('Keep the first tab open for the list of changes.', 'Giữ thẻ đầu để xem danh sách thay đổi.', 'Tetap di tab pertama untuk daftar perubahan.'),
    w('Enter the person’s name, then press Enter.', 'Nhập tên nhân viên rồi nhấn Enter.', 'Ketik nama orangnya, lalu tekan Enter.'),
    w('Check Lan’s name beside the change.', 'Kiểm tra tên Lan bên cạnh thay đổi.', 'Periksa nama Lan di samping perubahan.'),
    w('Read the old job title first.', 'Đọc chức danh cũ trước.', 'Baca jabatan sebelumnya.'),
    w('The arrow points to the new job title.', 'Mũi tên chỉ sang chức danh mới.', 'Panah menunjuk ke jabatan baru.'),
    w('The title shows when the job record began. Look above for the day it changed.', 'Ngày trong tiêu đề là ngày hồ sơ có hiệu lực. Xem ngày sửa ở phía trên.', 'Tanggal di judul menunjukkan awal berlakunya data jabatan. Lihat hari perubahan di atas.'),
    w('Read the time in your own time zone.', 'Xem giờ thay đổi theo múi giờ của bạn.', 'Baca waktunya dalam zona waktu Anda.'),
    w('Hoa Pham made the change. Lan is the person whose record changed.', 'Hoa Pham là người sửa. Hồ sơ được sửa là của Lan.', 'Hoa Pham yang mengubah data. Data itu milik Lan.'),
  ], async ({ at, office, show, fill, check }) => {
    assert.equal(await at('.pbau-spill--err').count(), 0);
    await show(at('.pbau-count').first());
    await show('.pbau-source-pills');
    await show('.pbau-tab--on');
    const search = at('.pbau-search__in');
    await fill(search, 'Lan Nguyen');
    const page = await office.action('pb.audit.console', 'get_stream', () => search.press('Enter'),
      ([filters]) => filters.text === 'Lan Nguyen');
    const old = 'Sales representative';
    const current = 'Senior sales representative';
    const hit = page.rows.find(row => row.old === old && row.new === current && row.actor.name === 'Hoa Pham');
    assert.ok(hit && hit.employee.name === 'Lan Nguyen');
    const row = at('.pbau-event').filter({ hasText: old }).filter({ hasText: current }).first();
    await show(row.locator('.pbau-empchip'));
    await show(row.locator('.pbau-diff--old'));
    await show(row.locator('.pbau-diff--new'));
    await show(row.locator('xpath=ancestor::div[contains(@class,"pbau-day")]').locator('.pbau-day__label'));
    await show(row.locator('.pbau-event__time'));
    await show(row.locator('.pbau-actorchip').filter({ hasText: 'Hoa Pham' }));
    await check('The actor, employee and timestamp match the event', async () =>
      (await row.locator('.pbau-event__time').innerText()).trim() === hit.stamp_display &&
      (await row.locator('.pbau-empchip').innerText()).includes('Lan Nguyen'));
  });
