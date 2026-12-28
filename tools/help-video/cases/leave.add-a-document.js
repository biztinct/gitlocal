const { people, tabs, nextWeekday } = require('./common');

const meta = {
  key: 'leave.add-a-document', group: 'Leave', set: 1, role: 'employee',
  title: { en: 'Add a sick note to a leave request', vi: 'Thêm giấy xác nhận vào đơn nghỉ ốm', id: 'Tambahkan surat sakit ke pengajuan cuti' },
  ask: {
    en: ['upload a sick note', 'add a document to my leave'],
    vi: ['tải giấy nghỉ ốm', 'thêm giấy tờ vào đơn nghỉ'],
    id: ['unggah surat sakit', 'tambahkan dokumen cuti'],
  },
  pages: ['/my/work/leave'], login: people.employee.login,
};

// One-page practice PDF marked as a sample, supplied in memory to the real file input.
const samplePdf = Buffer.from(
  'JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4KZW5kb2JqCjIgMCBvYmoK' +
  'PDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUl0gL0NvdW50IDEgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUg' +
  'L1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCAzMjAgMTI1XSAvUmVzb3VyY2VzIDw8IC9Gb250IDw8' +
  'IC9GMSA0IDAgUiA+PiA+PiAvQ29udGVudHMgNSAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwgL1R5cGUgL0ZvbnQg' +
  'L1N1YnR5cGUgL1R5cGUxIC9CYXNlRm9udCAvSGVsdmV0aWNhID4+CmVuZG9iago1IDAgb2JqCjw8IC9MZW5ndGgg' +
  'NzUgPj4Kc3RyZWFtCkJUIC9GMSAxOCBUZiA0MCA4NSBUZCAoU2FtcGxlIHNpY2sgbm90ZSkgVGogMCAtMjUgVGQg' +
  'KFByYWN0aWNlIG9ubHkpIFRqIEVUCmVuZHN0cmVhbQplbmRvYmoKeHJlZgowIDYKMDAwMDAwMDAwMCA2NTUzNSBm' +
  'IAowMDAwMDAwMDA5IDAwMDAwIG4gCjAwMDAwMDAwNTggMDAwMDAgbiAKMDAwMDAwMDExNSAwMDAwMCBuIAowMDAw' +
  'MDAwMjQxIDAwMDAwIG4gCjAwMDAwMDAzMTEgMDAwMDAgbiAKdHJhaWxlcgo8PCAvU2l6ZSA2IC9Sb290IDEgMCBS' +
  'ID4+CnN0YXJ0eHJlZgo0MzUKJSVFT0YK',
  'base64',
);

async function run(kit, { lang }) {
  const page = kit.page;
  const day = nextWeekday(4, 2);
  const name = {
    en: 'Sample sick note.pdf',
    vi: 'Giấy nghỉ ốm mẫu.pdf',
    id: 'Contoh surat sakit.pdf',
  }[lang];
  // pb_me_portal_website/views/pbme_chrome.xml:59–62; tab URL in pb_me_portal/models/pb_me_home.py:266.
  const leave = tabs(page).leave;
  // pb_ess_workforce/views/portal_templates.xml:415–424, 443–446, 476–485, 643–654.
  const row = page.locator('[data-pbew-leave]:has(.pbme-badge--confirm)').filter({
    has: page.locator('.pbew-lv-when > span:first-child').filter({ hasText: day }),
  });
  const panel = row.locator('details:has(form[data-pbew-docform])');
  const open = panel.locator('summary');
  const picker = panel.locator('label:has(input[name="doc"])');
  const selected = panel.locator('[data-pbew-docnames]').filter({ hasText: name });
  const save = panel.locator('button[type="submit"]');
  const saved = row.locator('.pbew-lv-files a[href*="access_token="] .pbew-doc-n').filter({ hasText: name });

  await kit.step({
    en: 'Tap {ui:Leave} at the bottom.',
    vi: 'Chạm {ui:Nghỉ phép} ở cuối màn hình.',
    id: 'Ketuk {ui:Cuti} di bagian bawah.',
  });
  await kit.scrollTo(leave);
  await kit.tap(leave);

  await kit.step({
    en: 'Find your request in {ui:My requests}. Tap {ui:Add a document}.',
    vi: 'Tìm đơn trong {ui:Đơn của tôi}. Chạm {ui:Thêm giấy tờ}.',
    id: 'Cari permintaan di {ui:Pengajuan saya}. Ketuk {ui:Tambahkan dokumen}.',
  });
  await kit.scrollTo(open);
  await kit.tap(open);
  const requestId = await row.getAttribute('data-pbew-leave');

  await kit.step({
    en: 'Tap {ui:Choose a file} and pick your sick note.',
    vi: 'Chạm {ui:Chọn tệp} rồi chọn giấy nghỉ ốm.',
    id: 'Ketuk {ui:Pilih file} lalu pilih surat sakit Anda.',
  });
  await kit.scrollTo(picker);
  const [chooser] = await Promise.all([
    page.waitForEvent('filechooser', { timeout: 8000 }),
    kit.tap(picker),
  ]);
  await chooser.setFiles({ name, mimeType: 'application/pdf', buffer: samplePdf });
  if (!await kit.check('The chosen file name is shown before saving', async () => {
    await kit.scrollTo(selected);
    return selected.isVisible();
  })) return;

  await kit.step({
    en: 'Tap {ui:Add it} to save the file with your request.',
    vi: 'Chạm {ui:Thêm} để lưu tệp vào đơn.',
    id: 'Ketuk {ui:Tambahkan} untuk menyimpan file pada permintaan Anda.',
  });
  await kit.scrollTo(save);
  // pb_ess_workforce/controllers/portal.py:263–270.
  await Promise.all([
    page.waitForURL(url => url.pathname.endsWith('/my/work/leave')
      && url.searchParams.get('done') === 'doc_added', { timeout: 8000 }),
    kit.tap(save),
  ]);

  await kit.step({
    en: 'The file now appears on your request.',
    vi: 'Tệp đã hiện trên đơn của bạn.',
    id: 'File kini muncul pada permintaan Anda.',
  });
  await kit.check('The saved file is linked from that request', async () => {
    await kit.scrollTo(saved);
    return await row.getAttribute('data-pbew-leave') === requestId && await saved.isVisible();
  });
}

module.exports = { meta, run };
