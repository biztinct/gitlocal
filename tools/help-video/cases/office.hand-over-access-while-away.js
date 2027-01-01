const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('hand-over-access-while-away',
  'biz_access.action_pb_access_board', '.pbva-studio-scope select',
  w('Hand over access while you are away', 'Bàn giao quyền khi vắng mặt', 'Serahkan akses saat Anda pergi'),
  w(['hand over my access', 'delegate my role', 'let someone cover for me'],
    ['bàn giao quyền của tôi', 'ủy quyền khi đi vắng', 'giao quyền tạm thời'],
    ['alihkan akses saya', 'delegasikan peran saya', 'serahkan akses sementara']));

async function run(kit) {
  const { at, office, attendance, category, click, name, tap, show, fill, isoDate, press, proof, waiting, dismissReceipt } = scene(kit);
  const role = await attendance();
  const start = isoDate(), end = isoDate(6);
  await category(w('Choose cover', 'Chọn người thay', 'Pilih pengganti'));
  await click(at('[data-coach="ac-tabs"] .pbva-tab').nth(5), w('Choose @.', 'Chọn @.', 'Pilih @.'));
  await press('.pbva-body .pbva-empty button.primary');
  await fill('.pbva-modal-b > input', 'Vy Ho', w('Look up the colleague who will cover for you.',
    'Tìm đồng nghiệp sẽ làm thay bạn.', 'Cari rekan yang akan menggantikan Anda.'), undefined, { keepFocus: true });
  await tap(name('.pbva-modal .pbva-pick', 'Vy Ho'), w('Check the email, then choose Vy.', 'Kiểm tra email rồi chọn Vy.', 'Periksa emailnya, lalu pilih Vy.'));
  await tap(at('.pbva-pickable').filter({ has: at('b:text-is(' + JSON.stringify(role.name) + ')') }),
    w('Lend just the time and attendance role.', 'Chỉ bàn giao vai trò chấm công.', 'Serahkan peran absensi saja.'),
    w('Set the dates', 'Đặt ngày', 'Tentukan tanggal'));
  await show('.pbva-modal .pbva-chip.is-on:first-child', w('Keep the temporary option so access has an end date.',
    'Giữ lựa chọn tạm thời để quyền có ngày hết hạn.', 'Pilih akses sementara agar ada tanggal berakhir.'));
  const dates = at('.pbva-two input[type=date]');
  await fill(dates.first(), start, w('Start today.', 'Bắt đầu hôm nay.', 'Mulai hari ini.'));
  await fill(dates.last(), end, w('Pick the last day Vy needs access.', 'Chọn ngày cuối Vy cần quyền này.', 'Pilih hari terakhir Vy perlu akses.'));
  const reason = w('Cover during my holiday', 'Làm thay khi tôi nghỉ phép', 'Pengganti selama saya cuti')[office.lang];
  await fill('.pbva-modal textarea', reason, w('Add a reason for the hand-over.', 'Ghi lý do bàn giao.', 'Tulis alasan pengalihan.'));
  const reply = await office.action('pb.access', 'delegate', () => press('.pbva-modal-f .primary', proof),
    ([v]) => v.kind === 'temporary' && v.date_start === start && v.date_end === end && v.profile_ids[0] === role.id);
  assert.ok(reply.ok);
  if (reply.pending) return waiting(reply, role, 'delegate', reason, { start, end });
  await dismissReceipt();
  const card = name('.pbva-hand--active', reason);
  await show(card.locator('.pbva-hand-who'), w('Check that the hand-over goes from Hoa to Vy.',
    'Kiểm tra người giao là Hoa và người nhận là Vy.', 'Periksa pengalihan dari Hoa ke Vy.'));
  await show(card.locator('.pbva-hand-f'), w('These dates show when the cover ends.', 'Xem ngày kết thúc bàn giao ở đây.', 'Tanggal ini menunjukkan kapan pengalihan berakhir.'));
  await kit.check('The temporary hand-over is active for exactly seven days', async () => {
    const saved = (await office.call('pb.access', 'get_board', [])).delegations.find(d => d.reason === reason && (!reply.id || d.id === reply.id));
    return saved.mine && saved.to === 'Vy Ho' && saved.state === 'active' && saved.date_start === start &&
      saved.date_end === end && saved.profiles.length === 1 && saved.profiles[0] === role.name && saved.applied > 0;
  });
}
module.exports = { meta, run };
