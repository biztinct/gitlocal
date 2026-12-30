const assert = require('node:assert/strict');
const { story, cues, words } = require('../office-story');

const meta = story('record-a-leaver', {
  pages: ['/bizapp/action-pb_offboarding.action_pb_resignation', 'Search > Resignations', 'People > Exits'],
  hub: { key: 'people', lens: 'employees' }, ready: '.o_data_row td[name=employee_id]:has-text("An Bui")',
  prepare: ({ page }) => page.locator('#biz-splash').waitFor({ state: 'hidden' }),
}, words('Record a leaver’s last day', 'Ghi nhận ngày làm việc cuối cùng', 'Catat hari terakhir karyawan'),
words(['record a leaver', 'approve a resignation', 'record someone leaving'],
  ['ghi nhận nhân viên nghỉ việc', 'duyệt đơn nghỉ việc'], ['catat karyawan keluar', 'setujui pengunduran diri']));

async function run(kit) {
  const { page, office } = kit;
  const { say, click } = cues(kit);
  const requests = await office.call('pb.resignation', 'search_read',
    [[['employee_id.name', '=', 'An Bui'], ['state', '=', 'manager_ok']]],
    { fields: ['employee_id', 'requested_lwd', 'departure_reason_id', 'reason_text', 'can_hr_approve'], limit: 2 });
  assert.equal(requests.length, 1);
  const [request] = requests;
  assert.ok(request.can_hr_approve && request.requested_lwd && request.departure_reason_id && request.reason_text);
  const form = page.locator('.o_form_view');
  const field = name => form.locator('.o_field_widget[name="' + name + '"]:visible');
  await say(page.locator(meta.ready), words('In {ui:Resignations}, open An Bui’s request. The manager has checked it.',
    'Trong {ui:Đơn nghỉ việc}, mở đơn của An Bui. Quản lý đã kiểm tra đơn.',
    'Di {ui:Resignations}, buka pengajuan An Bui. Manajer sudah memeriksanya.'),
  words('Open the resignation', 'Mở đơn nghỉ việc', 'Buka pengunduran diri'), true);
  await say(field('employee_id'), words('Check the employee’s name and team.', 'Kiểm tra tên nhân viên và bộ phận.',
    'Periksa nama dan tim karyawan.'));
  await say(field('reason_text'), words('Read the reason An gave for leaving.', 'Đọc lý do nghỉ việc của An.',
    'Baca alasan An mengundurkan diri.'));
  await say(field('departure_reason_id'), words('Check {ui:Reason on the record}.',
    'Kiểm tra mục {ui:Lý do ghi vào hồ sơ}.', 'Periksa bagian {ui:Reason on the record}.'),
  words('Agree the last day', 'Chốt ngày cuối', 'Sepakati hari terakhir'));
  await say(field('requested_lwd'), words('Check the {ui:Last working day asked for} against the notice period.',
    'Đối chiếu {ui:Ngày làm việc cuối cùng đề nghị} với thời hạn báo trước.',
    'Cocokkan {ui:Last working day asked for} dengan masa pemberitahuan.'));
  await say(field('approved_lwd'), words('Leave {ui:Agreed last working day} blank to accept An’s date.',
    'Để trống {ui:Ngày làm việc cuối cùng đã chốt} nếu đồng ý với ngày An đề nghị.',
    'Kosongkan {ui:Agreed last working day} untuk menerima tanggal pilihan An.'));
  await click(form.locator('button[name=action_hr_approve]:visible'), words('Click @ if the date and reason are right.',
    'Nếu ngày và lý do đúng, bấm @.', 'Jika tanggal dan alasan benar, klik @.'));
  await click(page.locator('.modal-dialog .modal-footer button.btn-primary'), words(
    'Click @ to record the date and open the leaving checklist.',
    'Bấm @ để ghi nhận ngày và mở danh sách nghỉ việc.', 'Klik @ untuk mencatat tanggal dan membuka daftar tugas keluar.'));
  await form.locator('button[name=action_open_case]:visible').waitFor();
  if (!await kit.check('HR approved the requested day, recorded the reason and opened a checklist', async () => {
    const [saved] = await office.call('pb.resignation', 'read', [[request.id], ['state', 'approved_lwd', 'case_id']]);
    const [emp] = await office.call('hr.employee', 'read', [[request.employee_id[0]],
      ['departure_date', 'departure_reason_id', 'active']]);
    return saved.state === 'approved' && !!saved.case_id && saved.approved_lwd === request.requested_lwd
      && emp.active && emp.departure_date === saved.approved_lwd && emp.departure_reason_id[0] === request.departure_reason_id[0];
  })) return;
  // Use the sidebar's in-app navigation. Hover first so the name and the
  // full button are visible before the recorder measures the click.
  const people = page.locator('.pb-sidebar .pb-nav-item:is([title="People"], [title="Con người"])');
  await page.locator('#biz-splash').waitFor({ state: 'hidden' });
  await kit.moveOfficePointer(people.locator('.pb-ic-wrap'));
  await people.locator('.pb-nav-tx').waitFor();
  await click(people, words('Open @ in the left menu.', 'Mở @ ở menu bên trái.', 'Buka @ di menu kiri.'),
    words('Follow up', 'Theo dõi', 'Tindak lanjut'));
  await office.settle(page.locator('.pbhub-rail__b[data-lens="employees"].is-on'));
  await page.locator('#biz-splash').waitFor({ state: 'hidden' });
  // On a scrolling rail the normal cue reveals the button. A folded rail
  // keeps a hidden copy with the translated label behind More.
  const exits = page.locator('.pbhub-rail__b[data-lens="exits"]');
  let target = exits;
  if (await exits.evaluate(el => el.classList.contains('is-folded'))) {
    const name = await exits.getAttribute('title');
    await click(page.locator('.pbhub-rail__more'), words('Choose @ to see the other screens.',
      'Chọn @ để xem các mục khác.', 'Pilih @ untuk melihat layar lainnya.'));
    target = page.getByRole('menuitem', { name, exact: true });
  }
  await click(target, words('Open @.', 'Mở @.', 'Buka @.'));
  const card = page.locator('.exb-card').filter({ hasText: 'An Bui' });
  await say(card.locator('.exb-when'), words('Check An’s last working day.',
    'Kiểm tra ngày làm việc cuối cùng của An.', 'Periksa hari kerja terakhir An.'));
  await say(card.locator('.exb-clear'), words('Approval does not switch off access. Arrange that with IT for the last day.',
    'Duyệt đơn không khóa tài khoản. Hẹn bộ phận IT khóa vào ngày cuối.',
    'Persetujuan tidak menutup akses. Atur dengan tim IT untuk hari terakhir.'));
  assert.equal(await card.locator('.exb-light').count(), 4);
  await say(card.locator('.exb-ff'), words('Check final pay here. All four teams must sign off before you close it.',
    'Xem khoản quyết toán tại đây. Cả bốn bộ phận phải xác nhận trước khi chốt.',
    'Periksa pembayaran akhir di sini. Keempat tim harus menyetujui sebelum ditutup.'));
  await kit.check('The exit shows a last day and a final settlement status', async () =>
    !!(await kit.text(card.locator('.exb-when-d'))) && !!(await kit.text(card.locator('.exb-ff .pbim-badge'))));
}
module.exports = { meta, run };
