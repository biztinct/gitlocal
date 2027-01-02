const assert = require('node:assert/strict');
const { pay, words: w, steps, payRunName } = require('../pay-story');
const { people, pw } = require('./common');
const { base } = require('../config');

const meta = pay('send-run-for-approval', 'runs', 'Runs > Inbox', '.pbr-lane.l-draft .pbr-nm:has-text("Sunrise ·")',
  w('Send a pay run for approval and approve it', 'Gửi duyệt và duyệt đợt lương', 'Ajukan dan setujui penggajian'),
  w(['send a pay run for approval', 'approve a pay run', 'approve payroll', 'submit a pay run for approval'],
    ['gửi duyệt đợt lương', 'duyệt bảng lương', 'phê duyệt đợt lương'],
    ['setujui penggajian', 'ajukan penggajian', 'menyetujui penggajian']));

async function run(kit) {
  const { page, office } = kit;
  const { show, click, say } = steps(kit);
  const name = payRunName(kit.lang);
  const card = page.locator('.pbr-lane.l-draft [data-card]').filter({ hasText: name });
  const id = Number(await card.getAttribute('data-card'));
  const board = async lane => (await office.call('pb.payruns', 'get_board_page', [], { lane })).lanes[lane].rows.find(r => r.id === id);
  const draft = await board('draft');
  assert.ok(draft.balance_ok && draft.net === 50155500 && draft.employees === 3);
  await kit.step(w('In {ui:Runs}, open the pay run you have already calculated.',
    'Trong {ui:Các đợt lương}, mở đợt lương đã tính.', 'Di {ui:Runs}, buka penggajian yang sudah dihitung.'),
  { chapter: w('Send the run', 'Gửi đợt lương', 'Ajukan penggajian') });
  await kit.tap(card.locator('.pbr-nm'), { text: true });
  const peek = page.getByRole('dialog', { name, exact: true });
  await say(peek.locator('.pbr-fig .net .full'), w('Check the full amount against your records before sending.',
    'Đối chiếu tổng thực nhận với hồ sơ trước khi gửi.', 'Cocokkan total gaji bersih dengan catatan sebelum mengirim.'));
  await office.action('hr.payslip.run', 'action_approval_submit', () => click(peek.locator('.pf > button.pbr-btn.primary'),
    w('When all checks are complete, choose @.', 'Kiểm tra xong, chọn @.', 'Setelah selesai memeriksa, pilih @.')));
  const withBao = page.locator('.l-approval_pending [data-card="' + id + '"] [data-coach="pk-route"] .who').filter({ hasText: 'Bao Do' });
  // The checks above the route can wrap after the card changes lanes.
  // Let the board finish laying out, then scroll all enclosing panels.
  const center = async target => {
    await office.settle(target);
    await target.evaluate(el => el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }));
  };
  await center(withBao);
  const pending = await board('approval_pending');
  assert.ok(pending.approval.with === 'Bao Do' && !pending.approval.blocked);
  await show(withBao, w('The run is waiting for Bao. Only one person needs to approve it here.',
    'Đợt lương đang chờ Bao. Ở đây chỉ cần một người duyệt.',
    'Penggajian menunggu Bao. Di sini hanya satu orang perlu menyetujui.'), undefined, { text: true, preoutline: true });

  // Switch the authenticated practice session away from the preparer. Recheck
  // the new user's company and language before any decision. Never show sign-in.
  assert.ok(!office.restoreLanguage);
  const login = 'payroll_mgr@sunrise.example';
  const auth = await office.rpc('/web/session/authenticate', { db: 'hv_demo', login, password: pw(people.hr.login) });
  assert.ok(auth.uid && auth.uid !== office.uid);
  office.meta = { ...meta, login };
  const session = await office.session();
  assert.equal(session.uid, auth.uid);
  assert.equal(session.user_context.lang, kit.language.code);
  office.uid = auth.uid;
  await page.addInitScript(uid => localStorage.setItem('pb_learn.fieldHelpHint.' + uid, '1'), auth.uid);
  await page.goto(new URL(meta.pages[0], base).href);
  const mine = page.locator('.l-approval_pending [data-card="' + id + '"]');
  const open = mine.locator('[data-coach="pk-card-actions"] button.pbr-btn.primary');
  await center(open);
  await click(open, w('Now Bao chooses @ on the same run.', 'Bây giờ Bao chọn @ trên cùng đợt lương.',
    'Sekarang Bao memilih @ pada penggajian yang sama.'),
  w('Review as the approver', 'Kiểm tra với vai trò người duyệt', 'Tinjau sebagai penyetuju'));
  const request = page.locator('.pbam-req.is-mine').filter({ hasText: name });
  await show(request.locator('.pbam-amt'), w('In the inbox, match the amount to the run you just checked.',
    'Trong hộp thư, đối chiếu số tiền với đợt lương vừa kiểm tra.',
    'Di kotak masuk, cocokkan jumlah dengan penggajian tadi.'), undefined, { park: true });
  const inbox = 'pb.approval.inbox';
  const record = await office.action(inbox, 'get_request', () => say(request.locator('.pbam-reqt > span').first(),
    w('Open the request to see what was sent for approval.',
      'Mở yêu cầu để xem nội dung gửi duyệt.', 'Buka permintaan untuk melihat rincian pengajuan.'), undefined, true));
  assert.ok(record.mine && record.amount === draft.net && record.process_key === 'payrun' && record.submitted_by === 'Hoa Pham');
  const drawer = page.locator('[data-coach="ai-drawer"]');
  await show(drawer.locator('.pbam-fact').first(), w('Check the figures as they were when Hoa sent the run.',
    'Kiểm tra số liệu tại thời điểm Hoa gửi đợt lương.', 'Periksa angka saat Hoa mengajukan penggajian.'),
  undefined, { park: true });
  const decision = await office.action(inbox, 'decide', () => click(drawer.locator('[data-coach="ai-approve"]'),
    w('If the figures are right, choose @.', 'Nếu số liệu đúng, chọn @.', 'Jika angkanya benar, pilih @.'),
    w('Approve and verify', 'Duyệt và kiểm tra', 'Setujui dan periksa')),
  args => args[0] === record.id && args[2] === 'approve' && !args[6]);
  assert.equal(decision.state, 'applied');
  await show(drawer.locator('.pbam-tlrow .pbam-person:has(.pbam-ok)').filter({ hasText: 'Bao Do' }),
    w('Bao’s decision is recorded. Paying staff is a separate step.',
      'Đã ghi nhận quyết định của Bao. Trả lương là bước riêng.',
      'Keputusan Bao tercatat. Pembayaran karyawan dilakukan terpisah.'), undefined, { park: true });
  await kit.check('An independent decision finished the same run and all three slips', async () => {
    const done = await board('done');
    const slips = await office.call('hr.payslip', 'search_read', [[['payslip_run_id', '=', id]]], { fields: ['state'] });
    return done.state === 'done' && done.net === draft.net && done.balance_ok &&
      slips.length === 3 && slips.every(s => s.state === 'done') && decision.steps.some(s => s.status === 'done');
  });
}

module.exports = { meta, run };
