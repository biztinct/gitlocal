const { guide, assert, w } = require('../across-story');

module.exports = guide('answer-an-hr-question', 'home', 'askhr', '.pbah-c >> nth=0',
  w('Answer an employee’s question in Ask HR', 'Trả lời nhân viên trong Hỏi nhân sự', 'Jawab pertanyaan karyawan di Tanya HR'),
  w(['answer an HR question', 'reply in Ask HR', 'answer employee questions',
      'close an HR question'],
    ['trả lời câu hỏi nhân sự', 'phản hồi trong Hỏi nhân sự', 'trả lời câu hỏi của nhân viên',
      'đóng câu hỏi nhân sự'],
    ['jawab pertanyaan karyawan', 'balas pertanyaan HR', 'menjawab di Tanya HR',
      'tutup pertanyaan HR']),
  { 1: w('Read the question', 'Đọc câu hỏi', 'Baca pertanyaan'),
    5: w('Write a reply', 'Viết câu trả lời', 'Tulis jawaban'),
    9: w('Check closed questions', 'Xem câu đã đóng', 'Periksa pertanyaan tertutup') }, [
    w('Find Lan’s name in the list of questions.', 'Tìm tên Lan trong danh sách câu hỏi.', 'Cari nama Lan di daftar pertanyaan.'),
    w('Lan wants to know where to collect a staff card.', 'Lan muốn biết nơi nhận thẻ nhân viên.', 'Lan ingin tahu tempat mengambil kartu pegawai.'),
    w('Read the details before you reply.', 'Đọc chi tiết trước khi trả lời.', 'Baca rinciannya sebelum menjawab.'),
    w('Tick only the question you are ready to close.', 'Chỉ đánh dấu câu hỏi bạn đã có thể đóng.', 'Centang hanya pertanyaan yang siap ditutup.'),
    w('Choose @ to answer and close it together.', 'Chọn @ để trả lời và đóng câu hỏi.', 'Pilih @ untuk menjawab sekaligus menutupnya.'),
    w('Give Lan a clear place and time.', 'Cho Lan biết rõ địa điểm và thời gian.', 'Beri tahu Lan tempat dan waktunya.'),
    w('Keep the first option so Lan can read your answer.', 'Giữ lựa chọn đầu để Lan đọc được câu trả lời.', 'Biarkan pilihan pertama agar Lan bisa membaca jawaban.'),
    w('Choose @ to send your reply and close the question.', 'Chọn @ để gửi câu trả lời và đóng câu hỏi.', 'Pilih @ untuk mengirim jawaban dan menutup pertanyaan.'),
    w('Select the last step to see closed questions.', 'Chọn bước cuối để xem các câu hỏi đã đóng.', 'Pilih tahap terakhir untuk melihat pertanyaan tertutup.'),
    w('Match the question number. Lan’s question is now closed.', 'Đối chiếu mã câu hỏi. Câu của Lan đã đóng.', 'Cocokkan nomornya. Pertanyaan Lan kini ditutup.'),
  ], async ({ closeNotice, at, office, lang, show, tap, fill, click, check }) => {
    const card = at('.pbah-c').filter({ hasText: /staff card|thẻ nhân viên/i });
    await show(card.locator('.pbah-c__who').filter({ hasText: 'Lan Nguyen' }));
    await show(card.locator('.pbah-c__q'));
    await show(card.locator('.pbah-c__line'));
    const id = Number(await card.getAttribute('data-id'));
    const number = await card.locator('.pbah-c__num').innerText();
    await tap(card.locator('input[type=checkbox]'), { keyboard: false });
    await click(at('.pbah-bulk button.pbah-btn').nth(2), { captionTop: true });
    const answer = lang === 'vi' ? 'Bạn nhận thẻ tại quầy lễ tân từ 9 giờ sáng thứ Hai.' :
      'Please collect your card at reception from 9 am on Monday.';
    await fill('.pbah-note-in', answer);
    const tell = at('.pbah-radio label').first();
    assert.ok(await tell.locator('input').isChecked());
    await show(tell);
    const result = await office.action('pb.ask.hr', 'act', () => click('.pbah-sheet__f button:last-child'),
      ([verb, data]) => verb === 'close' && data.tell && data.note === answer && data.ids.length === 1 && data.ids[0] === id);
    assert.deepEqual([result.done, result.skipped], [1, 0]);
    await closeNotice('success');
    await card.waitFor({ state: 'hidden' });
    const closed = at('[data-coach="ah-steps"] .pbim-st').last();
    await tap(closed);
    await show(card.locator('.pbah-c__num').filter({ hasText: number }));
    await check('HR closed only this question with a public reply', async () => {
      const [saved] = await office.call('pb.ask.hr.ticket', 'read', [[id], ['state', 'closed_by', 'last_public_by']]);
      return saved.state === 'closed' && saved.closed_by === 'hr' && saved.last_public_by === 'hr' &&
        (await closed.getAttribute('aria-pressed')) === 'true';
    });
  });
