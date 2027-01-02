const cfg = require('./config');
const { revealTarget } = require('./office-cue');

// CoachHost checks the current screen after each screen change, including
// the sign-in redirect and hub entry before a tab publishes its place.
// Start the fresh office context with the same origin-wide history as Learn.
function officeStorage(origin, workforceLens, meta = {}) {
  const screens = [
    'hub_home', 'dashboard',
    'hub_pay', 'payruns', 'newhire',
    'hub_workforce', 'wftoday', 'wftimeoff', 'wfclose',
  ];
  // Learn groups the publishing calendar under peoplemore. Opening a filing
  // leaves the Compliance hub and starts a separate first-visit timer.
  if (meta.set === 13) screens.push('approvals', 'askhr', 'peoplemore', 'hub_compliance',
    'govreports', 'filing_flow', 'compliancemore', 'audit', 'hub_insights', 'insights', 'reportbuilder',
    'results', 'afterrun', 'payai');
  if (meta.set === 12) screens.push('access', 'matrix', 'builder', 'docstudio', 'docdesigner',
    'formula', 'statutory', 'schemes', 'workforcesetup', 'settings', 'hub_settings');
  if (meta.set === 11) screens.push('wftime', 'leavesetup', 'approvals');
  if (meta.set === 10) screens.push('hub_hiring', 'hiring', 'hiringrole', 'hiring_request',
    'hiringroles', 'hiringapplicants', 'hiringoffers', 'hiringinterviews');
  if (meta.set === 9) screens.push('hub_people', 'employees', 'contracts', 'contractends', 'probation',
    'orgchart', 'joining', 'joiners', 'records', 'updates', 'peoplemore', 'growth', 'payreview');
  if (meta.set === 8) screens.push('wftime', 'wfclocks', 'wfovertime', 'wfot', 'approvals', 'schedule', 'patterns');
  if (meta.set === 7) screens.push("import", "importwizard", "payslips", "results", "afterrun",
    "fullfinal", "retro", "proration", "adjust", "approvals", "awards", "loans");
  if (meta.set === 6) screens.push('hub_people', 'employees', 'contracts', 'wfovertime', 'wfot',
    'wftime', 'afterrun', 'payreview', 'exits');
  return { cookies: [], origins: [{ origin, localStorage: [
    { name: 'pbLearnWelcomeAnswered', value: 'later' },
    { name: 'pbLearnSeenScreens', value: JSON.stringify(screens) },
    // Workforce restores the last rail choice before resolving access.
    // Its buttons expose translated titles, but no lens key in the DOM.
    ...(meta.hub ? [{ name: 'pbhub.' + meta.hub.key + '.lens.v1', value: meta.hub.lens }] : []),
    ...(workforceLens ? [{ name: 'pbms.lens.v1', value: workforceLens }] : []),
  ] }] };
}

// Use the verified session for the user's Got it and the current release.
// The unrecorded redirect may end before the announcement's 1.5 s timer.
function rememberOfficeSession({ origin, uid, release }) {
  if (location.origin !== origin || window !== window.top) return;
  localStorage.setItem('pb_learn.fieldHelpHint.' + uid, '1');
  if (release) localStorage.setItem('pb_tenancy.seen_release', release);
}

// Context scripts run before the document has a body. Start checking at the
// first task screen, then resume immediately on each same-tab navigation.
// The permanent launcher, inline help icons and data-coach anchors are normal UI.
function watchScreen({ origin, source, clockFix, managerMove, roleRequest }) {
  if (location.origin !== origin || window !== window.top) return;
  const pattern = new RegExp(source, 'i');
  const overlays = [
    '.lrn-welcome', '.lrn-fh-hint', '.lrn-fieldcard', '.lrn-glosscard', '.lrn-fh-toast',
    '.lrn-coach', '.lrn-spot-hole', '.lrn-pspot', '.lrn-scoverlay', '.lrn-sccard', '.lrn-hmoment',
    '.lrn-drawer', '.o_tour_pointer', '.o_tour_dropzone',
    // The release toast has a What's new button. Ordinary confirmations
    // such as Leave approved use the same container without action buttons.
    '.o_notification:has(.o_notification_buttons)',
  ].join(',');
  // A new document must not erase a brief hit in the preceding one. Every
  // recording gets a fresh context, so this history ends with the run.
  let active, seen;
  const inspect = () => {
    if (!active || !document.body) return;
    if (!window.hvBrandHit && pattern.test(document.body.innerText)) {
      window.hvBrandHit = true;
      sessionStorage.setItem('hv.office.brand', '1');
    }
    if (!seen) {
      for (const el of document.querySelectorAll(overlays)) {
        // A role awaiting approval has its own sticky receipt. Only this
        // exact action and message are filmed. The case verifies its ID.
        if (roleRequest && el.classList.contains('o_notification') &&
            el.querySelector('.o_notification_bar.bg-info') &&
            /^(Sent for approval|Đã gửi phê duyệt)(?: — |\.)/.test(el.querySelector('.o_notification_content')?.textContent.trim()) &&
            el.querySelectorAll('.o_notification_buttons button').length === 1 &&
            /^(See the request|Xem yêu cầu)$/.test(el.querySelector('.o_notification_buttons button').textContent.trim())) continue;
        // The chart offers Undo for ten seconds after this exact live move.
        // Leave it visible. Never accept another notice or a release prompt.
        if (managerMove && el.classList.contains('o_notification') &&
            el.textContent.includes('Lan Nguyen') && el.textContent.includes('Hoa Pham') &&
            el.querySelectorAll('.o_notification_buttons button').length === 1 &&
            /^(Undo|Hoàn tác)$/.test(el.querySelector('.o_notification_buttons button').textContent.trim())) continue;
        // Keep checking every other notice, including ones visible alongside it.
        if (clockFix && el.classList.contains('o_notification') &&
            /(?:^|\s)pbaf-undo-toast-\d+(?:\s|$)/.test(el.className)) continue;
        const r = el.getBoundingClientRect();
        if (r.width && r.height && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth &&
            el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) {
          seen = el.className;
          sessionStorage.setItem('hv.office.overlay', seen);
          break;
        }
      }
    }
  };
  window.hvCheckOverlay = () => {
    if (!active) {
      active = true;
      sessionStorage.setItem('hv.office.active', '1');
    }
    inspect();
    return seen;
  };
  new MutationObserver(records => {
    // Only the recorder's dot moved. Reading innerText here would force
    // layout on every mouse event. Always inspect mixed or product changes.
    if (records?.length && records.every(r => r.type === 'attributes' &&
        r.attributeName === 'style' && r.target.hvPointer === true)) return;
    inspect();
  }).observe(document, {
    subtree: true, childList: true, characterData: true, attributeFilter: ['class', 'hidden', 'style'],
  });
  for (const event of ['animationend', 'transitionend']) document.addEventListener(event, inspect, true);
  const resume = () => {
    active = sessionStorage.getItem('hv.office.active') === '1';
    seen = sessionStorage.getItem('hv.office.overlay') || '';
    window.hvBrandHit = sessionStorage.getItem('hv.office.brand') === '1';
    inspect();
  };
  // Back/forward can restore an older window without running init scripts.
  addEventListener('pageshow', event => { if (event.persisted) resume(); });
  resume();
}

// The hub awaits its own gates before rendering the requested tab. Learn
// can ask the same questions in the background. The notification worker's
// script also belongs to the browser session, not the displayed board.
const hiringBackground = new Set([
  '/bus/websocket_worker_bundle',
  '/web/dataset/call_kw/res.users/has_group',
  '/web/dataset/call_kw/pb.hiring/can_open',
  '/web/dataset/call_kw/pb.hiring/can_open_job_boards',
]);

function requestLabel(request) {
  // Only report resource types and method names. Never log cookies, query
  // strings, file names, candidate details or request bodies.
  const path = new URL(request.url()).pathname;
  const rpc = path.match(/^\/web\/dataset\/call_kw\/([a-z_.0-9]+)\/([a-z_0-9]+)$/i);
  if (rpc) return rpc[1] + '.' + rpc[2];
  return request.resourceType() + (path.startsWith('/web/assets/') ? ' asset' : '');
}

// Formula Studio opens the picker before it loads a scheme. The editor's
// placeholder stays busy behind the picker until someone opens a scheme.
function schemePickerBusy(indicators) {
  return indicators.some(el => {
    if (!el.matches('.pbfs > .pbfs-loading.pbfs-skel[aria-busy="true"]')) return true;
    const card = el.parentElement.querySelector(':scope > .pbfs-cfgsw-scrim > .pbfs-cfgsw .cs-grid .cs-card');
    return !card?.checkVisibility({ visibilityProperty: true });
  });
}

// Use the signed-in user's own preferences and read permissions for setup and silent result checks.
class Office {
  constructor(page, meta, language) {
    this.page = page;
    this.meta = meta;
    this.language = language;
    this.pending = new Set();
    this.requestVersion = 0;
    page.on('request', request => {
      if (['document', 'xhr', 'fetch', 'script', 'stylesheet', 'font', 'image'].includes(request.resourceType())) {
        if ([10, 11, 12, 13].includes(meta.set) && hiringBackground.has(new URL(request.url()).pathname)) return;
        this.requestVersion++;
        this.pending.add(request);
      }
    });
    for (const event of ['requestfinished', 'requestfailed']) {
      page.on(event, request => this.pending.delete(request));
    }
  }

  async rpc(path, params) {
    const response = await this.page.request.post(new URL(path, cfg.base).href, {
      data: { jsonrpc: '2.0', method: 'call', params, id: 1 }, maxRedirects: 0,
    }).catch(error => {
      if (![10, 11, 12, 13].includes(this.meta.set)) throw error;
      // Transport errors may carry private session headers in the call log.
      const reason = error.message.match(/ECONNREFUSED|ECONNRESET|ETIMEDOUT/)?.[0] || 'connection error';
      throw new Error(`Practice app request failed at ${path} (${reason})`);
    });
    const body = await response.json();
    if (path === '/web/session/authenticate' && (!response.ok() || !body.result?.uid)) {
      throw new Error('Practice employee sign-in failed');
    }
    if (!response.ok() || body.error || !Object.hasOwn(body, 'result')) {
      throw new Error(`Office request failed at ${path}: ${body.error?.data?.message || response.status()}`);
    }
    return body.result;
  }

  async session() {
    const info = await this.rpc('/web/session/get_session_info', {});
    const companies = Object.values(info.user_companies?.allowed_companies || {});
    // Only the company guide can rename the verified practice company.
    // Its ID must still match the original session after the observed save.
    const renamed = this.meta.key === 'office.update-company-details-and-logo' &&
      this.renamedCompanyId && this.renamedCompanyId === companies[0]?.id &&
      companies[0].name === 'DEMO Sunrise Trading East';
    if (info.db !== 'hv_demo' || info.username !== this.meta.login || !info.uid ||
        companies.length !== 1 || (!renamed && companies[0].name !== 'DEMO Sunrise Trading')) {
      throw new Error('Expected the practice officer in the practice company only');
    }
    this.context = { ...info.user_context, allowed_company_ids: [companies[0].id] };
    return info;
  }

  call(model, method, args, kwargs = {}) {
    return this.rpc(`/web/dataset/call_kw/${model}/${method}`, {
      model, method, args, kwargs: { context: this.context, ...kwargs },
    });
  }

  // Observe the reply to a real UI action, never replay the write.
  async action(model, method, click, matchArgs) {
    const path = `/web/dataset/call_kw/${model}/${method}`;
    const [response] = await Promise.all([
      // Allow the control's own visibility/enablement check to report first.
      // Two successive screens can ask for the same method during one caption.
      this.page.waitForResponse(r => {
        if (new URL(r.url()).pathname !== path) return false;
        if (!matchArgs) return true;
        const { args, kwargs } = r.request().postDataJSON().params;
        return matchArgs(args, kwargs);
      }, { timeout: 45000 }),
      click(),
    ]);
    const body = await response.json();
    if (!response.ok() || body.error) throw new Error(`Office action failed at ${path}`);
    return body.result;
  }

  async setLanguage(code) {
    await this.call('res.users', 'write', [[this.uid], { lang: code }]);
    if ((await this.session()).user_context.lang !== code) throw new Error(`Could not set language to ${code}`);
  }

  async open(lang) {
    this.lang = lang;
    const info = await this.session();
    this.uid = info.uid;
    const release = info.pb_tenancy?.release;
    await this.page.context().addInitScript(rememberOfficeSession, {
      origin: new URL(cfg.base).origin, uid: info.uid, release,
    });
    if (info.user_context.lang !== this.language.code) {
      this.restoreLanguage = info.user_context.lang;
      await this.setLanguage(this.language.code);
    }
    await this.page.goto(new URL(this.meta.pages[0], cfg.base).href);
    if (new URL(this.page.url()).origin !== new URL(cfg.base).origin) throw new Error('Left the practice site');
    if (release && await this.page.evaluate(() => localStorage.getItem('pb_tenancy.seen_release')) !== release) {
      throw new Error('The practice browser did not remember the current release');
    }
    for (const item of this.meta.menu || []) {
      const target = this.page.locator(item.within).getByRole(item.role || 'button', {
        name: item.name[lang], exact: true,
      });
      await this.settle(target);
      await target.press('Enter');
    }
    const first = this.page.locator(this.meta.ready);
    await first.waitFor({ timeout: this.meta.readyTimeout });
    if (this.meta.workforceLens) {
      await this.page.locator('[data-coach="wf-tabs"] button[aria-current="page"]').waitFor();
    }
    await this.page.evaluate(() => document.fonts.ready.then(() => true));
    await first.evaluate(revealTarget);
    await this.settle(first);
    await this.meta.prepare?.(this);
    await this.checkOverlays('first screen');
  }

  // The recorder takes every marked label from the screen-language sentence.
  // Use the live wording there, including partially translated screens.
  async labels(locator, translations, attribute) {
    await locator.waitFor({ state: 'visible' });
    const raw = attribute ? await locator.getAttribute(attribute) : await locator.textContent();
    const label = raw?.replaceAll('&amp;', '&').replace(/\s+/g, ' ').trim();
    if (!label) throw new Error(`Missing office label on ${locator}`);
    return { ...translations, [this.lang]: label };
  }

  async checkOverlays(where) {
    const seen = await this.page.evaluate(() => window.hvCheckOverlay());
    if (seen) throw new Error(`Help, tour or release overlay at ${where}: ${seen}`);
  }

  async restore() {
    if (this.restoreLanguage) {
      await this.setLanguage(this.restoreLanguage);
      this.restoreLanguage = null;
    }
  }

  // Recheck the live box and loading state after hover and before a click.
  // All outlined controls share one quiet interval. Reuse it only if the
  // same controls are still in the same places.
  async settle(target, { afterMove = false, also = [] } = {}) {
    const deadline = Date.now() + 20000;
    // The first frame of a hover animation can still have the old box.
    const last = afterMove ? null : this.lastSettled;
    this.lastSettled = null;
    const targets = [target, ...also];
    const same = last?.targets.length === targets.length && targets.every((el, i) => last.targets[i] === el);
    let previous = same ? last.position : null;
    let since = last?.since;
    const scheme = this.meta.key === 'office.set-up-a-pay-scheme';
    const busy = this.page.locator('.o_loading_indicator:visible, .o_blockUI:visible, [aria-busy="true"]:visible' +
      (scheme ? ', .pbfs-cfgsw .cs-loading:visible' : ''));
    const isBusy = () => scheme ? busy.evaluateAll(schemePickerBusy) : busy.count();
    if (!previous) await Promise.all(targets.map(el => el.waitFor({ state: 'visible' })));
    while (Date.now() < deadline) {
      const version = this.requestVersion;
      const [loading, ...boxes] = await Promise.all([isBusy(), ...targets.map(el => el.boundingBox({ timeout: 1500 }))]);
      const position = JSON.stringify([version, boxes]);
      if (boxes.some(box => !box) || loading || this.pending.size || version !== this.requestVersion) {
        previous = null;
      } else if (previous !== position) {
        previous = position;
        since = Date.now();
      } else if (Date.now() - since >= 250) {
        this.lastSettled = { targets, position, since };
        return boxes[0];
      }
      await this.page.waitForTimeout(65);
    }
    const detail = [10, 11, 12, 13].includes(this.meta.set) && this.pending.size
      ? ' ' + [...this.pending].map(requestLabel).join(', ') : '';
    throw new Error(`Screen did not settle at ${target} (${this.pending.size} requests pending)${detail}`);
  }
}

// Re-measure after scrolling, language changes and drawer transitions. The
// hover handler checks the icon itself and the text runs of dotted labels,
// including each line of a wrapped heading. Leave room for the pointer dot.
function officePointer(el, start) {
  const pad = 10;
  const blocks = [{ left: innerWidth - 440, right: innerWidth, top: 0, bottom: 180 }];
  const add = r => {
    if (r.width && r.height && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight) {
      blocks.push({ left: Math.floor(r.left) - pad, right: Math.ceil(r.right) + pad,
        top: Math.floor(r.top) - pad, bottom: Math.ceil(r.bottom) + pad });
    }
  };
  for (const icon of document.querySelectorAll('.lrn-i[data-learn-field], .lrn-gloss')) {
    for (const r of icon.getClientRects()) add(r);
  }
  for (const label of document.querySelectorAll('.lrn-fhl-bare[data-lrn-fhl]')) {
    const walker = document.createTreeWalker(label, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.data.trim() || node.parentElement.closest('select, textarea, [contenteditable=true]')) continue;
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) add(r);
    }
  }
  const box = el.getBoundingClientRect();
  const area = start?.box || box;
  const x = Math.round(start?.x ?? (area.left + area.right) / 2);
  const y = Math.round(start?.y ?? (area.top + area.bottom) / 2);
  const clear = p => p.x >= pad && p.x <= innerWidth - pad &&
    p.y >= pad && p.y <= innerHeight - pad && !blocks.some(r =>
      p.x > r.left && p.x < r.right && p.y > r.top && p.y < r.bottom);
  // Prefer a clear part of the target. A fully dotted heading can still
  // be outlined with the dot just outside it. Never click its neighbour.
  if (start?.beside) {
    const gap = pad + 7;
    const left = Math.floor(area.left - gap), right = Math.ceil(area.right + gap);
    const top = Math.floor(area.top - gap), bottom = Math.ceil(area.bottom + gap);
    const nearby = [{ x: left, y }, { x: right, y }, { x, y: bottom }, { x, y: top },
      { x: left, y: bottom }, { x: right, y: bottom }, { x: left, y: top }, { x: right, y: top }];
    const empty = p => {
      const hit = document.elementFromPoint(p.x, p.y);
      return !hit?.closest?.('img, svg, input, select, button, a') &&
        !Array.from(hit?.childNodes || []).some(n => n.nodeType === 3 && n.data.trim());
    };
    const point = nearby.find(p => clear(p) && empty(p)) ||
      nearby.find(p => clear(p) && !document.elementFromPoint(p.x, p.y)?.closest?.('img.av'));
    if (!point) throw new Error('No clear place beside the explanation');
    return { point, blocks, width: innerWidth, height: innerHeight };
  }
  const onTarget = p => p.x >= area.left && p.x < area.right && p.y >= area.top && p.y < area.bottom &&
    el.contains(document.elementFromPoint(p.x, p.y));
  let point = { x, y };
  let hit = clear(point) && onTarget(point);
  if (!hit) {
    const candidates = [point];
    for (const r of blocks) {
      candidates.push({ x: r.left, y }, { x: r.right, y }, { x, y: r.top }, { x, y: r.bottom });
    }
    const distance = p => Math.hypot(p.x - x, p.y - y);
    const safe = candidates.filter(clear).sort((a, b) => distance(a) - distance(b));
    const nearest = safe.find(onTarget);
    point = nearest || safe[0];
    hit = Boolean(nearest);
  }
  if (!point) throw new Error('No clear place for the office pointer');
  const position = hit ? { x: point.x - box.left - el.clientLeft, y: point.y - box.top - el.clientTop } : undefined;
  return { point, position, blocks, width: innerWidth, height: innerHeight };
}

// Route straight stretches between clear corners. Each mouse.move interpolates
// its own events, so check the whole segment, including diagonal approaches.
function pointerRoute(from, { point, blocks, width, height }) {
  const inside = p => blocks.some(r => p.x > r.left && p.x < r.right && p.y > r.top && p.y < r.bottom);
  // A scroll can put a new label under the old position. Leave it in one event.
  if (!from || inside(from)) return [{ ...point, steps: 1 }];
  if (from.x === point.x && from.y === point.y) return [];
  const interval = (a, b, lo, hi) => {
    if (a === b) return a > lo && a < hi ? [0, 1] : [1, 0];
    const l = (lo - a) / (b - a), h = (hi - a) / (b - a);
    return [Math.min(l, h), Math.max(l, h)];
  };
  const clear = (a, b) => !blocks.some(r => {
    const [x0, x1] = interval(a.x, b.x, r.left, r.right);
    const [y0, y1] = interval(a.y, b.y, r.top, r.bottom);
    return Math.max(0, x0, y0) < Math.min(1, x1, y1);
  });
  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  // Spend one movement budget across the entire route. Keep every corner
  // even for short segments, so interpolation still clears each anchor.
  const moves = path => {
    const lengths = path.slice(1).map((p, i) => distance(path[i], p));
    const stride = Math.max(45, lengths.reduce((a, b) => a + b, 0) / 8);
    return lengths.map((length, i) => ({ ...path[i + 1], steps: Math.max(1, Math.round(length / stride)) }));
  };
  if (clear(from, point)) return moves([from, point]);
  const corners = blocks.flatMap(r => [r.left, r.right].flatMap(x => [r.top, r.bottom].map(y => ({ x, y }))))
    .filter(p => p.x > 0 && p.x < width && p.y > 0 && p.y < height && !inside(p));
  const cost = p => distance(from, p) + distance(p, point);
  corners.sort((a, b) => cost(a) - cost(b));
  const queue = [[from]];
  const visited = new Set();
  for (const path of queue) {
    const last = path.at(-1);
    if (clear(last, point)) return moves([...path, point]);
    for (const p of corners) {
      if (!visited.has(p) && clear(last, p)) {
        visited.add(p);
        queue.push([...path, p]);
      }
    }
  }
  // Overlapping anchors may leave no continuous route. Send only a safe endpoint.
  return [{ ...point, steps: 1 }];
}

function pointer(origin) {
  if (location.origin !== origin || window !== window.top) return;
  const dot = document.createElement('div');
  dot.hvPointer = true;
  dot.style.cssText = 'position:fixed;pointer-events:none;z-index:2147483647;width:13px;height:13px;' +
    'border-radius:50%;border:2px solid white;background:#162943;box-shadow:0 1px 5px #0009;transform:translate(-50%,-50%)';
  addEventListener('mousemove', event => {
    if (!document.body) return;
    const layer = event.target?.closest?.('dialog.pbto-modal[open]') || document.body;
    if (dot.parentNode !== layer) layer.appendChild(dot);
    dot.style.left = event.clientX + 'px';
    dot.style.top = event.clientY + 'px';
  }, true);
  const pulseAtPointer = () => {
    if (!document.body) return;
    const pulse = dot.cloneNode();
    pulse.style.background = '#E8590C';
    (dot.parentNode || document.body).appendChild(pulse);
    pulse.animate([1, 3].map((scale, i) => ({
      transform: `translate(-50%,-50%) scale(${scale})`, opacity: 1 - i,
    })), 400).finished.finally(() => pulse.remove());
  };
  addEventListener('mousedown', pulseAtPointer, true);
  addEventListener('hv-selection', pulseAtPointer);
}

async function installOfficeHelpers(context, origin, key) {
  await context.addInitScript(pointer, origin);
  await context.addInitScript(watchScreen, { origin, source: cfg.brandWord.source, clockFix: key === 'office.fix-a-clock-time',
    managerMove: key === 'office.change-a-manager', roleRequest: key === 'office.give-someone-access' });
}

function words(en, vi, id) { return { en, vi, id }; }

module.exports = { Office, officeStorage, installOfficeHelpers, officePointer, pointerRoute, words };
