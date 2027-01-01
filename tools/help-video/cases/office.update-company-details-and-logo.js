const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('update-company-details-and-logo',
  'pb_settings.action_pb_company_profile', '.pbco-pick',
  w('Update your company name, address and logo', 'Đổi tên, địa chỉ và logo công ty', 'Perbarui nama, alamat dan logo perusahaan'),
  w(['change the company logo', 'edit company details', 'update the company address'],
    ['đổi logo công ty', 'sửa thông tin công ty', 'cập nhật địa chỉ công ty'],
    ['ubah logo perusahaan', 'edit data perusahaan', 'ganti alamat perusahaan']));

// A made-up sunrise mark, in memory. No file, web request or customer logo.
function sunrise() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 160;
  const pen = canvas.getContext('2d');
  pen.fillStyle = '#17375c';
  pen.fillRect(0, 0, 160, 160);
  pen.fillStyle = '#ffc55e';
  pen.beginPath();
  pen.arc(80, 90, 50, Math.PI, 2 * Math.PI);
  pen.fill();
  pen.fillRect(22, 98, 116, 7);
  pen.fillRect(42, 113, 76, 5);
  return canvas.toDataURL('image/jpeg').split(',')[1];
}

async function run(kit) {
  const { at, office, label, show, fill, press, proof } = scene(kit);
  const company = 'DEMO Sunrise Trading East', street = '12 Sunrise Lane';
  const fields = at('.pbco-grid input.pbco-in');
  assert.equal(await fields.first().inputValue(), 'DEMO Sunrise Trading');
  await show('.pbco-brand', w('Open your own company details.', 'Mở thông tin công ty của bạn.', 'Buka data perusahaan Anda.'),
    w('Name and logo', 'Tên và logo', 'Nama dan logo'));
  await fill(fields.first(), company, w('Enter the name you want on company documents.',
    'Nhập tên sẽ in trên giấy tờ công ty.', 'Masukkan nama yang akan tercetak di dokumen.'));
  const pick = await label('.pbco-pick');
  await show('.pbco-pick', w('Use {ui:' + pick + '} for the new logo.',
    'Nhấn {ui:' + pick + '} để đổi logo.', 'Gunakan {ui:' + pick + '} untuk logo baru.'));
  await at('.pbco-file').setInputFiles({ name: 'Sunrise.jpg', mimeType: 'image/jpeg',
    buffer: Buffer.from(await kit.page.evaluate(sunrise), 'base64') });
  await show('.pbco-logo__box:has(img[src^="data:"])', w('Check that the whole logo fits.',
    'Kiểm tra logo có hiện đầy đủ không.', 'Periksa apakah logo terlihat utuh.'));
  await fill(fields.nth(1), street, w('Enter the street and building number.',
    'Nhập tên đường và số nhà.', 'Masukkan nama jalan dan nomor bangunan.'),
  w('Check the address', 'Kiểm tra địa chỉ', 'Periksa alamat'));
  await fill(fields.nth(3), 'Hà Nội', w('Enter the city.', 'Nhập thành phố.', 'Masukkan kota.'));
  await show('.pbco-head__id', w('Read the new details in the payslip preview.',
    'Đọc thông tin mới trên bản xem trước phiếu lương.', 'Baca data baru di pratinjau slip gaji.'));
  const id = office.context.allowed_company_ids[0];
  const saved = await office.action('pb.company.profile', 'save', () => press('.pbco-top button.primary', proof),
    ([v]) => v.name === company && v.street === street && v.city === 'Hà Nội' && Boolean(v.logo));
  assert.ok(saved.saved && saved.profile.has_logo && saved.profile.company.name === company);
  office.renamedCompanyId = id;
  const profile = await office.call('pb.company.profile', 'profile', []);
  await show('.pbco-head > .pbco-head__logo:has(img[src^="/web/image"])', w('The saved logo is back on the page.',
    'Logo đã lưu hiện lại trên trang.', 'Logo yang tersimpan tampil kembali.'));
  await show('.pbco-head__id', w('Check the saved name and street together.',
    'Kiểm tra lại tên và địa chỉ đã lưu.', 'Periksa kembali nama dan jalan yang tersimpan.'));
  await kit.check('Saved company identity and address match the preview', async () =>
    profile.has_logo && profile.company.name === company && profile.company.street === street && profile.company.city === 'Hà Nội' &&
    await label('.pbco-head__id .nm') === company && (await label('.pbco-head__id .ad')).includes(street) &&
    await at('.pbco-head > .pbco-head__logo img').evaluate(img => img.complete && img.naturalWidth > 0));
}
module.exports = { meta, run };
