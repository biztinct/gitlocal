/** @odoo-module **/
/**
 * Employee 360 drawer — a bespoke slide-in over the People roster with three
 * tabs (Profile · Documents · Timeline). It registers into the soft
 * "pb_people_drawer" registry so the People cockpit mounts it ONLY when this
 * module is installed; People stays fully installable without the vault.
 *
 * RPC facade: pb.people (get_employee_360 / vault_* / get_timeline_page). Teal
 * .ppl theme. Lucide icons only. Wage VALUES are masked server-side for
 * non-payroll-managers — the client never sees a number it may not show.
 */
import { Component, useState, onWillStart, onMounted, useExternalListener } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService, useBus } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic, CAT_ICON } from "@pb_employee_vault/js/pev_icons";

let vaultInstance = 0;
const MODEL = "pb.people";
const STATE_CLS = { open: "ok", close: "warn", draft: "info", cancel: "muted", none: "muted", expired: "warn", running: "ok" };
const KIND_TONE = { employee: "indigo", contract: "teal", bank: "cyan", approval: "green" };

export class Employee360Drawer extends Component {
    static template = "pb_employee_vault.Employee360Drawer";
    static props = {
        empId: { type: [Number, String] },
        embedded: { type: Boolean, optional: true },
        onClose: { type: Function, optional: true },
    };

    setup() {
        this.filePrefix = "pev-file-" + (++vaultInstance) + "-";
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.overlay = useService("overlay");
        this.state = useState({
            loaded: false, shown: false, busy: false,
            tab: "profile", d: null,
            tlOffset: 0, uploadCatId: null, uploading: false, uploadDraft: null,
        });
        useBus(this.env.bus, "PB-EMPLOYEE-DOCUMENTS-CHANGED", ({ detail }) => {
            if (detail.employeeId === Number(this.props.empId) && detail.source !== this.filePrefix) {
                this.load();
            }
        });
        onWillStart(() => this.load());
        onMounted(() => { this.state.shown = true; });
        // ESC closes (capture phase — the roster does not consume Escape, but
        // capture is the safe C3 pattern for a non-focus-stealing overlay).
        useExternalListener(window, "keydown", (ev) => {
            // PayAI is open on top of this drawer (its Desk says so on its host):
            // Escape closes PayAI alone. Asked here, before any patched `onKey`.
            if (ev.key === "Escape" && document.querySelector(".lrn-coachhost[data-desk-over]")) { return; }
            this.onKey(ev);
        }, { capture: true });
    }

    ic(n, s = 16) { return ic(n, s); }
    catIcon(code) { return ic(CAT_ICON[code] || "file", 18); }

    /**
     * The chip seam on this drawer's header.
     *
     * The People cockpit's own drawer slot (`pb_people_drawer`) is
     * single-occupant and this component fills it, so a second module has
     * nowhere to say one line about a person. This registry is that place:
     * `pb_employee_360_chips` holds small components that each render one chip
     * beside the job, the manager and the contract state. GROUP P2's "Paid by"
     * is the first of them.
     *
     * Read once per mount rather than in a getter that returns a fresh array
     * on every paint (W21) — the chips receive stable props and must not
     * remount while somebody is reading them.
     */
    get extraChips() {
        if (!this._chips) {
            const cat = registry.category("pb_employee_360_chips");
            this._chips = cat.getEntries().map(
                ([key, Component]) => ({ key, Component }));
        }
        return this._chips;
    }

    get chipProps() {
        const id = Number(this.props.empId);
        if (!this._chipProps || this._chipProps.empId !== id) {
            // FILLIN P2 B4 — a chip may open a contract in the side panel
            // (`onOpenContract(contractId, tab)`); built once per person so the
            // chips never remount while somebody reads them.
            this._chipProps = {
                empId: id,
                onOpenContract: (cid, tab) => this.openContract(cid, tab),
            };
        }
        return this._chipProps;
    }
    /**
     * The props ONE chip declares, out of `chipProps`: OWL checks props in
     * debug mode, so a chip that does not take `onOpenContract` (the "Paid by"
     * chip) must not be handed it. Cached per person and chip so the object
     * stays stable between paints.
     */
    chipPropsFor(chip) {
        const all = this.chipProps;
        this._chipPropsBy = this._chipPropsBy || {};
        const cached = this._chipPropsBy[chip.key];
        if (cached && cached.empId === all.empId) { return cached; }
        const declared = chip.Component.props;
        let out = all;
        if (declared && !Array.isArray(declared) && typeof declared === "object") {
            out = {};
            for (const k of Object.keys(all)) {
                if (k in declared) { out[k] = all[k]; }
            }
        }
        this._chipPropsBy[chip.key] = out;
        return out;
    }
    get d() { return this.state.d || {}; }
    get profile() { return (this.state.d && this.state.d.profile) || {}; }
    stateCls(s) { return STATE_CLS[s] || "muted"; }
    kindTone(k) { return KIND_TONE[k] || "indigo"; }

    async load() {
        try {
            this.state.d = await this.orm.call(MODEL, this.props.embedded ? "get_employee_documents" : "get_employee_360", [Number(this.props.empId)]);
        } catch (e) {
            this.state.d = { error: (e && e.message && e.message.data && e.message.data.message) || "Could not load this employee." };
        } finally {
            this.state.loaded = true;
        }
    }

    // ---- chrome ----
    setTab(t) { this.state.tab = t; }
    /** Groups for one of the read-only detail tabs (Personal · Job · Pay & tax). */
    groups(tab) { return ((this.d.details || {})[tab]) || []; }
    /**
     * "Full details": the complete employee form — every field, editable.
     * The drawer is read-only by owner ruling, so this is the way to change
     * anything it shows and to see anything it leaves out.
     */
    openFull() {
        const id = Number(this.props.empId);
        this.close();
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "hr.employee",
            res_id: id,
            views: [[false, "form"]],
            target: "current",
            name: this.profile.name || _t("Employee"),
        });
    }
    /** The person's current contract, when they have one. */
    get contractId() { return (this.profile.contract && this.profile.contract.id) || 0; }
    /**
     * "Contract": the person's current contract in the contract slide-over,
     * from the soft `pb_contracts_drawer` registry (pb_contracts depends on
     * People, so no hard import). One panel at a time, as on the People
     * screen: this one slides out and the contract panel slides in through
     * the overlay service, so it works wherever this drawer is hosted.
     */
    openContract(contractId, tab) {
        // the header button passes a click event: only a number is a contract
        const id = (typeof contractId === "number" && contractId) || this.contractId;
        if (!id) { return; }
        const Drawer = registry.category("pb_contracts_drawer").get("contract_360", null);
        this.close();
        if (Drawer) {
            const props = { contractId: id, onClose: () => remove() };
            if (typeof tab === "string" && tab) { props.tab = tab; }
            const remove = this.overlay.add(Drawer, props);
            return;
        }
        this.action.doAction({ type: "ir.actions.client", tag: "pb_contract_detail",
                               name: _t("Contract"), params: { contract_id: id } });
    }
    onKey(ev) {
        if (this.props.embedded) { return; } if (ev.key === "Escape") { this.close(); } }
    close() {
        this.state.shown = false;
        // let the slide-out play before the parent unmounts us
        const done = this.props.onClose || (() => { });
        setTimeout(done, 180);
    }

    // ---- formatting ----
    money(n) {
        const cur = (this.profile.currency) || "₫";
        if (n === null || n === undefined || n === "") return "—";
        return cur + Math.round(n).toLocaleString("en-US");
    }
    initials(name) {
        const parts = (name || "").replace("-", " ").split(" ").filter(Boolean);
        return ((parts[0] ? parts[0][0] : "?") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
    }
    expiryCls(doc) {
        const s = doc.expiry_state;
        if (s === "expired") return "rose";
        if (s === "soon") return "amber";
        if (s === "valid") return "green";
        return "muted";
    }
    expiryLabel(doc) {
        if (!doc.expiry_date) return _t("No expiry");
        const d = doc.days_to_expiry;
        if (d === null || d === undefined) return doc.expiry_date;
        if (d < 0) return _t("Expired %(days)s days ago", { days: Math.abs(d) });
        if (d === 0) return _t("Expires today");
        return _t("Expires in %(days)s days", { days: d });
    }
    docsByCategory() {
        const groups = {};
        for (const c of (this.d.categories || [])) groups[c.id] = { cat: c, docs: [] };
        for (const doc of (this.d.documents || [])) {
            if (!groups[doc.category_id]) groups[doc.category_id] = { cat: { id: doc.category_id, name: doc.category, code: doc.category_code, requires_expiry: doc.requires_expiry }, docs: [] };
            groups[doc.category_id].docs.push(doc);
        }
        return Object.values(groups);
    }

    // ---- documents: upload / verify / delete ----
    fileInputId(catId) { return this.filePrefix + catId; }
    triggerPick(catId) {
        this.state.uploadCatId = catId;
        const input = document.getElementById(this.fileInputId(catId));
        if (input) { input.value = ""; input.click(); }
    }
    onFilePicked(catId, ev) {
        this.stageFiles(catId, Array.from(ev.target.files || []));
        ev.target.value = "";
    }
    onDrop(catId, ev) {
        ev.preventDefault();
        this.stageFiles(catId, Array.from(ev.dataTransfer?.files || []));
    }
    onDragOver(ev) { ev.preventDefault(); }

    stageFiles(catId, files) {
        if (this.state.uploading || !files.length) return;
        const OK = ["image/png", "image/jpeg", "application/pdf"];
        if (files.some(f => !OK.includes(f.type) || f.size > 10 * 1024 * 1024)) {
            this.notif.add(_t("Choose JPG, PNG or PDF files, up to 10 MB each."), { type: "danger" });
            return;
        }
        if (this.state.uploadDraft && this.state.uploadDraft.catId !== catId) {
            this.notif.add(_t("Upload or cancel the selected files before choosing another category."), { type: "warning" });
            return;
        }
        const previous = this.state.uploadDraft?.files || [];
        if (previous.length + files.length > 20 || [...previous.map(r => r.file), ...files].reduce((n, f) => n + f.size, 0) > 50 * 1024 * 1024) {
            this.notif.add(_t("Select up to 20 files, totalling at most 50 MB."), { type: "danger" });
            return;
        }
        this._uploadKey = this._uploadKey || 0;
        this.state.uploadDraft = { catId, files: [...previous, ...files.map(file => ({
            key: ++this._uploadKey, file, name: file.name, issueDate: "", expiryDate: "",
        }))] };
    }
    removeUploadFile(key) {
        this.state.uploadDraft.files = this.state.uploadDraft.files.filter(row => row.key !== key);
        if (!this.state.uploadDraft.files.length) this.state.uploadDraft = null;
    }
    async uploadSelected() {
        const draft = this.state.uploadDraft;
        if (!draft || this.state.uploading) return;
        const category = this.state.d.categories.find(c => c.id === draft.catId);
        if (category?.requires_expiry && draft.files.some(row => !row.expiryDate)) {
            this.notif.add(_t("Enter an expiry date for every selected file."), { type: "warning" });
            return;
        }
        if (draft.files.some(row => row.issueDate && row.expiryDate && row.expiryDate < row.issueDate)) {
            this.notif.add(_t("Expiry must be on or after the issue date."), { type: "warning" });
            return;
        }
        this.state.uploading = true;
        try {
            const documents = [];
            for (const row of draft.files) {
                const dataUrl = await this._readAsDataURL(row.file);
                documents.push({payload: {name: row.name, title: row.name.replace(/\.[^.]+$/, ""),
                    mime: row.file.type, data: String(dataUrl).split(",")[1] || ""},
                    issue_date: row.issueDate || false, expiry_date: row.expiryDate || false});
            }
            this.state.d = await this.orm.call(MODEL, "vault_upload_batch", [Number(this.props.empId), draft.catId, documents]);
            this.env.bus.trigger("PB-EMPLOYEE-DOCUMENTS-CHANGED", { employeeId: Number(this.props.empId), source: this.filePrefix });
            this.state.uploadDraft = null;
            this.notif.add(_t("Documents uploaded."), { type: "success" });
        } catch (e) {
            this.notif.add(this._err(e, _t("Upload failed. Your selected files are still available to retry.")), { type: "danger" });
        } finally {
            this.state.uploading = false;
        }
    }
    _readAsDataURL(file) {
        return new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(r.result);
            r.onerror = () => reject(r.error);
            r.readAsDataURL(file);
        });
    }

    async verify(doc, flag) {
        this.state.busy = true;
        try {
            this.state.d = await this.orm.call(MODEL, "vault_verify", [doc.id, flag]);
            this.env.bus.trigger("PB-EMPLOYEE-DOCUMENTS-CHANGED", { employeeId: Number(this.props.empId), source: this.filePrefix });
        } catch (e) {
            this.notif.add(this._err(e, _t("Could not update verification.")), { type: "danger" });
        } finally { this.state.busy = false; }
    }
    async del(doc) {
        this.state.busy = true;
        try {
            this.state.d = await this.orm.call(MODEL, "vault_delete", [doc.id]);
            this.env.bus.trigger("PB-EMPLOYEE-DOCUMENTS-CHANGED", { employeeId: Number(this.props.empId), source: this.filePrefix });
            this.notif.add(_t("Document removed."), { type: "success" });
        } catch (e) {
            this.notif.add(this._err(e, _t("Could not delete this document.")), { type: "danger" });
        } finally { this.state.busy = false; }
    }

    // ---- timeline load-more ----
    async loadMore() {
        this.state.busy = true;
        try {
            const res = await this.orm.call(MODEL, "get_timeline_page", [Number(this.props.empId), (this.d.timeline || []).length]);
            const merged = (this.d.timeline || []).concat(res.items || []);
            this.state.d = Object.assign({}, this.state.d, { timeline: merged, timeline_shown: res.shown, timeline_total: res.total });
        } catch (e) {
            this.notif.add(this._err(e, _t("Could not load more history.")), { type: "danger" });
        } finally { this.state.busy = false; }
    }
    get hasMoreTimeline() {
        return (this.d.timeline || []).length < (this.d.timeline_total || 0);
    }

    // month separators for the timeline
    timelineRows() {
        const out = [];
        let lastMonth = null;
        for (const it of (this.d.timeline || [])) {
            const m = (it.stamp || "").slice(0, 7);
            if (m && m !== lastMonth) { out.push({ sep: true, key: "sep-" + m, label: this._monthLabel(m) }); lastMonth = m; }
            out.push(Object.assign({ sep: false, key: "it-" + out.length }, it));
        }
        return out;
    }
    _monthLabel(m) {
        const [y, mo] = m.split("-");
        const names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        return (names[parseInt(mo, 10)] || "") + " " + y;
    }
    relDate(stamp) {
        if (!stamp) return "";
        const d = new Date(stamp.replace(" ", "T") + "Z");
        const days = Math.floor((Date.now() - d.getTime()) / 86400000);
        if (days <= 0) return "today";
        if (days === 1) return "yesterday";
        if (days < 30) return days + "d ago";
        if (days < 365) return Math.floor(days / 30) + "mo ago";
        return Math.floor(days / 365) + "y ago";
    }

    /**
     * The server's own sentence, or ours — and never the platform's.
     *
     * The sentence lives at `error.data.message` on this platform's RPC error;
     * the older `error.message.data.message` shape is kept as a second try.
     * The top-level `.message` is NOT a rung: it is the literal string "Odoo
     * Server Error", and falling back to it put the one word this product may
     * never say in front of a user inside a red toast.
     */
    _err(e, fallback) {
        const data = (e && e.data) || (e && e.message && e.message.data);
        return (data && data.message) || fallback;
    }
}

registry.category("pb_people_drawer").add("employee_360", Employee360Drawer);
