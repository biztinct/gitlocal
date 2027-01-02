const { guide, assert, w } = require('../across-story');

module.exports = guide('send-an-announcement', 'home', 'coming_up', '.wh-heading .wh-primary',
  w('Post an announcement for staff', 'Đăng thông báo cho nhân viên', 'Kirim pengumuman untuk karyawan'),
  w(['send an announcement', 'publish staff announcements', 'post a company notice'],
    ['gửi thông báo cho nhân viên', 'đăng thông báo công ty', 'đăng tin cho nhân viên'],
    ['kirim pengumuman', 'buat pengumuman staf', 'terbitkan pengumuman perusahaan']),
  { 1: w('Start a notice', 'Tạo thông báo', 'Mulai pengumuman'),
    4: w('Write the message', 'Viết nội dung', 'Tulis pesan'),
    7: w('Choose who and when', 'Chọn người và thời điểm', 'Pilih penerima dan waktu'),
    11: w('Check and publish', 'Kiểm tra và đăng', 'Periksa dan terbitkan') }, [
    w('Choose @ on the publishing calendar.', 'Chọn @ trên lịch đăng tin.', 'Pilih @ di kalender penerbitan.'),
    w('Keep the first choice for an announcement.', 'Giữ mục đầu để đăng thông báo.', 'Pertahankan pilihan pertama untuk pengumuman.'),
    w('Choose @ to write the message.', 'Chọn @ để viết nội dung.', 'Pilih @ untuk menulis pesan.'),
    w('Write a short title that says what is changing.', 'Viết tiêu đề ngắn nêu rõ thay đổi.', 'Tulis judul singkat tentang perubahannya.'),
    w('Tell people what to do and when.', 'Nêu rõ cần làm gì và khi nào.', 'Jelaskan apa yang perlu dilakukan dan kapan.'),
    w('Choose @ to check who will see it.', 'Chọn @ để xem ai sẽ nhận tin.', 'Pilih @ untuk memeriksa penerima.'),
    w('This notice is for everyone in this company.', 'Thông báo này dành cho mọi người trong công ty.', 'Pengumuman ini untuk semua orang di perusahaan.'),
    w('Choose @ to check when it will appear.', 'Chọn @ để xem thời điểm đăng.', 'Pilih @ untuk memeriksa waktu terbit.'),
    w('Keep the first choice to publish now.', 'Giữ lựa chọn đầu để đăng ngay.', 'Biarkan pilihan pertama untuk langsung terbit.'),
    w('Choose @ for a final check.', 'Chọn @ để kiểm tra lần cuối.', 'Pilih @ untuk pemeriksaan akhir.'),
    w('Read the message once more before you post it.', 'Đọc lại nội dung trước khi đăng.', 'Baca kembali pesan sebelum diterbitkan.'),
    w('Choose @ to post it on the staff wall.', 'Chọn @ để đăng lên bảng tin nhân viên.', 'Pilih @ untuk menerbitkannya di dinding karyawan.'),
    w('This message confirms the notice was published.', 'Dòng này xác nhận thông báo đã đăng.', 'Pesan ini memastikan pengumuman sudah terbit.'),
  ], async ({ page, at, lang, show, fill, click, check, office }) => {
    const title = lang === 'vi' ? 'Lối vào sáng thứ Hai' : 'Monday morning entrance';
    const body = lang === 'vi' ? 'Vui lòng đi cửa bên trước 10 giờ sáng thứ Hai.' : 'Please use the side door before 10 am on Monday.';
    const next = '.pb-wall-studio .pbgs-nav > button.pbgs-btn--pri';
    const selected = at('.pb-wall-studio fieldset.wh-fields .wh-filters button:first-child[aria-pressed=true]');
    await click('.wh-heading .wh-primary');
    await show(selected);
    await click(next, { captionTop: true });
    await fill('fieldset.wh-fields input[maxlength="200"]', title);
    await fill('fieldset.wh-fields textarea', body);
    await click(next, { captionTop: true });
    await show(selected);
    // Audience and timing both open with a pressed first button. The step saves
    // before it moves on, so wait for the audience one to leave the page.
    const audience = await selected.elementHandle();
    await click(next, { captionTop: true });
    await audience.waitForElementState('hidden');
    await show(selected);
    await click(next, { captionTop: true });
    await show(at('fieldset.wh-fields .wh-copy').filter({ hasText: body }));
    const [response] = await Promise.all([
      page.waitForResponse(r => new URL(r.url()).pathname === '/my/wall/save' && r.request().postDataJSON().params.publish),
      click(next, { captionTop: true }),
    ]);
    const { result } = await response.json();
    assert.equal(result.state, 'sent');
    await show('.pb-wall-studio .pbwall > p[role=status]');
    await check('Only the practice company wall received this notice', async () => {
      const [post] = await office.call('pb.hr.comm.post', 'read', [[result.id],
        ['company_id', 'state', 'subject', 'to_email', 'wall_only', 'audience_kind']]);
      return post.state === 'sent' && post.subject === title && post.wall_only && !post.to_email &&
        post.audience_kind === 'everyone' && post.company_id[0] === office.context.allowed_company_ids[0];
    });
  });
