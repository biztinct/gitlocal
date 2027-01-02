const assert = require('node:assert/strict');
const { story, cues, words } = require('../office-story');
const { isoDate } = require('./common');

const meta = story('change-pay', {
  pages: ['/bizapp/action-pb_people_hub.action_pb_people_contracts', 'People > Employees > Contracts > Change pay'],
  ready: '[data-coach="ct-roster"] .nm:text-is("Lan Nguyen")',
}, words('Change someone’s pay from a date', 'Thay đổi lương từ một ngày đã chọn', 'Ubah gaji mulai tanggal tertentu'),
words(['change someone’s pay', 'change an employee’s salary', 'give a pay rise'],
  ['thay đổi lương', 'tăng lương cho nhân viên'], ['ubah gaji karyawan', 'naikkan gaji']));

async function run(kit) {
  const { page, office } = kit;
  const { say, click } = cues(kit);
  const name = page.locator(meta.ready);
  const header = page.locator('.pbc-head[data-desk-id]');
  const modal = page.locator('.modal-dialog:has(.pbpb-change)');
  const digits = text => Number(text.replace(/\D/g, ''));
  const month = new Date(isoDate());
  month.setUTCMonth(month.getUTCMonth() + 1, 1);
  const date = month.toISOString().slice(0, 10);
  await say(name, words('In Contracts, open Lan Nguyen’s running contract.',
    'Trong Hợp đồng, mở hợp đồng đang hiệu lực của Lan Nguyen.',
    'Di Contracts, buka kontrak aktif Lan Nguyen.'), words('Find the contract', 'Tìm hợp đồng', 'Cari kontrak'), true);
  const card = page.locator('.pbc-cell:has(button.pbpb-change-door:visible)');
  const wage = card.locator(':scope > .v');
  await say(wage, words('Check the current monthly wage. Lan earns eighteen million dong.',
    'Kiểm tra lương hàng tháng. Lương của Lan là mười tám triệu đồng.',
    'Periksa gaji bulanan. Gaji Lan delapan belas juta dong.'));
  const contract = Number(await header.getAttribute('data-desk-id'));
  assert.equal(digits(await kit.text(wage)), 18000000);
  const start = await office.action('pb.pay.builder', 'change_open', () =>
    click(card.locator('button.pbpb-change-door'), words('Click @ below the wage.', 'Bấm @ bên dưới mức lương.', 'Klik @ di bawah gaji.')));
  assert.deepEqual([start.person, start.date, start.fast], ['Lan Nguyen', date, true]);
  const day = modal.locator('input[type=date]');
  await say(day, words('Choose when the new pay starts. We’ll use the first day of next month.',
    'Chọn ngày bắt đầu mức lương mới. Ở đây là ngày đầu tháng sau.',
    'Tentukan tanggal mulai. Kita pakai tanggal satu bulan depan.'), words('Set the new pay', 'Đặt mức lương mới', 'Tentukan gaji baru'));
  assert.equal(await day.inputValue(), date);
  const reason = modal.locator('.pbpb-change-fields select');
  assert.equal(await reason.inputValue(), 'review');
  await say(reason, words('Check the reason. Here it is {ui:Yearly review}.', 'Kiểm tra lý do. Ở đây là {ui:Đánh giá hằng năm}.',
    'Periksa alasan. Di sini pilihannya {ui:Yearly review}.'));
  const field = modal.locator('#change-pbpb-head');
  await kit.step(words('Enter the new monthly wage. Use nineteen million dong for Lan.',
    'Nhập lương tháng mới của Lan là mười chín triệu đồng.', 'Masukkan gaji bulanan baru Lan, sembilan belas juta dong.'));
  await kit.fill(field, '19000000');
  await field.blur();
  const old = modal.locator('.pbpb-agreement > [data-line] > del');
  await say(old, words('Compare the old and new amounts. The rise is one million dong.',
    'So sánh hai mức lương. Lan được tăng một triệu đồng.', 'Bandingkan gaji lama dan baru. Kenaikannya satu juta dong.'),
  words('Check and save', 'Kiểm tra và lưu', 'Periksa dan simpan'));
  assert.equal(digits(await kit.text(old)), 18000000);
  assert.equal(digits(await field.inputValue()), 19000000);
  await say(modal.locator('.pbpb-header .pbpb-title'), words('Review the figures for a full month before saving.',
    'Kiểm tra số tiền của cả tháng trước khi lưu.', 'Periksa perhitungan sebulan penuh sebelum menyimpan.'));
  const result = await office.action('pb.pay.builder', 'change_send', () => click(modal.locator('.modal-footer button.primary'),
    words('Click @. This example needs no further approval.', 'Bấm @. Ví dụ này không cần duyệt thêm.',
      'Klik @. Contoh ini tidak perlu persetujuan lagi.')));
  assert.ok(result.ok && result.state === 'scheduled' && result.id);
  await modal.waitFor({ state: 'hidden' });
  await say(wage, words('The contract still shows today’s pay. The new amount starts later.',
    'Hợp đồng vẫn ghi lương hiện tại. Lương mới sẽ áp dụng sau.', 'Kontrak tetap menunjukkan gaji saat ini sampai tanggal mulai.'));
  await page.goto(new URL('/bizapp/action-pb_job_change', page.url()).href);
  const row = page.locator('tr.pbjc-row').filter({ hasText: result.reference });
  await say(row.locator('.pbjc-badge.is-scheduled'), words('In Job changes, check Lan’s start date and status.',
    'Trong Thay đổi công việc, kiểm tra ngày bắt đầu và trạng thái của Lan.',
    'Di Job changes, periksa tanggal mulai dan status Lan.'), words('Find the saved change', 'Tìm thay đổi đã lưu', 'Cari perubahan'));
  await kit.check('Lan has a future pay change and the current contract is unchanged', async () => {
    const [change] = await office.call('pb.job.change', 'read', [[result.id], ['employee_id', 'state', 'new_wage', 'effective_date']]);
    const [current] = await office.call('hr.contract', 'read', [[contract], ['employee_id', 'wage']]);
    return change.employee_id[0] === current.employee_id[0] && current.wage === 18000000
      && change.state === 'scheduled' && change.new_wage === 19000000 && change.effective_date === date;
  });
}
module.exports = { meta, run };
