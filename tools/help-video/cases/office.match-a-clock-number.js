const assert = require('node:assert/strict');
const { timeGuide, scene, words } = require('../time-story');

const meta = timeGuide('match-a-clock-number', 'time', 'Time > Time clocks',
  '[data-coach="wf-time"]', words('Match a clock number to a person',
    'Ghép số trên máy chấm công với nhân viên', 'Cocokkan nomor mesin absensi dengan karyawan'),
  words(['match a clock number', 'assign a clock number'],
    ['ghép số trên máy', 'gán mã chấm công', 'khớp số máy chấm công'],
    ['cocokkan nomor mesin absensi', 'hubungkan nomor absen']));

async function run(kit) {
  const { at, tab, office, show, tap, click, enter } = scene(kit);
  await tab('Time clocks', 'Máy chấm công', words('Find the number', 'Tìm số trên máy', 'Cari nomor'));
  const row = at('.pbck-unk .pbck-tr:has(.code b:text-is("7316"))');
  await show('.pbck-sec:has(.pbck-unk) h3', words('Find the list of numbers with no matching person.',
    'Tìm danh sách số chưa khớp với ai.', 'Cari daftar nomor yang belum cocok dengan siapa pun.'));
  await show(row.locator('.code'), words('Check the number against the machine list. Mai uses seven three one six.',
    'Đối chiếu danh sách trên máy. Số của Mai là bảy ba một sáu.', 'Cocokkan dengan daftar mesin. Nomor Mai tujuh tiga satu enam.'));
  assert.equal(await kit.text(row.locator('.pbck-link')), '2');
  await show(row.locator('.pbck-link'), words('Two punches are waiting for this number.',
    'Số này có hai lượt chấm đang chờ.', 'Ada dua catatan yang menunggu untuk nomor ini.'));
  await click(row.locator('.act button.pbck-btn'), words('Choose @ beside that number.',
    'Chọn @ cạnh số này.', 'Pilih @ di samping nomor itu.'), words('Find the employee', 'Tìm nhân viên', 'Cari karyawan'));
  await enter('.pbck-ta__in', 'Mai Le', words('Type Mai Le to look her up.', 'Nhập Mai Le để tìm nhân viên.',
    'Ketik Mai Le untuk mencarinya.'));
  const match = at('.pbck-ta__opt').filter({ hasText: 'Mai Le' });
  await show(match.locator('.s'), words('Check her department before selecting her.',
    'Kiểm tra phòng ban trước khi chọn Mai.', 'Periksa departemennya sebelum memilih Mai.'));
  const result = await office.action('pb.clock.lens', 'assign_code', () => tap(match,
    words('Select Mai Le. This links her to the number and its saved punches.',
      'Chọn Mai Le để ghép số và các lượt chấm đã lưu với Mai.',
      'Pilih Mai Le untuk menghubungkan nomor dan catatannya dengan Mai.'),
    words('Confirm the match', 'Kiểm tra kết quả ghép', 'Pastikan kecocokan')), ([code]) => code === '7316');
  assert.ok(result.ok && result.paired === 2);
  await row.waitFor({ state: 'hidden' });
  const matched = at('.pbck-card.pbck-sec.is-zero:not([data-block]) .pbck-zero');
  await matched.waitFor();
  // assign_code also rechecks every terminal. Sunrise was already silent.
  // Read the refreshed alert and keep its heading clear of the hub banner.
  const attention = at('.pbck-attn.is-act');
  const heading = attention.locator('.pbck-attn__h');
  const warning = attention.locator('.pbck-attn__txt').filter({ hasText: 'Sunrise' });
  await warning.waitFor();
  await attention.evaluate(el => el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }));
  const lens = await office.call('pb.clock.lens', 'get_lens', []);
  assert.equal(lens.unknown.total, 0);
  assert.ok(lens.attention.items.some(item => item.kind === 'silent' && item.text.includes('Sunrise')));
  await show(matched, words('Both punches for this number now belong to Mai.',
    'Cả hai lượt chấm của số này đã được ghi cho Mai.', 'Kedua catatan nomor ini sekarang milik Mai.'),
  undefined, { also: [heading], park: true });
  await show(heading, words('The alert is separate. The Sunrise clock has stopped reporting.',
    'Cảnh báo này là việc khác. Máy Sunrise đã ngừng gửi dữ liệu.',
    'Peringatan ini terpisah. Mesin Sunrise berhenti mengirim data.'), undefined, { also: [warning], park: true });
  await kit.check('Mai owns the number and both punches make one attendance record', async () => {
    const people = await office.call('pb.clock.lens', 'search_people', ['Mai Le']);
    const mai = people.find(p => p.name === 'Mai Le' && p.active);
    const taps = await office.call('pb.clock.punch', 'search_read', [[['user_code', '=', '7316']]],
      { fields: ['employee_id', 'attendance_id', 'state'] });
    return mai.clock === '7316' && taps.length === 2 && taps.every(p => p.employee_id[0] === mai.id &&
      p.state === 'paired' && p.attendance_id && p.attendance_id[0] === taps[0].attendance_id[0]);
  });
}
module.exports = { meta, run };
