const { guide, words: w } = require('../hiring-story');

const meta = guide('open-a-role', 'roles',
  w("Open a new role", "Mở vị trí tuyển dụng mới", "Buka posisi baru"),
  w(["open a role", "create a vacancy", "create a job opening"], ["mở vị trí tuyển dụng", "tạo vị trí mới"], ["buka posisi", "buat lowongan baru"]));

async function run(kit, { t }) {
  const { tap, click, start, next, choose, finish } = require('../hiring-studio').studio(kit, t);
  const title = t('Sales trainer', 'Chuyên viên đào tạo bán hàng', 'Pelatih penjualan');
  await start(meta, title);
  await next(w('Choose @ to decide who will make the request.',
    'Chọn @ để chọn người đề xuất.', 'Pilih @ untuk menentukan pemohon.'));
  await tap('.pbgs-choice:has(.pbgs-usual)', w('Ask the hiring manager to complete the request.',
    'Đề nghị quản lý tuyển dụng hoàn tất đề xuất.', 'Minta manajer perekrut melengkapi permintaan.'),
  w('Choose the hiring team', 'Chọn nhóm tuyển dụng', 'Pilih tim rekrutmen'), { keyboard: true });
  await choose('requested_by_id', 'Minh Tran', w('Choose Minh Tran as the hiring manager.',
    'Chọn Minh Tran làm quản lý tuyển dụng.', 'Pilih Minh Tran sebagai manajer perekrut.'));
  await next(w('Choose @ to check the team.', 'Chọn @ để kiểm tra nhóm.', 'Pilih @ untuk memeriksa tim.'));
  await click('.pbor-usual', w('Choose @ to review the suggested settings.',
    'Chọn @ để xem lại thiết lập đề xuất.', 'Pilih @ untuk meninjau pengaturan yang disarankan.'), undefined, { captionTop: true });
  await finish(title, false);
}
module.exports = { meta, run };
