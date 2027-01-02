const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('set-up-a-pay-scheme',
  'pb_formula_studio.action_pb_formula_studio', '.pbfs-cfgsw .cs-grid .cs-card-code:text-is("HV_SUNRISE_VN")',
  w('Copy a pay scheme as a draft', 'Sao chép chế độ lương thành bản nháp', 'Salin skema gaji sebagai draf'),
  w(['copy a pay scheme', 'set up a pay scheme', 'clone a payroll scheme'],
    ['sao chép chế độ lương', 'thiết lập chế độ lương', 'nhân bản công thức lương'],
    ['salin skema gaji', 'buat skema gaji', 'atur skema penggajian']));

async function run(kit) {
  const { at, office, label, show, press, proof } = scene(kit);
  const model = 'hr.formula.config';
  const read = code => office.call(model, 'search_read', [[['code', '=', code]]],
    { fields: ['code', 'name', 'state', 'currency_id', 'company_id'] });
  const [source] = await read('HV_SUNRISE_VN');
  assert.equal(source.state, 'active');
  const heading = await label('.pbfs-cfgsw .cs-title b');
  await show(at('.pbfs-cfgsw .cs-title').filter({ hasText: source.company_id[1] }), w(
    'Check the company under {ui:' + heading + '}.', 'Kiểm tra tên công ty dưới {ui:' + heading + '}.',
    'Periksa nama perusahaan di bawah {ui:' + heading + '}.'),
  w('Find the original', 'Tìm bản gốc', 'Cari skema asal'));
  const tab = at('.pbfs-cfgsw .cs-sort').first().locator('button.on');
  const current = await label(tab);
  await show(tab, w('Use {ui:' + current + '} to find the original.',
    'Tìm bản gốc trong {ui:' + current + '}.', 'Cari versi asli di {ui:' + current + '}.'));
  const card = code => at('.pbfs-cfgsw .cs-grid .cs-card').filter({ has: at('.cs-card-code:text-is("' + code + '")') });
  async function checkCard(record, row) {
    const result = await office.call('pb.formula.studio', 'get_problems', [record.id]);
    assert.ok(result.ok && result.counts.error === 0);
    await row.waitFor();
    assert.equal(await row.locator('.cs-flag.err').count(), 0);
  }
  const original = card(source.code);
  await checkCard(source, original);
  await show(original.locator('.cs-card-nm'), w('Find the monthly payroll configuration you want to copy.',
    'Tìm cấu hình bảng lương tháng cần sao chép.', 'Cari konfigurasi gaji bulanan yang ingin disalin.'));
  await show(original.locator('.cs-card-code'), w('Check the code. Names can look alike.',
    'Kiểm tra mã vì tên có thể giống nhau.', 'Periksa kodenya. Nama bisa mirip.'));
  const chips = original.locator('.cs-card-chips');
  const cycle = await label(chips.locator('.cs-chip.cyc'));
  assert.equal(await label(chips.locator('.cs-chip.cur')), 'VND');
  assert.equal(await label(chips.locator('.cs-chip').first()), 'VN');
  await show(chips, w('Check for VN, VND and {ui:' + cycle + '}.',
    'Kiểm tra VN, VND và {ui:' + cycle + '}.', 'Periksa VN, VND dan {ui:' + cycle + '}.'),
  w('Make a copy', 'Tạo bản sao', 'Buat salinan'));
  const components = await label(original.locator('.cs-m-lbl').first());
  await show(original.locator('.cs-metric').first(), w('Note the number above {ui:' + components + '}.',
    'Ghi nhớ số phía trên {ui:' + components + '}.', 'Catat angka di atas {ui:' + components + '}.'));
  const copy = await office.action('pb.formula.studio', 'bureau_clone',
    () => press(original.locator('.cs-card-actions').getByRole('button', { name: /^(Clone|Sao chép)$/ })), ([id]) => id === source.id);
  assert.ok(copy.ok && copy.config_id !== source.id);
  const [draft] = await office.call(model, 'read', [[copy.config_id], ['name', 'code', 'state', 'company_id', 'currency_id']]);
  const next = card(draft.code);
  await checkCard(draft, next);
  await show(next.locator('.cs-card-nm'), w('Find the new name in the list.', 'Tìm tên mới trong danh sách.', 'Cari nama baru dalam daftar.'), proof);
  await show(next.locator('.cs-card-code'), w('The copy has its own code.', 'Bản sao có mã riêng.', 'Salinan punya kode sendiri.'));
  await show(next.locator('.cs-metric').first(), w('Compare the number above {ui:' + components + '} with the original.',
    'So sánh số phía trên {ui:' + components + '} với bản gốc.', 'Bandingkan angka di atas {ui:' + components + '} dengan versi asli.'));
  await show(next.locator('.cs-state.draft'), w('This is a draft. Test it before using it for pay.',
    'Đây là bản nháp. Hãy kiểm tra trước khi tính lương.', 'Ini masih draf. Uji dahulu sebelum dipakai.'));
  await kit.check('The copy is a separate draft, the original is unchanged', async () => {
    assert.deepEqual(await read(source.code), [source]);
    assert.deepEqual(draft.company_id, source.company_id);
    assert.deepEqual(draft.currency_id, source.currency_id);
    return draft.state === 'draft' && draft.code !== source.code && await label(next.locator('.cs-card-nm')) === copy.name &&
      await label(next.locator('.cs-m-val').first()) === await label(original.locator('.cs-m-val').first());
  });
}
module.exports = { meta, run };
