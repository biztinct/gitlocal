const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('change-a-letters-wording',
  'pb_doc_studio.action_pb_doc_studio', 'article.pbds-card >> nth=0',
  w('Change the wording of a letter', 'Sửa lời văn trong thư', 'Ubah isi surat'),
  w(['edit a letter template', 'change a letter’s wording', 'edit a document template'],
    ['sửa mẫu thư', 'đổi nội dung thư', 'sửa mẫu tài liệu'],
    ['edit templat surat', 'ubah teks surat', 'ubah templat dokumen']));

async function run(kit) {
  const { at, office, lang, show, tap, fill, proof } = scene(kit);
  const title = 'Sunrise ' + (lang === 'vi' ? '· Thư chào mừng' : '· Welcome letter');
  const heading = w('Your first morning', 'Buổi sáng đầu tiên', 'Pagi pertama Anda')[lang];
  const sentence = w('Please meet us at reception at nine.', 'Mời bạn đến quầy lễ tân lúc chín giờ.', 'Temui kami di resepsionis pukul sembilan.')[lang];
  const card = at('article.pbds-card[aria-label="' + title + '"]');
  await show(card.locator('.pbds-card-t'), w('Find the practice welcome letter in Documents.',
    'Tìm thư chào mừng mẫu trong tài liệu.', 'Cari contoh surat sambutan di dokumen.'),
  w('Find the letter', 'Tìm thư', 'Cari surat'));
  const doc = await office.action('pb.doc.studio', 'open', () => tap(card.locator('.pbds-card-t h3'),
    w('Open the letter to change its wording.', 'Mở thư để sửa nội dung.', 'Buka surat untuk mengedit isinya.'), undefined, { keyboard: false }));
  assert.equal(doc.name, title);
  await show('.pbds-name-in', w('This is the name in the list. Leave it as it is.',
    'Đây là tên trong danh sách. Hãy giữ nguyên.', 'Ini nama dalam daftar. Biarkan seperti semula.'));
  await show('.pbds-lang-tab.is-on', w('Check which language you are editing.',
    'Kiểm tra ngôn ngữ đang sửa.', 'Periksa bahasa yang sedang diedit.'),
  w('Edit the wording', 'Sửa nội dung', 'Edit isi'));
  await fill('.pbds-subject-in', heading, w('Change the heading that appears on the page.',
    'Sửa tiêu đề in trên trang.', 'Ubah judul yang tercetak di halaman.'));
  const body = at('.pbds-ed-body');
  await show(body.locator('p').first(), w('Keep the name field. Each letter will use the person’s own name.',
    'Giữ ô tên. Mỗi thư sẽ dùng tên của người nhận.', 'Biarkan kolom nama agar setiap surat memakai nama penerimanya.'));
  const paragraph = body.locator('p').nth(1);
  assert.equal((await paragraph.innerText()).trim(), '');
  await paragraph.scrollIntoViewIfNeeded();
  await paragraph.click();
  await kit.page.keyboard.insertText(sentence);
  await show(body.locator('p').filter({ hasText: sentence }), w('Add the meeting time and place on the blank line.',
    'Ghi giờ và nơi gặp vào dòng trống.', 'Isi waktu dan tempat pertemuan pada baris kosong.'));
  const save = at('.pbds-dz-top button.primary');
  const word = (await save.locator('span').last().innerText()).trim();
  await office.action('pb.doc.studio', 'save', () => tap(save, w('Choose {ui:' + word + '} for future letters.',
    'Chọn {ui:' + word + '} để dùng cho thư sau này.', 'Pilih {ui:' + word + '} untuk surat berikutnya.'), proof), ([id]) => id === doc.id);
  await show('.pbds-savestate:not(.is-dirty)', w('Check the saved status. No letter was sent.',
    'Kiểm tra trạng thái đã lưu. Chưa gửi thư nào.', 'Periksa status tersimpan. Tidak ada surat yang dikirim.'));
  await show(body.locator('p').filter({ hasText: sentence }), w('Read the saved instruction once more.',
    'Đọc lại lời nhắn đã lưu.', 'Baca kembali petunjuk yang tersimpan.'));
  await kit.check('Saved letter retains the name field and the new sentence', async () => {
    const saved = await office.call('pb.doc.studio', 'open', [doc.id]);
    return saved.name === title && saved.subject === heading && saved.body.includes(sentence) &&
      saved.body.includes('${employee_name}') && await body.locator('[data-key="employee_name"]').count() === 1;
  });
}
module.exports = { meta, run };
