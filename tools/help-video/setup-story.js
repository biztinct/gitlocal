const { story } = require('./office-story');
const { assert, scene: officeScene, w } = require('./leave-story');
const { isoDate } = require('./cases/common');

function guide(key, action, ready, title, ask) {
  return story(key, {
    pages: ['/bizapp/action-' + action, 'Set-up > ' + title.en], ready,
    set: 12, variant: 'main', readyTimeout: 60000, readingFloor: 4500,
    browser: { serviceWorkers: 'block' },
  }, title, ask);
}

const peopleCategory = text => w('In {ui:Access Studio}, choose {ui:' + text + '} for time and attendance.',
      'Trong {ui:Quản lý quyền truy cập}, chọn {ui:' + text + '} để quản lý chấm công.',
      'Di {ui:Pengaturan akses}, pilih {ui:' + text + '} untuk mengelola absensi.');
const allPeople = all => w('Choose {ui:' + all + '} to include people without a role here.',
      'Chọn {ui:' + all + '} để thấy cả người chưa có vai trò ở đây.',
      'Pilih {ui:' + all + '} untuk melihat orang tanpa peran di sini.');
const accessLines = {
  search: w('Search for the person by name.', 'Tìm người theo tên.', 'Cari berdasarkan nama.'),
  row: w('Check the email before you open the record.',
      'Kiểm tra email trước khi mở hồ sơ.', 'Periksa email sebelum membuka data.'),
  pending: w('Sent for approval. Vy still needs to wait for a decision.',
      'Đã gửi phê duyệt. Vy cần chờ quyết định.',
      'Dikirim untuk persetujuan. Vy masih harus menunggu keputusan.'),
};

function scene(kit) {
  // Reuse the reviewed drawer, focus, scroll and pointer behaviour.
  const base = officeScene(kit);
  const { at, click, fill, lang, office, show, tap } = base;
  const label = async s => (await office.labels(at(s), {}))[lang];
  const name = (s, value) => at(s).filter({ hasText: value });
  const press = (s, chapter) => click(s, w('Choose @.', 'Chọn @.', 'Pilih @.'), chapter);
  const proof = w('Check the result', 'Kiểm tra kết quả', 'Periksa hasilnya');
  // Access Studio replaces the old four-tab template, removes the header
  // shortcut and limits both role pickers to the selected category.
  const selectPeople = async () => {
    const select = at('.pbva-studio-scope select');
    assert.equal(await at('[data-coach="ac-tabs"] .pbva-tab').count(), 7);
    // The browser checks the old option immediately. setWorkspace then
    // replaces the board, including the select, while loading the new data.
    const studio = await office.action('pb.access', 'studio_data', () => select.selectOption('people'),
      ([workspace]) => workspace === 'people');
    assert.equal(studio.workspace, 'people');
    const current = at('.pbva-studio-scope select:has(option[value="people"]:checked)');
    await office.settle(current);
    const text = (await current.locator('option:checked').textContent()).trim();
    assert.equal(text, studio.workspaces.find(ws => ws.key === 'people').label);
    return { current, text };
  };
  const category = async chapter => {
    const { current, text } = office.preparedPeople || await selectPeople();
    await show(current, peopleCategory(text), chapter);
  };
  const person = async (withRole = false) => {
    const find = w('Find the person', 'Tìm người', 'Cari orangnya');
    if (withRole) await category(find);
    const tab = at('[data-coach="ac-tabs"] .pbva-tab').first();
    await click(tab, w('Choose @.', 'Chọn @.', 'Pilih @.'), withRole ? undefined : find);
    const filter = at('.pbva-plist > select');
    await filter.selectOption('all');
    const all = (await filter.locator('option:checked').textContent()).trim();
    await show(filter, allPeople(all));
    await fill('.pbva-plist-search input', 'Vy Ho', accessLines.search);
    const row = name('.pbva-personrow', 'Vy Ho');
    await tap(row, accessLines.row);
    await at('.pbva-pass-id h3:text-is("Vy Ho")').waitFor();
    assert.equal(await label('.pbva-pass-sub span:first-child'), 'finance@sunrise.example');
  };
  const attendance = async () => {
    const rows = await office.call('pb.role.profile', 'search_read',
      [[['ability_ids.technical_key', '=', 'time-attendance-work']]], { fields: ['name', 'ability_ids'] });
    const single = rows.filter(row => row.ability_ids.length === 1);
    assert.equal(single.length, 1);
    return single[0];
  };
  // A company may require a second person to agree. Never bypass that
  // decision or claim access was granted while the request is waiting.
  async function waiting(reply, role, kind, reason, dates) {
    assert.ok(reply.request_id && reply.access_request_id && reply.message);
    const notice = at('.o_notification_content').filter({ hasText: reply.message });
    await show(notice, accessLines.pending, undefined, { receipt: true });
    await kit.check('Only the selected role was requested and it is still waiting', async () => {
      const [request] = await office.call('pb.access.request', 'read', [[reply.access_request_id],
        ['kind', 'state', 'profile_ids', 'target_user_id', 'delegate_user_id', 'reason', 'date_start', 'date_end']]);
      const to = dates ? request.delegate_user_id : request.target_user_id;
      return request.state === 'pending' && request.kind === kind && request.reason === reason &&
        request.profile_ids.length === 1 && request.profile_ids[0] === role.id && to[1] === 'Vy Ho' &&
        (!dates || (request.date_start === dates.start && request.date_end === dates.end)) && await notice.isVisible();
    });
  }
  // The Access board keeps successful changes on screen until dismissed.
  async function dismissReceipt() {
    const receipt = at('.o_notification:has(.o_notification_bar.bg-success)');
    const close = receipt.locator('.o_notification_close');
    await close.waitFor();
    await kit.hold(1700);
    await close.press('Enter');
    await receipt.waitFor({ state: 'hidden' });
  }
  return { ...base, label, name, press, proof, selectPeople, category, person, attendance, waiting, dismissReceipt, isoDate };
}

module.exports = { assert, guide, scene, w, peopleCategory, allPeople, accessLines };
