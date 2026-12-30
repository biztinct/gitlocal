const assert = require('node:assert/strict');
const { pay, steps, words: w } = require('../pay-story');
const { isoDate } = require('./common');

const meta = pay('load-pay-data', 'import', 'Inputs', '.pbm-cta button.go',
  w('Load this month’s pay data', 'Nạp dữ liệu lương tháng này', 'Muat data gaji bulan ini'),
  w(['load pay data', 'import payroll data', 'upload a payroll file'], ['nhập dữ liệu lương', 'tải lên tệp lương'],
    ['impor data gaji', 'unggah berkas gaji', 'muat data penggajian']));

async function run(kit, { t }) {
  const { page, office } = kit;
  const { click, say } = steps(kit);
  const model = 'pb.import.wizard';
  const scheme = t('Sunrise monthly pay and bonuses', 'Lương tháng và thưởng Sunrise');
  const defaults = await office.action(model, 'get_defaults', () => click(page.locator(meta.ready),
    w('In {ui:Inputs}, choose @.', 'Trong {ui:Đầu vào}, chọn @.', 'Di {ui:Inputs}, pilih @.'),
    w('Choose a file', 'Chọn tệp', 'Pilih berkas'), { keyboard: true }));
  assert.equal(defaults.company, 'DEMO Sunrise Trading');
  assert.equal(defaults.sources[0].id, 'excel');
  const source = page.locator('[data-coach="iw-source"]');
  await click(source.locator('.iw-segbtn').first(), w('Choose @ for a spreadsheet.', 'Chọn @ để dùng bảng tính.', 'Pilih @ untuk lembar kerja.'));
  await kit.step(w('Select the monthly pay scheme used for this file.',
    'Chọn cách tính lương tháng dùng cho tệp này.', 'Pilih skema gaji bulanan untuk berkas ini.'));
  await kit.choose(source.locator('select'), scheme);
  const month = isoDate().slice(0, 7);
  const current = defaults.periods.find(p => p.id === 'current');
  const end = new Date(month + '-01T00:00:00Z');
  end.setUTCMonth(end.getUTCMonth() + 1, 0);
  const expected = [month + '-01', end.toISOString().slice(0, 10)];
  assert.deepEqual([current.date_from, current.date_to], expected);
  await click(page.locator('.iw-periods').getByRole('button', { name: current.label, exact: true }), w('Choose @ and check the dates.',
    'Chọn @ rồi kiểm tra ngày.', 'Pilih @ lalu periksa tanggal.'));
  // Releasing the button starts a render. The workday count is already
  // populated on opening, so only the two live date values confirm the change.
  await page.waitForFunction(values => {
    const dates = document.querySelectorAll('.iw-root .iw-row2 input[type=date]');
    return dates.length === 2 && values.every((value, i) => dates[i].value === value);
  }, expected, { timeout: 10000 });
  await say(page.locator('input.iw-in[type=number]'), w('Check how many working days count as a full month.',
    'Kiểm tra số ngày công chuẩn trong tháng.', 'Periksa jumlah hari kerja untuk satu bulan penuh.'));
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), say(page.locator('.iw-drop'),
    w('Choose your file. Use one row per person and include their staff code.',
      'Chọn tệp. Mỗi người một dòng, có mã nhân viên.',
      'Pilih berkas. Gunakan satu baris per orang beserta kode karyawan.'),
    w('Match employees', 'Đối chiếu nhân viên', 'Cocokkan karyawan'), true)]);
  const names = ['Lan Nguyen', 'Mai Le', 'Minh Tran'];
  const csv = ['Employee Code,Employee Name,BASIC', ...names.map((name, i) => 'SUN0' + (i + 1) + ',' + name + ',18000000')];
  await chooser.setFiles({ name: 'Sunrise-' + month + '.csv', mimeType: 'text/csv', buffer: Buffer.from(csv.join('\r\n')) });
  await page.locator('.iw-drop .fn').waitFor();
  const next = page.locator('.iw-foot .primary');
  // The file name can wrap and the footer starts below the first screen.
  await office.settle(next);
  await next.evaluate(el => el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }));
  const loaded = await office.action(model, 'create_and_load', () => click(next, w('Choose @ to find the employees.',
    'Chọn @ để tìm nhân viên.', 'Pilih @ untuk menemukan karyawan.')),
  args => Number(args[0].formula_config_id) === defaults.configs.find(c => c.name === scheme).id &&
    args[0].date_from === expected[0] && args[0].date_to === expected[1]);
  assert.deepEqual([loaded.error, loaded.total_lines, loaded.matched, loaded.new, loaded.errors], [null, 3, 3, 0, 0]);
  assert.deepEqual(loaded.lines.map(l => l.name), names);
  await say(page.locator('[data-coach="iw-review"] .pbim-gl').nth(1),
    w('All three people match. Check the names against your file.',
      'Đã khớp cả ba người. Đối chiếu tên với tệp.', 'Ketiganya cocok. Periksa nama dengan berkas Anda.'));
  const same = args => args[0] === loaded.batch_id;
  const valid = await office.action(model, 'do_validate', () => click(next, w('Choose @ to check each row.',
    'Chọn @ để kiểm tra từng dòng.', 'Pilih @ untuk memeriksa setiap baris.'),
  w('Check and send', 'Kiểm tra và gửi', 'Periksa dan kirim')), same);
  assert.ok(!valid.error && !valid.errors && valid.lines.every(l => l.state === 'validated'));
  await say(page.locator('.iw-clear'), w('Only continue when the checks pass. Fix any errors first.',
    'Chỉ tiếp tục khi đã kiểm tra xong và không còn lỗi.', 'Lanjutkan hanya setelah semua kesalahan diperbaiki.'));
  const sent = await office.action(model, 'do_process', () => click(next,
    w('Choose @ once.', 'Chọn @ một lần.', 'Pilih @ sekali.')), same);
  assert.ok(sent.pending && !sent.error && !sent.block_reason && sent.request_id);
  await say(page.locator('.iw-done .iw-muted').filter({ hasText: 'Bao Do' }),
    w('Bao will check this file. No new payslips have been made yet.',
      'Bao sẽ kiểm tra tệp. Chưa có phiếu lương mới.', 'Bao akan memeriksa berkas. Belum ada slip baru.'));
  await kit.check('The same three rows await Bao with no duplicate pay', async () => {
    const saved = await office.call(model, 'get_summary', [loaded.batch_id]);
    return saved.request_id === sent.request_id && saved.pending && !saved.block_reason &&
      saved.with_whom.includes('Bao Do') && saved.total_lines === 3 && !saved.created_employees && !saved.created_payslips;
  });
}

module.exports = { meta, run };
