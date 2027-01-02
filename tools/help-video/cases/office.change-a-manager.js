const assert = require('node:assert/strict');
const { guide, scene, words: w, chart, side } = require('../people-story');

const meta = guide('change-a-manager', 'orgchart', 'Org chart > Change manager', chart,
  w('Give someone a new manager', 'Đổi người quản lý cho nhân viên', 'Ganti atasan karyawan'),
  w(['change a manager', 'give someone a new manager'], ['đổi quản lý', 'thay người quản lý'],
    ['ganti atasan', 'ubah manajer karyawan']));

async function run(kit) {
  const { at, show, tap, click, jump, office } = scene(kit);
  const staff = () => office.call('hr.employee', 'search_read',
    [[['name', 'in', ['Lan Nguyen', 'Hoa Pham', 'Mai Le']]], ['name', 'parent_id']]);
  const before = await staff(), lan = before.find(r => r.name === 'Lan Nguyen'), hoa = before.find(r => r.name === 'Hoa Pham');
  assert.equal(lan.parent_id[1], 'Minh Tran');
  await jump(lan.name, w('Check the current manager', 'Xem quản lý hiện tại', 'Periksa atasan saat ini'));
  const chain = at(side + ' .chain button');
  await show(chain.filter({ hasText: 'Minh Tran' }), w('Lan reports to Minh today. We are moving just Lan to Hoa’s team.',
    'Lan đang báo cáo cho Minh. Ta chỉ chuyển Lan sang nhóm của Hoa.',
    'Lan saat ini melapor kepada Minh. Hanya Lan yang akan pindah ke tim Hoa.'));
  await click(side + ' .sf:not(.pbjc-ocdoor) button:nth-child(2)', w('Choose @ in Lan’s panel.',
    'Chọn @ trong khung của Lan.', 'Pilih @ di panel Lan.'), w('Choose a manager', 'Chọn quản lý', 'Pilih atasan'));
  const field = at('.pboc-dlg .field input');
  await field.fill(hoa.name);
  const match = at('.pboc-dlg .picker .pboc-rep:visible').filter({ hasText: hoa.name });
  await match.waitFor();
  await show(field, w('Search for the new manager by name or job title.',
    'Tìm quản lý mới theo tên hoặc chức danh.', 'Cari atasan baru berdasarkan nama atau jabatan.'));
  await tap(match, w('Choose Hoa Pham. Check the job under the name.',
    'Chọn Hoa Pham. Kiểm tra chức danh dưới tên.', 'Pilih Hoa Pham. Periksa jabatan di bawah namanya.'));
  await at('.pboc-dlg .picker .pboc-rep.on').filter({ hasText: hoa.name }).waitFor();
  const primary = '.pboc-dlg .df button.primary:enabled';
  await click(primary, w('Choose @ to review the move.', 'Chọn @ để xem lại thay đổi.', 'Pilih @ untuk meninjau perpindahan.'));
  await show('.pboc-dlg:has(.impact) h3', w('Read both names. Lan will report to Hoa.',
    'Kiểm tra cả hai tên. Lan sẽ báo cáo cho Hoa.', 'Periksa kedua nama. Lan akan melapor kepada Hoa.'),
  w('Confirm the move', 'Xác nhận thay đổi', 'Konfirmasi perpindahan'));
  await show('.pboc-dlg .impact', w('Check what changes. This is the live chart, so the move takes effect now.',
    'Xem ảnh hưởng của thay đổi. Trên sơ đồ hiện tại, thay đổi có hiệu lực ngay.',
    'Periksa dampaknya. Pada bagan aktif, perpindahan langsung berlaku.'));
  const saved = await office.action('pb.orgchart', 'move', () => click(primary,
    w('Choose @ only when the change is agreed.', 'Chỉ chọn @ khi mọi người đã thống nhất.',
      'Pilih @ hanya setelah perubahan disepakati.')), ([id, manager]) => id === lan.id && manager === hoa.id);
  assert.ok(saved.ok && saved.undo);
  await at('.pboc-dlg').waitFor({ state: 'hidden' });
  const notice = at('.o_notification:visible').filter({ hasText: lan.name }).filter({ hasText: hoa.name });
  await show(notice.locator('.o_notification_buttons button'), w(
    'If you picked the wrong manager, choose {ui:Undo} now.',
    'Nếu chọn nhầm quản lý, hãy chọn {ui:Hoàn tác} ngay.',
    'Jika salah memilih atasan, segera pilih {ui:Undo}.'));
  await show(chain.filter({ hasText: hoa.name }), w('Check the line again. Hoa now appears immediately before Lan.',
    'Xem lại thứ tự. Bây giờ tên Hoa ở ngay trước Lan.', 'Periksa lagi. Nama Hoa kini tepat sebelum Lan.'));
  await notice.waitFor({ state: 'hidden', timeout: 20000 });
  await kit.check('Only Lan moved to Hoa', async () => {
    const after = await staff();
    return after.length === 3 && after.every(r => r.id === lan.id ? r.parent_id[0] === hoa.id
      : r.parent_id[0] === before.find(b => b.id === r.id).parent_id[0]);
  });
}
module.exports = { meta, run };
