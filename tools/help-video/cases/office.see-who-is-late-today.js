const assert = require('node:assert/strict');
const { timeGuide, scene, words, isoDate } = require('../time-story');

const meta = timeGuide('see-who-is-late-today', 'today', 'Today',
  '.pbtd-prow:has(.n:text-is("Lan Nguyen"))', words('See who is late or missing today',
    'Xem ai đi trễ hoặc chưa vào làm hôm nay', 'Lihat siapa yang terlambat atau belum masuk hari ini'),
  words(['who is late today', 'who has not clocked in'],
    ['ai đi trễ hôm nay', 'ai chưa chấm công'],
    ['siapa yang terlambat hari ini', 'siapa belum absen']));

async function run(kit) {
  const { at, office, show, tap, click } = scene(kit);
  const day = isoDate();
  const board = await office.action('pb.today', 'get_today_data', () => tap('.pbtd-meta .pbtd-icbtn',
    words('Refresh Today to see the latest clock times.', 'Làm mới Hôm nay để xem giờ chấm công mới nhất.',
      'Segarkan Today untuk melihat jam absen terbaru.'),
    words('Check today', 'Kiểm tra hôm nay', 'Periksa hari ini')), ([, date]) => date === day);
  assert.equal(board.day, day);
  assert.ok(board.is_today);
  const lan = board.rows.find(r => r.name === 'Lan Nguyen');
  const minh = board.rows.find(r => r.name === 'Minh Tran');
  assert.deepEqual([lan.is_late, lan.shift_start, lan.check_in, minh.state, !!minh.check_in],
    [true, '08:00', '08:30', 'not_started', false]);
  const late = at('.pbtd-tile--rose'), absent = at('.pbtd-tile--amber');
  const row = name => at('.pbtd-prow').filter({ hasText: name });
  await show('.pbtd-upd', words('Check when the board was updated.', 'Xem giờ cập nhật bảng.', 'Periksa waktu pembaruan papan.'));
  await tap(late, words('Select {ui:Late} to see who missed their start time.',
    'Chọn {ui:Trễ} để xem ai trễ giờ vào ca.', 'Pilih {ui:Late} untuk melihat siapa yang terlambat.'),
  words('Compare arrival times', 'So sánh giờ vào', 'Bandingkan jam masuk'));
  await at('.pbtd-tile--rose[aria-pressed=true]').waitFor();
  // Leave the pointer on Late. Check the actual name, including its last
  // letter, rather than just the box that could contain a shortened name.
  await show(row(lan.name).locator('.pbtd-who .n'), words('Find Lan Nguyen in this list.',
    'Tìm Lan Nguyen trong danh sách.', 'Cari Lan Nguyen di daftar ini.'), undefined, { text: true, park: true });
  const story = row(lan.name).locator('.pbtd-story');
  assert.match(await kit.text(story), /08:30/);
  await show(story, words('Her shift starts at eight. She clocked in at eight thirty.',
    'Ca bắt đầu lúc tám giờ. Lan chấm công lúc tám giờ rưỡi.', 'Sif mulai pukul delapan. Lan masuk pukul setengah sembilan.'));
  assert.equal(lan.minutes_late, 30);
  assert.match(await kit.text(row(lan.name).locator('.pbtd-latepill')), /^30\s/);
  await show(row(lan.name).locator('.pbtd-latepill'), words('The red label shows how many minutes she was late.',
    'Nhãn đỏ cho biết Lan trễ bao nhiêu phút.', 'Label merah menunjukkan berapa menit ia terlambat.'));
  await tap(absent, words('Choose {ui:Not started} to check for missing arrivals.',
    'Chọn {ui:Chưa bắt đầu} để tìm người chưa chấm công vào.', 'Pilih {ui:Not started} untuk mencari yang belum absen masuk.'),
  words('Check missing arrivals', 'Kiểm tra người chưa vào', 'Periksa yang belum masuk'));
  await row(lan.name).waitFor({ state: 'hidden' });
  await show(row(minh.name).locator('.pbtd-story'), words('Minh has no start time recorded. Check his shift before calling him.',
    'Minh chưa chấm công vào. Xem giờ ca trước khi gọi cho Minh.', 'Jam masuk Minh belum tercatat. Periksa sifnya sebelum menelepon.'));
  await click('.pbtd-clear', words('Choose @ to see everyone again.', 'Chọn @ để xem lại mọi người.', 'Pilih @ untuk melihat semua orang lagi.'));
  await row(lan.name).waitFor();
  await row(minh.name).waitFor();
  await at('.pbtd-tile.is-on').waitFor({ state: 'detached' }).catch(() => {});
  await show(row(lan.name).locator('.pbtd-who .n'), words('Lan and Minh are both back on the list.',
    'Lan và Minh đều đã hiện lại trong danh sách.', 'Lan dan Minh kembali terlihat di daftar.'),
  undefined, { text: true, park: true, also: [row(minh.name).locator('.pbtd-who .n')] });
  await kit.check('Both people return after clearing the filter', async () =>
    await row(lan.name).isVisible() && await row(minh.name).isVisible() && !await at('.pbtd-tile.is-on').count());
}
module.exports = { meta, run };
