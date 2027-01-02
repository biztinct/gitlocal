const assert = require('node:assert/strict');
const { guide, scene, words: w, chart, side } = require('../people-story');

const meta = guide('see-who-reports-to-whom', 'orgchart', 'Org chart', chart,
  w('See who reports to whom', 'Xem ai báo cáo cho ai', 'Lihat siapa melapor kepada siapa'),
  w(['who reports to whom', 'view the org chart'], ['xem sơ đồ tổ chức', 'ai báo cáo cho ai'],
    ['lihat bagan organisasi', 'siapa melapor ke siapa']));

async function run(kit) {
  const { at, show, tap, click, jump } = scene(kit);
  const panel = at(side), report = name => panel.locator('.pboc-rep b').filter({ hasText: name });
  const chain = name => panel.locator('.chain button').filter({ hasText: name });
  await jump('Lan Nguyen', w('Find a person', 'Tìm một người', 'Cari seseorang'));
  await show(panel.locator('.prof .nm'), w('The panel shows the selected person. Here it is Lan Nguyen.',
    'Khung bên hiển thị người đã chọn. Ở đây là Lan Nguyen.', 'Panel menampilkan orang yang dipilih, yaitu Lan Nguyen.'));
  await show(chain('Minh Tran'), w('Read the names above Lan. The last one before her is her manager, Minh.',
    'Đọc các tên trước Lan. Người ngay trước Lan là quản lý của cô ấy, Minh.',
    'Baca urutan nama sebelum Lan. Nama tepat sebelumnya adalah atasannya, Minh.'),
  w('Follow the reporting line', 'Xem cấp quản lý', 'Telusuri garis pelaporan'));
  await tap(chain('Minh Tran'), w('Select Minh to see his team.', 'Chọn Minh để xem nhóm của anh ấy.', 'Pilih Minh untuk melihat timnya.'));
  await panel.locator('.prof .nm').filter({ hasText: 'Minh Tran' }).waitFor();
  await show(report('Lan Nguyen'), w('Lan appears here because she reports directly to Minh.',
    'Lan có tên ở đây vì cô ấy báo cáo trực tiếp cho Minh.', 'Lan muncul di sini karena ia melapor langsung kepada Minh.'));
  await tap(report('Mai Le'), w('Mai also reports to Minh. Open her name to check the link from her side.',
    'Mai cũng báo cáo cho Minh. Chọn tên Mai để kiểm tra từ phía cô ấy.',
    'Mai juga melapor kepada Minh. Buka namanya untuk memeriksa dari sisi Mai.'),
  w('Check teammates', 'Xem đồng nghiệp', 'Periksa rekan setim'));
  await panel.locator('.chain .me').filter({ hasText: 'Mai Le' }).waitFor();
  await show(chain('Minh Tran'), w('Minh is also just before Mai in the line.',
    'Tên Minh cũng ở ngay trước Mai.', 'Nama Minh juga tepat sebelum Mai.'));
  await click(panel.locator('.stabs button').nth(1), w('Choose @ for people with the same manager.',
    'Chọn @ để xem người có cùng quản lý.', 'Pilih @ untuk melihat rekan dengan atasan yang sama.'));
  await panel.locator('.stabs button:nth-child(2).on').waitFor();
  await show(report('Lan Nguyen'), w('Lan is listed as a peer. You can follow any of these names in the same way.',
    'Lan là đồng nghiệp cùng cấp. Bạn có thể chọn tên khác để xem tiếp.',
    'Lan tercantum sebagai rekan setingkat. Pilih nama lain untuk menelusuri timnya.'));
  await kit.check('Mai and Lan report directly to Minh', async () => {
    const staff = await kit.office.call('hr.employee', 'search_read',
      [[['name', 'in', ['Lan Nguyen', 'Mai Le']]], ['name', 'parent_id']]);
    assert.equal(staff.length, 2);
    return staff.every(r => r.parent_id[1] === 'Minh Tran' && r.parent_id[0] === staff[0].parent_id[0]);
  });
}
module.exports = { meta, run };
