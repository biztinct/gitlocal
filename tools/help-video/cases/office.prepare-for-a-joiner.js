const assert = require('node:assert/strict');
const { guide, scene, words: w, nextWeekday } = require('../people-story');

const meta = guide('prepare-for-a-joiner', 'joining', 'Joining > First-day details', '.jnb-card .jnb-person strong:text-is("An Bui")',
  w('Prepare for a new starter’s first day', 'Chuẩn bị ngày đầu đi làm', 'Siapkan hari pertama karyawan baru'),
  w(['prepare for a joiner', 'set first day instructions'], ['chuẩn bị đón người mới', 'hướng dẫn ngày đầu đi làm'],
    ['siapkan hari pertama karyawan baru', 'petunjuk hari pertama kerja']));

async function run(kit, { t }) {
  const { at, show, tap, click, enter, office } = scene(kit);
  const model = 'pb.joining.board', card = at('.jnb-card').filter({ hasText: 'An Bui' });
  await show(card.locator(':scope > div:nth-child(2) b'), w('In {ui:Joining}, check An Bui’s agreed start date.',
    'Trong {ui:Gia nhập}, kiểm tra ngày bắt đầu của An Bui.', 'Di {ui:Joining}, periksa tanggal mulai An Bui.'),
  w('Find the invitation', 'Tìm lời mời', 'Cari undangan'));
  const person = await office.action(model, 'get_one', () => tap(meta.ready,
    w('Open the existing invitation. There is no need to invite An again.',
      'Mở lời mời hiện có. Không cần mời An lần nữa.', 'Buka undangan yang ada. An tidak perlu diundang lagi.')));
  assert.ok(person.can_manage && person.name === 'An Bui' && person.first_day === nextWeekday(1));
  async function openDay(again) {
    await click('.jnb-more summary', again
      ? w('Choose @ again to check the saved details.', 'Chọn lại @ để kiểm tra thông tin đã lưu.',
        'Pilih @ lagi untuk memeriksa data yang tersimpan.')
      : w('Choose @ at the bottom of the panel.', 'Chọn @ ở cuối bảng.', 'Pilih @ di bagian bawah panel.'),
    undefined, { captionTop: true });
    await click(at('.jnb-more[open] button').first(), again
      ? w('Choose @ to reopen An’s instructions.', 'Chọn @ để xem lại hướng dẫn của An.',
        'Pilih @ untuk melihat kembali petunjuk An.')
      : w('Choose @ to add arrival instructions.', 'Chọn @ để thêm hướng dẫn khi đến nơi.',
        'Pilih @ untuk menambahkan petunjuk kedatangan.'),
    again ? undefined : w('Plan the arrival', 'Chuẩn bị đón An', 'Rencanakan kedatangan'), { captionTop: true });
  }
  await openDay(false);
  const form = at('form.jnb-form.jnb-body'), inputs = form.locator('input');
  const day = { day_time: '09:00', day_place: t('Main reception', 'Quầy lễ tân chính'), day_ask_for: 'Minh Tran',
    day_bring: t('A photo ID', 'Giấy tờ tùy thân có ảnh'),
    manager_note: t('Welcome, An! We will meet the team at 10.', 'Chào An! Chúng ta sẽ gặp cả nhóm lúc 10 giờ.') };
  await enter(inputs.nth(0), day.day_time, w('Give an arrival time. An should be here at nine in the morning.',
    'Nhập giờ có mặt. An cần đến lúc chín giờ sáng.', 'Isi waktu kedatangan. An perlu tiba pukul sembilan pagi.'));
  await enter(inputs.nth(1), day.day_place, w('Name an exact meeting place, like the main reception.',
    'Ghi rõ điểm hẹn, ví dụ quầy lễ tân chính.', 'Tulis tempat yang jelas, misalnya meja resepsionis utama.'));
  await enter(inputs.nth(2), day.day_ask_for, w('Say who will meet An. Use a name reception will recognise.',
    'Ghi họ tên người đón An để lễ tân dễ tìm.', 'Tulis nama orang yang menyambut An agar mudah dikenali resepsionis.'));
  await enter(inputs.nth(3), day.day_bring, w('List what to bring. Here An needs a photo ID.',
    'Ghi những thứ cần mang theo. An cần giấy tờ tùy thân có ảnh.', 'Tulis apa yang perlu dibawa. An perlu kartu identitas berfoto.'),
  w('Add a welcome note', 'Thêm lời chào', 'Tambahkan sambutan'));
  await enter(form.locator('textarea'), day.manager_note, w('Add a short welcome from the manager with the first meeting time.',
    'Thêm lời chào của quản lý và giờ gặp nhóm.', 'Tambahkan sambutan dari atasan beserta waktu pertemuan pertama.'));
  const saved = await office.action(model, 'set_day', () => click(form.locator('button.primary'),
    w('Check all five details, then choose @.', 'Kiểm tra cả năm mục rồi chọn @.', 'Periksa kelima isian lalu pilih @.')),
  ([id]) => id === person.id);
  assert.deepEqual(saved.day, day);
  await at('#jnb-title').filter({ hasText: person.name }).waitFor();
  // The status bar runs to the drawer edge. Outline only its inset text.
  const notice = at('.jnb-notice[role="status"]').filter({ hasText: t('Saved', 'Đã lưu') });
  await kit.step(w('Look for the confirmation. The instructions are saved with An’s invitation.',
    'Xem thông báo xác nhận. Hướng dẫn đã lưu trong lời mời của An.',
    'Periksa konfirmasi. Petunjuk tersimpan di undangan An.'));
  await kit.highlight(notice, { text: true, park: true });
  await openDay(true);
  await inputs.first().waitFor();
  const reopened = await form.locator('input, textarea').evaluateAll(fields => fields.map(field => field.value));
  assert.deepEqual(reopened, Object.values(day));
  await show(inputs.nth(1), w('Check the time, place and welcome note. An should arrive at nine.',
    'Kiểm tra giờ, địa điểm và lời chào. An sẽ đến lúc chín giờ.',
    'Periksa waktu, tempat, dan pesan sambutan. An akan tiba pukul sembilan.'));
  await kit.check('First-day details saved on the same invitation', async () => {
    const check = await office.call(model, 'get_one', [person.id]);
    assert.deepEqual(check.day, day);
    return check.first_day === person.first_day && check.state === 'invited' && !check.link.sent_at;
  });
}
module.exports = { meta, run };

