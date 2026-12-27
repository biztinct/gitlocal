const assert = require('node:assert/strict');
const { people, isoDate } = require('./common');
const { words } = require('../office');

const meta = {
  key: 'office.add-an-employee', group: 'Back office', set: 5, role: 'office', shape: 'wide',
  login: people.hr.login, pages: ['/bizapp/add-employee', 'People > Employees > Add employee'],
  ready: '[data-coach="nh-step-who"] #pbnh-f-name',
  title: words('Add a new employee', 'Thêm nhân viên mới', 'Tambahkan karyawan baru'),
  ask: words(['add an employee', 'new hire', 'create an employee record'],
    ['thêm nhân viên', 'người mới vào làm', 'tạo hồ sơ nhân viên'],
    ['tambah karyawan', 'karyawan baru', 'buat data karyawan']),
};

async function run(kit, { t }) {
  const { page, office } = kit;
  const say = (en, vi, id, chapter) => kit.step(words(en, vi, id), { chapter });
  const field = key => page.locator('#pbnh-f-' + key);
  const next = page.locator('.pbgs-stage > .pbgs-nav > button.pbgs-btn--pri');
  const name = 'Linh Vu';
  const team = t('Sales', 'Kinh doanh', 'Penjualan');
  const job = t('Sales assistant', 'Trợ lý kinh doanh', 'Asisten penjualan');

  await say('Enter the full name as it appears on the identity card.',
    'Nhập họ và tên đúng như trên giấy tờ tùy thân.',
    'Masukkan nama lengkap sesuai kartu identitas.',
    words('Enter the name and first day', 'Nhập tên và ngày đầu tiên', 'Isi nama dan hari pertama'));
  await kit.fill(field('name'), name);

  await say('Check the first day of work. Linh starts today, so we can keep this date.',
    'Kiểm tra ngày đầu tiên đi làm. Linh bắt đầu hôm nay nên giữ nguyên ngày này.',
    'Periksa hari pertama kerja. Linh mulai hari ini, jadi tanggal ini sudah benar.');
  assert.equal(await kit.value(field('date_start')), isoDate());
  await kit.highlight(field('date_start'));

  const role = await office.labels(next, words('Next: role and place', 'Tiếp theo: vị trí và nơi làm việc', 'Berikutnya: peran dan tempat kerja'));
  await say(`Leave the work email blank for now. Click ${role.en}.`,
    `Tạm để trống email công việc. Bấm ${role.vi}.`,
    `Kosongkan email kerja dulu. Klik ${role.id}.`);
  assert.equal(await kit.value(field('work_email')), '');
  await kit.tap(next);

  await say('Check the country of work first. Linh works in Vietnam.',
    'Kiểm tra Quốc gia làm việc trước. Linh làm việc ở Việt Nam.',
    'Periksa Negara kerja dulu. Linh bekerja di Vietnam.',
    words('Choose the team and job', 'Chọn nhóm và công việc', 'Pilih tim dan jabatan'));
  assert.equal(await kit.value(field('payroll_country')), 'VN');
  await kit.highlight(field('payroll_country'));

  await say('Choose the team Linh is joining. Here it is Sales.',
    'Chọn nhóm Linh sẽ tham gia. Ở đây là Kinh doanh.',
    'Pilih tim Linh. Di sini kita pilih Penjualan.');
  await kit.choose(field('department_id'), team);

  await say('Choose a job from the list. For a job that is missing, choose A new job title.',
    'Chọn công việc trong danh sách. Nếu chưa có, chọn Chức danh công việc mới.',
    'Pilih jabatan dari daftar. Jika belum ada, pilih Jabatan baru.');
  await kit.choose(field('job_id'), t('A new job title…', 'Chức danh công việc mới…', 'Jabatan baru…'));

  await say('Type the new job title. Linh is a sales assistant.',
    'Nhập chức danh công việc mới. Linh là trợ lý kinh doanh.',
    'Ketik jabatan baru. Linh adalah asisten penjualan.');
  await kit.fill(field('job_title'), job);

  const pay = await office.labels(next, words('Next: contract and pay', 'Tiếp theo: hợp đồng và lương', 'Berikutnya: kontrak dan gaji'));
  await say(`Click ${pay.en}.`,
    `Bấm ${pay.vi}.`,
    `Klik ${pay.id}.`,
    words('Enter contract and pay', 'Nhập hợp đồng và lương', 'Isi kontrak dan gaji'));
  await kit.tap(next);

  await say('Enter the agreed monthly wage. Here it is eighteen million dong.',
    'Nhập lương tháng đã thỏa thuận. Ở đây là mười tám triệu đồng.',
    'Masukkan gaji bulanan yang disepakati. Di sini delapan belas juta dong.');
  const wage = page.locator('[data-coach="nh-step-pay"] .pbpb-box--head input');
  await kit.fill(wage, '18000000');
  await wage.press('Tab');

  await say('Check the contract type. Linh has a permanent contract.',
    'Kiểm tra loại hợp đồng. Linh có hợp đồng không xác định thời hạn.',
    'Periksa jenis kontrak. Linh memiliki kontrak tetap.');
  const permanent = page.getByRole('radio', { name: t('Permanent', 'Không xác định thời hạn', 'Tetap'), exact: true });
  assert.equal(await permanent.getAttribute('aria-checked'), 'true');
  await kit.highlight(permanent);

  // stepList puts Welcome sixth. The rail exposes no step key, so confirm
  // the destination by its screen anchor after using the real rail button.
  const welcomeStep = page.locator('[data-coach="nh-rail"] button.pbgs-step').nth(5);
  const title = await office.labels(welcomeStep.locator('.pbgs-step-t b'),
    words('Welcome and first day', 'Chào đón và ngày đầu', 'Sambutan dan hari pertama'));
  await say(`Open ${title.en}. Leave sign-in set to Not yet.`,
    `Mở ${title.vi}. Giữ lựa chọn Chưa ở mục đăng nhập.`,
    `Buka ${title.id}. Biarkan pilihan masuk di Belum.`,
    words('Choose the welcome options', 'Chọn cách chào đón', 'Pilih pengaturan sambutan'));
  await kit.tap(welcomeStep);
  const welcome = page.locator('[data-coach="nh-step-welcome"]');
  const later = welcome.getByRole('radio', { name: t('Not yet', 'Chưa', 'Belum'), exact: true });
  await kit.highlight(later);
  assert.equal(await later.getAttribute('aria-checked'), 'true', 'Expected sign-in to be deferred');

  await say('To print the letter later, turn off Prepare the contract letter.',
    'Để in thư sau, tắt Chuẩn bị thư hợp đồng.',
    'Untuk mencetak surat nanti, matikan Siapkan surat kontrak.');
  const letter = welcome.getByRole('switch', {
    name: t('Prepare the contract letter', 'Chuẩn bị thư hợp đồng', 'Siapkan surat kontrak'), exact: true,
  });
  assert.equal(await letter.getAttribute('aria-checked'), 'true', 'Expected the letter option to start on');
  await kit.tap(letter);
  await letter.and(page.locator('[aria-checked="false"]')).waitFor({ state: 'visible' });

  const check = await office.labels(next, words('Next: check and add', 'Tiếp theo: kiểm tra và thêm', 'Berikutnya: periksa dan tambahkan'));
  await say(`Click ${check.en}.`,
    `Bấm ${check.vi}.`,
    `Klik ${check.id}.`);
  await kit.tap(next);

  await say('Read the details again. Use Change beside any line that needs fixing.',
    'Đọc lại thông tin. Bấm Đổi bên cạnh dòng cần sửa.',
    'Baca lagi datanya. Klik Ubah di samping baris yang perlu diperbaiki.');
  const review = page.locator('[data-coach="nh-step-check"] .pbnh-check');
  await kit.highlight(review.filter({ has: page.getByText(name, { exact: true }) }));
  await kit.highlight(review.filter({ hasText: job }).filter({ hasText: team }));
  assert.equal(await kit.text(page.locator('.pbnh-pvpaid.is-set > b')), 'Sunrise monthly pay');

  await say('Here you can add the person straight away. Click Add Linh.',
    'Ở đây bạn có thể thêm nhân viên ngay. Bấm Thêm Linh.',
    'Di sini Anda bisa langsung menambahkan karyawan. Klik Tambahkan Linh.',
    words('Add the employee', 'Thêm nhân viên', 'Tambahkan karyawan'));
  const send = page.locator('button[data-coach="nh-send"]');
  await send.waitFor();
  assert.equal(await kit.text(send), t('Add Linh', 'Thêm Linh', 'Tambahkan Linh'));
  if (!await send.isEnabled()) assert.fail(await kit.text(page.locator('.pbnh-launch-t')));
  const result = await office.action('pb.new.hire', 'send', () => kit.tap(send));
  assert.ok(result.applied && result.employee_id && result.contract_id, result.message || 'Hire was not applied');
  const done = page.locator('.pbnh-done[role="status"]');
  await done.waitFor();

  await say('Check the name in the confirmation. Linh now has an employee record and a contract.',
    'Kiểm tra tên trong thông báo. Linh đã có hồ sơ nhân viên và hợp đồng.',
    'Periksa nama di konfirmasi. Data karyawan dan kontrak Linh sudah dibuat.');
  await kit.highlight(done.locator('h1'), 900, { pointAt: done.locator('.pbnh-tick') });
  await say('There is no welcome link yet. Set up Linh’s sign-in later in Access.',
    'Chưa có đường dẫn chào mừng. Hãy tạo tài khoản cho Linh sau trong Quyền truy cập.',
    'Belum ada tautan sambutan. Buat akun masuk Linh nanti di Akses.');
  const alerts = done.locator('[role="alert"]');
  const matched = await kit.check('Confirmation and saved employee match the new hire', async () => {
    assert.equal(await kit.text(done.locator('h1')), t('Linh Vu is added', 'Đã thêm Linh Vu', 'Linh Vu ditambahkan'));
    return verifyHire(office, result, name, team, await alerts.allInnerTexts(), t);
  });
  if (matched) await kit.highlight(alerts);
}

async function verifyHire(office, result, name, team, alerts, t) {
  const rows = await office.call('hr.employee', 'search_read', [[['name', '=', name]]],
    { fields: ['name', 'department_id', 'payroll_country', 'user_id'], limit: 2 });
  assert.deepEqual(rows.map(row => row.id), [result.employee_id], 'Expected only the employee returned by Add');
  assert.equal(rows[0].name, name);
  assert.equal(rows[0].department_id[1], team);
  assert.equal(rows[0].payroll_country, 'VN');
  assert.equal(rows[0].user_id, false, 'Linh should have no sign-in yet');
  const contracts = await office.call('hr.contract', 'search_read', [[['employee_id', '=', result.employee_id]]],
    { fields: ['employee_id', 'state', 'date_start', 'wage'], limit: 2 });
  assert.deepEqual(contracts.map(row => row.id), [result.contract_id], 'Expected only the contract returned by Add');
  const [contract] = contracts;
  assert.equal(contract.employee_id[0], result.employee_id);
  assert.equal(contract.state, 'open');
  assert.equal(contract.date_start, isoDate());
  assert.equal(contract.wage, 18000000);

  // StepCheck renders one alert for each unsuccessful follow-up. With
  // sign-in set to Not yet, the invite must explain why there is no link.
  const notice = t(
    'No welcome link: Linh has no sign-in yet. Once one is made in Access, these are waiting for them on My Payobook.',
    'Không có đường dẫn chào mừng: Linh chưa có tài khoản đăng nhập. Khi tài khoản được tạo trong Quyền truy cập, các mục này sẽ chờ họ trên My Payobook.',
    'Tidak ada tautan sambutan: Linh belum memiliki akun masuk. Setelah akun dibuat di Akses, semua ini akan menunggunya di My Payobook.');
  const legs = result.result.legs;
  assert.ok(legs.some(leg => leg.key === 'asks' && leg.ok), 'Expected joining details to be requested');
  assert.ok(!legs.some(leg => ['letter', 'login'].includes(leg.key)), 'Letter and sign-in were deferred');
  assert.deepEqual(legs.filter(leg => !leg.ok), [{ key: 'invite', ok: false, message: notice }]);
  assert.deepEqual(alerts.map(text => text.replace(/\s+/g, ' ').trim()), [notice]);
  return true;
}

module.exports = { meta, run, verifyHire };
