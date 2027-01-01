const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const ffmpeg = require('ffmpeg-static');
const cfg = require('./config');
const { Office, officeStorage, installOfficeHelpers, officePointer, pointerRoute } = require('./office');
const { pw } = require('./cases/common');
const { minimumMs, screenWords, vtt } = require('./captions');
const { wideCue } = require('./office-cue');
const { Narration } = require('./voice');

function desktopPointer() {
  const arrow = document.createElement('div');
  arrow.style.cssText = 'position:fixed;pointer-events:none;z-index:2147483647';
  arrow.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M3 2l7.5 19 2.6-7.6L21 11z" fill="#111" stroke="white" stroke-width="1.6"/></svg>';
  addEventListener('mousemove', event => {
    if (!arrow.isConnected) document.body.appendChild(arrow);
    arrow.style.left = event.clientX - 3 + 'px';
    arrow.style.top = event.clientY - 2 + 'px';
  }, true);
}

class Kit {
  constructor(meta, { lang = 'en', voices = cfg.languages, profile = 'phone', outDir } = {}) {
    this.meta = meta;
    this.lang = lang;
    this.voices = voices;
    this.language = cfg.langs[lang];
    this.wide = meta.shape === 'wide';
    this.profile = cfg.profiles[this.wide ? 'desktop' : profile];
    this.cues = [];
    this.outDir = outDir || path.join(cfg.outRoot, meta.key, lang);
    this.frames = [];
    this.checks = [];
    this.chapters = [];
    this.brandHits = [];
    this.errors = [];
    this.pendingResponses = new Set();
    this.failures = 0;
  }

  _watchErrors(source) {
    const origin = new URL(cfg.base).origin;
    const report = message => {
      console.error(message);
      if (this.errors.length < 3) this.errors.push(message);
    };
    const pageError = error => report(`Page error: ${error.message}`);
    // Context events include the first response and script errors of a new popup.
    if (source.pages) source.on('weberror', event => pageError(event.error()));
    else source.on('pageerror', pageError);
    source.on('response', response => {
      const url = new URL(response.url());
      const type = response.request().resourceType();
      const api = type === 'xhr' || type === 'fetch';
      if (response.status() >= 500 && (type === 'document' || api)
          && !cfg.ignoreErrors.some(pattern => pattern.test(url.href))) {
        report(`HTTP ${response.status()} ${url.pathname}`);
      }
      if (!api || response.status() !== 200 || url.origin !== origin) return;
      const pending = response.json().then(body => {
        if (!body || !Object.hasOwn(body, 'error')) return;
        const error = body.error;
        report(`RPC error ${url.pathname}: ${error?.data?.message || error?.message || 'error in response'}`);
      }, () => {}); // Non-JSON responses and cancelled requests have no JSON body to inspect.
      this.pendingResponses.add(pending);
      pending.finally(() => this.pendingResponses.delete(pending));
    });
  }

  async checkErrors() {
    // The response event fires on headers, before the JSON body is available.
    while (this.pendingResponses.size) await Promise.all(this.pendingResponses);
    await this.check('No server or page errors', async () => {
      if (this.errors.length) throw new Error(this.errors.join('\n'));
      return true;
    });
  }

  contextOptions(base) {
    return {
      ...this.profile, locale: this.language.locale, timezoneId: cfg.timezone,
      ...(this.wide ? { storageState: officeStorage(base.origin, this.meta.workforceLens, this.meta) } : {}),
      ...(this.meta.browser?.userAgent ? { userAgent: this.meta.browser.userAgent } : {}),
      permissions: this.meta.browser?.permissions || [],
      serviceWorkers: this.meta.browser?.serviceWorkers || 'allow',
    };
  }

  async start({ recordSignIn = this.meta.recordSignIn === true } = {}) {
    const base = new URL(cfg.base);
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname) ||
        !['http:', 'https:'].includes(base.protocol) || base.href !== base.origin + '/') {
      throw new Error(`Expected a local practice origin for HV_BASE, saw ${base.origin}`);
    }
    const password = pw(this.meta.login);
    fs.mkdirSync(this.outDir, { recursive: true });
    for (const name of fs.readdirSync(this.outDir)) if (/^failed-\d+\.png$/.test(name)) fs.rmSync(path.join(this.outDir, name));
    // The default headless shell reports notifications as blocked. A case that needs them asks for full Chromium
    // in its new headless mode: meta.browser.channel = 'chromium'.
    this.browser = await chromium.launch(this.meta.browser?.channel ? { channel: this.meta.browser.channel } : {});
    const context = await this.browser.newContext(this.contextOptions(base));
    if ([10, 11, 12, 13].includes(this.meta.set)) {
      await context.route('**/*', route => new URL(route.request().url()).origin === base.origin
        ? route.continue() : route.abort('blockedbyclient'));
    }
    this._watchErrors(context);
    if (this.wide) await installOfficeHelpers(context, base.origin, this.meta.key);
    else if (!this.profile.isMobile) await context.addInitScript(desktopPointer);
    const page = this.page = await context.newPage();
    page.setDefaultTimeout(20000); // a busy machine needs it; real faults still fail
    // A freshly restored Leave copy can spend over 45 seconds loading
    // the first app page. Give only the off-camera startup more time.
    const navigationTimeout = 45000;
    page.setDefaultNavigationTimeout(this.meta.set >= 11 ? 120000 : navigationTimeout);
    if (this.wide) {
      recordSignIn = false;
      if (![10, 11, 12, 13].includes(this.meta.set)) this.office = new Office(page, this.meta, this.language);
    }
    const home = this.wide ? '/bizapp' : this.language.prefix + '/my/home';
    const login = new URL('/web/login', base);
    login.searchParams.set('db', 'hv_demo');
    // Normal off-camera form sign-in, then a local response with no scripts.
    // Don't boot the whole backend twice and interrupt the first page's workers.
    login.searchParams.set('redirect', [10, 11, 12, 13].includes(this.meta.set) ? '/web/health' : home);
    await page.goto(login.href);
    const user = page.locator('#login');
    const secret = page.locator('#password[type="password"]');
    const submit = page.locator('form:has(#login) button.btn-primary[type="submit"]');
    await user.waitFor();
    if (new URL(page.url()).origin !== base.origin || await secret.getAttribute('type') !== 'password') {
      throw new Error('Expected a masked local login form, saw a different origin or field type');
    }
    if (recordSignIn) {
      if (!this.meta.intro) throw new Error('Expected meta.intro captions when recording sign-in');
      await page.evaluate(() => document.fonts.ready.then(() => true));
      await this._record(context);
      await this.step(this.meta.intro, { signIn: true });
      await this.fill(user, this.meta.login);
      await this.fill(secret, password).catch(() => { throw new Error('Could not type into the masked password field'); });
      await this.endStep();
    } else {
      await user.fill(this.meta.login);
      await secret.fill(password).catch(() => { throw new Error('Expected an editable #password, fill failed'); });
    }
    const signedIn = page.waitForEvent('framenavigated', frame => frame === page.mainFrame()).catch(() => null);
    if (recordSignIn) await this.tap(submit);
    else await submit.click();
    await signedIn;
    // Office sign-in is off camera. Allow a busy practice copy more time
    // to load here without changing the recording or action time limits.
    await page.waitForLoadState('domcontentloaded', { timeout: this.wide ? 90000 : 45000 });
    if (new URL(page.url()).pathname.endsWith('/web/login')) {
      const alert = await page.locator('.alert-danger').allInnerTexts();
      throw new Error(`Expected sign-in to ${home}, still on login page. ${alert.join(' ')}`);
    }
    if (this.wide) {
      // For Hiring and Leave, track the task document from its first request. The
      // context-wide error watcher still covers sign-in and every probe.
      if ([10, 11, 12, 13].includes(this.meta.set)) this.office = new Office(page, this.meta, this.language);
      await this.office.open(this.lang);
      if (this.meta.set >= 11) page.setDefaultNavigationTimeout(navigationTimeout);
      // Start on the empty part of the top bar, clear of notifications.
      await this.moveOfficePointer(page.locator('body'), { x: 180, y: 22 });
      await this._screenLanguage();
      await this.brandCheck('first screen');
      if (this.brandHits.length) throw new Error('Unexpected branding on first screen');
      await this._record(context);
      return;
    }
    if (page.url() !== base.origin + home) await page.goto(base.origin + home);
    else await page.waitForLoadState('load');
    const location = new URL(page.url());
    if (location.origin !== base.origin || location.pathname !== home) {
      throw new Error(`Expected ${base.origin + home}, saw ${location.origin + location.pathname}`);
    }
    await this._screenLanguage();
    await page.evaluate(() => document.fonts.ready.then(() => true));
    if (!recordSignIn) await this._record(context);
    this._guard('title and search phrases', JSON.stringify([this.meta.title, this.meta.ask]));
  }

  async _screenLanguage() {
    if (this.wide && !this.employeePage) {
      const code = (await this.office.session()).user_context.lang;
      if (code !== this.language.code) throw new Error(`Unexpected office language: ${code}`);
      return;
    }
    const actual = await this.page.locator('html').getAttribute('lang');
    if (actual?.split(/[-_]/)[0] !== this.lang) {
      throw new Error(`Expected ${this.language.code} screen, saw html lang="${actual}" on ${new URL(this.page.url()).pathname}`);
    }
  }

  async _record(context) {
    this.framesDir = fs.mkdtempSync(path.join(this.outDir, '.frames-'));
    this.narration = new Narration(this.voices, this.framesDir);
    // Use the same per-track cache as wideCue. One line at a time because
    // each track allocates its next filename from the completed cache size.
    for (const line of this.meta.prepareNarration?.() || []) {
      const title = screenWords(line, this.lang);
      if (this._guard('prepared narration', JSON.stringify([line, title]))) throw new Error('Unexpected narration branding');
      await this.narration.measure(title);
    }
    const cdp = this.cdp = await context.newCDPSession(this.page);
    cdp.on('Page.screencastFrame', frame => {
      try {
        if (this.showingPdf) return;
        const file = `f${this.frames.length}.jpg`;
        fs.writeFileSync(path.join(this.framesDir, file), Buffer.from(frame.data, 'base64'));
        this.frames.push({ file, time: frame.metadata.timestamp });
      } catch (error) {
        this.frameError = error;
      }
      cdp.send('Page.screencastFrameAck', { sessionId: frame.sessionId }).catch(() => {});
    });
    const { viewport, deviceScaleFactor } = this.profile;
    this.width = viewport.width * deviceScaleFactor;
    this.height = viewport.height * deviceScaleFactor;
    this.started = Date.now();
    await cdp.send('Page.startScreencast', {
      format: 'jpeg', quality: 92, everyNthFrame: 1, maxWidth: this.width, maxHeight: this.height,
    });
  }

  hold(ms) { return new Promise(resolve => setTimeout(resolve, ms)); }
  async text(locator) { return (await locator.innerText()).replace(/\s+/g, ' ').trim(); }
  value(locator) { return locator.inputValue(); }

  async step(title, { signIn = false, chapter } = {}) {
    if (!this.wide) await this.endStep();
    const label = `step ${this.cues.length + 1}`;
    const resolved = screenWords(title, this.lang);
    if (this._guard(label + ' captions', JSON.stringify([title, resolved]))) {
      throw new Error(`Cannot speak or display a forbidden brand in ${label}`);
    }
    title = resolved;
    if (this.wide) {
      if (this.pendingCue) throw new Error('The previous caption has no target');
      if (chapter && this._guard(label + ' chapter', JSON.stringify(chapter))) throw new Error('Unexpected chapter branding');
      // The target may still need scrolling or a new document. Start the
      // caption clock only when the case identifies that settled target.
      this.pendingCue = { title, chapter, label };
      return;
    }
    const now = signIn ? this.started : Date.now();
    const spokenMs = await this.narration.measure(title);
    const start = (now - this.started) / 1000;
    this.cues.push({ start, title });
    this.chapters.push({ start, title });
    this.until = now + minimumMs(title, this.lang, spokenMs);
    await this.brandCheck(label);
    // The plain sign-in page need not have the language of the employee pages.
    if (!signIn) await this._screenLanguage();
  }

  async finishCaption() {
    await this.endStep();
    const last = this.cues.at(-1);
    if (last) last.end ??= (Date.now() - this.started) / 1000;
  }

  // Finish the previous line before scrolling. Keep the outline on the live
  // control until every voice finishes, including on the fixed bottom bar.
  async present(locator, title) {
    await this.finishCaption();
    await locator.waitFor({ state: 'visible' });
    const frame = await locator.evaluateHandle(async el => {
      const nav = el.closest('nav.o_pbme_appbar');
      if (!nav) el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
      const clear = () => {
        const b = el.getBoundingClientRect();
        const menu = document.querySelector('nav.o_pbme_appbar')?.getBoundingClientRect();
        const limit = !nav && menu?.height ? Math.min(menu.top, innerHeight) : innerHeight;
        if (!el.isConnected || !b.height || !b.width || b.left < 0 || b.right > innerWidth ||
            b.top < 0 || b.bottom > limit - (nav ? 0 : 4)) return false;
        const x = b.left + b.width / 2, y = b.top + b.height / 2;
        return [[x, y], [x, b.top + 2], [x, b.bottom - 2], [b.left + 2, y], [b.right - 2, y]]
          .every(([px, py]) => el.contains(document.elementFromPoint(px, py)));
      };
      const deadline = performance.now() + 5000;
      while (!clear() && performance.now() < deadline) await new Promise(resolve => setTimeout(resolve, 80));
      if (!clear()) throw new Error('Caption target clipped or covered by the menu or another control');
      const outline = { outline: '3px solid #E8590C', outlineOffset: nav ? '-3px' : '2px' };
      const mark = el.animate([outline, outline], { duration: 1, fill: 'forwards' });
      return {
        inspect() {
          if (!clear() || getComputedStyle(el).outlineColor !== 'rgb(232, 89, 12)') {
            throw new Error('Caption target or its outline disappeared');
          }
        },
        remove() { mark.cancel(); },
      };
    });
    try {
      await this.step(title);
      const start = this.started + this.cues.at(-1).start * 1000;
      for (const fraction of [0, 0.35, 0.85, 1]) {
        await this.hold(Math.max(0, start + (this.until - start) * fraction - Date.now()));
        await frame.evaluate(f => f.inspect());
      }
      await this.finishCaption();
    } finally {
      await frame.evaluate(f => f.remove()).catch(() => {});
      await frame.dispose();
    }
  }

  async endStep() {
    while (this.until > Date.now()) await this.hold(this.until - Date.now());
  }

  _guard(where, text) {
    const hit = cfg.brandWord.exec(text);
    if (!hit) return;
    this.brandHits.push(where);
    console.error(`Forbidden brand found at ${where}`);
    return true;
  }

  async brandCheck(where) {
    this._guard(where, await this.page.locator('body').innerText());
  }

  async moveOfficePointer(target, start) {
    const plan = await target.evaluate(officePointer, start);
    for (const { x, y, steps } of pointerRoute(this.lastPoint, plan)) {
      await this.page.mouse.move(x, y, { steps });
    }
    this.lastPoint = plan.point;
    return plan.position;
  }

  async highlight(locator, durationOrOptions, { markTap = false } = {}) {
    if (this.wide) return wideCue(this, locator, durationOrOptions);
    const ms = durationOrOptions ?? 900;
    await locator.waitFor({ state: 'visible' });
    await locator.evaluate(el => el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }));
    const box = await locator.boundingBox();
    if (!box) throw new Error(`Expected visible ${locator}, saw no bounding box`);
    const point = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    if (!this.profile.isMobile) await this.page.mouse.move(point.x, point.y, { steps: 12 });
    await locator.evaluate(async (el, { duration, markTap }) => {
      let ring;
      if (markTap) {
        // Give transient notices time to move away before the visible countdown.
        const visibleBox = () => {
          const b = el.getBoundingClientRect();
          if (b.left < 0 || b.top < 0 || b.right > innerWidth || b.bottom > innerHeight) return null;
          const x = b.left + b.width / 2, y = b.top + b.height / 2;
          const points = [[x, y], [x, b.top + 2], [x, b.bottom - 2], [b.left + 2, y], [b.right - 2, y]];
          return points.every(([px, py]) => el.contains(document.elementFromPoint(px, py))) ? { x, y } : null;
        };
        const deadline = performance.now() + 5000;
        let center = visibleBox();
        while (!center && performance.now() < deadline) {
          await new Promise(resolve => setTimeout(resolve, 100));
          center = visibleBox();
        }
        if (!center) throw new Error('Expected a fully visible tap target, but it is clipped or covered');
        ring = document.createElement('div');
        ring.style.cssText = 'position:fixed;pointer-events:none;z-index:2147483647;width:32px;height:32px;' +
          'border-radius:50%;border:3px solid #E8590C;box-sizing:border-box;margin:-16px';
        ring.style.left = center.x + 'px';
        ring.style.top = center.y + 'px';
        document.body.appendChild(ring);
        ring.animate([{ transform: 'scale(.6)' }, { transform: 'scale(1)' }], 200);
      }
      const outline = { outline: '3px solid #E8590C', outlineOffset: '2px' };
      try {
        await el.animate([outline, outline], duration).finished;
      } finally {
        ring?.remove();
      }
    }, { duration: ms, markTap });
    return point;
  }

  scrollTo(locator) { return this.highlight(locator); }

  async tap(locator, options = {}) {
    if (this.wide) return wideCue(this, locator, { ...options, action: 'click' });
    await this.highlight(locator, 1100, { markTap: true });
    if (this.profile.hasTouch) await locator.tap();
    else await locator.click();
    await this.hold(500);
  }

  async fill(locator, text) {
    await this.tap(locator);
    await this.typeValue(locator, text);
  }

  async typeValue(locator, text) {
    await locator.fill('');
    await locator.pressSequentially(String(text), { delay: this.wide ? 50 : 65 });
  }

  async choose(locator, label, caption) {
    if (!this.wide) await this.finishCaption();
    // Native popup windows are outside the page screencast. Expand this
    // same select as an inline list, using its actual options and events.
    const saved = await locator.evaluate(el => {
      const original = [el.getAttribute('size'), el.style.height, el.style.maxHeight];
      el.size = Math.min(6, Math.max(2, el.querySelectorAll('option,optgroup').length));
      el.style.height = 'auto';
      el.style.maxHeight = 'none';
      return original;
    });
    try {
      await locator.evaluate((el, name) => {
        el.focus({ preventScroll: true });
        const option = [...el.options].find(o => o.label === name);
        if (!option) throw new Error('Missing option ' + name);
        el.scrollTop += option.getBoundingClientRect().top - el.getBoundingClientRect().top - el.clientHeight / 2;
      }, label);
      const pick = async () => {
        await locator.selectOption({ label });
        await locator.evaluate((el, name) => {
          const option = el.selectedOptions[0];
          const b = el.getBoundingClientRect(), r = option.getBoundingClientRect();
          if (option.label !== name || !r.height || r.top < b.top - 1 || r.bottom > b.bottom + 1) {
            throw new Error('Selected option is not visible in the list');
          }
        }, label);
      };
      if (this.wide) await wideCue(this, locator, { preoutline: true, pick });
      else {
        await pick();
        await this.present(locator, caption);
      }
    } finally {
      await locator.evaluate((el, [size, height, maxHeight]) => {
        if (size === null) el.removeAttribute('size');
        else el.setAttribute('size', size);
        Object.assign(el.style, { height, maxHeight });
        el.blur();
      }, saved);
    }
  }

  async setDate(locator, isoDate) {
    await this.highlight(locator);
    await locator.evaluate((el, value) => {
      if (!el.matches('input[type=date]')) throw new Error(`Expected date input, saw ${el.tagName} ${el.type}`);
      el.value = value;
      if (!value || el.value !== value) throw new Error(`Expected ISO date ${value}, saw "${el.value}"`);
      for (const name of ['input', 'change']) el.dispatchEvent(new Event(name, { bubbles: true }));
    }, isoDate);
    await this.hold(500);
  }

  // A check that could not be made here. It never counts as a pass: run.json and the catalog list it as unchecked.
  skip(label, why) {
    this.checks.push({ label, ok: null, skipped: true, detail: why });
    console.error(`NOT CHECKED ${label}: ${why}`);
  }

  async check(label, fn) {
    try {
      const result = await fn();
      if (result !== true) throw new Error(`Expected true, saw ${result}`);
      this.checks.push({ label, ok: true, detail: '' });
      return true;
    } catch (error) {
      const detail = error.message || String(error);
      this.checks.push({ label, ok: false, detail });
      console.error(`FAIL ${label}: ${detail}`);
      const file = path.join(this.outDir, `failed-${++this.failures}.png`);
      await this.page.screenshot({ path: file }).catch(e => console.error('Screenshot failed', e.message));
      return false;
    }
  }

  async close() {
    try {
      try { await this.office?.restore(); }
      finally { await this.browser?.close(); }
    }
    finally {
      if (this.framesDir) fs.rmSync(this.framesDir, { recursive: true, force: true });
    }
  }

  clearMedia() {
    // A single-voice retry must not leave older tracks beside a new picture.
    const stem = `${this.meta.key}.${this.lang}`;
    fs.mkdirSync(this.outDir, { recursive: true });
    const remove = file => fs.rmSync(path.join(this.outDir, file), { force: true });
    for (const name of [stem, ...cfg.languages.map(lang => `${stem}.${lang}`)]) {
      remove(name + '.mp4');
      remove('FAILED-' + name + '.mp4');
    }
    remove(stem + '.silent.mp4');
    for (const lang of cfg.languages) remove(`${stem}.${lang}.vtt`);
  }

  failOffice(run) {
    // Supersede any earlier pass, even on a reset, navigation or encoding error.
    this.clearMedia();
    run.voices ??= {};
    run.captions = [];
    fs.writeFileSync(path.join(this.outDir, 'run.json'), JSON.stringify(run, null, 2) + '\n');
    return run;
  }

  // A native PDF tab is outside the source page's CDP stream. Capture the
  // actual response to the tap and render page one as the final held frame.
  async openGuide(link, sample) {
    const url = new URL(await link.getAttribute('href'), this.page.url());
    if (url.origin !== new URL(cfg.base).origin || !/\/my\/policies\/\d+\/file$/.test(url.pathname)) {
      throw new Error('Expected a practice handbook link');
    }
    const context = this.page.context();
    let timer, handler;
    const opened = new Promise((resolve, reject) => {
      timer = setTimeout(() => reject(new Error('Read did not open a guide')), 20000);
      handler = async route => {
        let response;
        try {
          response = await route.fetch({ maxRedirects: 0, timeout: 15000 });
          const body = await response.body();
          await route.fulfill({ response, body });
          const headers = response.headers();
          if (!route.request().isNavigationRequest() || response.status() !== 200 ||
              !/^application\/pdf(?:;|$)/i.test(headers['content-type'] || '') ||
              !/^inline\b/i.test(headers['content-disposition'] || '') ||
              body.subarray(0, 5).toString() !== '%PDF-') {
            throw new Error('Read did not return an inline PDF');
          }
          resolve(body);
        } catch (error) {
          reject(error);
        } finally {
          await response?.dispose();
        }
      };
    });
    let pdf;
    try {
      await context.route(url.href, handler, { times: 1 });
      [pdf] = await Promise.all([opened, this.tap(link)]);
    } finally {
      clearTimeout(timer);
      await context.unroute(url.href, handler);
    }
    const text = execFileSync('pdftotext', ['-f', '1', '-l', '1', '-', '-'],
      { input: pdf, encoding: 'utf8' }).replace(/\s+/g, ' ');
    if (this._guard('handbook', text) || !text.includes(sample.handbook) || !text.includes(sample.rule)) {
      throw new Error('The opened handbook title or rule does not match the policy preview');
    }
    const frame = execFileSync('pdftoppm', ['-singlefile', '-scale-to-x', String(this.width),
      '-scale-to-y', String(this.height), '-jpeg', '-jpegopt', 'quality=95', '-'], { input: pdf });
    if (!frame.length) throw new Error('The guide has no first page');
    const file = 'handbook.jpg';
    fs.writeFileSync(path.join(this.framesDir, file), frame);
    await this.cdp.send('Page.stopScreencast');
    this.showingPdf = true;
    this.frames.push({ file, time: Date.now() / 1000 });
    return true;
  }

  async finish() {
    try {
      await this.endStep();
      if (!this.page.isClosed()) await this.brandCheck('end');
      if (!this.showingPdf) await this.cdp.send('Page.stopScreencast');
      const seconds = (Date.now() - this.started) / 1000;
      if (seconds > 120) console.warn(`R1: expected at most 120 seconds, recorded ${seconds}s`);
      if (this.frameError) throw this.frameError;
      const { lang, checks, brandHits, chapters, outDir } = this;
      const key = this.meta.key;
      const hasCaseCheck = checks.some(check => !check.cue && check.ok === true);
      if (this.wide) {
        await this.check('Every office caption has a checked target', async () =>
          !this.pendingCue && this.cues.length > 0 && this.cues.every((cue, i) =>
            checks.some(c => c.cue === i + 1 && c.ok) && cue.end > cue.start &&
            cue.end <= (this.cues[i + 1]?.start ?? seconds)));
        await this.check('Office duration and chapters', async () =>
          seconds >= 60 && seconds <= 120 && chapters.length >= 3 && chapters.length <= 6);
        await this.check('No transient branding', async () => this.page.evaluate(() => window.hvBrandHit === false));
        await this.check('No help, tour or release overlays', async () => {
          await this.office.checkOverlays('end');
          return true;
        });
        await this.check('Restore office language', async () => { await this.office.restore(); return true; });
      }
      await this.checkErrors();
      const video = this._encode(seconds);
      let files = {}, voices = {};
      try {
        ({ files, voices } = this.narration.build(video, this.cues));
      } catch (error) {
        // Keep the silent evidence and supersede any earlier pass even if mixing broke.
        await this.check('Build spoken tracks', async () => { throw error; });
      }
      for (const [language, track] of Object.entries(voices)) {
        if (track.overruns.length) console.error(`Speech in ${language} ran more than 0.15 s past its slot`, track.overruns);
      }
      const passed = hasCaseCheck && checks.every(check => check.ok === true || check.skipped)
        && !brandHits.length && this.voices.length > 0 &&
        this.voices.every(v => files[v] && voices[v]?.overruns.length === 0);
      const commit = execFileSync('git', ['rev-parse', '--short', 'HEAD'], { cwd: __dirname, encoding: 'utf8' }).trim();
      const unchecked = checks.filter(check => check.skipped).map(check => check.label);
      const run = { key, lang, shape: this.meta.shape || 'phone', role: this.meta.role,
        passed, unchecked, seconds, checks, brandHits, chapters, voices, captions: cfg.languages,
        recordedAt: new Date(this.started).toISOString(), commit };
      const stem = `${key}.${lang}`;
      if (this.wide && !passed) return this.failOffice(run);
      this.clearMedia();
      for (const sub of cfg.languages) {
        fs.writeFileSync(path.join(outDir, `${stem}.${sub}.vtt`), vtt(this.cues, seconds, sub));
      }
      const name = passed ? stem : 'FAILED-' + stem;
      fs.renameSync(video, path.join(outDir, stem + '.silent.mp4'));
      for (const [voice, file] of Object.entries(files)) {
        fs.renameSync(file, path.join(outDir, `${name}.${voice}.mp4`));
      }
      fs.writeFileSync(path.join(outDir, 'run.json'), JSON.stringify(run, null, 2) + '\n');
      return run;
    } finally {
      await this.close();
    }
  }

  _encode(seconds) {
    const frames = this.frames;
    if (!frames.length) throw new Error('Expected CDP screencast frames, saw none');
    // Extend the first frame to zero and repeat the last so concat honours its duration.
    const list = frames.map(({ file, time }, i) => {
      const start = i ? time : this.started / 1000;
      const end = frames[i + 1]?.time ?? this.started / 1000 + seconds;
      return `file '${file}'\nduration ${Math.max(0.001, end - start).toFixed(6)}\n`;
    }).join('') + `file '${frames.at(-1).file}'\n`;
    const manifest = path.join(this.framesDir, 'list.txt');
    const video = path.join(this.framesDir, 'video.mp4');
    fs.writeFileSync(manifest, list);
    execFileSync(ffmpeg, ['-y', '-loglevel', 'error', '-f', 'concat', '-i', manifest,
      '-map', '0:v:0', '-vf', `fps=25,scale=${this.width}:${this.height}:flags=lanczos,setsar=1,format=yuv420p`,
      '-c:v', 'libx264', '-crf', '26', '-movflags', '+faststart', '-t', String(seconds), video]);
    return video;
  }
}

module.exports = { Kit };
