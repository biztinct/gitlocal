const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { story, words, cues } = require('./office-story');
const { payRunName } = require('./cases/office.run-a-pay-run');

function pay(key, lens, name, ready, title, ask) {
  return story(key, {
    set: 7, readingFloor: 3800, variant: lens === 'deliver' ? 'bank' : 'main',
    pages: ['/bizapp/action-pb_pay_hub', 'Payroll > ' + name],
    hub: { key: 'pay', lens }, ready, readyTimeout: 60000,
  }, title, ask);
}

function steps(kit) {
  const { say, click } = cues(kit);
  const show = async (target, text, chapter, options) => {
    await kit.step(text, { chapter });
    await kit.highlight(target, options);
  };
  const enter = async (target, value, text, chapter) => {
    await target.fill(String(value));
    assert.equal(await target.inputValue(), String(value));
    await show(target, text, chapter);
  };
  return { say, click, show, enter };
}

// Check the browser's actual download, then discard the private temporary file.
async function downloaded(page, action, validate) {
  const [file, response] = await Promise.all([page.waitForEvent('download', { timeout: 45000 }), action()]);
  try {
    assert.equal(await file.failure(), null);
    const data = await fs.readFile(await file.path());
    assert.ok(data.length > 0 && !/^\s*<(!doctype|html)/i.test(data.subarray(0, 64).toString()));
    validate(file.suggestedFilename(), data, response);
  } finally {
    await file.delete();
  }
}

const slipModel = 'pb.payslip.review';
const slipReady = '.psr-card-nm:text-is("Lan Nguyen")';
async function openSlip(kit, name) {
  const { page, office } = kit;
  const { say, show } = steps(kit);
  const run = page.locator('.psr-runsel');
  assert.equal(await run.evaluate(el => el.selectedOptions[0].text), payRunName(kit.lang));
  await show(run, words('In {ui:Payslips}, check the pay run and month first.',
    'Trong {ui:Phiếu lương}, kiểm tra đợt lương và tháng trước khi xem.',
    'Di {ui:Payslips}, periksa proses dan bulan gaji dahulu.'),
  words('Choose the payslip', 'Chọn phiếu lương', 'Pilih slip gaji'), { park: true });
  const card = page.locator('.psr-card').filter({ has: page.getByText(name, { exact: true }) });
  const result = await office.action(slipModel, 'get_slip_detail', () => say(card.locator('.psr-card-nm'),
    words('Select ' + name + ' in the list.', 'Chọn ' + name + ' trong danh sách.', 'Pilih ' + name + ' di daftar.'),
    undefined, true));
  assert.equal(result.emp, name);
  assert.equal(result.state, 'draft');
  assert.equal(result.net, 16718500);
  await page.locator('.psr-detail-nm').filter({ hasText: name }).waitFor();
  return { card, result };
}

async function openLine(kit, model, name, text, chapter) {
  const row = kit.page.locator('.pbl-card .ppl-id .nm').filter({ hasText: name });
  const detail = await kit.office.action(model, 'get_detail', () => cues(kit).say(row, text, chapter, true));
  assert.equal(detail.title, name);
  const drawer = kit.page.locator('.wfdr').filter({ hasText: name });
  const fields = drawer.locator('.pbl-dr__kv');
  const values = detail.sections.flatMap(section => section.fields);
  await fields.last().waitFor();
  assert.equal(await fields.count(), values.length);
  // Follow the returned labels, including empty fields omitted by the server.
  const field = async (section, index, expected) => {
    const item = detail.sections[section].fields[index];
    if (expected !== undefined) assert.equal(item.value, expected);
    const target = fields.nth(values.indexOf(item));
    assert.equal(await kit.text(target.locator('.k')), item.label);
    assert.ok(await kit.text(target.locator('.v')));
    return target;
  };
  return { detail, field, drawer };
}

module.exports = { pay, steps, words, downloaded, payRunName, openSlip, slipReady, slipModel, openLine };
