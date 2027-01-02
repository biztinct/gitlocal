const assert = require('node:assert/strict');
const { pay, words: w, steps, downloaded, payRunName } = require('../pay-story');

const meta = pay('compare-with-last-month', 'results', 'Results', '.pbp-card-name:has-text("Sunrise ·")',
  w('Compare pay with last month and download results', 'So sánh lương với tháng trước và tải kết quả', 'Bandingkan gaji dengan bulan lalu dan unduh hasil'),
  w(['compare payslips', 'compare payroll', 'compare pay runs', 'compare with last month', 'export payroll results'],
    ['so sánh phiếu lương', 'so sánh lương', 'so với kỳ trước', 'xuất kết quả lương'], ['bandingkan gaji', 'bandingkan penggajian', 'unduh hasil penggajian']));

async function run(kit) {
  const { page, office } = kit;
  const { say, click } = steps(kit);
  const model = 'pb.payrun.results';
  const card = page.locator('.pbp-card').filter({ hasText: payRunName(kit.lang) });
  await say(card.locator('.pbp-card-name'), w('In {ui:Results}, find this month’s run.',
    'Trong {ui:Kết quả}, tìm đợt lương tháng này.', 'Di {ui:Results}, cari penggajian bulan ini.'),
  w('Choose the run', 'Chọn đợt lương', 'Pilih penggajian'));
  await say(card.locator('.pbp-card-period'), w('Check the dates before comparing the figures.',
    'Kiểm tra ngày trước khi so sánh số liệu.', 'Periksa tanggal sebelum membandingkan angka.'));
  // The card only reveals its action while hovered.
  await kit.moveOfficePointer(card.locator('.pbp-card-name'));
  await office.settle(card.locator('.pbp-open'), { afterMove: true });
  const grid = await office.action(model, 'get_grid', () => click(card.locator('.pbp-open'),
    w('Choose @.', 'Chọn @.', 'Pilih @.')));
  assert.equal(grid.run.name, payRunName(kit.lang));
  assert.equal(grid.row_count, 3);
  assert.equal(grid.columns[0].code, 'BASIC');
  const minh = page.locator('.pbr-row').filter({ hasText: 'Minh Tran' });
  await say(minh.locator('.pbr-emp-name'), w('Find Minh’s row. Each column shows one part of his pay.',
    'Tìm dòng của Minh. Mỗi cột là một khoản lương.', 'Cari baris Minh. Tiap kolom menunjukkan satu bagian gajinya.'),
  w('Compare amounts', 'So sánh số tiền', 'Bandingkan jumlah'));
  const basic = minh.locator('.pbr-cell').first();
  await say(basic, w('His basic salary this month is eighteen million dong.',
    'Lương cơ bản tháng này là mười tám triệu đồng.', 'Gaji pokok bulan ini delapan belas juta dong.'));
  const compared = await office.action(model, 'get_grid', () => click(page.locator('[data-coach="rs-compare"]'),
    w('Choose @. It uses each person’s last slip on the same scheme.',
      'Chọn @ để so với phiếu gần nhất cùng cách tính lương.',
      'Pilih @ untuk membandingkan slip terakhir dengan skema yang sama.')),
  args => args[0] === grid.run.id && args[1].with_variance);
  const row = compared.rows.find(r => r.employee_name === 'Minh Tran');
  assert.deepEqual([row.values.BASIC, row.deltas.BASIC], [18000000, 500000]);
  assert.deepEqual([row.deltas.GROSS, row.deltas.NET], [500000, 500000]);
  for (const code of ['SIEMP', 'HIEMP', 'UIEMP', 'PIT']) assert.equal(row.deltas[code], 0, code);
  await say(basic.locator('.pbr-delta.up'), w('Minh’s basic pay rose by five hundred thousand dong. Deductions stayed the same.',
    'Lương cơ bản của Minh tăng năm trăm nghìn đồng. Các khoản trừ không đổi.',
    'Gaji pokok Minh naik lima ratus ribu dong. Potongannya tetap.'));
  await say(page.locator('.pbr-count'), w('Check who is included. All three people are included here.',
    'Kiểm tra số người. Ở đây có đủ ba người.', 'Periksa siapa yang disertakan. Ketiga orang ada di sini.'),
  w('Download results', 'Tải kết quả', 'Unduh hasil'));
  await downloaded(page, () => office.action(model, 'export_grid', () => click(page.locator('[data-coach="rs-head"] .primary'),
    w('Choose @. The file has this run’s figures. Changes appear only on screen.',
      'Chọn @. Tệp có số liệu kỳ này. Chênh lệch chỉ hiện trên màn hình.',
      'Pilih @. Berkas berisi angka periode ini. Selisih hanya ada di layar.'), undefined, { keyboard: true }),
  args => args[0] === grid.run.id && args[1].with_variance), (name, bytes, reply) => {
    assert.ok(reply.ok && name.endsWith('.xlsx') && bytes.subarray(0, 2).toString() === 'PK');
    assert.ok(bytes.equals(Buffer.from(reply.file_b64, 'base64')), 'Downloaded results differ from the export');
  });
  await kit.check('The three-person grid and the comparison remain visible after export', async () =>
    await page.locator('.pbr-row').count() === 3 && await basic.locator('.pbr-delta.up').isVisible() &&
    compared.totals.NET === 50155500);
}

module.exports = { meta, run };
