const { guide, words: w } = require('../hiring-story');

const meta = guide('ask-for-a-hiring-request', 'roles',
  w("Ask to hire someone for your team", "Đề xuất tuyển người cho nhóm", "Ajukan permintaan rekrutmen untuk tim"),
  w(["raise a hiring request", "ask to hire someone", "ask for a new hire", "I want to hire someone", "I need a new person for my team"],
    ["đề xuất tuyển dụng", "yêu cầu tuyển thêm người", "tôi cần tuyển thêm người"],
    ["ajukan permintaan rekrutmen", "minta tambahan staf", "saya butuh karyawan baru"]));

async function run(kit, { t }) {
  const { field, start, enter, next, choose, finish } = require('../hiring-studio').studio(kit, t);
  const title = t('Sales planner', 'Nhân viên kế hoạch kinh doanh', 'Perencana penjualan');
  await start(meta, title);
  await enter(field('pb_role_level'), t('Junior', 'Mới vào nghề', 'Pemula'),
    w('Enter the level of experience needed.', 'Nhập mức kinh nghiệm cần có.', 'Isi tingkat pengalaman yang dibutuhkan.'));
  await enter(field('requirements'), t('Plan stock for each shop.', 'Lên kế hoạch hàng cho từng cửa hàng.', 'Rencanakan stok tiap toko.'),
    w('Describe one skill the person needs.', 'Nêu một kỹ năng cần có.', 'Tuliskan satu keterampilan yang diperlukan.'));
  await next(w('Choose @ to add the cost.', 'Chọn @ để nhập chi phí.', 'Pilih @ untuk mengisi biaya.'));
  await enter(field('budget_cost').locator('input'), '216000000',
    w('Enter the expected cost for a whole year.', 'Nhập chi phí dự kiến cho cả năm.', 'Isi perkiraan biaya setahun penuh.'),
    w('Plan the cost and timing', 'Dự tính chi phí và thời gian', 'Rencanakan biaya dan waktu'));
  await enter(field('pb_target_close_date'), require('./common').isoDate(30),
    w('Set the date you need someone by.', 'Chọn ngày cần có người.', 'Tentukan kapan staf baru dibutuhkan.'));
  await next(w('Choose @ to plan the interview.', 'Chọn @ để lên lịch trao đổi.', 'Pilih @ untuk merencanakan wawancara.'));
  await choose('iv_person_0', 'Hoa Pham', w('Choose Hoa Pham to interview candidates.',
    'Chọn Hoa Pham để phỏng vấn ứng viên.', 'Pilih Hoa Pham untuk mewawancarai kandidat.'),
  w('Plan the interview', 'Lên kế hoạch phỏng vấn', 'Rencanakan wawancara'));
  await enter(field('iv_focus_0'), t('Stock planning', 'Lập kế hoạch tồn kho', 'Perencanaan stok'),
    w('Say what Hoa should check.', 'Nêu điều Hoa cần đánh giá.', 'Tulis hal yang perlu dinilai Hoa.'));
  await next(w('Choose @ to review the request.', 'Chọn @ để xem lại đề xuất.', 'Pilih @ untuk meninjau permintaan.'));
  await finish(title, true);
}
module.exports = { meta, run };
