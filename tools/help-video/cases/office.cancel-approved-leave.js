const { assert, guide, scene, w } = require('../leave-story');
const { isoDate } = require('./common');

const meta = guide('cancel-approved-leave', 'balances',
  w('Cancel or shorten approved leave', 'Hủy hoặc rút ngắn kỳ nghỉ đã duyệt', 'Batalkan atau perpendek cuti yang sudah disetujui'),
  w(['cancel approved leave', 'shorten approved leave', 'change dates on approved leave'],
    ['hủy đơn nghỉ đã duyệt', 'rút ngắn thời gian nghỉ đã duyệt', 'đổi ngày nghỉ phép đã được duyệt'],
    ['batalkan cuti yang sudah disetujui', 'persingkat cuti yang disetujui', 'ubah tanggal cuti yang sudah disetujui']));

async function run(kit) {
  const { at, tab, show, fill, tap, click, action, office, lang, named, annual } = scene(kit);
  const person = 'Minh Tran';
  await tab('balances', w('Find the booking', 'Tìm đơn nghỉ', 'Cari pengajuan'));
  await fill('.pbto-scope input[type=search]', person, w('Search for Minh Tran.',
    'Tìm Minh Tran.', 'Cari Minh Tran.'));
  const panel = await action('get_person_panel', () => tap(named('.pbto-bal tr.click', person).locator('th.emp'),
    w('Open Minh Tran’s row to check his leave.', 'Mở dòng của Minh Tran để xem ngày nghỉ.', 'Buka baris Minh Tran untuk memeriksa cutinya.'),
    undefined, { keyboard: false }));
  assert.equal(panel.employee.name, person);
  const card = panel.cards.find(c => c.name === annual);
  const balance = at(`.pbto-person .lcard:has(.tx b:text-is("${annual}")) .ring b`);
  await show(balance, w('Note how many days of annual leave Minh has left.',
    'Ghi nhớ số ngày phép năm còn lại của Minh.', 'Perhatikan sisa cuti tahunan Minh.'));
  assert.equal(Number(await balance.innerText()), card.left);
  const bookings = panel.requests.filter(r => r.type.id === card.id && r.state === 'validate' &&
    r.change?.can_shorten && r.change.amount === 3 && r.change.date_from.startsWith(isoDate().slice(0, 7)));
  assert.equal(bookings.length, 1);
  const { change: original, range } = bookings[0];
  const request = dates => at(`.pbto-person .sent:has(.mid b:text-is(${JSON.stringify(dates)})):has(.st.validate)`)
    .filter({ hasText: annual });
  const row = request(range);
  await show(row.locator('.mid'), w('Under Requests, find the three approved days of annual leave.',
    'Trong danh sách đơn, tìm ba ngày phép năm đã duyệt.', 'Di daftar pengajuan, cari tiga hari cuti tahunan yang disetujui.'));
  await click(row.locator('.change-acts button:not(.bad)'), w('Minh needs just two days. Choose @.',
    'Minh chỉ cần nghỉ hai ngày. Chọn @.', 'Minh hanya perlu dua hari. Pilih @.'),
  w('Keep two days', 'Giữ lại hai ngày', 'Pertahankan dua hari'));

  const dialog = at('dialog.pbto-modal.pbto-change[open]');
  const dates = dialog.locator('.change-fields input[type=date]');
  assert.equal(await dates.first().inputValue(), original.date_from);
  assert.equal(await dates.last().inputValue(), original.date_to);
  await show(dates.first(), w('Keep the original first day.', 'Giữ nguyên ngày đầu.', 'Pertahankan tanggal mulai.'));
  const last = new Date(original.date_to);
  last.setUTCDate(last.getUTCDate() - 1);
  const end = last.toISOString().slice(0, 10);
  const matches = ([facts, change]) => facts.id === original.id && change.action === 'shorten' &&
    change.date_from === original.date_from && change.date_to === end;
  const preview = await action('preview_approved_change', () => fill(dates.last(), end), matches);
  assert.deepEqual([preview.after.id, preview.after.amount, preview.after.date_from, preview.after.date_to,
    preview.old, preview.new], [original.id, 2, original.date_from, end, card.left, card.left + 1]);
  await show(dates.last(), w('Set the last day one day earlier.', 'Lùi ngày cuối lại một ngày.', 'Majukan tanggal akhir satu hari.'));
  const change = dialog.locator('.change-preview');
  assert.equal(await change.locator('b').innerText(), preview.before_label + ' → ' + preview.after_label);
  assert.equal(await change.locator('div:last-child').innerText(), preview.effect);
  await show(change, w('Check that three days become two and one day goes back to the balance.',
    'Kiểm tra đơn còn hai ngày thay vì ba và số dư tăng một ngày.', 'Pastikan tiga hari menjadi dua dan satu hari kembali ke saldo.'));
  const reason = lang === 'vi' ? 'Minh chỉ cần nghỉ hai ngày.' : 'Minh only needs two days off.';
  await fill(dialog.locator('textarea[required]'), reason, w('Give a short reason the employee will understand.',
    'Ghi lý do ngắn gọn để nhân viên hiểu.', 'Tulis alasan singkat yang mudah dipahami karyawan.'),
  w('Save the change', 'Lưu thay đổi', 'Simpan perubahan'));
  const result = await action('save_approved_change', () => click(dialog.locator('.m-f button.primary:enabled'),
    w('Choose @ to keep the two days.', 'Chọn @ để giữ lại hai ngày.', 'Pilih @ untuk menyimpan dua hari itu.'),
    undefined, { captionTop: true }), args => matches(args) && args[2] === reason && args[3].new === preview.new);
  assert.deepEqual([result.id, result.state, result.notified, result.alerted], [original.id, 'validate', true, true]);
  await dialog.waitFor({ state: 'hidden' });

  const saved = await office.call('pb.timeoff', 'get_person_panel', [panel.employee.id, card.id], { leave_id: original.id });
  const updated = saved.requests.find(r => r.id === original.id);
  assert.deepEqual([updated.state, updated.days, updated.change.date_from, updated.change.date_to],
    ['validate', 2, original.date_from, end]);
  const kept = request(updated.range);
  await show(kept.locator('.mid'), w('Check the new dates. The two days are still approved.',
    'Kiểm tra ngày mới. Hai ngày còn lại vẫn được duyệt.', 'Periksa tanggal baru. Dua hari ini tetap disetujui.'));
  const cancel = kept.locator('.change-acts button.bad');
  const label = (await office.labels(cancel, {}))[lang];
  await show(cancel, w('To remove the whole booking, use {ui:' + label + '}. We’ll keep these two days.',
    'Muốn hủy cả đơn, chọn {ui:' + label + '}. Ví dụ này giữ lại hai ngày.', 'Untuk membatalkan semuanya, gunakan {ui:' + label + '}. Kali ini kita tetap menyimpan dua hari.'));
  await show(balance, w('The annual leave balance has gone up by one day.',
    'Số dư phép năm đã tăng một ngày.', 'Saldo cuti tahunan bertambah satu hari.'),
  w('Check the record', 'Kiểm tra sổ nghỉ phép', 'Periksa catatan'));
  const entry = saved.record.rows.find(r => r.history && r.what.includes(reason));
  const shortened = lang === 'vi' ? 'Đã rút ngắn thời gian nghỉ' : 'Leave shortened';
  assert.ok(entry && !entry.effect && entry.days === 0 && entry.by &&
    entry.what.startsWith(shortened) && entry.what.includes('→'));
  const line = named('.pbto-person .rec td.history', reason);
  await show(line, w('The leave record shows the shorter booking and your reason.',
    'Sổ nghỉ phép ghi thời gian nghỉ đã rút ngắn và lý do.', 'Catatan cuti menunjukkan perubahan tanggal dan alasannya.'));
  await kit.check('The same request kept two days, returned one day and logged the reason once', async () =>
    saved.employee.id === panel.employee.id && saved.type_id === card.id &&
    saved.cards.find(c => c.id === card.id).left === preview.new && Number(await balance.innerText()) === preview.new &&
    saved.record.rows.filter(r => r.history && r.what.includes(reason)).length === 1 &&
    (await line.textContent()).trim() === entry.what && await line.isVisible());
}

module.exports = { meta, run };
