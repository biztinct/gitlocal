const assert = require('node:assert/strict');
const { pay, words: w, steps, openSlip, slipReady, slipModel } = require('../pay-story');

const meta = pay('check-a-payslip', 'payslips', 'Payslips', slipReady,
  w('Check one person’s payslip', 'Kiểm tra phiếu lương của một nhân viên', 'Periksa slip gaji seorang karyawan'),
  w(['check a payslip', 'review an employee payslip', 'check one person’s payslip'],
    ['kiểm tra phiếu lương nhân viên', 'xem phiếu lương của nhân viên'],
    ['periksa slip gaji karyawan', 'cek slip gaji pegawai']));

async function run(kit) {
  const { page, office } = kit;
  const { say, show } = steps(kit);
  const { result } = await openSlip(kit, 'Lan Nguyen');
  const line = code => page.locator('.psr-bk-row').filter({ has: page.locator('.psr-bk-code:text-is("' + code + '")') });
  const amount = code => line(code).locator('.psr-bk-amt');
  await show(page.locator('.psr-detail-sub'), w('Check that the dates cover the right period.',
    'Kiểm tra ngày đầu và cuối kỳ lương.', 'Periksa tanggal awal dan akhir periode.'), undefined, { park: true });
  await say(line('BASIC'), w('Start with basic salary. Compare it with Lan’s contract.',
    'Đối chiếu lương cơ bản với hợp đồng của Lan.', 'Cocokkan gaji pokok dengan kontrak Lan.'),
  w('Check earnings', 'Kiểm tra thu nhập', 'Periksa penghasilan'));
  await show(line('LUNCH'), w('Add the lunch and phone allowances to basic salary.',
    'Cộng phụ cấp ăn trưa và điện thoại vào lương cơ bản.', 'Tambahkan tunjangan makan dan telepon ke gaji pokok.'),
  undefined, { also: [line('PHONE')] });
  await say(line('GROSS'), w('This is the total before deductions. Count it only once.',
    'Đây là tổng thu nhập trước khấu trừ. Chỉ tính một lần.', 'Ini total sebelum potongan. Hitung hanya sekali.'));
  await say(line('SIEMP'), w('Check the three insurance amounts below the total.',
    'Kiểm tra ba khoản bảo hiểm dưới tổng thu nhập.', 'Periksa tiga potongan asuransi di bawah total.'),
  w('Check take-home pay', 'Kiểm tra lương thực nhận', 'Periksa gaji bersih'));
  await say(line('PIT'), w('Check personal income tax too. A minus sign means a deduction.',
    'Kiểm tra cả thuế thu nhập cá nhân. Dấu trừ là khoản khấu trừ.', 'Periksa juga pajak penghasilan. Tanda minus berarti potongan.'));
  await say(line('NET'), w('Subtract insurance and tax. The result must match Lan’s net pay.',
    'Trừ bảo hiểm và thuế. Kết quả phải khớp với lương thực nhận của Lan.',
    'Kurangi asuransi dan pajak. Hasilnya harus sama dengan gaji bersih Lan.'));
  await kit.check('The nine displayed lines balance and belong to Lan', async () => {
    const saved = await office.call(slipModel, 'get_slip_detail', [result.id]);
    assert.deepEqual(saved.lines, result.lines);
    assert.equal(saved.lines.length, 9);
    for (const { code, total } of saved.lines) {
      assert.equal((await kit.text(amount(code))).replace(/\D/g, ''), String(Math.abs(total)));
    }
    const v = Object.fromEntries(saved.lines.map(l => [l.code, l.total]));
    return v.BASIC + v.LUNCH + v.PHONE === v.GROSS && v.GROSS === 19030000 &&
      v.GROSS + v.SIEMP + v.HIEMP + v.UIEMP + v.PIT === v.NET && v.NET === saved.net;
  });
}

module.exports = { meta, run };
