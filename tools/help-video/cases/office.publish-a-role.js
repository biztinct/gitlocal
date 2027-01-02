const assert = require('node:assert/strict');
const { guide, scene, words: w } = require('../hiring-story');

const meta = guide('publish-a-role', 'roles',
  w("Publish a role on the careers page", "Đăng tin trên trang tuyển dụng", "Tayangkan lowongan di halaman karier"),
  w(["publish a role", "post a vacancy", "put the job on our careers site"], ["đăng tin tuyển dụng", "đăng vị trí tuyển dụng"], ["terbitkan lowongan", "pasang lowongan"]));

async function run(kit, { t }) {
  const { at, show, click, act, role, read } = scene(kit);
  const job = await role();
  await show('.pbhr-role-h1', w('Check the job and location before making the advert public.',
    'Kiểm tra vị trí và địa điểm trước khi đăng tin.', 'Periksa posisi dan lokasi sebelum memasang iklan.'), undefined, { text: true });
  await click('[data-coach=hb-publish]', w('Choose @ to see where the advert can appear.',
    'Chọn @ để xem các nơi có thể đăng tin.', 'Pilih @ untuk melihat pilihan tempat memasang iklan.'));
  const sheet = at('.pbhr-p7-sheet'), row = sheet.locator('.pbhr-p7-row[data-key=careers]');
  const before = await read('get_publish_panel', job.id);
  assert.ok(!before.on_page && !before.confidential && before.has_job);
  await show(row.locator('.pbhr-p7-name'), w('Find your company’s own careers page.',
    'Tìm trang tuyển dụng của công ty.', 'Cari halaman karier perusahaan sendiri.'),
  w('Choose the careers page', 'Chọn trang tuyển dụng', 'Pilih halaman karier'));
  const state = row.locator('.pbhr-p7-state');
  await show(state.filter({ hasText: before.rows.find(r => r.kind === 'careers').state_label }),
    w('This role is still unpublished.', 'Vị trí này chưa được đăng.', 'Lowongan ini belum tayang.'));
  await show(row.locator('.pbhr-p7-note'), w('The job links will work once the advert is on the page.',
    'Các liên kết sẽ hoạt động khi tin được đăng.', 'Tautan lowongan akan berfungsi setelah iklan tayang.'));
  const saved = await act('p7_publish', () => click(row.locator('.pbhr-p7-acts button.primary'),
    w('Choose @ on this practice site.', 'Chọn @ trên trang thực hành.',
      'Pilih @. Hanya di situs latihan.'), undefined, { keyboard: false }));
  assert.equal(saved.id, job.id);
  const after = await read('get_publish_panel', job.id);
  const careers = after.rows.find(r => r.kind === 'careers');
  const link = row.locator('.pbhr-p7-acts a');
  await show(link, w('A link to the job page now appears here.',
    'Liên kết đến trang việc làm đã hiện ở đây.', 'Tautan ke halaman lowongan kini muncul di sini.'),
  w('Check the listing', 'Kiểm tra tin đã đăng', 'Periksa iklan'));
  await show(state.filter({ hasText: careers.state_label }), w('The status confirms the advert is on the careers page.',
    'Trạng thái xác nhận tin đã lên trang tuyển dụng.', 'Status menunjukkan iklan sudah tayang di halaman karier.'));
  await kit.check('Published on the careers page with the saved page link', async () =>
    after.on_page && careers.live && !!careers.link && await link.getAttribute('href') === careers.link &&
    after.rows.every(r => r.kind === 'careers' || r.live === before.rows.find(old => old.id === r.id)?.live));
}
module.exports = { meta, run };
