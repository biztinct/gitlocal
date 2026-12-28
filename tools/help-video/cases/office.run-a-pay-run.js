const assert = require('node:assert/strict');
const { people, isoDate } = require('./common');
const { words } = require('../office');

const meta = {
  key: 'office.run-a-pay-run', group: 'Back office', set: 5, role: 'office', shape: 'wide',
  login: people.hr.login, pages: ['/bizapp/action-pb_pay_hub', 'Payroll > Runs'],
  ready: '.pbr-lane.l-draft [data-coach="pk-card"] .pbr-nm:text-is("Sunrise · ' + isoDate().slice(0, 7) + '")',
  title: words("Run this month's pay", 'Chạy lương tháng này', 'Proses gaji bulan ini'),
  ask: words(["run this month's pay", 'check a pay run', 'submit payroll for approval'],
    ['chạy lương tháng này', 'kiểm tra đợt lương', 'gửi bảng lương để duyệt'],
    ['proses gaji bulan ini', 'periksa penggajian', 'ajukan gaji untuk persetujuan']),
};

async function run(kit) {
  const { page, office } = kit;
  const say = (en, vi, id, chapter) => kit.step(words(en, vi, id), { chapter });
  const name = 'Sunrise · ' + isoDate().slice(0, 7);
  const card = page.locator('[data-coach="pk-card"]').filter({ has: page.getByText(name, { exact: true }) });
  const draft = page.locator('.pbr-lane.l-draft');
  const runId = Number(await card.getAttribute('data-card'));
  const peek = page.getByRole('dialog', { name, exact: true });

  await say('In {ui:Runs}, start with the draft for this month.',
    'Trong {ui:Các đợt lương}, tìm bản nháp của tháng này.',
    'Di {ui:Runs}, cari draf gaji bulan ini.',
    words('Find the draft', 'Tìm bản nháp', 'Cari draf'));
  // The stage text opens "Where it is" on hover. Point at its number
  // in the expanded heading, clear of both the text and the folded lane.
  const heading = draft.locator('[data-coach="pk-steps"] .pbr-lh-row');
  await kit.highlight(heading.locator('.pbr-lh-t'), { pointAt: heading.locator('.pbr-lh-n') });

  await say('Check the dates on the card. They should cover the days you want to pay for.',
    'Kiểm tra ngày trên thẻ. Khoảng thời gian này phải đúng với kỳ bạn muốn trả lương.',
    'Periksa tanggal di kartu. Pastikan rentangnya sesuai dengan periode gaji.');
  await kit.highlight(card.locator('.pbr-pd'), { text: true });

  await say('Check the headcount against your list. We have three people this month.',
    'Đối chiếu số người với danh sách của bạn. Tháng này có ba người.',
    'Cocokkan jumlah orang dengan daftar Anda. Bulan ini ada tiga orang.');
  const count = card.locator('.pbr-card-main > .pbr-sub');
  assert.match(await kit.text(count), /\b3\b/);
  await kit.highlight(count, { text: 'count' });

  await say('Click the name of the pay run to see the details.',
    'Bấm vào tên đợt lương để xem chi tiết.',
    'Klik nama pay run untuk melihat rinciannya.',
    words('Open the pay run', 'Mở đợt lương', 'Buka rincian gaji'));
  await kit.tap(card.locator('.pbr-nm'), { text: true });

  await say('The steps at the top show where the run is. It is still a draft.',
    'Các bước ở trên cho biết tiến độ. Đợt lương vẫn là bản nháp.',
    'Langkah di atas menunjukkan tahap saat ini. Gaji masih dalam bentuk draf.');
  await kit.highlight(peek.locator('.pbr-steps3'));

  // peekFigures renders gross, deductions, employer cost and net per person
  // in that order. Its keys are internal. Verify both amounts before narration.
  const figures = peek.locator('.pbr-fig');
  const rows = figures.locator(':scope > .f:not(.net)');
  const gross = rows.nth(0), deductions = rows.nth(1);
  assert.equal(await kit.text(gross.locator('.v')), '₫57.1M');
  assert.equal(await kit.text(deductions.locator('.v')), '₫6.9M');
  const grossLabel = await office.labels(gross.locator('.k'), words('Gross', 'Tổng thu nhập', 'Gross'));
  const dedLabel = await office.labels(deductions.locator('.k'), words('Deductions', 'Khấu trừ', 'Potongan'));
  const netLabel = await office.labels(figures.locator('.net .k'), words('Net pay', 'Thực nhận', 'Net pay'));
  await say(`Check {ui:${grossLabel.en}} and {ui:${dedLabel.en}}. Deductions include tax and insurance.`,
    `Kiểm tra {ui:${grossLabel.vi}} và {ui:${dedLabel.vi}}, gồm thuế và bảo hiểm.`,
    `Periksa {ui:${grossLabel.id}} dan {ui:${dedLabel.id}}. Potongan mencakup pajak dan asuransi.`,
    words('Check the totals', 'Kiểm tra tổng số tiền', 'Periksa total'));
  await kit.highlight(gross, { also: [deductions] });

  await say(`Check the full {ui:${netLabel.en}} amount. Gross minus deductions should match it.`,
    `Đối chiếu số tiền {ui:${netLabel.vi}} với tổng thu nhập trừ các khoản khấu trừ.`,
    `Periksa jumlah {ui:${netLabel.id}}. Hasilnya harus sama dengan gaji kotor dikurangi potongan.`);
  const net = figures.locator('.net .full');
  assert.equal((await kit.text(net)).replace(/\D/g, ''), '50155500');
  await kit.highlight(net, { also: [peek.locator('.pbr-chk:not(.bad)')] });

  // The same office snapshot must leave last week open for weekly close.
  // The board shows this line only when attendance weeks are still open.
  const weeks = peek.locator('.pbr-pchecks .pbr-pline.wk');
  if (await weeks.count()) {
    await say('Hours can still change in open weeks. Check them before you send the run.',
      'Giờ công ở các tuần chưa chốt có thể thay đổi. Hãy kiểm tra trước khi gửi.',
      'Jam kerja minggu yang belum ditutup bisa berubah. Periksa sebelum mengirim.');
    await kit.highlight(weeks);
  }

  const submit = peek.locator('.pf > button.pbr-btn.primary');
  const action = await office.labels(submit, words('Submit for approval', 'Gửi để phê duyệt', 'Submit for approval'));
  await say(`When the figures are right, click {ui:${action.en}}.`,
    `Khi các số đã đúng, bấm {ui:${action.vi}}.`,
    `Jika angkanya sudah benar, klik {ui:${action.id}}.`,
    words('Send for approval', 'Gửi để phê duyệt', 'Kirim untuk disetujui'));
  // The notification's next action reloads the entire application. Ignore
  // any short-lived card on the old board before that navigation commits.
  const documentStart = await page.evaluate(() => performance.timeOrigin);
  await kit.tap(submit);
  await page.waitForFunction(previous => performance.timeOrigin !== previous, documentStart, { timeout: 45000 });
  const pending = page.locator('.pbr-lane.l-approval_pending').locator('[data-card="' + runId + '"]');
  const reviewer = pending.locator('[data-coach="pk-route"] .who').filter({ hasText: 'Bao Do' });
  await reviewer.waitFor({ state: 'visible', timeout: 45000 });

  await say('The card now shows who needs to check it. Payment comes after approval.',
    'Thẻ cho biết ai cần kiểm tra tiếp. Sau khi được duyệt mới đến bước trả lương.',
    'Kartu menunjukkan siapa yang perlu memeriksa. Pembayaran dilakukan setelah disetujui.');
  await kit.highlight(reviewer, { text: true, preoutline: true });
  await kit.check('Same monthly run is pending with Bao Do and three balanced payslips', async () => {
    const { lanes } = await office.call('pb.payruns', 'get_board_page', [], { lane: 'approval_pending' });
    const row = lanes.approval_pending.rows.find(r => r.id === runId);
    assert.match(await kit.text(reviewer), /Bao Do/);
    assert.equal(await pending.locator('.why').count(), 0);
    assert.equal(row.name, name);
    assert.equal(row.month, isoDate().slice(0, 7));
    return row.state === 'approval_pending' && row.employees === 3 && row.net === 50155500 &&
      row.balance_ok && !row.approval.blocked && row.approval.with === 'Bao Do';
  });
}

module.exports = { meta, run };
