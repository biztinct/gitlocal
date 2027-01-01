const { assert, guide, scene, w } = require('../setup-story');

const meta = guide('change-who-approves-something',
  'pb_approval_config.action_pb_approval_matrix', '.pbam-row >> nth=0',
  w('Change who approves a pay run', 'Đổi người duyệt đợt lương', 'Ubah penyetuju proses gaji'),
  w(['change who approves requests', 'change a pay run approval route', 'edit an approval route'],
    ['đổi người duyệt yêu cầu', 'đổi luồng duyệt bảng lương', 'sửa quy trình phê duyệt'],
    ['ubah alur persetujuan gaji', 'ganti penyetuju permintaan', 'atur alur persetujuan']));

async function run(kit) {
  const { at, office, lang, tap, show, fill, press, proof, name } = scene(kit);
  const model = 'pb.approval.matrix';
  const board = await office.call(model, 'get_matrix', [false]);
  const pay = board.areas.flatMap(a => a.rows).find(r => r.process_key === 'payrun');
  assert.ok(pay.workflow_id && board.company_name === 'DEMO Sunrise Trading');
  const row = at('.pbam-row').filter({ has: at('.pbam-pn > span:first-child:text-is(' + JSON.stringify(pay.name) + ')') });
  const cell = row.locator('td:first-child');
  await show(cell, w('Find the pay run. Read its current checks in order.',
    'Tìm đợt lương. Đọc các bước duyệt hiện tại theo thứ tự.', 'Cari proses gaji. Baca urutan pemeriksaannya.'),
  w('Open the route', 'Mở luồng duyệt', 'Buka alur'));
  const before = await office.action(model, 'get_workflow', () =>
    tap(cell, w('Open the row to work on a draft.', 'Mở dòng này để sửa bản nháp.', 'Buka baris ini untuk mengedit draf.'), undefined, { keyboard: false }),
  ([id]) => id === pay.workflow_id);
  assert.ok(before.published?.version_id);
  assert.equal(before.draft.definition.steps[0].who.role, 'payroll_mgr');
  await show('.pbam-bhead .pbam-info', w('Check the company. The current route stays in use.',
    'Kiểm tra công ty. Luồng hiện tại vẫn được dùng.', 'Periksa perusahaan. Alur lama tetap berlaku.'));
  const people = at('.pbam-pstep').nth(1);
  await tap(people, w('Open the second step to see who checks each request.',
    'Mở bước hai để xem ai kiểm tra yêu cầu.', 'Buka langkah kedua untuk melihat pemeriksanya.'),
  w('Change the first check', 'Đổi người kiểm tra đầu tiên', 'Ganti pemeriksa pertama'));
  const first = at('.pbam-steps .pbam-step').first();
  await tap(first.locator('.pbam-chip-act'), w('Choose the pencil beside the first reviewer.',
    'Chọn bút chì cạnh người kiểm tra đầu tiên.', 'Pilih pensil di samping pemeriksa pertama.'));
  const named = name('.pbam-pick', lang === 'vi' ? 'Những người được chỉ định' : 'Named people');
  await tap(named, w('Choose a named person instead of a job responsibility.',
    'Chọn đích danh một người thay vì theo trách nhiệm.', 'Pilih orang tertentu untuk pemeriksaan ini.'));
  await fill('.pbam-drawer .pbam-search input', 'Linh Dao', w('Search for the new reviewer.', 'Tìm người kiểm tra mới.', 'Cari pemeriksa baru.'));
  const candidates = await office.call(model, 'user_options', ['Linh Dao'], { process_key: 'payrun' });
  assert.ok(candidates.length === 1 && candidates[0].eligible && candidates[0].name === 'Linh Dao');
  const reviewer = name('.pbam-drawer .pbam-prow', 'Linh Dao');
  await reviewer.waitFor();
  assert.equal(await reviewer.locator('.pbam-warn').count(), 0);
  await tap(reviewer, w('Check that Linh has permission, then select the name.',
    'Kiểm tra quyền của Linh rồi chọn tên.', 'Periksa izin Linh, lalu pilih namanya.'), undefined, { keyboard: false });
  const reply = await office.action(model, 'save_draft', () => press('.pbam-drawer .pbam-df .primary', proof),
    ([id]) => id === before.draft.version_id);
  const saved = await office.call(model, 'get_workflow', [pay.workflow_id]);
  assert.equal(saved.draft.draft_revision, reply.draft_revision);
  assert.deepEqual(saved.published, before.published);
  await show('.pbam-bhead .pbam-muted', w('Only the draft changed. Review it before publishing.',
    'Chỉ bản nháp thay đổi. Xem lại trước khi công bố.', 'Hanya draf yang berubah. Periksa sebelum menerbitkan.'));
  const result = name(first.locator('.pbam-resolved .pbam-pname'), 'Linh Dao');
  await show(result, w('The draft now sends the first check to Linh.',
    'Trong bản nháp, Linh kiểm tra đầu tiên.', 'Dalam draf ini, Linh memeriksa lebih dahulu.'));
  await kit.check('Only the first draft reviewer changed', async () => {
    const [one, ...rest] = saved.draft.definition.steps;
    assert.deepEqual(rest, before.draft.definition.steps.slice(1));
    return one.who.mode === 'people' && one.who.user_ids.length === 1 && one.who.user_ids[0] === candidates[0].id &&
      await result.isVisible();
  });
}
module.exports = { meta, run };
