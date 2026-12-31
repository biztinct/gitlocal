const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('add-leave-days', 'records',
  w("Add days to a leave balance", "Cộng thêm ngày phép", "Tambah hari ke saldo cuti"),
  w(["add leave days", "correct a leave balance", "give someone extra leave days"],
    ["cộng ngày phép", "điều chỉnh số dư phép", "thêm ngày phép cho nhân viên"],
    ["tambah hari cuti", "perbaiki saldo cuti", "koreksi saldo cuti karyawan"]));

async function run(kit) {
  const { at, show, tap, click, fill, annual, records, action, named, lang } = scene(kit);
  const drawer = at('aside.pbto-person.pbto-change');
  const field = selector => drawer.locator(selector);
  await records();
  await click('.recs .panel-h > button:first-of-type',
    w('Choose @ to record a correction.', 'Chọn @ để điều chỉnh.', 'Pilih @ untuk mencatat koreksi.'));
  await fill(field('input[type=search]'), 'Lan');
  const before = await action('get_change_form', () => tap(named(field('[role=option]')), w('Select Lan Nguyen. Check her department first.',
    'Kiểm tra phòng ban rồi chọn Lan Nguyen.', 'Periksa bagian lalu pilih Lan Nguyen.'),
  w('Enter the correction', 'Nhập điều chỉnh', 'Isi koreksi')));
  assert.deepEqual([before.employee.name, before.kind.name], ['Lan Nguyen', annual]);
  await show(field('select'), w('Make sure the change is for annual leave.',
    'Kiểm tra lại loại nghỉ phép năm.', 'Pastikan koreksi untuk cuti tahunan.'));
  // The drawer opens on Take days away. Choose the direction before typing.
  const add = field('.seg.wide > button:first-child');
  await click(add, w('Choose @ to increase the balance.', 'Chọn @ để tăng số dư.', 'Pilih @ untuk menambah saldo.'));
  await field('.seg.wide > button:first-child.on[aria-pressed="true"]').waitFor();
  await fill(field('input[type=number]'), '1', w('Enter one extra day in this example.',
    'Ví dụ này cộng thêm một ngày.', 'Contoh ini menambahkan satu hari.'));
  const reason = lang === 'vi' ? 'Bổ sung một ngày còn thiếu' : 'One day missing from the opening balance';
  await fill(field('input[type=text]'), reason, w('Give a reason that another reviewer can check.',
    'Ghi lý do để người khác có thể kiểm tra.', 'Tulis alasan yang bisa diperiksa kembali.'));
  const preview = field('.pv-line:not(.muted)');
  assert.deepEqual((await preview.innerText()).match(/-?\d+/g)?.map(Number), [before.left, before.left + 1]);
  await show(preview, w('Compare the old and new amounts before saving.',
    'So sánh số dư cũ và mới trước khi lưu.', 'Bandingkan saldo lama dan baru sebelum menyimpan.'),
  w('Check the change', 'Kiểm tra thay đổi', 'Periksa perubahan'));
  const result = await action('change_balance', () => click(field('.df .primary:enabled'),
    w('Choose @ once.', 'Chọn @ một lần.', 'Pilih @ satu kali.'), undefined, { captionTop: true }),
  args => args[0] === before.employee.id && args[1] === before.kind.id && args[2] === 'add' && args[3] === 1 && args[4] === reason);
  assert.ok(result.ok && result.id);
  const cell = named('.recs .bal-scroll:not(.is-busy) tr.click').locator('td.pos');
  assert.match(await cell.innerText(), /\+?1\b/);
  await show(cell, w('Lan’s row now shows the extra day added by HR.',
    'Dòng của Lan đã hiện một ngày nhân sự cộng thêm.', 'Baris Lan menunjukkan tambahan satu hari dari HR.'));
  await kit.check('The saved annual balance increased by exactly one day', async () => {
    const current = await kit.office.call('pb.timeoff', 'get_change_form', [before.employee.id, before.kind.id]);
    return before.employee.name === 'Lan Nguyen' && before.kind.name === annual &&
      current.left === result.left && current.left === before.left + 1 && Number(await cell.innerText()) === 1;
  });
}

module.exports = { meta, run };
