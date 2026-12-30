const assert = require('node:assert/strict');
const { scene, words: w } = require('./hiring-story');
const { revealTarget } = require('./office-cue');

function studio(kit, t) {
  const { at, show, tap, click, enter: fillAndShow, office } = scene(kit);
  const manager = kit.meta.key === 'office.ask-for-a-hiring-request';
  const field = name => at('#pbor-f-' + name);
  const footer = { captionTop: true, keyboard: !manager };
  // Learn opens a card on keyboard focus, even if fill() blurs immediately.
  // As in Time, use the real pointer route around the marked labels and
  // click inside the editor before typing. Keep all overlay checks active.
  const pointAndClick = async target => {
    await target.waitFor({ state: 'visible' });
    await target.evaluate(revealTarget);
    await office.settle(target);
    const position = await kit.moveOfficePointer(target);
    assert.ok(position, 'Expected a clear point inside the request control');
    await target.click({ position });
  };
  const enter = async (target, value, line, chapter) => {
    if (manager) {
      await pointAndClick(target);
      await kit.moveOfficePointer(target, { beside: true });
    }
    await fillAndShow(target, value, line, chapter);
  };
  const next = text => click('.pbor .pbgs-nav button.pbgs-btn--pri', text, undefined, footer);
  const start = async (meta, title) => {
    await click(meta.ready, w('In Hiring, choose @.', 'Trong Tuyển dụng, chọn @.', 'Di Rekrutmen, pilih @.'),
      w('Describe the job', 'Mô tả công việc', 'Jelaskan pekerjaan'));
    await enter(field('title'), title, w('Give the job a clear title.', 'Nhập tên vị trí rõ ràng.', 'Isi nama posisi yang jelas.'));
    const dept = field('department_id'), sales = t('Sales', 'Kinh doanh', 'Penjualan');
    if (!(await dept.inputValue())) await dept.selectOption({ label: sales });
    assert.equal((await dept.locator('option:checked').innerText()).trim(), sales);
    await show(dept, w('Check the department. This job is in sales.',
      'Kiểm tra phòng ban. Vị trí này thuộc phòng kinh doanh.', 'Periksa departemen. Posisi ini di bagian penjualan.'));
    const country = field('country_id');
    const vietnam = country.locator('option').filter({ hasText: /^(Viet ?Nam|Việt Nam)$/i });
    const code = await vietnam.getAttribute('value');
    assert.ok(code);
    if (await country.inputValue() !== code) await country.selectOption(code);
    await show(country, w('Choose the country handling this hire.',
      'Chọn quốc gia phụ trách tuyển dụng.', 'Pilih negara yang menangani rekrutmen ini.'));
    await enter(field('location'), 'Hanoi', w('Add the place where the person will work.',
      'Nhập nơi làm việc.', 'Isi lokasi kerja.'));
  };
  const choose = async (key, name, line, chapter) => {
    const target = field(key);
    await target.waitFor();
    const chosen = at('.pbor-person:has(#pbor-f-' + key + ') .pbor-person-t b').filter({ hasText: name });
    if (await chosen.isVisible()) return show(chosen, line, chapter);
    if (await at('button#pbor-f-' + key).isVisible()) {
      if (manager) await pointAndClick(target);
      else await target.press('Enter');
    }
    const search = at('input#pbor-f-' + key);
    if (manager) await pointAndClick(search);
    await search.fill(name);
    await tap(at('.pbor-opt b').filter({ hasText: name }), line, chapter);
    await chosen.waitFor();
  };
  const finish = async (title, request) => {
    const submit = at('.pbor-open .pbgs-btn--big:enabled');
    await submit.waitFor();
    await show('.pbor-open-copy h3', w('Read what happens next before you confirm.',
      'Đọc các bước tiếp theo trước khi xác nhận.', 'Baca langkah berikutnya sebelum mengonfirmasi.'),
    w('Check and confirm', 'Kiểm tra và xác nhận', 'Periksa dan konfirmasi'));
    const result = await office.action('pb.hiring.role.studio', request ? 'send_request' : 'open', () =>
      click(submit, w('If the details are right, choose @.', 'Nếu thông tin đúng, chọn @.', 'Jika sudah benar, pilih @.'),
        undefined, footer));
    assert.ok(result.ok && result.id && result.title === title);
    const done = at('.pbor .pbgs-fail');
    const label = request ? result.headline : result.request_label;
    assert.ok(label);
    const line = done.locator('p').filter({ hasText: label });
    await line.waitFor();
    if (!request) await done.locator('h1').filter({ hasText: title }).waitFor();
    await show(line, request
      ? w('Check the confirmation for the sign-off status of your request.',
        'Xem trạng thái phê duyệt trong xác nhận đề xuất.', 'Lihat status persetujuan pada konfirmasi permintaan.')
      : w('The role is open. The line below the title shows the request status.',
        'Vị trí đã mở. Trạng thái đề xuất ở dưới tiêu đề.', 'Posisi sudah dibuka. Status permintaan terlihat di bawah judul.'),
    undefined, { text: true });
    await kit.check('The studio confirmed the same job and request status', async () =>
      await line.isVisible() && (!request || (!!result.request_state && result.request_state !== 'none')));
  };
  return { at, show, tap, click, enter, field, next, start, choose, finish };
}
module.exports = { studio };
