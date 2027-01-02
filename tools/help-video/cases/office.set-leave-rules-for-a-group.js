const { assert, guide, scene, w } = require('../leave-story');

const meta = guide('set-leave-rules-for-a-group', 'policies',
  w("Set leave rules for full-time staff", "Đặt quy định nghỉ phép cho nhân viên toàn thời gian", "Atur cuti untuk karyawan penuh waktu"),
  w(["set leave rules for a group", "create a leave policy", "set up leave policies"],
    ["đặt quy định nghỉ phép", "tạo chính sách nghỉ phép", "thiết lập chính sách nghỉ"],
    ["atur aturan cuti tim", "buat kebijakan cuti", "atur cuti untuk kelompok staf"]));

async function run(kit) {
  const { at, show, click, tap, fill, lang, office } = scene(kit);
  const model = 'pb.leave.policy.studio';
  const blank = await office.action(model, 'blank', () => click(meta.ready,
    w('In Leave policies, choose @.', 'Trong chính sách nghỉ phép, chọn @.', 'Di kebijakan cuti, pilih @.'),
    w('Define the group', 'Chọn nhóm', 'Tentukan kelompok')));
  const name = lang === 'vi' ? 'Nhân viên toàn thời gian' : 'Full-time staff';
  await fill('input[name=name]', name, w('Name the policy after the group it covers.',
    'Đặt tên chính sách theo nhóm áp dụng.', 'Beri nama sesuai kelompok yang dicakup.'));
  const vn = blank.countries.find(c => c.code === 'VN');
  const country = at('select[name=country_id]');
  await country.selectOption(String(vn.id));
  await show(country, w('Choose the country of work.', 'Chọn quốc gia làm việc.', 'Pilih negara tempat bekerja.'));
  await fill('input[name=effective_from]', require('./common').isoDate(14), w('Enter the date the rules should start.',
    'Nhập ngày bắt đầu áp dụng.', 'Isi tanggal mulai berlakunya aturan.'));
  const only = at('input[name=full_time_only]');
  await only.check();
  assert.ok(await only.isChecked());
  await show(only.locator('..'), w('Limit this example to full-time staff.',
    'Ví dụ này chỉ áp dụng cho nhân viên toàn thời gian.', 'Contoh ini hanya untuk staf penuh waktu.'));
  await fill('[name=source_reference]', lang === 'vi' ? 'Sổ tay nhân viên, mục 4' : 'Staff handbook, section 4',
    w('Name the written policy so others can check the rules.',
      'Ghi tên văn bản để người khác đối chiếu.', 'Cantumkan dokumen agar aturan bisa diperiksa.'),
    w('Save a draft', 'Lưu bản nháp', 'Simpan draf'));
  const next = '.pbgs-stage > .pbgs-nav .pbgs-btn--pri:enabled';
  const draft = await office.action(model, 'save', () => click(next, w('Choose @ to save the group.',
    'Chọn @ để lưu nhóm.', 'Pilih @ untuk menyimpan kelompok.'), undefined, { captionTop: true }));
  assert.ok(draft.edition.id && draft.edition.full_time_only && draft.edition.country_id === vn.id);
  await fill('.pbgs-big input', '14', w('Enter the yearly allowance. Here it is fourteen days.',
    'Nhập số ngày phép năm. Ví dụ này là mười bốn ngày.', 'Isi jatah tahunan. Contoh ini empat belas hari.'),
  w('Check the allowance', 'Kiểm tra số ngày', 'Periksa jatah'));
  const saved = await office.action(model, 'save', () => click(next, w('Choose @ to keep these days in the draft.',
    'Chọn @ để lưu số ngày vào bản nháp.', 'Pilih @ untuk menyimpan jumlah hari di draf.'),
    undefined, { captionTop: true }));
  assert.equal(saved.edition.annual_days, 14);
  assert.equal(saved.status, 'draft');
  await at('[name=carry_cap]').waitFor();
  await tap(at('.pbgs-steps .pbgs-step').nth(1), w('Go back to the yearly amount to check it.',
    'Quay lại số ngày phép năm để kiểm tra.', 'Kembali ke jatah tahunan untuk memeriksanya.'));
  assert.equal(Number(await at('.pbgs-big input').inputValue()), 14);
  await show('.pbgs-big input', w('Fourteen days are saved. Review the other rules before publishing.',
    'Đã lưu mười bốn ngày. Kiểm tra quy định khác trước khi áp dụng.', 'Empat belas hari tersimpan. Periksa aturan lain sebelum menerbitkan.'));
  await kit.check('Fourteen days were saved for full-time staff without publishing', async () => {
    const { edition, status } = await office.call(model, 'load', [draft.edition.id]);
    return status === 'draft' && edition.name === name && edition.full_time_only && edition.country_id === vn.id &&
      edition.annual_days === 14 && Number(await at('.pbgs-big input').inputValue()) === 14;
  });
}

module.exports = { meta, run };
