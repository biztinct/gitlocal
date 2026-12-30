const assert = require('node:assert/strict');
const { timeGuide, scene, words, nextWeekday } = require('../time-story');

const meta = timeGuide('copy-last-weeks-shifts', 'schedule', 'Schedule',
  '.pbsc-tools .pbsc-counts', words('Copy last week’s shifts',
    'Sao chép ca làm tuần trước', 'Salin sif minggu lalu'),
  words(["copy last week's shifts", 'copy a roster'],
    ['sao chép tuần', 'sao chép lịch ca'],
    ['salin sif', 'salin jadwal kerja']));

async function run(kit, { t }) {
  const { at, office, show, click, tap } = scene(kit);
  const source = nextWeekday(1, -1), dest = nextWeekday(1, 0);
  const grid = 'hr.shift.planning.grid';
  const week = (start, action) => office.action(grid, 'get_schedule_data', action, ([date]) => date === start);
  await show('.pbsc-seg__b[aria-selected=true]', words('Start in {ui:Week}. Copying moves the roster forward one week.',
    'Chọn chế độ {ui:Tuần}. Lịch ca sẽ được chép sang tuần kế tiếp.', 'Mulai di {ui:Week}. Jadwal disalin satu minggu ke depan.'),
  words('Choose the original week', 'Chọn tuần gốc', 'Pilih minggu asal'));
  const arrow = '.pbms-ctx .wfctx-week button.wfctx-nav';
  const data = await week(source, () => tap(arrow + ':has(.wfctx-flip)', words('Go back to last week.',
    'Quay lại tuần trước.', 'Kembali ke minggu lalu.'), undefined, { keyboard: true }));
  assert.equal(data.week_start, source);
  await at('.pbsc-date-scroll > span').filter({ hasText: source }).waitFor();
  const counts = at('.pbsc-counts');
  assert.equal(await kit.text(counts.locator('b').first()), '15');
  await show(counts, words('Check the fifteen shifts in the original week.', 'Kiểm tra mười lăm ca của tuần gốc.',
    'Periksa lima belas sif pada minggu asal.'));
  const copyWeek = at('.pbsc-tools button').filter({ hasText: t('Copy week', 'Sao chép tuần') });
  await click(copyWeek, words('Choose @ to repeat this roster.',
    'Chọn @ để dùng lại lịch này.', 'Pilih @ untuk mengulang jadwal ini.'),
  words('Copy the shifts', 'Sao chép ca', 'Salin sif'), { keyboard: true });
  const dates = at('.pbsc-modal__h .sub');
  assert.deepEqual((await kit.text(dates)).match(/\d{4}-\d\d-\d\d/g), [source, dest]);
  await show(dates, words('Read both dates. The second is the start of this week.',
    'Xem cả hai ngày. Ngày thứ hai là ngày đầu tuần này.', 'Periksa kedua tanggal. Tanggal kedua adalah awal minggu ini.'));
  const button = '.pbsc-modal__actions button.primary';
  const copy = await office.action(grid, 'copy_week_checked', () => click(button,
    words('Choose @. New shifts stay in draft.', 'Chọn @. Các ca mới vẫn là bản nháp.',
      'Pilih @. Sif baru tetap berupa draf.')), ([a, b]) => a === source && b === dest);
  assert.equal(copy.considered, 15);
  assert.ok(copy.created > 0 && copy.skipped.length > 0 && copy.created + copy.skipped.length === 15);
  assert.equal(copy.target_start, dest);
  await show('.pbsc-report__h', words('Compare the number copied with the number skipped.',
    'So sánh số ca đã chép với số ca bị bỏ qua.', 'Bandingkan jumlah sif yang disalin dan dilewati.'),
  words('Check the drafts', 'Kiểm tra ca nháp', 'Periksa draf'));
  await show(at('.pbsc-report__row .why').first(), words('Read each reason. A shift already here can block a copy.',
    'Đọc từng lý do. Ca đã có có thể khiến ca mới bị bỏ qua.', 'Baca setiap alasan. Sif yang sudah ada bisa menghalangi salinan.'));
  await click(button, words('Choose @ to return to the original week.', 'Chọn @ để quay lại tuần gốc.',
    'Pilih @ untuk kembali ke minggu asal.'), undefined, { captionTop: true });
  await week(dest, () => tap(arrow + ':not(:has(.wfctx-flip))', words('Move forward to check the new week.',
    'Sang tuần kế tiếp để kiểm tra lịch mới.', 'Maju satu minggu untuk memeriksa jadwal baru.'), undefined, { keyboard: true }));
  const badge = at('.pbsc-tools button.primary .pbsc-badge');
  await badge.waitFor();
  await show(badge, words('Review these drafts before you publish them.', 'Kiểm tra các ca nháp trước khi công khai.',
    'Periksa draf ini sebelum menerbitkannya.'), undefined, { park: true });
  await kit.check('Every copied shift stays in draft in the destination week', async () => {
    const rows = await office.call('hr.shift.planning', 'search_read',
      [[['date', '>=', dest], ['date', '<', nextWeekday(1)], ['state', '=', 'draft']]],
      { fields: ['date', 'planned_hours', 'employee_id'] });
    return Number(await kit.text(badge)) === copy.created && rows.length === copy.created &&
      rows.every(r => r.planned_hours === 8 && !copy.skipped.some(s => s.employee_id === r.employee_id[0] && s.date === r.date));
  });
}
module.exports = { meta, run };
