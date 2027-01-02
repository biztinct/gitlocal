const assert = require('node:assert/strict');
const { guide, scene, words: w, roster } = require('../people-story');

const meta = guide('find-someone', 'employees', 'Employees', roster + ':has-text("Lan Nguyen")',
  w('Find someone and check what payroll needs', 'Tìm nhân viên và xem thông tin còn thiếu để tính lương',
    'Cari karyawan dan periksa data yang diperlukan untuk penggajian'),
  w(['find an employee', 'check payroll readiness'], ['tìm nhân viên', 'xem thông tin tính lương còn thiếu'],
    ['cari karyawan', 'periksa kesiapan penggajian']));

async function run(kit) {
  const { at, show, tap, person, office } = scene(kit);
  const name = 'Lan Nguyen', card = person(name);
  const search = at('.pbf-search input:visible');
  await show(search, w('Start in {ui:Employees}. You can search by name, email, job or team.',
    'Trong {ui:Nhân viên}, bạn có thể tìm theo tên, email, chức danh hoặc nhóm.',
    'Di {ui:Employees}, cari berdasarkan nama, email, jabatan atau tim.'), w('Find Lan', 'Tìm Lan', 'Cari Lan'));
  const result = await office.action('pb.people', 'get_roster_page', () => search.fill(name),
    (_, kw) => kw.search === name);
  assert.equal(result.total, 1);
  const [row] = result.rows;
  assert.deepEqual([row.name, row.state, row.ready, row.bank], [name, 'open', false, false]);
  await at(roster).nth(1).waitFor({ state: 'detached' });
  await card.waitFor();
  await show(card.locator('.jb'), w('We searched for Lan Nguyen. Check her job and team to avoid a mix-up.',
    'Ta vừa tìm Lan Nguyen. Xem chức danh và nhóm để tránh nhầm người.',
    'Kita mencari Lan Nguyen. Periksa jabatan dan tim agar orangnya tepat.'));
  await show(card.locator('.ppl-meta .pbim-badge'), w('Her contract is running. That is one of the two payroll checks here.',
    'Hợp đồng của Lan đang có hiệu lực. Đây là một trong hai mục cần kiểm tra.',
    'Kontrak Lan aktif. Itu satu dari dua pemeriksaan di sini.'), w('Read the warning', 'Xem cảnh báo', 'Baca peringatan'));
  await show(card.locator('.ppl-ready .no'), w('The warning means something is still missing. Check the bank details next.',
    'Biểu tượng cảnh báo cho biết còn thiếu thông tin. Hãy kiểm tra ngân hàng.',
    'Tanda peringatan berarti ada data yang kurang. Periksa rekening bank.'));
  const data = await office.action('pb.people', 'get_employee_360', () => tap(card.locator('.nm'),
    w('Open Lan’s name to see her profile.', 'Chọn tên Lan để mở hồ sơ.', 'Pilih nama Lan untuk membuka profilnya.')),
  ([id]) => id === row.id);
  await show('.pev-head-tx h2', w('Check the name again before asking for personal information.',
    'Kiểm tra lại tên trước khi hỏi thông tin cá nhân.', 'Periksa kembali nama sebelum meminta data pribadi.'),
  w('Follow up', 'Bổ sung thông tin', 'Tindak lanjut'));
  await show(at('.pev-grid .v').filter({ hasText: 'Minh Tran' }), w('Minh Tran is her manager. Check with him if you need help reaching Lan.',
    'Minh Tran quản lý Lan. Nếu khó liên hệ với Lan, hãy hỏi Minh.', 'Minh Tran adalah atasannya. Hubungi Minh jika Lan sulit dihubungi.'));
  await show('.pev-stats .pev-stat:first-child.off', w('Lan’s bank details are missing. Ask her to provide them securely.',
    'Lan còn thiếu thông tin ngân hàng. Đề nghị Lan gửi qua kênh bảo mật.',
    'Data bank Lan belum ada. Minta Lan mengirimnya lewat saluran aman.'));
  await show(at('.pev-stat').last(), w('Check tax and insurance separately. Come back after the details are saved.',
    'Kiểm tra riêng thuế và bảo hiểm. Xem lại sau khi lưu thông tin.',
    'Periksa pajak dan asuransi secara terpisah. Cek lagi setelah data disimpan.'));
  await kit.check('The warning matches the same employee’s record', async () =>
    data.profile.id === row.id && data.profile.manager === 'Minh Tran' && !data.profile.statutory.bank
      && data.profile.contract.state === 'open' && data.profile.contract.id === row.contract_id);
}
module.exports = { meta, run };
