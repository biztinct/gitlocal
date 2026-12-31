const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('check-a-leave-balance', 'balances',
  w("Check an employee’s leave balance", "Xem số ngày phép còn lại của nhân viên", "Periksa sisa cuti karyawan"),
  w(["check an employee's leave balance", "how much leave someone has left", "staff leave balances"],
    ["xem số dư phép của nhân viên", "nhân viên còn bao nhiêu ngày phép", "kiểm tra phép còn lại của nhân viên"],
    ["cek saldo cuti karyawan", "lihat sisa cuti staf", "berapa sisa cuti pegawai"]));

async function run(kit) {
  const { at, show, tap, tab, fill, named, annual, choose, action } = scene(kit);
  await tab('balances', w('Find a person', 'Tìm nhân viên', 'Cari karyawan'));
  await fill('.pbto-scope input[type=search]', 'Lan', w('Search for Lan to narrow the list.',
    'Tìm Lan để thu gọn danh sách.', 'Cari Lan untuk mempersempit daftar.'));
  const row = named('.pbto-bal tr.click');
  const panel = await action('get_person_panel', () => tap(row.locator('th.emp'),
    w('Open Lan Nguyen’s row to see the details.', 'Mở dòng của Lan Nguyen để xem chi tiết.',
      'Buka baris Lan Nguyen untuk melihat rinciannya.'), undefined, { keyboard: false }));
  assert.equal(panel.employee.name, 'Lan Nguyen');
  const card = named('.pbto-person .lcard', annual);
  await show(card, w('Find annual leave. Each card shows one kind of leave.',
    'Tìm nghỉ phép năm. Mỗi thẻ là một loại nghỉ.', 'Cari cuti tahunan. Tiap kartu untuk satu jenis cuti.'),
  w('Read the balance', 'Đọc số dư', 'Baca saldo'));
  await show(card.locator('.tx small').first(), w('Compare the days left with the total given.',
    'So sánh số ngày còn lại với tổng số ngày được cấp.', 'Bandingkan sisa cuti dengan jumlah yang diberikan.'));
  await show(card.locator('.tx small').nth(1), w('Check what Lan has taken and what she has booked.',
    'Xem số ngày Lan đã nghỉ và đã đặt trước.', 'Periksa cuti yang sudah diambil dan dipesan.'));
  await choose('.pbto-person .g2 select', annual);
  await show('.pbto-person .g2 input[type=date]', w('Check the date used for the estimate.',
    'Kiểm tra ngày dùng để ước tính.', 'Periksa tanggal yang dipakai untuk perkiraan.'),
  w('Trace the changes', 'Xem từng thay đổi', 'Telusuri perubahan'));
  const ledger = at('.pbto-person .rec tbody tr:has(td.neg)').last();
  await show(ledger.locator('td').nth(1), w('The record below explains each change in date order.',
    'Sổ bên dưới giải thích từng thay đổi theo ngày.', 'Catatan di bawah menjelaskan perubahan sesuai tanggal.'));
  await show(ledger.locator('td.neg'), w('A minus sign marks days taken from the balance.',
    'Dấu trừ chỉ số ngày bị trừ khỏi số dư.', 'Tanda minus berarti saldo berkurang.'));
  const left = ledger.locator('td').nth(3);
  assert.match(await left.innerText(), /[0-9]/);
  await show(left, w('Read across to see the balance after that entry.',
    'Đọc ngang để xem số dư sau lần thay đổi đó.', 'Lihat saldo setelah perubahan itu di baris yang sama.'));
  await kit.check('The running balance matches the last deduction in the annual record', async () => {
    const kind = panel.cards.find(c => c.name === annual);
    const saved = await kit.office.call('pb.timeoff', 'get_person_panel', [panel.employee.id, kind.id]);
    const deduction = saved.record.rows.filter(r => r.effect && r.days < 0).at(-1);
    return saved.type_id === kind.id && deduction.run !== null && Number(await left.innerText()) === deduction.run;
  });
}

module.exports = { meta, run };
