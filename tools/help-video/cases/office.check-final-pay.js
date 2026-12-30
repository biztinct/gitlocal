const assert = require('node:assert/strict');
const { pay, words: w, steps, openLine } = require('../pay-story');

const meta = pay('check-final-pay', 'settle', 'Settle', '.pbl-card .nm:has-text("An Bui")',
  w('Check a leaver’s final pay', 'Kiểm tra lương khi nghỉ việc', 'Periksa gaji terakhir karyawan yang keluar'),
  w(['check final pay', 'review a final settlement', 'check a leaver’s pay'],
    ['kiểm tra quyết toán', 'kiểm tra lương khi nghỉ việc'], ['cek gaji terakhir', 'periksa gaji terakhir', 'periksa pembayaran akhir']));

async function run(kit) {
  const { page, office } = kit;
  const { say, show } = steps(kit);
  const card = page.locator('.pbl-card').filter({ hasText: 'An Bui' });
  await say(card.locator('.nm'), w('In {ui:Settle}, find the person who is leaving.',
    'Trong {ui:Quyết toán}, tìm người nghỉ việc.', 'Di {ui:Settle}, cari karyawan yang keluar.'),
  w('Find the right person', 'Tìm đúng người', 'Cari orang yang tepat'));
  await say(card.locator('.jb'), w('Check the department so you have the right person.',
    'Kiểm tra phòng ban để chọn đúng người.', 'Periksa departemen agar orangnya benar.'));
  const { field, detail } = await openLine(kit, 'pb.fullfinal', 'An Bui',
    w('Select An’s name to see what makes up the last payment.',
      'Chọn tên An để xem chi tiết khoản trả cuối cùng.', 'Pilih nama An untuk melihat rincian pembayaran terakhir.'));
  const explain = (target, text, chapter) => show(target, text, chapter, { park: true });
  await explain(await field(1, 0), w('Check the settlement date.', 'Kiểm tra ngày quyết toán.', 'Periksa tanggal penyelesaian.'));
  await explain(await field(1, 2), w('Match the pay period to the days An worked.',
    'Đối chiếu kỳ lương với những ngày An làm việc.', 'Cocokkan periode gaji dengan hari kerja An.'),
  w('Check the breakdown', 'Kiểm tra chi tiết', 'Periksa rincian'));
  await explain(await field(3, 0, 9000000), w('Start with basic salary for that period.',
    'Bắt đầu với lương cơ bản của kỳ này.', 'Mulai dengan gaji pokok periode itu.'));
  await explain(await field(3, 1, 300000), w('Include any allowances. An has a phone allowance.',
    'Cộng các khoản phụ cấp. An có phụ cấp điện thoại.', 'Tambahkan tunjangan. An mendapat tunjangan telepon.'));
  await explain(await field(3, 4, 0), w('Check unused leave. An has no leave payment here.',
    'Kiểm tra phép chưa nghỉ. An không có khoản này.', 'Periksa sisa cuti. An tidak menerima pembayaran cuti di sini.'));
  await explain(await field(3, 6, 100000), w('Check tax and any other deductions before agreeing to the amount.',
    'Kiểm tra thuế và các khoản khấu trừ khác trước khi đồng ý.', 'Periksa pajak dan potongan lain sebelum menyetujui jumlahnya.'));
  await explain(await field(2, 0, 9300000), w('Return to the totals. Earnings include the allowance.',
    'Quay lại phần tổng. Thu nhập đã gồm phụ cấp.', 'Kembali ke total. Penghasilan sudah termasuk tunjangan.'),
  w('Check the final amount', 'Kiểm tra số tiền cuối cùng', 'Periksa jumlah akhir'));
  await explain(await field(2, 2, 9200000), w('Subtract deductions. An should get nine million two hundred thousand dong.',
    'Sau khấu trừ, An nhận chín triệu hai trăm nghìn đồng.', 'Setelah potongan, An menerima sembilan juta dua ratus ribu dong.'));
  await kit.check('The settlement balances and has not been changed', async () => {
    const saved = await office.call('pb.fullfinal', 'get_detail', [detail.id]);
    assert.deepEqual(saved.sections, detail.sections);
    const [gross, deductions, net] = saved.sections[2].fields;
    return gross.value - deductions.value === net.value && net.value === 9200000;
  });
}

module.exports = { meta, run };
