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
  await show(at('.pbfs-cfgsw .cs-title').filter({ hasText: source.company_id[1] }), w('Check the company above the list of pay schemes.',
    'Kiểm tra công ty phía trên danh sách chế độ lương.', 'Periksa perusahaan di atas daftar skema gaji.'),
  w('Find the original', 'Tìm bản gốc', 'Cari skema asal'));
  const card = code => at('.pbfs-cfgsw .cs-grid .cs-card').filter({ has: at('.cs-card-code:text-is("' + code + '")') });
  const original = card(source.code);
  await show(original.locator('.cs-card-nm'), w('Find the monthly scheme you want to copy.',
    'Tìm chế độ lương tháng bạn muốn sao chép.', 'Cari skema bulanan yang ingin disalin.'));
  await show(original.locator('.cs-card-code'), w('Check the code. Names can look alike.',
    'Kiểm tra mã vì tên có thể giống nhau.', 'Periksa kodenya. Nama bisa mirip.'));
  await show(original.locator('.cs-card-chips'), w('Check the currency and pay cycle before copying.',
    'Kiểm tra tiền tệ và kỳ lương trước khi sao chép.', 'Periksa mata uang dan siklus gaji dahulu.'),
  w('Make a copy', 'Tạo bản sao', 'Buat salinan'));
  await show(original.locator('.cs-metrics'), w('Note the number of pay items on the original.',
    'Ghi nhớ số khoản lương ở bản gốc.', 'Catat jumlah komponen gaji pada skema asal.'));
  const copy = await office.action('pb.formula.studio', 'bureau_clone',
    () => press(original.locator('.cs-card-actions').getByRole('button', { name: /^(Clone|bản sao)$/i })), ([id]) => id === source.id);
  assert.ok(copy.ok && copy.config_id !== source.id);
  const [draft] = await office.call(model, 'read', [[copy.config_id], ['name', 'code', 'state', 'company_id', 'currency_id']]);
  const next = card(draft.code);
  await show(next.locator('.cs-card-nm'), w('Find the new name in the list.', 'Tìm tên mới trong danh sách.', 'Cari nama baru dalam daftar.'), proof);
  await show(next.locator('.cs-card-code'), w('The copy has its own code.', 'Bản sao có mã riêng.', 'Salinan punya kode sendiri.'));
  await show(next.locator('.cs-metrics'), w('Compare the number of pay items with the original.',
    'So sánh số khoản lương với bản gốc.', 'Bandingkan jumlah komponen dengan skema asal.'));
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
