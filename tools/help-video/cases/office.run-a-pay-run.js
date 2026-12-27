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

  await say('In Runs, start with the draft for this month.',
    'Trong Các đợt lương, tìm bản nháp của tháng này.',
    'Di Runs, cari draf gaji bulan ini.',
    words('Find the draft', 'Tìm bản nháp', 'Cari draf'));
  // The stage text opens "Where it is" on hover. Point at its number
  // in the expanded heading, clear of both the text and the folded lane.
  const heading = draft.locator('[data-coach="pk-steps"] .pbr-lh-row');
  await kit.highlight(heading.locator('.pbr-lh-t'), 900, { pointAt: heading.locator('.pbr-lh-n') });

  await say('Check the dates on the card. They should cover the days you want to pay for.',
    'Kiểm tra ngày trên thẻ. Khoảng thời gian này phải đúng với kỳ bạn muốn trả lương.',
    'Periksa tanggal di kartu. Pastikan rentangnya sesuai dengan periode gaji.');
  await kit.highlight(card.locator('.pbr-pd'));

  await say('Check the headcount against your list. We have three people this month.',
    'Đối chiếu số người với danh sách của bạn. Tháng này có ba người.',
    'Cocokkan jumlah orang dengan daftar Anda. Bulan ini ada tiga orang.');
  const count = card.locator('.pbr-card-main > .pbr-sub');
  assert.match(await kit.text(count), /\b3\b/);
  await kit.highlight(count);

  await say('Click the name of the pay run to see the details.',
    'Bấm vào tên đợt lương để xem chi tiết.',
    'Klik nama proses gaji untuk melihat rinciannya.',
    words('Open the pay run', 'Mở đợt lương', 'Buka rincian gaji'));
  await kit.tap(card.locator('.pbr-nm'));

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
  await say(`Check the amounts before you send them. ${grossLabel.en} is pay before deductions.`,
    `Kiểm tra các khoản trước khi gửi. ${grossLabel.vi} là số tiền trước khi khấu trừ.`,
    `Periksa jumlahnya sebelum mengirim. ${grossLabel.id} adalah gaji sebelum potongan.`,
    words('Check the totals', 'Kiểm tra tổng số tiền', 'Periksa total'));
  await kit.highlight(gross);

  await say(`${dedLabel.en} include the amounts taken out for tax and insurance.`,
    `${dedLabel.vi} gồm các khoản trừ vào lương như thuế và bảo hiểm.`,
    `${dedLabel.id} mencakup pajak dan iuran asuransi.`);
  await kit.highlight(deductions);

  await say(`${netLabel.en} is what everyone takes home in total. Check the full amount here.`,
    `${netLabel.vi} là tổng số tiền mọi người nhận được. Kiểm tra con số đầy đủ ở đây.`,
    `${netLabel.id} adalah total gaji bersih semua orang. Periksa angka lengkapnya di sini.`);
  const net = figures.locator('.net .full');
  assert.equal((await kit.text(net)).replace(/\D/g, ''), '50155500');
  await kit.highlight(net);

  await say('Check that the figures add up. If anything looks wrong, stop and check the payslips.',
    'Kiểm tra xem các số có khớp không. Nếu thấy sai, hãy dừng lại và xem từng phiếu lương.',
    'Pastikan angkanya cocok. Jika ada yang salah, berhenti dan periksa slip gaji.');
  await kit.highlight(peek.locator('.pbr-chk:not(.bad)'));

  const submit = peek.locator('.pf > button.pbr-btn.primary');
  const action = await office.labels(submit, words('Submit for approval', 'Gửi để phê duyệt', 'Submit for approval'));
  await say(`When the figures are right, click ${action.en}.`,
    `Khi các số đã đúng, bấm ${action.vi}.`,
    `Jika angkanya sudah benar, klik ${action.id}.`,
    words('Send for approval', 'Gửi để phê duyệt', 'Kirim untuk disetujui'));
  await kit.tap(submit);
  const pending = page.locator('.pbr-lane.l-approval_pending').locator('[data-card="' + runId + '"]');
  const reviewer = pending.locator('[data-coach="pk-route"] .who');
  await reviewer.waitFor();

  await say('The card now shows who needs to check it. Payment comes after approval.',
    'Thẻ cho biết ai cần kiểm tra tiếp. Sau khi được duyệt mới đến bước trả lương.',
    'Kartu menunjukkan siapa yang perlu memeriksa. Pembayaran dilakukan setelah disetujui.');
  await kit.highlight(reviewer);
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
