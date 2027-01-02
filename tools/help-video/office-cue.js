// A wide caption has its own end. Loading, scrolling and waiting for the next
// screen are recorded but do not stretch the outgoing caption or start a new one.
const { minimumMs } = require('./captions');

// Spread the reading time over the short stories. The hire has 13 captions,
// the shortest other story has nine (payroll without an attendance warning).
// Time spent typing and loading already counts towards this pace. Never take
// time away from the text, the voice or the two live visibility checks.
function cueDuration(hire, number, elapsedMs, minimum, readingFloor = 5500) {
  const end = hire ? 95000 * Math.min(1, number / 13) : 60000 * Math.min(1, number / 9);
  return Math.max(hire ? 5000 : readingFloor, minimum, Math.round(end) - elapsedMs);
}

// Scroll the nearest real panel only. In the hire studio the stage grows with
// its contents, while the studio root scrolls under a sticky breadcrumb.
function revealTarget(el, secondary = false) {
  const studio = el.closest('.pbim.pbgs');
  // A wrapped rail can have its own scrollbar. Never scroll the whole
  // studio to move a sticky control, which would move the wage field away.
  const sticky = studio && el.closest('.pbgs-steps, .pbgs-top');
  let panel = sticky ? null : studio;
  if (!panel) {
    for (let p = el.parentElement; p && p !== studio && p !== document.body; p = p.parentElement) {
      if (p.scrollHeight > p.clientHeight && /^(auto|scroll)$/.test(getComputedStyle(p).overflowY)) {
        panel = p;
        break;
      }
    }
  }
  if (!panel || panel === document.scrollingElement) return;
  const r = el.getBoundingClientRect(), frame = panel.getBoundingClientRect();
  const top = Math.max(0, frame.top, studio?.querySelector('.pbgs-top')?.getBoundingClientRect().bottom || 0);
  const bottom = Math.min(innerHeight, frame.bottom);
  // Leave space for sticky headings and footers. For a companion target
  // scroll only the missing edge into view so the first one stays onscreen.
  const inset = Math.min(100, (bottom - top) / 4);
  if (secondary || sticky) {
    const shift = Math.min(0, r.top - top - 5) || Math.max(0, r.bottom - bottom + 5);
    if (shift) panel.scrollBy({ top: shift, behavior: 'instant' });
  } else if (r.top < top + inset || r.bottom > bottom - inset) {
    panel.scrollBy({ top: (r.top + r.bottom - top - bottom) / 2, behavior: 'instant' });
  }
}

// Run both samples in the recorded page. Waiting for a Playwright reply in
// Node can take longer than the check itself, especially during screencasts.
async function inspectCue({ frames, start, planned }) {
  // A list selection or the wage entry can reflow the form. If it took a
  // long time, leave the settled result visible from 30% of the actual cue.
  // Set the length once, before either sample. Never retry a missed sample.
  const duration = Math.max(planned, Math.ceil((Date.now() - start) / 0.30));
  for (const percent of [35, 85]) {
    const at = start + Math.ceil(duration * percent / 100);
    while (Date.now() < at) await new Promise(resolve => setTimeout(resolve, at - Date.now()));
    for (const frame of frames) frame.inspect();
    const late = Date.now() - at;
    if (late > 150) throw new Error(`Missed the ${percent}% visibility check by ${late} ms`);
  }
  return duration;
}

// This handle lives for exactly one cue. A re-render that removes a target,
// an obscured control, or a detached or displaced outline must fail the cue.
function makeOutline(el, { text, hire }) {
  const frame = document.createElement('div');
  frame.style.cssText = 'position:fixed;pointer-events:none;box-sizing:border-box;z-index:2147483646;' +
    'border:3px solid #E8590C;border-radius:6px;background:transparent';
  const bounds = () => {
    if (!text) return el.getBoundingClientRect();
    // The run name, dates, headcount and route text occupy just part of a
    // full-width block. Use its own text node, excluding avatars and help.
    const node = [...el.childNodes].find(n => n.nodeType === 3 && n.data.trim());
    if (!node) throw new Error('Expected visible text on the highlighted row');
    const range = document.createRange();
    const value = text === 'count' ? node.data.split('·')[0] : node.data;
    range.setStart(node, value.search(/\S/));
    range.setEnd(node, value.trimEnd().length);
    return range.getBoundingClientRect();
  };
  const measure = () => {
    if (!el.isConnected || !el.checkVisibility({ visibilityProperty: true, opacityProperty: true })) {
      throw new Error('Target disappeared');
    }
    const r = bounds();
    if (r.width <= 0 || r.height <= 0 || r.top < 5 || r.left < 5 || r.right > innerWidth - 5 || r.bottom > innerHeight - 5) {
      throw new Error('Target or outline is outside the viewport');
    }
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    for (const [px, py] of [[x, y], [r.left + 2, y], [r.right - 2, y], [x, r.top + 2], [x, r.bottom - 2]]) {
      if (!el.contains(document.elementFromPoint(px, py))) throw new Error('Target is clipped or covered');
    }
    if (hire) {
      const bar = document.querySelector('.o_main_navbar')?.getBoundingClientRect();
      const studio = el.closest('.pbim.pbgs');
      const header = studio?.querySelector('.pbgs-top')?.getBoundingClientRect();
      if (!bar || !bar.height || Math.abs(bar.top) > 0.5 || !header ||
          Math.abs(header.top - studio.getBoundingClientRect().top) > 1 || header.top < bar.bottom - 1) {
        throw new Error(`Hire top bar moved (y=${bar?.top}, breadcrumb y=${header?.top})`);
      }
    }
    return { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
  };
  return {
    measure,
    show() {
      const r = measure();
      Object.assign(frame.style, { left: r.left - 5 + 'px', top: r.top - 5 + 'px',
        width: r.right - r.left + 10 + 'px', height: r.bottom - r.top + 10 + 'px' });
      // A native modal sits above every body overlay, regardless of z-index.
      if (!frame.isConnected) (el.closest?.('dialog.pbto-modal[open]') || document.body).appendChild(frame);
    },
    inspect() {
      const r = measure(), f = frame.getBoundingClientRect(), s = getComputedStyle(frame);
      if (!frame.isConnected || !frame.checkVisibility({ visibilityProperty: true, opacityProperty: true }) ||
          s.borderTopStyle !== 'solid' || s.borderTopColor !== 'rgb(232, 89, 12)' || s.borderTopWidth !== '3px' ||
          Math.abs(f.left - r.left + 5) > 1 || Math.abs(f.top - r.top + 5) > 1 ||
          Math.abs(f.right - r.right - 5) > 1 || Math.abs(f.bottom - r.bottom - 5) > 1) {
        throw new Error('Orange outline is missing or no longer surrounds the target');
      }
    },
    remove() { frame.remove(); },
  };
}

async function wideCue(kit, target, { also = [], pointAt, text, action, pick, beforeMove, keyboard = false, park = false, preoutline = false, captionTop = false, receipt = false } = {}) {
  const pending = kit.pendingCue;
  if (!pending) throw new Error('Expected a caption before the office target');
  kit.pendingCue = null;
  const { title, label, chapter } = pending;
  const hire = kit.meta.key === 'office.add-an-employee';
  const targets = [target, ...also];
  const companions = pointAt ? [...also, pointAt] : also;
  const controls = [target, ...companions];
  const frames = [];
  const check = { label: label + ' visible and outlined at 35% and 85%' + (hire ? ', top bar at y = 0' : ''),
    cue: kit.cues.length + 1, ok: false, detail: '' };
  kit.checks.push(check);
  const waitUntil = async deadline => {
    while (Date.now() < deadline) await kit.hold(deadline - Date.now());
  };
  try {
    const show = () => Promise.all(frames.map(handle => handle.evaluate(frame => frame.show())));
    let position;
    const move = async () => {
      const box = await frames[0].evaluate(frame => frame.measure());
      position = await kit.moveOfficePointer(pointAt || target, pointAt ? undefined : { box, beside: !action });
      // Hover can lift a card or move the rail after typing changes its summary.
      await kit.office.settle(target, { afterMove: true, also: companions });
    };
    const ready = async () => {
      await Promise.all(controls.map(el => el.waitFor({ state: 'visible' })));
      for (const el of controls) await el.evaluate(revealTarget, el !== target);
      await kit.office.settle(target, { also: companions });
      if (keyboard) {
        if (action !== 'click') throw new Error('Keyboard activation requires a button');
        await target.focus();
        await kit.office.settle(target, { also: companions });
        // Focus can scroll a wrapping drawer just far enough for the button,
        // leaving its outline offscreen. Recheck the settled layout before
        // drawing anything, keeping companions in the same panel visible.
        for (const el of controls) await el.evaluate(revealTarget, el !== target);
        await kit.office.settle(target, { also: companions });
      }
      if (hire || kit.meta.set >= 11) {
        const notices = kit.page.locator('.pbgs-toast:visible, .o_notification:visible');
        // Keep the actual pending decision in view. Any *other* toast
        // still blocks this shot, as it does on every other screen.
        const others = receipt ? notices.filter({ hasNot: target }) : notices;
        await others.first().waitFor({ state: 'hidden' });
      }
      await Promise.all([kit.office.checkOverlays(label), kit.brandCheck(label), kit._screenLanguage()]);
      for (const el of targets) {
        frames.push(await el.evaluateHandle(makeOutline, { hire, text: el === target && text }));
      }
      if (preoutline && !beforeMove) await show();
      // A drawer button can be inside the area reserved for notifications.
      // Outline and check it as usual, leaving the pointer parked for Enter.
      if (keyboard) return;
      if (park) {
        // Read-only header values can sit entirely inside the notification area.
        // Keep the pointer away. Both outline checks still apply.
        if (action || pick || beforeMove) throw new Error('Only explanations may park the pointer');
      } else if (!beforeMove) await move();
    };
    // Finish creating the handles before cleanup even if speech synthesis fails.
    // Keep the two overlapping waits separate in the private run report.
    // Failed recordings have no subtitle file to recover the gaps from.
    const timing = kit.meta.prepareNarration && (check.timingMs = {});
    const begin = timing && Date.now();
    if (timing) timing.beforeCue = begin - kit.started - Math.round((kit.cues.at(-1)?.end || 0) * 1000);
    const timed = (key, task) => timing ? task.finally(() => { timing[key] = Date.now() - begin; }) : task;
    const [speech, view] = await Promise.allSettled([timed('voice', kit.narration.measure(title)), timed('screen', ready())]);
    if (view.status === 'rejected') throw view.reason;
    if (speech.status === 'rejected') throw speech.reason;
    await show();
    const start = Date.now();
    const planned = cueDuration(hire, check.cue, start - kit.started, minimumMs(title, kit.lang, speech.value), kit.meta.readingFloor);
    const cue = { title, start: (start - kit.started) / 1000, end: (start + planned - kit.started) / 1000 };
    // The Leave studios and table drawers move their controls as they
    // scroll. Place the caption after focus and the final layout check.
    if (kit.meta.set >= 11) {
      const box = await target.boundingBox();
      if (box && box.y > 180 && box.y + box.height > 535) captionTop = true;
    }
    if (captionTop) cue.captionTop = true;
    kit.cues.push(cue);
    if (chapter) kit.chapters.push({ start: kit.cues.length === 1 ? 0 : cue.start, title: chapter });
    if (beforeMove) {
      await beforeMove();
      await move();
      await show();
    }
    if (pick) {
      // Let viewers see the open list, then keep the selected item on
      // screen for both visibility checks and the rest of the caption.
      await waitUntil(start + planned * 0.15);
      await pick();
      await show();
    }
    const duration = await kit.page.evaluate(inspectCue, { frames, start, planned });
    if (timing) timing.display = duration;
    cue.end = (start + duration - kit.started) / 1000;
    if (action) {
      await kit.office.settle(target, { also: companions });
      await kit.office.checkOverlays('before ' + action);
      if (!await target.isEnabled()) throw new Error('Disabled office control');
      if (!keyboard && !position) throw new Error('No clear point on the office control');
      await frames[0].evaluate(frame => frame.inspect());
      // Show the press on the original screen. Release only after the pulse,
      // so an opening drawer cannot inherit a pulse over an unrelated action.
      await waitUntil(start + duration - 480);
      if (action === 'click' && !keyboard) {
        await target.evaluate((el, p) => {
          const hit = document.elementFromPoint(p.x, p.y);
          if (!el.contains(hit) || hit.closest('.lrn-i, .lrn-gloss')) throw new Error('Click target changed');
        }, kit.lastPoint);
        await kit.page.mouse.down();
      } else if (!keyboard) {
        await kit.page.evaluate(() => dispatchEvent(new Event('hv-selection')));
      }
    }
    await waitUntil(start + duration);
    if (keyboard) await target.press('Enter');
    else if (action === 'click') await kit.page.mouse.up();
    check.ok = true;
  } catch (error) {
    check.detail = error.message;
    throw new Error(`${label}: ${error.message}`, { cause: error });
  } finally {
    // A real navigation may already have disposed of the old document.
    await Promise.all(frames.map(async handle => {
      await handle.evaluate(frame => frame.remove()).catch(() => {});
      await handle.dispose();
    }));
  }
}

module.exports = { wideCue, revealTarget, cueDuration };
