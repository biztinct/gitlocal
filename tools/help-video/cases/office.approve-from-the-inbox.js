const { guide, assert, w, inbox, inboxReady, cardFor, requestId } = require('../across-story');

module.exports = guide('approve-from-the-inbox', 'home', 'approvals', inboxReady,
  w('Approve or send back a request in the Inbox', 'Duyệt hoặc trả lại yêu cầu trong Hộp thư', 'Setujui atau kembalikan permintaan di Kotak Masuk'),
  w(['approve a request in my inbox', 'send a request back from the inbox', 'approve from the inbox',
      'approve a request', 'send back a request', 'approve a business trip'],
    ['duyệt yêu cầu trong hộp thư', 'gửi trả yêu cầu trong hộp thư', 'trả lại yêu cầu từ hộp thư',
      'duyệt yêu cầu', 'trả lại yêu cầu', 'duyệt chuyến công tác'],
    ['setujui permintaan di kotak masuk', 'kembalikan permintaan dari kotak masuk', 'menyetujui dari kotak masuk',
      'setujui permintaan', 'kembalikan permintaan', 'setujui perjalanan dinas']),
  { 1: w('Check the trip', 'Kiểm tra chuyến đi', 'Periksa perjalanan'),
    5: w('Choose a response', 'Chọn cách trả lời', 'Pilih tanggapan'),
    9: w('Check your note', 'Kiểm tra ghi chú', 'Periksa catatan') }, [
    w('In your Inbox, find the trip to Hue.', 'Trong hộp thư, tìm chuyến đi Huế.', 'Di kotak masuk, cari perjalanan ke Hue.'),
    w('The next line shows that Minh Tran sent it and when.', 'Dòng bên dưới ghi người gửi là Minh Tran và thời điểm gửi.', 'Baris berikutnya menunjukkan pengirimnya, Minh Tran, dan waktu pengiriman.'),
    w('Open the request to read the details.', 'Mở yêu cầu để xem chi tiết.', 'Buka permintaan untuk membaca rinciannya.'),
    w('Check both dates against the travel plan.', 'Đối chiếu hai ngày với kế hoạch đi công tác.', 'Cocokkan kedua tanggal dengan rencana perjalanan.'),
    w('If everything is right, choose @. Here we need a correction.', 'Nếu đúng, chọn @. Ở đây cần sửa lại.', 'Jika sudah benar, pilih @. Kali ini ada yang perlu diperbaiki.'),
    w('Choose @ so Minh can correct the request.', 'Chọn @ để Minh có thể sửa yêu cầu.', 'Pilih @ agar Minh bisa memperbaiki permintaan.'),
    w('Tell Minh exactly what to check.', 'Ghi rõ điều Minh cần kiểm tra.', 'Jelaskan apa yang perlu Minh periksa.'),
    w('Choose @ to return it with your note.', 'Chọn @ để trả lại kèm ghi chú.', 'Pilih @ untuk mengembalikannya beserta catatan.'),
    w('Look for your name beside the decision.', 'Tìm tên bạn bên cạnh quyết định.', 'Cari nama Anda di samping keputusan.'),
    w('Your note is saved with the request.', 'Ghi chú đã được lưu cùng yêu cầu.', 'Catatan tersimpan bersama permintaan.'),
  ], async ({ closeNotice, at, office, lang, show, tap, click, fill, check }) => {
    const card = cardFor(at, 'Hue');
    const id = await requestId(office, card, 'pb.business.trip');
    await show(card.locator('.pbam-reqt').filter({ hasText: 'Hue' }));
    await show(card.locator('.pbam-reqs2').filter({ hasText: 'Minh Tran' }));
    await tap(card.locator('.pbam-reqt'), { keyboard: false });
    await show('[data-coach="ai-drawer"] .pbam-detail-chips');
    const approve = at('[data-coach="ai-approve"]');
    const label = (await office.labels(approve, {}))[lang];
    // Read the alternative without making the decision.
    await show(approve, { captionTop: true, label });
    await click('[data-coach="ai-sendback"]', { captionTop: true });
    const note = lang === 'vi' ? 'Minh vui lòng kiểm tra lại ngày về.' : 'Minh, please check the return date.';
    await fill('.pbam-modalbox textarea.pbam-textarea', note);
    const result = await office.action(inbox, 'decide', () => click('.pbam-modalbox .pbam-mf button.primary'),
      args => args[0] === id && args[2] === 'return' && args[3] === note);
    assert.equal(result.state, 'returned');
    await closeNotice('info');
    const row = at('.pbam-decisions .pbam-drow').filter({ hasText: note });
    await show(row.locator('.pbam-mt').filter({ hasText: 'Hoa Pham' }));
    await show(row.locator('.pbam-ms').filter({ hasText: note }));
    await check('Returned to the sender with the exact note', async () => {
      const saved = await office.call(inbox, 'get_request', [id]);
      return saved.state === 'returned' && saved.decisions.some(d => d.action === 'return' && d.who === 'Hoa Pham' && d.reason === note);
    });
  });
