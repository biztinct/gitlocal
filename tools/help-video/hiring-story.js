const assert = require('node:assert/strict');
const { story, cues, words: w } = require('./office-story');
const { people } = require('./cases/common');

const raise = '.pbhr-head-actions [data-coach="hi-raise"]';
const assistant = w('Sales assistant', 'Trợ lý kinh doanh', 'Asisten penjualan');
const adviser = w('Sales adviser', 'Tư vấn bán hàng', 'Penasihat penjualan');
const board = 'pb.hiring';

function guide(key, lens, title, ask) {
  const manager = key === 'ask-for-a-hiring-request';
  const ready = lens === 'offers' ? '[data-coach="hi-offer-row"]:has-text("Ha Vo")'
    : lens === 'applicants' ? '.pbhr-p9-view.on' : raise;
  return story(key, { set: 10, variant: 'main', hub: { key: 'hiring', lens },
    browser: { serviceWorkers: 'block' }, login: (manager ? people.manager : people.hr).login,
    pages: ['/bizapp/action-pb_hiring_hub', 'Hiring > ' + lens + ' > ' + title.en],
    ready, readyTimeout: 60000, readingFloor: 4500 }, title, ask);
}

function scene(kit) {
  const { office, page } = kit;
  const at = s => typeof s === 'string' ? page.locator(s) : s;
  const show = async (s, text, chapter, options) => {
    await kit.step(text, { chapter });
    await kit.highlight(at(s), { park: true, ...options });
  };
  const tap = async (s, text, chapter, options) => {
    await kit.step(text, { chapter });
    await kit.tap(at(s), options);
  };
  const click = (s, text, chapter, options) => cues(kit).click(at(s), text, chapter, { keyboard: true, ...options });
  const enter = async (s, value, text, chapter) => {
    const field = at(s);
    await field.fill(value);
    await field.blur();
    assert.equal(await field.inputValue(), value);
    await show(field, text, chapter);
  };
  const read = (method, id) => office.call(board, method, [id]);
  const act = (verb, press) => office.action(board, 'act', press, ([action]) => action === verb);
  const role = async (offer = false) => {
    const title = (offer ? adviser : assistant)[office.lang];
    const card = at('.pbhr-card-title').filter({ hasText: title });
    assert.equal((await card.innerText()).trim(), title);
    const job = await office.action(board, 'get_requisition', () => tap(card,
      offer ? w('In Hiring, open the sales adviser role.', 'Trong Tuyển dụng, mở vị trí tư vấn bán hàng.',
        'Di Rekrutmen, buka posisi penasihat penjualan.')
        : w('In Hiring, open the sales assistant role.', 'Trong Tuyển dụng, mở vị trí trợ lý kinh doanh.',
          'Di Rekrutmen, buka posisi asisten penjualan.'),
      w('Find the role', 'Tìm vị trí', 'Cari posisi')));
    assert.equal(job.title, title);
    await at('.pbhr-role-h1').filter({ hasText: title }).waitFor();
    return job;
  };
  const candidate = async (target, name, text, chapter) => {
    const person = await office.action(board, 'get_candidate', () => tap(target, text, chapter, { text: true }));
    assert.equal(person.name, name);
    await at('.pbhr-cd-id h2').filter({ hasText: name }).waitFor();
    return person;
  };
  const applicant = async (name) => {
    await tap(at('.pbhr-p9-view').last(), w('In Applicants, switch to the list to see one row per person.',
      'Trong mục ứng viên, chọn dạng danh sách để xem từng người.', 'Di daftar pelamar, pilih tampilan satu baris per orang.'),
    w('Find the application', 'Tìm hồ sơ', 'Cari lamaran'), { keyboard: true });
    const row = at('.pbhr-p9-tr').filter({ hasText: name });
    const job = row.locator('.pbhr-p9-rolechip');
    assert.equal((await job.innerText()).trim(), assistant[office.lang]);
    await show(job, w('Check the role. The same person can apply for several jobs.',
      'Kiểm tra vị trí vì một người có thể ứng tuyển nhiều việc.', 'Periksa posisi karena satu orang bisa melamar beberapa pekerjaan.'));
    // The inline stage wraps in all three languages. The space between its
    // lines belongs to the cell, so outline that whole cell, including both lines.
    const stage = row.locator('td:has(.pbhr-p9-stage)');
    const shown = (await stage.innerText()).trim().replace(/\s+/g, ' ');
    assert.ok(shown);
    await show(stage, w('Read the current stage in this row.',
      'Xem bước hiện tại trên dòng này.', 'Lihat tahap saat ini di baris ini.'));
    const person = await candidate(row.locator('.pbhr-p9-who b'), name,
      w('Open the application for ' + name + '.', 'Mở hồ sơ của ' + name + '.', 'Buka lamaran ' + name + '.'));
    assert.equal(person.role, assistant[office.lang]);
    assert.equal(person.stage_key, 'screening');
    assert.equal(person.stage.trim().replace(/\s+/g, ' '), shown);
    await at('.pbhr-cd-sub b').filter({ hasText: shown }).waitFor();
    return person;
  };
  const finishMove = async (person, result, reason) => {
    assert.equal(result.moved.length, 1);
    const move = result.moved[0];
    assert.equal(move.id, person.id);
    assert.equal(move.from_key, person.stage_key);
    assert.notEqual(move.to_key, move.from_key);
    assert.equal(move.to_key, reason ? 'cv_reject' : 'shortlist');
    const saved = await read('get_candidate', person.id);
    assert.equal(saved.stage_key, move.to_key);
    assert.equal(saved.family, reason ? 'closed' : 'open');
    const stage = at('.pbhr-cd-sub b').filter({ hasText: saved.stage });
    await stage.waitFor();
    await at('.pbhr-toast').waitFor({ state: 'hidden' });
    await show('.pbhr-cd-id h2', w('Check the name once more before leaving the record.',
      'Kiểm tra lại tên trước khi đóng hồ sơ.', 'Periksa lagi namanya sebelum menutup lamaran.'),
    w('Check the result', 'Kiểm tra kết quả', 'Periksa hasil'));
    await show('.pbhr-cd-sub', reason ? w('The result under the name shows this application is closed.',
      'Kết quả dưới tên cho biết hồ sơ đã đóng.', 'Hasil di bawah nama menunjukkan lamaran sudah ditutup.')
      : w('The new stage is now shown under the name.',
        'Bước mới hiện ngay dưới tên.', 'Tahap baru kini terlihat di bawah nama.'));
    await kit.check('Only this application changed stage', async () =>
      saved.name === person.name && saved.requisition_id === person.requisition_id &&
      (await stage.innerText()).trim() === saved.stage && (!reason || saved.reason === reason));
  };
  return { at, show, tap, click, enter, read, act, role, candidate, applicant, finishMove, office };
}
module.exports = { guide, scene, words: w };
