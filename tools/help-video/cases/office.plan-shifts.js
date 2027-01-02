const assert = require('node:assert/strict');
const { story, workforce, cues, words } = require('../office-story');
const { nextWeekday } = require('./common');

const meta = story('plan-shifts', workforce('schedule', 'Schedule', '.pbsc-tools .pbsc-counts'),
  words('Plan and publish next week’s shifts', 'Xếp và công khai ca làm tuần tới', 'Atur dan terbitkan jadwal sif minggu depan'),
  words(['plan shifts', 'publish the roster', 'assign shifts'], ['xếp ca', 'công khai lịch ca', 'phân ca'],
    ['atur jadwal sif', 'terbitkan jadwal kerja', 'buat jadwal shift']));

// The roster takes several seconds to settle between clicks. Count that
// time toward the pace while preserving the full caption and voice minimum.
meta.readingFloor = 3500;

async function run(kit, { t }) {
  const { page, office } = kit;
  const { say } = cues(kit);
  const model = 'hr.shift.planning.grid';
  const monday = nextWeekday(1);
  const team = ['Lan Nguyen', 'Minh Tran', 'Mai Le'];
  const week = page.locator('.pbsc-seg__b[aria-selected=true]');
  assert.equal(await kit.text(week), t('Week', 'Tuần'));
  await kit.step(words('In {ui:Week} view, go to next week.', 'Trong chế độ {ui:Tuần}, chuyển sang tuần tới.',
    'Di tampilan {ui:Week}, buka minggu depan.'), { chapter: words('Choose the week', 'Chọn tuần', 'Pilih minggu') });
  const next = page.locator('.pbms-ctx .wfctx-week button.wfctx-nav:not(:has(.wfctx-flip))');
  const roster = await office.action(model, 'get_schedule_data', () => kit.tap(next, { also: [week] }),
    ([start]) => start === monday);
  assert.equal(roster.week_start, monday);
  const counts = page.locator('.pbsc-counts');
  await office.settle(counts);
  assert.equal(await kit.text(counts.locator('b').first()), '0');
  assert.equal(await kit.text(page.locator('.pbsc-date-scroll > span').first()), monday);
  const cell = name => page.locator('.pbsc-emp:has(.n:text-is("' + name + '")) + .pbsc-cell');
  const captions = [
    words('Click Monday beside Lan Nguyen.', 'Bấm ô thứ Hai cạnh Lan Nguyen.', 'Klik hari Senin di sebelah Lan Nguyen.'),
    words('Click Monday for Minh Tran too.', 'Bấm ô thứ Hai của Minh Tran.', 'Klik hari Senin untuk Minh Tran juga.'),
    words('Now select Monday for Mai Le.', 'Tiếp theo, chọn thứ Hai cho Mai Le.', 'Sekarang pilih Senin untuk Mai Le.'),
  ];
  for (const [i, name] of team.entries()) {
    await say(cell(name), captions[i], i === 0 ? words('Add the shifts', 'Thêm ca', 'Tambah sif') : undefined, true);
    const template = page.locator('button.pbsc-tmpl').filter({ hasText: t('Sales', 'Kinh doanh') });
    await kit.step(i === 0 ? words('Choose {ui:Sales}, eight to five.', 'Chọn ca {ui:Kinh doanh} từ tám giờ đến năm giờ.',
      'Pilih {ui:Sales}, pukul delapan sampai lima.')
      : i === 1 ? words('Give Minh the same shift.', 'Chọn cùng ca cho Minh.', 'Pilih sif yang sama untuk Minh.')
        : words('Check the hours and add Mai’s shift.', 'Kiểm tra giờ và thêm ca của Mai.', 'Periksa jam dan tambahkan sif Mai.'));
    await office.action(model, 'quick_create_shift', () => kit.tap(template));
    await cell(name).locator('.pbsc-card.is-draft').waitFor();
  }
  const publish = page.locator('.pbsc-tools button.primary');
  assert.equal(await kit.text(publish.locator('.pbsc-badge')), '3');
  assert.equal(await page.locator('.pbsc-card.is-conflict').count(), 0);
  await kit.step(words('Check the three drafts. Click {ui:Publish}.', 'Kiểm tra ba ca nháp. Bấm {ui:Công khai}.',
    'Periksa tiga draf. Klik {ui:Publish}.'), { chapter: words('Publish the roster', 'Công khai lịch ca', 'Terbitkan jadwal') });
  const result = await office.action(model, 'publish_shifts_notified', () => kit.tap(publish, { also: [counts] }));
  assert.deepEqual([result.published, result.portal, result.no_channel], [3, 3, 0]);
  for (const name of team) await cell(name).locator('.pbsc-card.is-published').waitFor();
  await say(counts, words('Staff can now confirm all three shifts in My Payobook.',
    'Nhân viên có thể xác nhận ba ca trong My Payobook.',
    'Staf bisa mengonfirmasi ketiga sif di My Payobook.'));
  await kit.check('All three Monday shifts are published and awaiting confirmation', async () => {
    const rows = await office.call('hr.shift.planning', 'search_read', [[['date', '=', monday]]],
      { fields: ['employee_id', 'state', 'planned_hours', 'ack_state'] });
    assert.deepEqual(rows.map(r => r.employee_id[1]).sort(), team.slice().sort());
    return rows.every(r => r.state === 'published' && r.planned_hours === 8 && r.ack_state === 'pending');
  });
}
module.exports = { meta, run };
