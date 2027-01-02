const { story } = require('./office-story');
const { scene, assert, w } = require('./leave-story');

// Warm both known versions of a label before the first frame. A partially
// translated screen may still show the English version. At capture the
// actual DOM text always wins, including any later translation corrections.
const approve = ['Approve', 'Phê duyệt'];
const back = ['Send it back', 'Trả lại'];
const nextStep = ['Continue →', 'Tiếp tục →'];
const generate = ['Generate', 'Tạo'];
const controls = {
  'approve-from-the-inbox': [approve, back, back],
  'approve-several-from-the-inbox': [['Approve selected', 'Duyệt các mục đã chọn'], ['Approve 2', 'Duyệt 2']],
  'prepare-a-government-report': [generate, generate],
  'download-the-payroll-report': [['Open results', 'Mở kết quả'], ['Export to Excel', 'Xuất ra Excel']],
  'build-your-own-report': [['New report', 'Báo cáo mới'], ['Name', 'Tên'], ['Department', 'Phòng ban'],
    ['Filter', 'Lọc'], ['Apply', 'Áp dụng'], ['Save', 'Lưu']],
  'ask-payai-for-a-report': [['Download', 'Tải xuống'], ['My reports', 'Báo cáo của tôi']],
  'answer-an-hr-question': [['Close with a note', 'Đóng kèm ghi chú'], ['Close this question', 'Đóng câu hỏi này']],
  'send-an-announcement': [['Create item', 'Tạo mục'], nextStep, nextStep, nextStep, nextStep, ['Publish', 'Công bố']],
  'check-an-expense-claim': [back, approve],
  'see-who-changed-something': [],
};

function named(line, label) {
  assert.ok(label && label.length < 70);
  return Object.fromEntries(Object.entries(line).map(([lang, text]) => [lang, text.replace('@', '{ui:' + label + '}')]));
}

function warm(key, lines) {
  const buttons = [...controls[key]];
  const speech = lines.flatMap(line => line.en.includes('@') ? buttons.shift().map(label => named(line, label)) : [line]);
  assert.equal(buttons.length, 0);
  return speech;
}

// Each numbered entry is one checked target. Resolve the actual button label
// at the point of use, even when only part of a screen has been translated.
function guide(key, hub, lens, ready, title, ask, chapters, lines, walk) {
  const tag = hub === 'pay' ? 'pb_pay_hub' : hub ? 'pb_' + hub + '_hub' : 'payai_chat_full';
  const first = hub === 'home' ? '.pbhub-rail [aria-current="page"]' : ready;
  const meta = story(key, {
    pages: ['/bizapp/action-' + tag, [hub || 'PayAI', lens, title.en].filter(Boolean).join(' > ')],
    set: 13, variant: 'main', ready: first, readyTimeout: 60000, readingFloor: 4200,
    browser: { serviceWorkers: 'block' },
    hub: hub && { key: hub, lens },
    // Home deliberately ignores the remembered lens and starts on Pulse.
    async prepare(office) {
      if (hub === 'home') {
        const rail = office.page.locator('.pbhub-rail');
        const button = rail.locator('[data-lens="' + lens + '"]');
        if (await button.isVisible()) {
          await button.click();
        } else {
          const title = await button.getAttribute('title');
          assert.ok(title);
          await rail.locator('.pbhub-rail__more').click();
          await rail.getByRole('menuitem', { name: title, exact: true }).click();
        }
      }
      const target = office.page.locator(ready);
      await target.waitFor({ timeout: 60000 });
      await office.settle(target);
      if (lens === 'approvals') assert.equal(await office.page.locator('.pbam-req .pbam-err').count(), 0);
    },
    prepareNarration: () => warm(key, lines),
  }, title, ask);
  async function run(kit) {
    const base = scene(kit);
    const { at, office, lang } = base;
    let i = 0;
    function next() {
      const line = lines[i++];
      assert.ok(line, 'Missing caption ' + i);
      return [line, chapters[i]];
    }
    const show = (s, { label, ...opts } = {}) => {
      const [text, chapter] = next();
      assert.equal(text.en.includes('@'), Boolean(label));
      return base.show(s, label ? named(text, label) : text, chapter, opts);
    };
    const tap = (s, opts) => base.tap(s, ...next(), opts);
    const fill = (s, value) => base.fill(s, value, ...next());
    const click = (s, opts) => base.click(s, ...next(), opts);
    const check = async (description, verify) => {
      assert.equal(i, lines.length);
      await kit.check(description, verify);
    };
    // After a verified decision, close only its ordinary confirmation.
    // Error, action and help notices must still stop the recording.
    const closeNotice = async type => {
      const notice = at('.o_notification:has(.o_notification_bar.bg-' + type + '):not(:has(.o_notification_buttons))');
      await notice.waitFor();
      await kit.hold(900);
      await notice.locator('.o_notification_close').press('Enter');
      await notice.waitFor({ state: 'hidden' });
    };
    await walk({ ...base, closeNotice, at, office, lang, show, tap, fill, click, check, page: kit.page, kit });
  }
  return { meta, run };
}

const inbox = 'pb.approval.inbox';
const inboxReady = '.pbam-req.is-mine >> nth=0';
const cardFor = (at, text) => at('.pbam-req.is-mine').filter({ hasText: text });
async function requestId(office, card, model) {
  await card.waitFor();
  const id = Number(await card.getAttribute('data-desk-id'));
  const [row] = await office.call('biz.approval.request', 'read', [[id], ['res_model', 'state']]);
  assert.deepEqual([row.res_model, row.state], [model, 'pending']);
  return id;
}
module.exports = { guide, assert, w, inbox, inboxReady, cardFor, requestId };
