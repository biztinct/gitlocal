const { isoDate, people, tabs, printedMonth } = require('./common');

const meta = {
  key: 'pay.see-your-tax', group: 'Pay', set: 1, role: 'employee',
  title: { en: 'See your tax for each pay period', vi: 'Xem thuế theo kỳ lương', id: 'Melihat pajak tiap periode gaji' },
  ask: {
    en: ['how much tax did I pay', 'find my tax by month'],
    vi: ['tôi đã đóng bao nhiêu thuế', 'xem thuế theo tháng'],
    id: ['berapa pajak saya', 'lihat pajak per bulan'],
  },
  pages: ['/my/more', '/my/taxsheet'], login: people.employee.login,
};

async function run(kit, { lang, t }) {
  const page = kit.page;
  // pb_me_portal_website/views/pbme_chrome.xml:59–63, tab from pb_me_portal/models/pb_me_home.py.
  const more = tabs(page).more;
  // pb_me_portal/views/portal_templates.xml:69–76, 186–198.
  const tax = page.locator('[data-pbme-group] a[href$="/my/taxsheet"]');

  await kit.step({ en: 'Tap {ui:More}.', vi: 'Chạm {ui:Khác}.', id: 'Ketuk {ui:Lainnya}.' });
  await kit.scrollTo(more);
  await kit.tap(more);

  await kit.step({ en: 'Open {ui:Tax Sheet}.', vi: 'Mở {ui:Bảng thuế}.', id: 'Buka {ui:Lembar pajak}.' });
  await kit.scrollTo(tax);
  await kit.tap(tax);

  // pb_me_portal/views/portal_templates.xml:1127–1156.
  const table = page.locator('.pbme-taxtable');
  const rows = table.locator('tbody tr');
  const tiles = page.locator('.pbme-tiles .pbme-tile');
  const today = new Date(isoDate());
  const periods = [1, 2, 3].map(offset =>
    new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - offset, 1)));
  const labels = periods.map(period => printedMonth(period, lang));
  let column;

  await kit.step({
    en: 'Each row shows one pay period. Find the month on the left.',
    vi: 'Mỗi dòng là một kỳ lương. Tìm tháng ở cột bên trái.',
    id: 'Setiap baris menunjukkan satu periode gaji. Cari bulannya di kolom kiri.',
  });
  // pb_me_portal/views/portal_templates.xml:1138–1153. Start at the period before moving across the same row.
  const firstRow = rows.first().locator('td');
  await kit.scrollTo(firstRow.first());
  if (!await kit.check('Three pay periods each show the seeded tax deduction', async () => {
    // pb_me_portal/views/portal_templates.xml:1142–1143 exposes only the line name.
    // Read the original text before CSS uppercases it. See seed/seed.py:41,54 (PIT).
    const taxName = t('Personal income tax', 'Thuế thu nhập cá nhân', 'Pajak penghasilan pribadi');
    const headings = await table.locator('thead th').allTextContents();
    column = headings.findIndex(heading => heading.trim() === taxName);
    if (column < 1 || await rows.count() !== labels.length) {
      throw new Error(`Expected three periods and "${taxName}", saw ${await rows.count()} rows and ${headings}`);
    }
    for (const [index, label] of labels.entries()) {
      const cells = rows.nth(index).locator('td');
      if (await kit.text(cells.first()) !== label ||
          (await kit.text(cells.nth(column))).replace(/[^\d-]/g, '') !== '-421500') {
        throw new Error(`Unexpected tax row for ${label}: ${await kit.text(rows.nth(index))}`);
      }
    }
    return true;
  })) return;

  await kit.step({
    en: 'Swipe left on the table to see the tax taken out.',
    vi: 'Vuốt bảng sang trái để xem số thuế đã trừ.',
    id: 'Geser ke kiri untuk melihat pajak yang dipotong pada baris itu.',
  });
  const taxCell = firstRow.nth(column);
  await taxCell.evaluate(async cell => {
    const panel = cell.closest('.pbme-tablewrap');
    const start = panel.scrollLeft;
    const month = cell.parentElement.cells[0].getBoundingClientRect();
    const target = cell.getBoundingClientRect();
    const end = Math.min(panel.scrollWidth - panel.clientWidth,
      start + target.left + target.width / 2 - (month.right + panel.getBoundingClientRect().right) / 2);
    if (end - start < 24) throw new Error('No sideways movement to the tax column');
    const at = performance.now();
    await new Promise(resolve => {
      function swipe(now) {
        const t = Math.min(1, Math.max(0, (now - at) / 850));
        panel.scrollLeft = start + (end - start) * (1 - Math.cos(Math.PI * t)) / 2;
        if (t < 1) requestAnimationFrame(swipe);
        else resolve();
      }
      requestAnimationFrame(swipe);
    });
    const box = cell.getBoundingClientRect();
    if (panel.scrollLeft - start < 24 || box.left < month.right - 1 || box.right > panel.getBoundingClientRect().right + 1) {
      throw new Error('Tax amount did not move fully into view beside the month');
    }
  });
  await kit.highlight(taxCell, Math.max(1800, kit.until - Date.now()));

  await kit.step({
    en: 'The amount above is the total tax for that year.',
    vi: 'Số ở trên là tổng thuế của năm đang xem.',
    id: 'Angka di atas adalah total pajak tahun itu.',
  });
  await kit.check('The year total includes only periods from the newest tax year', async () => {
    const year = periods[0].getUTCFullYear();
    const expected = -421500 * periods.filter(period => period.getUTCFullYear() === year).length;
    const tile = tiles.nth(column - 1);
    await kit.scrollTo(tile);
    const amount = (await kit.text(tile.locator('.pbme-tile-v'))).replace(/[^\d-]/g, '');
    const yearText = await kit.text(tile.locator('.pbme-tile-y'));
    if (amount !== String(expected) || !yearText.includes(String(year))) {
      throw new Error(`Expected ${expected} for ${year}, saw ${amount} and "${yearText}"`);
    }
    return true;
  });
}

module.exports = { meta, run };
