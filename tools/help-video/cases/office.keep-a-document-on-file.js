const assert = require('node:assert/strict');
const { guide, scene, words: w, roster, isoDate } = require('../people-story');

// A one-page sample. No user files or paths are read.
const resume = Buffer.from(
  'JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4KZW5kb2JqCjIgMCBvYmoK' +
  'PDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUl0gL0NvdW50IDEgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUg' +
  'L1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCAzMjAgMTI1XSAvUmVzb3VyY2VzIDw8IC9Gb250IDw8' +
  'IC9GMSA0IDAgUiA+PiA+PiAvQ29udGVudHMgNSAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwgL1R5cGUgL0ZvbnQg' +
  'L1N1YnR5cGUgL1R5cGUxIC9CYXNlRm9udCAvSGVsdmV0aWNhID4+CmVuZG9iago1IDAgb2JqCjw8IC9MZW5ndGgg' +
  'NzUgPj4Kc3RyZWFtCkJUIC9GMSAxOCBUZiA0MCA4NSBUZCAoU2FtcGxlIHJlc3VtZSAgICkgVGogMCAtMjUgVGQg' +
  'KFByYWN0aWNlIG9ubHkpIFRqIEVUCmVuZHN0cmVhbQplbmRvYmoKeHJlZgowIDYKMDAwMDAwMDAwMCA2NTUzNSBm' +
  'IAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDAwNTggMDAwMDAgbiAKMDAwMDAwMDExNSAwMDAwMCBuIAowMDAw' +
  'MDAwMjQxIDAwMDAwIG4gCjAwMDAwMDAzMTEgMDAwMDAgbiAKdHJhaWxlcgo8PCAvU2l6ZSA2IC9Sb290IDEgMCBS' +
  'ID4+CnN0YXJ0eHJlZgo0MzUKJSVFT0YK', 'base64');

const meta = guide('keep-a-document-on-file', 'employees', 'Employees > Documents', roster + ':has-text("Mai Le")',
  w('Keep a document on an employee’s file', 'Lưu tài liệu vào hồ sơ nhân viên', 'Simpan dokumen di berkas karyawan'),
  w(['file an employee document', 'upload an employee CV'], ['lưu giấy tờ nhân viên', 'tải CV nhân viên lên'],
    ['simpan dokumen karyawan', 'unggah CV karyawan']));

async function run(kit) {
  const { at, tap, click, enter, show, person, office } = scene(kit);
  const mai = person('Mai Le'), id = Number(await mai.getAttribute('data-desk-id'));
  const data = await office.action('pb.people', 'get_employee_360', () => tap(mai.locator('.nm'),
    w('Open Mai Le in {ui:Employees}. We will file her CV.', 'Trong {ui:Nhân viên}, mở Mai Le để lưu CV của Mai.',
      'Buka Mai Le di {ui:Employees} untuk menyimpan CV miliknya.'),
    w('Check whose file it is', 'Kiểm tra tên nhân viên', 'Periksa pemilik berkas')), ([emp]) => emp === id);
  const category = data.categories.find(c => c.code === 'RESUME');
  assert.ok(category && !category.requires_expiry);
  await show(at('.pev-head-tx h2').filter({ hasText: 'Mai Le' }), w('Match the name to the document before uploading.',
    'Đối chiếu tên với tài liệu trước khi tải lên.', 'Cocokkan nama dengan dokumen sebelum mengunggah.'));
  const tab = '[data-coach="pe-doc-tab"]';
  await at(tab).scrollIntoViewIfNeeded();
  await click(tab, w('Choose @ to see what is already on file.', 'Chọn @ để xem tài liệu đã lưu.',
    'Pilih @ untuk melihat dokumen yang sudah tersimpan.'), undefined, { keyboard: true });
  await at('.pev-tab.on' + tab).waitFor();
  await show('.pev-document-summary', w('Check for a copy first. Empty sections are places to add files.',
    'Kiểm tra để tránh lưu trùng. Có thể thêm tệp vào các mục trống.', 'Periksa agar tidak ada duplikat. Bagian kosong bisa diisi berkas.'),
  w('Choose the right section', 'Chọn đúng mục', 'Pilih bagian yang tepat'));
  const block = at('.pev-catblock:has(input[type=file][id$="-' + category.id + '"])');
  await show(block.locator('.pev-cathead .cn'), w('Find the CV section. Each type of document has its own space.',
    'Tìm mục CV. Mỗi loại tài liệu có một mục riêng.', 'Cari bagian CV. Setiap jenis dokumen punya tempat tersendiri.'));
  const [chooser] = await Promise.all([kit.page.waitForEvent('filechooser'), tap(block.locator('.pev-drop'),
    w('Choose the file from your computer. We are using a PDF.', 'Chọn tệp trên máy tính. Ở đây ta dùng PDF.',
      'Pilih berkas di komputer. Di sini kita memakai PDF.'), undefined, { captionTop: true })]);
  const name = 'Mai Le CV.pdf', date = isoDate(-7);
  await chooser.setFiles({ name, mimeType: 'application/pdf', buffer: resume });
  await show(block.locator('.pev-upload-name strong').filter({ hasText: name }), w('Check the filename. Remove it here if you picked the wrong one.',
    'Kiểm tra tên tệp. Nếu chọn nhầm, hãy bỏ tệp ở đây.', 'Periksa nama berkas. Hapus di sini jika salah pilih.'),
  w('Save and check', 'Lưu và kiểm tra', 'Simpan dan periksa'));
  const dates = block.locator('.pev-upload-dates input');
  await enter(dates.first(), date, w('Enter the date on the CV if you know it.',
    'Nhập ngày ghi trên CV nếu biết.', 'Masukkan tanggal pada CV jika diketahui.'));
  await show(dates.last(), w('This CV has no expiry date. Leave this field empty.',
    'CV này không có ngày hết hạn. Để trống ô này.', 'CV ini tidak memiliki tanggal kedaluwarsa. Kosongkan kolom ini.'));
  await office.action('pb.people', 'vault_upload_batch', () => click(block.locator('.pev-upload-buttons button[type=submit]'),
    w('Choose @ and wait for the file to appear.', 'Chọn @ rồi chờ tệp hiện ra.', 'Pilih @ dan tunggu berkas muncul.')),
  ([emp, cat, docs]) => emp === id && cat === category.id && docs.length === 1 && docs[0].issue_date === date);
  await block.locator('.pev-doc-name').filter({ hasText: 'Mai Le CV' }).waitFor();
  await show(block.locator('[data-coach="pe-doc-verify"]'), w('Saving and checking are separate. Only verify after reviewing the document.',
    'Lưu tệp và xác minh là hai việc riêng. Chỉ xác minh sau khi kiểm tra tài liệu.',
    'Menyimpan dan memeriksa itu terpisah. Verifikasi hanya setelah meninjau dokumen.'));
  await kit.check('One readable CV on Mai’s file, still unverified', async () => {
    const { documents } = await office.call('pb.people', 'get_employee_documents', [id]);
    const matches = documents.filter(d => d.category_code === 'RESUME');
    assert.equal(matches.length, 1);
    const [doc] = matches;
    assert.match(doc.view_url, /^\/web\/content\/ir\.attachment\/\d+\/datas$/);
    const response = await kit.page.request.get(new URL(doc.view_url, kit.page.url()).href);
    return doc.file_name === name && doc.issue_date === date && !doc.expiry_date && !doc.verified
      && doc.mimetype === 'application/pdf' && response.ok() && (await response.body()).equals(resume);
  });
}
module.exports = { meta, run };

