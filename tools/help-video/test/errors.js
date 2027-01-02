const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { Kit } = require('../kit');

async function test() {
  const kit = new Kit({ key: 'dry' });
  const page = kit.page = new EventEmitter();
  page.screenshot = async () => {};
  kit._watchErrors(page);
  const response = (type, status) => page.emit('response', {
    url: () => `http://localhost/${type}?private=value`,
    request: () => ({ resourceType: () => type }),
    headers: () => ({}),
    status: () => status,
  });
  response('document', 499);
  response('image', 500);
  await kit.checkErrors();
  assert.deepEqual(kit.checks[0], { label: 'No server or page errors', ok: true, detail: '' });

  const log = console.error;
  try {
    console.error = () => {};
    response('document', 500);
    response('xhr', 502);
    response('fetch', 503);
    page.emit('pageerror', new Error('fourth'));
    await kit.checkErrors();
    assert.deepEqual(kit.checks[1], {
      label: 'No server or page errors', ok: false,
      detail: 'HTTP 500 /document\nHTTP 502 /xhr\nHTTP 503 /fetch',
    });
    const script = new Kit({ key: 'dry' });
    script.page = new EventEmitter();
    script.page.screenshot = async () => {};
    script._watchErrors(script.page);
    script.page.emit('pageerror', new Error('uncaught'));
    await script.checkErrors();
    assert.equal(script.checks[0].ok, false);
    assert.match(script.checks[0].detail, /uncaught/);
  } finally {
    console.error = log;
  }
  console.log('PASS 5xx documents, XHR, fetch and uncaught page errors fail with the first three details');
}

test().catch(error => { console.error(error); process.exitCode = 1; });
