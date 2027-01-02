const { guide, assert, w, inbox, inboxReady, cardFor, requestId } = require('../across-story');

module.exports = guide('check-an-expense-claim', 'home', 'approvals', inboxReady,
  w('Check and approve an expense claim', 'Kiểm tra và duyệt yêu cầu hoàn chi phí', 'Periksa dan setujui klaim biaya'),
  w(['check an expense claim', 'approve expenses', 'review expense claims'],
    ['kiểm tra yêu cầu hoàn chi phí', 'duyệt chi phí', 'duyệt đề nghị thanh toán chi phí'],
    ['periksa klaim biaya', 'setujui klaim pengeluaran', 'menyetujui klaim biaya']),
  { 1: w('Find the claim', 'Tìm yêu cầu', 'Cari klaim'),
    4: w('Check the amount', 'Kiểm tra số tiền', 'Periksa jumlah'),
    8: w('Record your decision', 'Ghi quyết định', 'Catat keputusan') }, [
    w('Find Lan’s expense claim in your Inbox.', 'Tìm yêu cầu hoàn chi phí của Lan trong hộp thư.', 'Cari klaim biaya Lan di kotak masuk.'),
    w('Check who sent it before you open it.', 'Xem ai đã gửi trước khi mở.', 'Periksa pengirimnya sebelum membuka klaim.'),
    w('Open this claim on its own.', 'Mở riêng yêu cầu này.', 'Buka klaim ini secara terpisah.'),
    w('Check the type of expense and the date.', 'Kiểm tra loại chi phí và ngày chi.', 'Periksa jenis biaya dan tanggalnya.'),
    w('Check the amount Lan entered for the taxi.', 'Kiểm tra số tiền taxi Lan đã nhập.', 'Periksa biaya taksi yang dimasukkan Lan.'),
    w('There is one receipt. Check the total as well.', 'Có một hóa đơn. Kiểm tra cả tổng tiền.', 'Ada satu bukti. Periksa juga totalnya.'),
    w('Use @ if Lan needs to correct anything.', 'Chọn @ nếu Lan cần sửa thông tin.', 'Gunakan @ jika Lan perlu memperbaiki sesuatu.'),
    w('If the claim is correct, choose @.', 'Nếu yêu cầu đúng, chọn @.', 'Jika klaim sudah benar, pilih @.'),
    w('Your approval now appears under your name.', 'Quyết định duyệt đã hiện dưới tên bạn.', 'Persetujuan kini tercatat atas nama Anda.'),
    w('Finance still needs to check the claim before payment.', 'Bộ phận tài chính còn phải kiểm tra trước khi trả tiền.', 'Bagian keuangan masih harus memeriksa klaim sebelum pembayaran.'),
  ], async ({ closeNotice, at, office, lang, show, tap, click, check }) => {
    const card = cardFor(at, 'Lan Nguyen').filter({ has: at('.pbam-pick-in:disabled') });
    const id = await requestId(office, card, 'pb.expense.claim');
    await show(card.locator('.pbam-reqt'));
    await show(card.locator('.pbam-reqs2'));
    await tap(card.locator('.pbam-reqt'), { keyboard: false });
    const receipt = at('.pbam-detail tbody tr');
    await show(receipt.locator('th'));
    const amount = receipt.locator('td');
    assert.match((await amount.innerText()).replace(/\D/g, ''), /^1500000*$/);
    await show(amount);
    await show('.pbam-detail-chips');
    const back = at('[data-coach="ai-sendback"]');
    await show(back, { label: (await office.labels(back, {}))[lang], captionTop: true });
    const saved = await office.action(inbox, 'decide', () => click('[data-coach="ai-approve"]', { captionTop: true }),
      args => args[0] === id && args[2] === 'approve');
    assert.equal(saved.state, 'pending');
    await closeNotice('success');
    await show(at('.pbam-decisions .pbam-drow .pbam-mt').filter({ hasText: 'Hoa Pham' }));
    assert.equal(saved.steps[1].status, 'active');
    await show('.pbam-tlrow.pbam-tl-current .pbam-mt');
    await check('One approval saved, still waiting for Finance', async () => {
      const row = await office.call(inbox, 'get_request', [id]);
      return row.state === 'pending' && !row.mine && row.decisions.some(d => d.action === 'approve' && d.who === 'Hoa Pham');
    });
  });
