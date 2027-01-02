const { guide, assert, w } = require('../across-story');

module.exports = guide('ask-payai-for-a-report', null, '', '.payai-full-input',
  w('Ask PayAI for a report or chart', 'Yêu cầu PayAI lập báo cáo hoặc biểu đồ', 'Minta laporan atau grafik dari PayAI'),
  w(['ask PayAI for a report', 'ask PayAI for charts', 'create reports with PayAI'],
    ['nhờ PayAI lập báo cáo', 'vẽ biểu đồ bằng PayAI', 'yêu cầu PayAI tạo biểu đồ'],
    ['minta laporan dari PayAI', 'buat grafik dengan PayAI', 'minta PayAI membuat laporan']),
  { 1: w('Write the question', 'Viết câu hỏi', 'Tulis pertanyaan'),
    4: w('Read the report', 'Đọc báo cáo', 'Baca laporan'),
    7: w('Find it again', 'Tìm lại báo cáo', 'Cari kembali') }, [
    w('Open the full PayAI chat to ask for a report.', 'Mở trò chuyện PayAI toàn màn hình để yêu cầu báo cáo.', 'Buka obrolan penuh PayAI untuk meminta laporan.'),
    w('Ask for a report. Say what to count and how to group it.', 'Yêu cầu báo cáo. Nêu rõ cần đếm gì và chia theo nhóm nào.', 'Minta laporan. Sebutkan apa yang dihitung dan kelompoknya.'),
    w('Send the question with the arrow.', 'Bấm mũi tên để gửi câu hỏi.', 'Kirim pertanyaan dengan tombol panah.'),
    w('Check the title of the new report.', 'Kiểm tra tiêu đề báo cáo mới.', 'Periksa judul laporan baru.'),
    w('Read the figures for each department.', 'Đọc số liệu của từng phòng ban.', 'Baca angka untuk setiap departemen.'),
    w('Choose @ to see the file types.', 'Chọn @ để xem các loại tệp.', 'Pilih @ untuk melihat jenis berkas.'),
    w('You can take a copy in Excel. Leave it here for now.', 'Bạn có thể tải bản Excel. Lần này chỉ xem.', 'Anda bisa mengunduh salinan Excel. Kali ini cukup lihat.'),
    w('Choose @ to see reports you have saved.', 'Chọn @ để xem các báo cáo đã lưu.', 'Pilih @ untuk melihat laporan tersimpan.'),
    w('Open the newest report again.', 'Mở lại báo cáo mới nhất.', 'Buka lagi laporan terbaru.'),
    w('The same report opens with the department figures.', 'Báo cáo đã mở lại với số liệu theo phòng ban.', 'Laporan yang sama terbuka dengan angka per departemen.'),
  ], async ({ at, lang, office, show, fill, tap, click, check }) => {
    const question = lang === 'vi' ? 'Báo cáo số nhân viên theo phòng ban' : 'Report on headcount by department';
    const model = 'pb.payai.report';
    assert.equal(await office.call(model, 'rpc_is_report', [question]), true);
    await show('.payai-full-header h2');
    await fill('.payai-full-input', question);
    const report = await office.action(model, 'rpc_ask', () => tap('.payai-full-send-btn'), args => args[0] === question);
    assert.ok(report.ok && report.report_id && !report.hidden);
    const title = at('.par-content .brk-title').first();
    await show(title);
    const text = await title.innerText();
    const sales = at('.par-content table').getByText(/^(Sales|Kinh doanh)$/i).first();
    const salesRow = sales.locator('xpath=ancestor::tr[1]');
    await show(salesRow);
    assert.match(await salesRow.innerText(), /[1-9]/);
    await at('.par-content table').getByText(/^(Operations|Vận hành)$/i).first().waitFor();
    await click('.par-controls .payai-btn--primary');
    await show('.par-menu button:text-is("Excel")');
    const mine = '.par-page > .par-controls > button.payai-btn--ghost[aria-expanded]';
    const saved = await office.action(model, 'rpc_mine', () => click(mine));
    assert.equal(saved[0]?.report_id, report.report_id);
    const latest = at('.par-mine > button').first();
    await latest.waitFor();
    assert.equal((await latest.locator('span').innerText()).trim(), saved[0].title.trim());
    const opened = await office.action(model, 'rpc_open', () => tap(latest), ([id]) => id === report.report_id);
    assert.equal(opened.report_id, report.report_id);
    await show(salesRow);
    await check('Reopened the report saved for this person', async () =>
      !!text && (await title.innerText()) === text && await sales.isVisible() && !await at('.par-note[role=alert]').count());
  });
