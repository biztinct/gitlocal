/** @odoo-module **/
/**
 * <HubShell/> — the workspace every Option-A mission is built from.
 *
 * This is `pb_mission`'s shell with Workforce taken out of it. The geometry, the
 * tokens and the interaction rules are lifted unchanged (a dark #241F52 command
 * bar, a 72px white lens rail of 60px buttons with an icon above a short capital
 * label, always visible (NAV ledger R1, 2026-10-20), a full-bleed canvas, an
 * optional 268px right dock) because the point of a kit is that the fifth hub
 * looks like the first one, not that it looks new.
 *
 * What the shell owns:
 *   1. the command bar — brand chip, an optional back chip, a `context` slot for
 *      the hub's own segments, the period tracker, the ⌘K launcher, an optional
 *      cog, the user;
 *   2. the lens rail, which lens is showing, and remembering it per hub;
 *   3. group gating: a lens this persona cannot use is ABSENT, not disabled — an
 *      offer the server would refuse is worse than no offer (W29);
 *   4. arrival routing (`pb_lens` / `pb_focus` / `pb_back`, see hub_nav.js);
 *   5. the canvas box, which is definite-height and creates NO stacking context,
 *      because an embedded cockpit's `position: fixed; z-index: 1050` modal must
 *      still resolve against the root (W20/W37).
 *
 * What it deliberately does NOT own: any data. The shell ships no model, no ACL,
 * no RPC — `user.hasGroup` is the only server round trip in the file, and it is
 * cached by the user service. Everything on screen is handed in by the hub.
 *
 * Binding non-goal for Cycle 1: `pb_mission` is NOT refactored onto this. It
 * keeps its own copy of the shape until a later cycle retires it.
 */
import {
    Component, useState, useEffect, useRef, onWillStart, onWillUnmount,
    onMounted, onPatched,
} from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { isMacOS } from "@web/core/browser/feature_detection";
import { user } from "@web/core/user";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";
import { HubBackChip, HUB_LENS_KEY, railKeydown, hubBack } from "@pb_hub/js/hub_nav";
import { provideNavigationMemory } from "@pb_hub/js/navigation_state";
import { hubLocationTitle } from "@pb_hub/js/navigation";
import { HubTracker } from "@pb_hub/js/hub_tracker";
import { featureGate, featuresState } from "@pb_hub/js/hub_features";
import { HubFeatureOff } from "@pb_hub/js/hub_feature_off";
import { publishPlace, clearPlace } from "@pb_hub/js/hub_place";
import { resolveLensAccess } from "@pb_hub/js/hub_gates";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";

/**
 * `pbhub.<config.key>.lens.v1` — namespaced per hub, versioned per shape.
 *
 * Returns null for a hub that declared no key, and the shell then simply does
 * not remember its lens. The alternative — writing `pbhub.undefined.lens.v1` —
 * is worse than not persisting: two keyless hubs would silently share one slot
 * and each would open on the other's last lens.
 */
export function hubLensStorageKey(key) {
    return key ? `pbhub.${key}.lens.v1` : null;
}

export class HubShell extends Component {
    static template = "pb_hub.HubShell";
    static components = { HubBackChip, HubTracker, HubFeatureOff };
    static props = {
        /**
         * The hub's whole definition. ONE object, so a hub declares itself at
         * module level and the shell's props never change identity between
         * renders — a fresh literal per render would recreate every lens on
         * every keystroke elsewhere on the page (the refetch trap P1a fixed
         * twice, W21).
         *
         * {
         *   key:     "pay",                       // localStorage namespace
         *   brand:   { label, icon },
         *   feature?: "insights",                 // the whole hub is one part
         *                                         // of the product; a company
         *                                         // without it gets the "not
         *                                         // switched on" page instead
         *   lenses:  [ { key, icon, label,
         *                title?: "Payroll inputs", // the full name, shown as
         *                                         // the rail tooltip when the
         *                                         // label is a short word (NAV P2)
         *                groups?: [xmlid],        // absent lens if not granted
         *                probe?: { model, method }, // and absent if this
         *                                         // @api.model call is falsy
         *                feature?: "bank_ocr",    // absent, or locked, if the
         *                                         // company has not got it
         *                Component?,              // omitted = placeholder lens
         *                props?: {},              // merged into the lens props
         *                wantsArrival?: true      // also receive `arrival`
         *                pinned?: true,           // RAIL FIT 2026-11-02: drawn
         *                                         // at the foot of the rail
         *                                         // under a hairline (Access,
         *                                         // Set-up); folds first
         *                under?: "insights",      // RAIL FIT: not on the rail;
         *                                         // a TAB inside that lens,
         *                                         // which must accept
         *                                         // `subLenses`/`tab`/`onTab`
         *                                         // (PbModuleInsights does).
         *                                         // Without that parent on
         *                                         // the rail it is an ordinary
         *                                         // rail item again.
         *              } ],
         *   dock?:    Component,                  // 268px right column
         *   tracker?: { label, stage, total, onClick? },
         *   cog?:     () => {},                   // renders the cog button
         *   defaultLens?: "run",                  // else the first allowed lens
         *   rememberLens?: false,                 // always open on defaultLens
         * }
         */
        config: { type: Object },
        // The client action that opened this hub. Optional and typed, so it is
        // passed as `{}` and never as `null` — a typed optional prop still
        // rejects null (W35).
        action: { type: Object, optional: true },
        slots: { type: Object, optional: true },
        "*": true,
    };

    setup() {
        this.actionService = useService("action");
        this.orm = useService("orm");
        this.palette = useService("pb_hub_palette");
        this.dialogService = useService("dialog");

        // WHICH PARTS OF THE PRODUCT THIS COMPANY HAS, WATCHED RATHER THAN
        // READ. `useState` on the Platform Link's own reactive state means the
        // rail repaints on its own when the platform flips a switch — the
        // once-a-minute read that already exists brings the change in, and a
        // tile fades out without anybody reloading anything. Null on a
        // database with no Platform Link, and then everything is simply on.
        // The RETURN VALUE of `useState` is the subscription: a component is
        // registered by the reads it makes through the object it was handed
        // back, and a discarded `useState` watches nothing at all. So the proxy
        // is kept, and `gate()` touches it.
        const feats = featuresState(this.env);
        this._features = feats ? useState(feats) : null;

        // Read ONCE, in setup, from props. Never written back anywhere.
        this.arrival = this._arrival();
        this.navigationMemory = provideNavigationMemory(this.props.action);

        this.state = useState({
            lens: this.navigationMemory.lens || this.arrival.lens || this._restoreLens(),
            // RAIL FIT: the `under` lens shown as a tab inside `lens`, or "".
            sub: "",
            // key -> boolean; null while unresolved, which the rail reads as
            // "show everything" so the shell never flashes an empty rail
            allowed: null,
            // RAIL FIT: rail keys that did not fit the window's height and
            // sit behind MORE instead. Never the selected lens.
            folded: [],
            moreOpen: false,
        });

        // RAIL FIT (2026-11-02). A rail taller than the window used to scroll
        // inside itself, and a classic scrollbar (Windows, any Mac with a
        // mouse) took 16px of the 72px column and sliced every label. Now the
        // rail never scrolls: what does not fit folds into MORE. Measured on
        // every patch and every rail resize; the measure only writes state
        // when the answer changes, so it cannot loop.
        this.railRef = useRef("rail");
        this.moreRef = useRef("more");
        this._onSubTab = (key) => this._setSub(key);
        this._childProps = {};
        onMounted(() => {
            this._fitRail();
            if (window.ResizeObserver && this.railRef.el) {
                this._railObserver = new ResizeObserver(() => this._fitRail());
                this._railObserver.observe(this.railRef.el);
            }
            // Web fonts arrive after the first paint and change label heights.
            if (document.fonts && document.fonts.ready) {
                document.fonts.ready.then(() => this._fitRail());
            }
        });
        onPatched(() => this._fitRail());
        onWillUnmount(() => {
            if (this._railObserver) { this._railObserver.disconnect(); }
        });
        // MORE closes on a press anywhere outside it.
        useEffect(
            (open) => {
                if (!open) { return; }
                const away = (ev) => {
                    const nav = this.railRef.el && this.railRef.el.parentElement;
                    if (nav && !nav.contains(ev.target)) { this.state.moreOpen = false; }
                };
                document.addEventListener("pointerdown", away, true);
                const first = this.moreRef.el && this.moreRef.el.querySelector(".pbhub-more__i");
                if (first) { first.focus(); }
                return () => document.removeEventListener("pointerdown", away, true);
            },
            () => [this.state.moreOpen],
        );

        // lensProps memo (see the getter). Module-level constants would be
        // shared between two hubs on one page; instance fields are not.
        this._propsFor = null;
        this._propsCache = null;
        this._emptyProps = {};

        // The arrival payload a `wantsArrival` lens receives, built ONCE: the
        // lens props are re-memoised whenever the lens changes, and a fresh
        // object per mount would make one deep link look like a new one every
        // time the reader comes back to that tab.
        this._arrivalProp = { lens: this.arrival.lens || "", focus: this.arrival.focus };

        onWillStart(async () => { await this._resolveAccess(); });

        // LEARN REFRESH step 1 — say where we are (hub_place.js). An effect,
        // so it runs after the patch and never writes during a render; the
        // deps are exactly what a reader shows: the lens, who may see what,
        // and which parts of the product are switched on.
        useEffect(
            () => { this._publishPlace(); },
            () => [this.state.lens, this.state.allowed,
                   this._features ? this._features.features_sig : 0],
        );
        onWillUnmount(() => clearPlace(this));
    }

    _publishPlace() {
        // The sub-tab is where the reader IS (Insights › Budget), so memory,
        // the location row and Learn all name it rather than its parent.
        this.navigationMemory.lens = this.state.sub || this.state.lens;
        const title = hubLocationTitle(this.config.key, this.placeDef);
        if (title && this.env.config?.setDisplayName) { this.env.config.setDisplayName(title); }
        const tag = (this.props.action && this.props.action.tag) || "";
        if (!tag) { return; }
        publishPlace(this, {
            tag,
            hubKey: this.config.key || "",
            hubLabel: this.brand.label,
            lens: this.state.sub || this.state.lens,
            lenses: this.lenses.map((l) => ({ key: l.key, label: l.label,
                                              icon: l.icon,
                                              locked: this.isLocked(l) })),
            ready: this.state.allowed !== null,
            switchTo: (key) => this.setLens(key),
        });
    }

    ic(n, s = 17) { return ic(n, s); }

    // --------------------------------------------------------------- config
    get config() { return this.props.config; }
    get navigationLabel() { return _t("Views in %s", this.brand.label); }
    get brand() { return this.config.brand || { label: "", icon: "compass" }; }
    get tracker() { return this.config.tracker || null; }
    get back() { return this.arrival.back; }
    get locationTitle() { return hubLocationTitle(this.config.key, this.placeDef); }
    get hasCog() { return typeof this.config.cog === "function"; }

    // --------------------------------------------------------------- arrival
    /**
     * What the action that opened this hub asked for (hub_nav.js).
     *
     * `pb_focus` is carried but not acted on by the shell itself in C1: it means
     * "a pinned selection is a FILTER, not a panel to pop over what I was sent to
     * read" (W26), and C1's shell owns no person surface to pop. A lens that
     * wants it declares `wantsArrival` and receives the whole payload.
     */
    _arrival() {
        const ctx = (this.props.action && this.props.action.context) || {};
        const keys = (this.config.lenses || []).map((l) => l.key);
        const asked = ctx[HUB_LENS_KEY];
        return {
            lens: keys.includes(asked) ? asked : null,
            focus: ctx.pb_focus || "",
            // a back door with no destination is not a back door
            back: hubBack(this.props),
        };
    }

    /** The localStorage slot, or null when this hub keeps no memory. */
    get _lensStorageKey() {
        // A hub whose first tab IS the point (Home opens on Pulse) says
        // `rememberLens: false`; it then neither reads nor writes the slot.
        return this.config.rememberLens === false
            ? null : hubLensStorageKey(this.config.key);
    }

    _restoreLens() {
        const keys = (this.config.lenses || []).map((l) => l.key);
        const storageKey = this._lensStorageKey;
        try {
            const v = storageKey && window.localStorage.getItem(storageKey);
            if (keys.includes(v)) { return v; }
        } catch { /* private mode */ }
        if (keys.includes(this.config.defaultLens)) { return this.config.defaultLens; }
        return keys[0] || "";
    }

    // ---------------------------------------------------------------- access
    /**
     * Which lenses go on the rail.
     *
     * Same shape and same reasoning as `pb_mission._resolveAccess`: ask the
     * questions the retired rail items asked, so collapsing several doors into
     * one hub cannot advertise a surface whose facade would answer AccessError.
     *
     * Fails OPEN per group — an xmlid that will not resolve means the module is
     * not installed, and treating that as "denied" would hide a lens for the
     * wrong reason. Nothing here is a security boundary; every facade keeps its
     * own (W12).
     */
    async _resolveAccess() {
        const lenses = this.config.lenses || [];
        // Groups (any-of, failing open), then THE SCREEN'S OWN QUESTION for a
        // lens whose door is not a group — Hiring lets a department head in
        // and keeps an administrator out; Goals opens for whoever has a sheet
        // to see. One resolver (hub_gates.js), shared with the learning
        // surfaces that must know a tab is gated before anybody opens it.
        const allowed = await resolveLensAccess(lenses, this.orm);
        this.state.allowed = allowed;
        // Never open on a lens this persona cannot read: a remembered lens or a
        // stale deep link would land them on an error state. A lens the company
        // has not bought counts too — a deep link to a surface that is not
        // switched on must land on the rail's first real lens, not on a padlock
        // somebody has to click their way out of.
        const usable = (l) => allowed[l.key] && this.gate(l.feature).shown
            && !this.gate(l.feature).locked;
        if (!usable({ key: this.state.lens, feature: this._featureOfLens(this.state.lens) })) {
            const first = lenses.find(usable);
            this._settle(first ? first.key : this.state.lens);
        } else {
            this._settle(this.state.lens);
        }
    }

    /**
     * Put `key` on screen: a lens that lives `under` another one becomes that
     * lens with `key` as its tab, everything else is itself. Reads `lenses`,
     * so it must run after `allowed` is known.
     */
    _settle(key) {
        const def = (this.config.lenses || []).find((l) => l.key === key);
        if (def && this._parentShown(def)) {
            this.state.lens = def.under;
            this.state.sub = key;
        } else {
            this.state.lens = key;
            this.state.sub = "";
        }
    }

    /** True when `def` sits as a tab inside a parent that is on the rail. */
    _parentShown(def) {
        return !!def.under && this.lenses.some((p) => p.key === def.under && !p.under);
    }

    // ------------------------------------------------ parts of the product
    //
    // A lens says which part of the product it belongs to; a whole hub may say
    // it too. Everything below asks the same one function, so "hidden" and
    // "shown locked" cannot be decided one way on the rail and another way on
    // the canvas.

    /** (shown, locked, text) for a feature key. Everything on when absent. */
    gate(key) {
        // One read, against the one value that moves when the platform flips a
        // switch — which is what makes a tile fade out inside a minute with
        // nobody reloading anything. Watching a map instead would repaint this
        // hub once a minute for ever, because the maps are replaced on every
        // read whether or not an answer changed.
        if (this._features) { void this._features.features_sig; }
        return featureGate(this.env, key);
    }

    _featureOfLens(key) {
        const def = (this.config.lenses || []).find((l) => l.key === key);
        return (def && def.feature) || "";
    }

    /** The whole hub, when the hub itself is one part of the product. */
    get hubGate() { return this.gate(this.config.feature); }

    /** True when this company simply has not got this hub. */
    get hubOff() {
        const g = this.hubGate;
        return !g.shown || g.locked;
    }

    /**
     * What the canvas says when somebody arrives at a hub their company has
     * not got — typed into the address bar, followed from a bookmark, or sent
     * a link by a colleague at another company.
     *
     * ZERO DEAD ENDS IS THE WHOLE REASON THIS EXISTS. Taking the entry off the
     * rail stops people FINDING the door; it does nothing about the people who
     * already know where it is. Without this they would get an empty workspace
     * or a stack trace; with it they get one sentence and a way back.
     */
    get hubOffText() {
        return this.hubGate.text
            || _t("This part of Payobook is not switched on for your company.");
    }

    // ---------------------------------------------------------------- lenses
    get lenses() {
        const allowed = this.state.allowed;
        return (this.config.lenses || [])
            .filter((l) => !allowed || allowed[l.key])
            // A lens the company has not got is ABSENT when the platform said
            // hide, and still on the rail with a padlock when it said lock.
            .filter((l) => this.gate(l.feature).shown);
    }

    /** True while this rail button should be drawn with a padlock. */
    isLocked(lens) { return this.gate(lens.feature).locked; }

    // ------------------------------------------------------- RAIL FIT
    /** What the rail draws: every lens except those living inside another. */
    get railLenses() { return this.lenses.filter((l) => !this._parentShown(l)); }
    get scrollWorkScreens() {
        return this.railLenses.some(l => l.pinned && l.icon === "settings");
    }
    get mainLenses() { return this.railLenses.filter((l) => !l.pinned); }
    get pinnedLenses() { return this.railLenses.filter((l) => l.pinned); }
    /** In rail order: the main list first, pinned items (Access) last. */
    get foldedLenses() {
        return this.mainLenses.concat(this.pinnedLenses).filter((l) => this.isFolded(l));
    }
    isFolded(l) { return this.state.folded.includes(l.key); }
    /** Pinned items still on screen, plus MORE when anything folded. */
    get hasFoot() {
        return this.state.folded.length > 0
            || this.pinnedLenses.some((l) => !this.isFolded(l));
    }
    get moreLabel() { return _t("More"); }
    get moreTitle() { return _t("More in %s", this.brand.label); }

    /**
     * Fold the tail of the rail into MORE when the items are taller than the
     * column. Pinned items fold first, then the main list from the end; the
     * selected lens always stays. Folded buttons are still in the DOM (hidden,
     * out of flow) so their heights can be measured without guessing.
     */
    _fitRail() {
        const el = this.railRef.el;
        if (!el) { return; }
        let folded = [];
        const phone = window.matchMedia && window.matchMedia("(max-width: 767px)").matches;
        if (!phone && !this.scrollWorkScreens && el.clientHeight > 0) {
            const cs = window.getComputedStyle(el);
            const avail = el.clientHeight - parseFloat(cs.paddingTop || 0)
                - parseFloat(cs.paddingBottom || 0);
            const gap = parseFloat(cs.rowGap) || 4;
            const h = {};
            for (const b of el.querySelectorAll(".pbhub-rail__b[data-lens]")) {
                h[b.dataset.lens] = b.offsetHeight;
            }
            const more = el.querySelector(".pbhub-rail__more");
            const foot = 10;   // the foot's hairline and its padding
            const main = this.mainLenses.map((l) => l.key);
            const pinned = this.pinnedLenses.map((l) => l.key);
            const sum = (keys) => keys.reduce((s, k) => s + (h[k] || 0) + gap, 0);
            const need = sum(main) + (pinned.length ? foot + sum(pinned) : 0);
            if (need > avail + 1) {
                const on = this.state.lens;
                const keepPinned = pinned.includes(on) ? [on] : [];
                let budget = avail - foot - ((more && more.offsetHeight) || 52) - gap
                    - sum(keepPinned);
                if (main.includes(on)) { budget -= (h[on] || 0) + gap; }
                // A prefix of the main list fits; the selected item is kept
                // wherever it sits (its room was reserved above), so the scan
                // never stops before reaching it.
                const keep = [];
                let full = false;
                for (const k of main) {
                    if (k === on) { keep.push(k); continue; }
                    if (full) { continue; }
                    const cost = (h[k] || 0) + gap;
                    if (cost > budget) { full = true; continue; }
                    keep.push(k);
                    budget -= cost;
                }
                folded = main.concat(pinned)
                    .filter((k) => !keep.includes(k) && !keepPinned.includes(k));
            }
        }
        if (folded.join("|") !== this.state.folded.join("|")) {
            this.state.folded = folded;
            if (!folded.length) { this.state.moreOpen = false; }
        }
    }

    toggleMore() { this.state.moreOpen = !this.state.moreOpen; }

    pickFolded(key) {
        this.state.moreOpen = false;
        this.setLens(key);
    }

    /** Up / Down / Home / End inside MORE; Escape returns to the MORE button. */
    onMoreKeydown(ev) {
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.state.moreOpen = false;
            const btn = this.railRef.el && this.railRef.el.querySelector(".pbhub-rail__more");
            if (btn) { btn.focus(); }
            return;
        }
        railKeydown(ev, ".pbhub-more__i");
    }

    // ------------------------------------------------- tabs inside a lens
    /** The `under` lenses the given rail lens hosts as tabs, in rail order. */
    _subLensesFor(key) {
        return this.lenses
            .filter((l) => l.under === key && !this.isLocked(l))
            .map((l) => ({
                key: l.key, label: l.title || l.label, icon: l.icon,
                Component: l.Component, props: this._childPropsFor(l),
            }));
    }

    /** Identity-stable props per hosted lens (W21), arrival included. */
    _childPropsFor(def) {
        if (!this._childProps[def.key]) {
            const props = { embedded: true, ...(def.props || {}) };
            if (def.wantsArrival) { props.arrival = this._arrivalProp; }
            this._childProps[def.key] = props;
        }
        return this._childProps[def.key];
    }

    /** A tab press inside the host: remember it like a rail press. */
    _setSub(key) {
        const isSub = (this.config.lenses || []).some(
            (l) => l.key === key && l.under === this.state.lens);
        const sub = isSub ? key : "";
        if (sub === this.state.sub) { return; }
        this.state.sub = sub;
        this._publishPlace();
        this._remember(sub || this.state.lens);
    }

    _remember(key) {
        const storageKey = this._lensStorageKey;
        if (!storageKey) { return; }
        try {
            window.localStorage.setItem(storageKey, key);
        } catch { /* private mode */ }
    }

    get lensDef() {
        return (this.config.lenses || []).find((l) => l.key === this.state.lens)
            || null;
    }

    /** The lens the reader is actually looking at: the tab, else the lens. */
    get placeDef() {
        const sub = this.state.sub
            && (this.config.lenses || []).find((l) => l.key === this.state.sub);
        return sub || this.lensDef;
    }

    /** The lens on screen is one this company has not got. */
    get lensLocked() {
        const def = this.lensDef;
        return !!def && this.gate(def.feature).locked;
    }

    get lensLockText() {
        const def = this.lensDef;
        return (def && this.gate(def.feature).text)
            || _t("This part of Payobook is not switched on for your company.");
    }

    /**
     * The padlock's own dialog: one sentence, one button, no dead end.
     * Deliberately the same shape the rail answers a locked entry with, so the
     * two surfaces feel like one product.
     */
    openLock(lens) {
        this.dialogService.add(AlertDialog, {
            title: _t("Not switched on for your company"),
            body: this.gate(lens.feature).text
                || _t("This part of Payobook is not switched on for your company."),
            confirmLabel: _t("Got it"),
        });
    }

    /**
     * The props the current lens is mounted with.
     *
     * `embedded: true` is the W17 contract: it suppresses only the chrome the
     * hub already owns (the cockpit's own hero, title and context bar), never
     * its logic and never its facade calls.
     *
     * `arrival` is opt-in (`wantsArrival`) because an unknown prop is a hard
     * validation error in dev mode — a lens receives the deep link only if it
     * has said it reads one.
     */
    get lensProps() {
        const def = this.lensDef;
        if (!def) { return this._emptyProps; }
        // Memoised per lens: a getter that returns a FRESH object on every
        // render makes OWL see the child's props as changed every time the
        // shell repaints, which re-runs the cockpit's onWillUpdateProps fetch
        // for nothing. Stable identity per lens is the same rule the LENSES
        // feature maps in pb_mission are written to.
        // RAIL FIT: a lens hosting tabs is re-memoised per tab, so the host
        // sees `tab` change when a rail press or a deep link moves it.
        const memo = `${def.key}|${this.state.sub}`;
        if (this._propsFor === memo) { return this._propsCache; }
        const props = { embedded: true, ...(def.props || {}) };
        if (def.wantsArrival) {
            props.arrival = this._arrivalProp;
        }
        const subs = this._subLensesFor(def.key);
        if (subs.length) {
            props.subLenses = subs;
            props.tab = this.state.sub || undefined;
            props.onTab = this._onSubTab;
        }
        this._propsFor = memo;
        this._propsCache = props;
        return props;
    }

    setLens(key) {
        const keys = (this.config.lenses || []).map((l) => l.key);
        if (!keys.includes(key)) { return; }
        // A padlock is a door that says why, not a door that does nothing: the
        // click is answered with the sentence rather than swallowed. Checked
        // BEFORE the "already on this lens" test, so clicking the padlock
        // twice tells you twice.
        const def = (this.config.lenses || []).find((l) => l.key === key);
        if (def && this.gate(def.feature).locked) { this.openLock(def); return; }
        if (this.state.allowed && !this.state.allowed[key]) { return; }
        this.state.moreOpen = false;
        const lens = def && this._parentShown(def) ? def.under : key;
        const sub = lens === key ? "" : key;
        if (this.state.lens === lens && this.state.sub === sub) { return; }
        this.state.lens = lens;
        this.state.sub = sub;
        // Said NOW, from the click, not after the patch: OWL does not patch
        // the shell until the new lens has finished loading, and the helper
        // must follow the tab the reader pressed, not the data behind it.
        this._publishPlace();
        this._remember(key);
    }

    /**
     * Up / Down (and Home / End) walk the rail with the keyboard; Enter and
     * Space on the focused button open the lens through `setLens` above, as a
     * click does (NAV P1). The helper is shared with pb_mission's own rail.
     * Folded buttons are hidden and skipped; MORE is part of the walk.
     */
    onRailKeydown(ev) { railKeydown(ev, ".pbhub-rail__b:not(.is-folded)"); }

    // ------------------------------------------------------------ ⌘K palette
    /** "⌘K" on macOS, "Ctrl K" elsewhere — the label must match the key. */
    get paletteHint() { return isMacOS() ? "⌘K" : "Ctrl K"; }

    /**
     * The launcher opens the GLOBAL palette (the service), not a private one.
     * A hub with its own palette would be the thing the yield rule exists to
     * work around; the kit does not create that problem for itself.
     */
    openPalette() { this.palette.open(); }

    // ------------------------------------------------------------------ cog
    openCog() { if (this.hasCog) { this.config.cog(); } }

    // ------------------------------------------------------------------ user
    get userName() { return user.name || ""; }

    get userInitials() {
        return (this.userName || "U").split(" ").filter(Boolean)
            .map((p) => p[0]).join("").slice(0, 2).toUpperCase() || "U";
    }

    get emptyLensLabel() { return _t("This lens has no surface yet."); }
}
