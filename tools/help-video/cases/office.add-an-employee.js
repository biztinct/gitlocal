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

  assert.equal(await kit.value(field('date_start')), isoDate());
  assert.equal(await kit.value(field('work_email')), '');
  const role = await office.labels(next, words('Next: role and place', 'Tiếp theo: vị trí và nơi làm việc', 'Berikutnya: peran dan tempat kerja'));
  await say(`Linh starts today. Click ${role.en}.`,
    `Linh bắt đầu hôm nay. Bấm ${role.vi}.`,
    `Linh mulai hari ini. Klik ${role.id}.`);
  await kit.tap(next);

  assert.equal(await kit.value(field('payroll_country')), 'VN');
  await say('Choose Sales as Linh’s team.',
    'Chọn nhóm Kinh doanh cho Linh.',
    'Pilih Penjualan sebagai tim Linh.',
    words('Choose the team and job', 'Chọn nhóm và công việc', 'Pilih tim dan jabatan'));
  await kit.choose(field('department_id'), team);

  await say('If the job is missing, choose A new job title.',
    'Nếu chưa có công việc này, chọn Chức danh công việc mới.',
    'Jika jabatannya belum ada, pilih Jabatan baru.');
  await kit.choose(field('job_id'), t('A new job title…', 'Chức danh công việc mới…', 'Jabatan baru…'));

  await say('Type the new job title. Linh is a sales assistant.',
    'Nhập chức danh công việc mới. Linh là trợ lý kinh doanh.',
    'Ketik jabatan baru. Linh adalah asisten penjualan.');
  await kit.fill(field('job_title'), job);

  const pay = await office.labels(next, words('Next: contract and pay', 'Tiếp theo: hợp đồng và lương', 'Berikutnya: kontrak dan gaji'));
  await say(`With the team and job filled in, click ${pay.en}.`,
    `Sau khi nhập nhóm và công việc, bấm ${pay.vi}.`,
    `Setelah mengisi tim dan jabatan, klik ${pay.id}.`,
    words('Enter contract and pay', 'Nhập hợp đồng và lương', 'Isi kontrak dan gaji'));
  await kit.tap(next);

  await say('Enter the agreed monthly wage. Here it is eighteen million dong.',
    'Nhập lương tháng đã thỏa thuận. Ở đây là mười tám triệu đồng.',
    'Masukkan gaji bulanan yang disepakati. Di sini delapan belas juta dong.');
  const wage = page.locator('[data-coach="nh-step-pay"] .pbpb-box--head input');
  await kit.fill(wage, '18000000');
  await wage.blur();

  const permanent = page.getByRole('radio', { name: t('Permanent', 'Không xác định thời hạn', 'Tetap'), exact: true });
  assert.equal(await permanent.getAttribute('aria-checked'), 'true');

  // stepList puts Welcome sixth. The rail exposes no step key, so confirm
  // the destination by its screen anchor after using the real rail button.
  const welcomeStep = page.locator('[data-coach="nh-rail"] button.pbgs-step').nth(5);
  const title = await office.labels(welcomeStep.locator('.pbgs-step-t b'),
    words('Welcome and first day', 'Chào đón và ngày đầu', 'Sambutan dan hari pertama'));
  await say(`Open ${title.en}. Leave sign-in set to Not yet.`,
    `Mở ${title.vi}. Giữ lựa chọn Chưa ở mục đăng nhập.`,
    `Buka ${title.id}. Biarkan pilihan akun masuk tetap di Belum.`,
    words('Choose the welcome options', 'Chọn cách chào đón', 'Pilih pengaturan sambutan'));
  await kit.tap(welcomeStep);
  const welcome = page.locator('[data-coach="nh-step-welcome"]');
  const later = welcome.getByRole('radio', { name: t('Not yet', 'Chưa', 'Belum'), exact: true });
  await office.settle(later);
  assert.equal(await later.getAttribute('aria-checked'), 'true', 'Expected sign-in to be deferred');

  await say('To print the letter later, turn off Prepare the contract letter.',
    'Để in thư sau, tắt Chuẩn bị thư hợp đồng.',
    'Untuk mencetak surat nanti, matikan Siapkan surat kontrak.');
  const letter = welcome.getByRole('switch', {
    name: t('Prepare the contract letter', 'Chuẩn bị thư hợp đồng', 'Siapkan surat kontrak'), exact: true,
  });
  assert.equal(await letter.getAttribute('aria-checked'), 'true', 'Expected the letter option to start on');
  await kit.tap(letter, { also: [letter.locator('..').locator('.pbnh-row-t > b')] });
  await letter.and(page.locator('[aria-checked="false"]')).waitFor({ state: 'visible' });

  const check = await office.labels(next, words('Next: check and add', 'Tiếp theo: kiểm tra và thêm', 'Berikutnya: periksa dan tambahkan'));
  await say(`With the letter turned off, click ${check.en}.`,
    `Sau khi tắt tùy chọn tạo thư, bấm ${check.vi}.`,
    `Setelah menonaktifkan surat, klik ${check.id}.`);
  await kit.tap(next);

  await say('Read the details again. Use Change beside any line that needs fixing.',
    'Đọc lại thông tin. Bấm Đổi bên cạnh dòng cần sửa.',
    'Baca lagi datanya. Klik Ubah di samping baris yang perlu diperbaiki.');
  const review = page.locator('[data-coach="nh-step-check"] .pbnh-check');
  await kit.highlight(review.filter({ has: page.getByText(name, { exact: true }) }), {
    also: [review.filter({ hasText: job }).filter({ hasText: team })],
  });
  assert.equal(await kit.text(page.locator('.pbnh-pvpaid.is-set > b')), 'Sunrise monthly pay');

  await say('No approval is needed here, so the person is added straight away.',
    'Ở đây không cần phê duyệt nên nhân viên được thêm ngay.',
    'Di sini tidak perlu persetujuan, jadi karyawan langsung ditambahkan.',
    words('Add the employee', 'Thêm nhân viên', 'Tambahkan karyawan'));
  const send = page.locator('button[data-coach="nh-send"]');
  await send.waitFor();
  assert.equal(await kit.text(send), t('Add Linh', 'Thêm Linh', 'Tambahkan Linh'));
  if (!await send.isEnabled()) assert.fail(await kit.text(page.locator('.pbnh-launch-t')));
  const result = await office.action('pb.new.hire', 'send', () => kit.tap(send));
  assert.ok(result.applied && result.employee_id && result.contract_id, result.message || 'Hire was not applied');
  const done = page.locator('.pbnh-done[role="status"]');
  await done.waitFor();

  await say('Linh is added without a sign-in. Set one up later in Access.',
    'Đã thêm Linh. Sau này, hãy tạo tài khoản cho Linh trong Quyền truy cập.',
    'Linh sudah ditambahkan tanpa akun masuk. Buat akunnya nanti di Akses.');
  const confirmation = done.locator('h1');
  const alerts = done.locator('[role="alert"]');
  await kit.highlight(confirmation, { also: [alerts] });
  await kit.check('Confirmation and saved employee match the new hire', async () => {
    assert.equal(await kit.text(confirmation), t('Linh Vu is added', 'Đã thêm Linh Vu', 'Linh Vu ditambahkan'));
    return verifyHire(office, result, name, team, await alerts.allInnerTexts(), t);
  });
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
