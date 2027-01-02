const { guide, assert, w, inbox, inboxReady, cardFor, requestId } = require('../across-story');

module.exports = guide('approve-several-from-the-inbox', 'home', 'approvals', inboxReady,
  w('Approve several requests in the Inbox', 'Duyệt nhiều yêu cầu trong Hộp thư', 'Setujui beberapa permintaan di Kotak Masuk'),
  w(['approve several requests in my inbox', 'bulk approve in the inbox', 'approve trips together'],
    ['duyệt hàng loạt trong hộp thư', 'duyệt nhiều yêu cầu trong hộp thư', 'duyệt nhiều chuyến công tác'],
    ['setujui beberapa permintaan di kotak masuk', 'persetujuan massal di kotak masuk', 'setujui beberapa perjalanan sekaligus']),
  { 1: w('Review two trips', 'Xem hai chuyến đi', 'Tinjau dua perjalanan'),
    6: w('Select the trips', 'Chọn chuyến đi', 'Pilih perjalanan'),
    9: w('Confirm the count', 'Xác nhận số lượng', 'Pastikan jumlahnya') }, [
    w('Find the trip to Hue and check the dates.', 'Tìm chuyến đi Huế và kiểm tra ngày đi và về.', 'Cari perjalanan ke Hue dan periksa tanggalnya.'),
    w('The next line shows who sent it. Here it is Minh Tran.', 'Dòng bên dưới cho biết người gửi là Minh Tran.', 'Baris berikutnya menunjukkan pengirimnya, yaitu Minh Tran.'),
    w('Check the dates for the trip to Hanoi too.', 'Kiểm tra cả ngày đi và về của chuyến đi Hà Nội.', 'Periksa juga tanggal perjalanan ke Hanoi.'),
    w('Minh Tran sent this request too.', 'Minh Tran cũng gửi yêu cầu này.', 'Minh Tran juga mengirim permintaan ini.'),
    w('This claim needs its own decision. Its box is grey.', 'Khoản chi này phải duyệt riêng. Ô chọn có màu xám.', 'Klaim ini perlu keputusan tersendiri. Kotaknya abu-abu.'),
    w('Tick the trip to Hue once you have checked it.', 'Đánh dấu chuyến đi Huế sau khi kiểm tra.', 'Centang perjalanan ke Hue setelah diperiksa.'),
    w('Tick the trip to Hanoi as well.', 'Đánh dấu cả chuyến đi Hà Nội.', 'Centang juga perjalanan ke Hanoi.'),
    w('Check the count. Only two requests should be selected.', 'Kiểm tra số lượng. Chỉ chọn hai yêu cầu.', 'Periksa jumlahnya. Hanya dua permintaan yang dipilih.'),
    w('Choose @ to review your choice.', 'Chọn @ để kiểm tra lựa chọn.', 'Pilih @ untuk meninjau pilihan.'),
    w('Both decisions will carry your name.', 'Cả hai quyết định đều ghi tên bạn.', 'Kedua keputusan akan mencantumkan nama Anda.'),
    w('Choose @ to approve your part of both trips.', 'Chọn @ để duyệt bước của bạn cho cả hai chuyến.', 'Pilih @ untuk menyetujui tahap Anda pada kedua perjalanan.'),
    w('Check the first tab for requests that still need you.', 'Xem các yêu cầu còn chờ bạn duyệt ở thẻ đầu tiên.', 'Periksa tab pertama untuk permintaan yang masih menunggu Anda.'),
    w('Both trips have left your queue. The claim is still waiting.', 'Cả hai chuyến đã rời hàng chờ của bạn. Khoản chi vẫn chờ duyệt.', 'Kedua perjalanan keluar dari antrean Anda. Klaim masih menunggu.'),
  ], async ({ closeNotice, at, office, show, tap, click, check }) => {
    const trips = [];
    const ids = [];
    for (const city of ['Hue', 'Hanoi']) {
      const card = cardFor(at, city);
      trips.push(card);
      ids.push(await requestId(office, card, 'pb.business.trip'));
      await show(card.locator('.pbam-reqt').filter({ hasText: city }));
      await show(card.locator('.pbam-reqs2').filter({ hasText: 'Minh Tran' }));
    }
    const claim = cardFor(at, 'Lan Nguyen').filter({ has: at('input.pbam-pick-in:disabled') });
    await requestId(office, claim, 'pb.expense.claim');
    await show(claim.locator('.pbam-pick'));
    for (const card of trips) await tap(card.locator('input.pbam-pick-in:enabled'), { keyboard: false });
    // A third eligible card is leave. Check the actual IDs before either press.
    const onlyTrips = selected => selected.length === 2 && ids.every(id => selected.includes(id));
    assert.equal(new Set(ids).size, 2);
    const selectedIds = await at('.pbam-req--sel').evaluateAll(cards => cards.map(c => Number(c.dataset.deskId)));
    assert.ok(onlyTrips(selectedIds), 'Select only the Hue and Hanoi trips');
    await show('.pbam-tray-cnt');
    const summary = await office.action(inbox, 'bulk_summary', () => click('.pbam-tray-bar button.primary'),
      ([selected]) => onlyTrips(selected));
    assert.deepEqual([summary.count, summary.confirm], [2, 0]);
    await show('.pbam-tray-note');
    const answer = await office.action(inbox, 'decide_many', () => click('.pbam-tray-confirm button.primary'),
      ([selected]) => onlyTrips(selected));
    assert.deepEqual([answer.done, answer.failed], [2, 0]);
    assert.deepEqual(answer.results.map(r => r.id).sort(), ids.sort());
    await closeNotice('success');
    const mine = at('[data-coach="ai-tabs"] button.pbf-tab').first();
    await office.settle(mine);
    assert.match((await mine.locator('.pbf-tab-l').innerText()).trim(), /^(My approvals|Phê duyệt của tôi)$/i);
    if (await mine.getAttribute('aria-selected') === 'true') await show(mine);
    else await tap(mine);
    const active = at('[data-coach="ai-tabs"] button.pbf-tab:first-child[aria-selected=true]');
    await active.waitFor();
    await office.settle(active);
    for (const id of ids) await at('.pbam-req[data-desk-id="' + id + '"]').waitFor({ state: 'hidden' });
    await show(claim.locator('.pbam-reqt'), { also: [active] });
    await check('Both trips advanced and the expense stayed open', async () => {
      const saved = await Promise.all(ids.map(id => office.call(inbox, 'get_request', [id])));
      return saved.every(d => !d.mine && d.decisions.some(r => r.action === 'approve' && r.who === 'Hoa Pham')) && await claim.isVisible() && await active.isVisible();
    });
  });
