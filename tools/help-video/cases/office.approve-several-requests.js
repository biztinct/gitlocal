const assert = require('node:assert/strict');
const { timeGuide, scene, words } = require('../time-story');

const meta = timeGuide('approve-several-requests', 'approvals', 'Approvals',
  '.pbam-pickall', words('Approve several team requests at once',
    'Duyệt nhiều yêu cầu của nhóm cùng lúc', 'Setujui beberapa pengajuan tim sekaligus'),
  words(['approve several requests', 'approve selected requests'],
    ['duyệt nhiều yêu cầu', 'duyệt các yêu cầu đã chọn'],
    ['setujui beberapa pengajuan', 'setujui permintaan sekaligus']));

async function run(kit, { t }) {
  const { at, show, click, tap, office } = scene(kit);
  const model = 'pb.approval.inbox';
  const cards = at('.pbam-req.is-mine:has(.pbam-pick-in:enabled)');
  assert.equal(await cards.count(), 2);
  const ids = await cards.evaluateAll(els => els.map(el => Number(el.dataset.deskId)));
  const requests = await office.call('biz.approval.request', 'read', [ids, ['res_model', 'res_id', 'state']]);
  assert.ok(requests.length === 2 && requests.every(r => r.state === 'pending' && r.res_model === 'hr.leave'));
  const leave = () => office.call('hr.leave', 'read', [requests.map(r => r.res_id),
    ['employee_id', 'request_date_from', 'number_of_days', 'state']]);
  const before = await leave();
  assert.ok(before.every(r => r.employee_id[1] === 'Lan Nguyen' && r.number_of_days === 1 && r.state === 'confirm'));
  assert.equal(new Set(before.map(r => r.request_date_from)).size, 2);
  const scope = at('.pbam-scope.is-on');
  assert.equal(await kit.text(scope), t('My team', 'Nhóm của tôi'));
  await show(scope, words('In Approvals, check that you are looking at your team.',
    'Trong Phê duyệt, kiểm tra xem bạn đang xem nhóm của mình.', 'Di Approvals, pastikan tim Anda yang ditampilkan.'),
  words('Review the requests', 'Xem các yêu cầu', 'Tinjau pengajuan'));
  await show(cards.first().locator('.pbam-reqt'), words('Check the first leave request from Lan Nguyen.',
    'Kiểm tra đơn nghỉ đầu tiên của Lan Nguyen.', 'Periksa pengajuan cuti pertama dari Lan Nguyen.'));
  await show(cards.last().locator('.pbam-reqt'), words('Lan also asked for a different day. Check both dates.',
    'Lan còn xin nghỉ một ngày khác. Kiểm tra cả hai ngày.', 'Lan juga meminta hari lain. Periksa kedua tanggal.'));
  await tap(cards.first().locator('input'), words('Tick the first request only after checking it.',
    'Kiểm tra xong mới đánh dấu đơn đầu tiên.', 'Centang pengajuan pertama setelah memeriksanya.'),
  words('Select two requests', 'Chọn hai yêu cầu', 'Pilih dua pengajuan'));
  await tap(cards.last().locator('input'), words('Tick the second request too. Leave anything uncertain for later.',
    'Đánh dấu cả đơn thứ hai. Để lại đơn nào bạn chưa chắc.', 'Centang juga pengajuan kedua. Sisakan yang masih diragukan.'));
  assert.equal(await at('.pbam-req--sel').count(), 2);
  await show('.pbam-tray-cnt', words('Check that you selected just two requests.',
    'Kiểm tra xem bạn chỉ chọn hai đơn.', 'Pastikan hanya dua pengajuan yang dipilih.'));
  const summary = await office.action(model, 'bulk_summary', () => click('.pbam-tray-bar button.primary',
    words('Choose @ to see the final check.', 'Chọn @ để kiểm tra lần cuối.', 'Pilih @ untuk pemeriksaan akhir.'),
    words('Confirm the decision', 'Xác nhận quyết định', 'Konfirmasi keputusan')));
  assert.deepEqual([summary.count, summary.confirm], [2, 0]);
  await show('.pbam-tray-q', words('Both approvals will be recorded in your name.',
    'Cả hai quyết định sẽ ghi tên bạn.', 'Kedua persetujuan akan tercatat atas nama Anda.'));
  const answer = await office.action(model, 'decide_many', () => click('.pbam-tray-confirm button.primary',
    words('Choose @ to approve both requests.', 'Chọn @ để duyệt cả hai đơn.', 'Pilih @ untuk menyetujui keduanya.')));
  assert.deepEqual([answer.done, answer.failed], [2, 0]);
  assert.deepEqual(answer.results.map(r => r.id).sort(), ids.sort());
  const empty = at('.pbam-empty:not(:has(button.primary)) h3');
  await empty.waitFor();
  await show(empty, words('Both requests have left the waiting list.',
    'Cả hai đơn đã rời danh sách chờ.', 'Kedua pengajuan sudah keluar dari daftar tunggu.'));
  await kit.check('Both selected leave days are approved', async () => {
    const after = await leave();
    return after.length === 2 && after.every(r => r.state === 'validate') && !await at('.pbam-bulkfail').count();
  });
}
module.exports = { meta, run };
