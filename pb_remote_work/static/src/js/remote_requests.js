/** @odoo-module **/
/**
 * PORTAL3 P4 — "Remote work" for HR: every request of the companies HR works
 * in, beside Time Off in Workforce. Filters (status, year, country, abroad,
 * a name), the days and requests each person has used this year, a drawer
 * with every answer and every approval, HR's cancel, and an Excel file.
 * Everything comes from `pb.remote.hr` (HR officer gate, company-scoped).
 */
import { Component, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { GsRowPanel } from "@pb_guided_studio/js/parts";
import { gsIcon } from "@pb_guided_studio/js/icons";
import { saveFile } from "@pb_filter_kit/js/list_table";

const MODEL = "pb.remote.hr";

export class RemoteRequests extends Component {
    static template = "pb_remote_work.RemoteRequests";
    static components = { GsRowPanel };
    static props = ["*"];
    icon = gsIcon;

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.action = useService("action");
        this.state = useState({
            loading: true, error: "", head: null, page: null, busy: false,
            filters: { status: "", year: "", country_id: "", place: "", q: "" },
            openId: null, detail: null, detailBusy: false, detailError: "",
            cancelOpen: false, reason: "", cancelError: "", exporting: false,
        });
        this.seq = 0;
        onWillStart(() => this.start());
        onWillUnmount(() => clearTimeout(this.timer));
    }

    message(e) { return e?.data?.message || _t("That did not work. Check your connection and try again."); }

    async start() {
        this.state.loading = true;
        try {
            this.state.head = await this.orm.call(MODEL, "requests_head", []);
            this.state.filters.year = String(this.state.head.year || "");
            await this.load(0);
            this.state.error = "";
        } catch (e) {
            this.state.error = this.message(e);
        } finally {
            this.state.loading = false;
        }
    }

    async load(offset = 0) {
        const token = ++this.seq;
        this.state.busy = true;
        try {
            const page = await this.orm.call(MODEL, "requests_page", [this.state.filters, offset]);
            if (token === this.seq) {
                this.state.page = page;
                this.state.error = "";
            }
        } catch (e) {
            if (token === this.seq) this.state.error = this.message(e);
        } finally {
            if (token === this.seq) this.state.busy = false;
        }
    }

    setFilter(key, value) {
        this.state.filters[key] = value;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.load(0), key === "q" ? 300 : 0);
    }
    clearFilters() {
        Object.assign(this.state.filters, { status: "", year: "", country_id: "", place: "", q: "" });
        this.load(0);
    }
    get anyFilter() {
        const f = this.state.filters;
        return Boolean(f.status || f.year || f.country_id || f.place || f.q);
    }

    /** Select values are text (templates have no `String`). */
    idText(id) { return String(id); }
    get statusChips() {
        const counts = this.state.page?.counts || {};
        return [{ key: "", label: _t("All"), n: null },
            ...(this.state.head?.statuses || []).map((s) => ({ ...s, n: counts[s.key] || 0 }))];
    }
    get yearOptions() { return (this.state.head?.years || []).map((y) => String(y)); }
    get placeOptions() {
        return [{ value: "", label: _t("Anywhere") }, { value: "country", label: _t("In the country") },
                { value: "abroad", label: _t("Abroad") }];
    }
    get rangeWords() {
        const p = this.state.page;
        if (!p || !p.total) return "";
        return _t("%(from)s–%(to)s of %(total)s", { from: p.offset + 1, to: Math.min(p.offset + p.page, p.total), total: p.total });
    }
    daysWords(n) { return n === 1 ? _t("1 day") : _t("%s days", n); }

    // ----------------------------------------------------------- the drawer
    async openRow(row) {
        this.state.openId = row.id;
        this.state.detail = null;
        this.state.cancelOpen = false;
        this.state.reason = "";
        this.state.cancelError = "";
        await this.loadDetail();
    }
    async loadDetail() {
        this.state.detailBusy = true;
        this.state.detailError = "";
        try {
            this.state.detail = await this.orm.call(MODEL, "request_detail", [this.state.openId]);
        } catch (e) {
            this.state.detailError = this.message(e);
        } finally {
            this.state.detailBusy = false;
        }
    }
    closeDrawer() {
        this.state.openId = null;
        this.state.detail = null;
    }
    originalWords(d) { return _t("Was to end on %s", d.original_to); }
    splitWords(sp) { return _t("%(days)s in %(year)s", { days: sp.days, year: sp.year }); }
    stepWords(s) {
        if (s.notify) return _t("told");
        return { done: _t("approved"), active: _t("deciding now"), blocked: _t("nobody can decide yet"),
                 skipped: _t("not needed"), returned: _t("sent back"), rejected: _t("turned down"),
                 cancelled: _t("stopped") }[s.status] || _t("next");
    }
    get drawerTitle() { return this.state.detail?.person || _t("Remote work request"); }

    async cancelRequest() {
        this.state.detailBusy = true;
        this.state.cancelError = "";
        try {
            this.state.detail = await this.orm.call(MODEL, "request_cancel", [this.state.openId, this.state.reason]);
            this.state.cancelOpen = false;
            this.state.reason = "";
            this.notification.add(_t("Cancelled. The person is told, with your reason."), { type: "success" });
            await this.load(this.state.page?.offset || 0);
        } catch (e) {
            this.state.cancelError = this.message(e);
        } finally {
            this.state.detailBusy = false;
        }
    }

    // --------------------------------------------------------------- export
    async exportFile() {
        this.state.exporting = true;
        try {
            const res = await this.orm.call(MODEL, "requests_export", [this.state.filters]);
            saveFile(res);
        } catch (e) {
            this.notification.add(this.message(e), { type: "danger" });
        } finally {
            this.state.exporting = false;
        }
    }

    openRules() {
        this.action.doAction("pb_remote_work.action_pb_remote_rules");
    }
}

registry.category("actions").add("pb_remote_requests", RemoteRequests);

// Workforce › Remote work, beside Time Off (a soft lens: nothing breaks when
// the workspace is not installed). The literal is pb_mission's MISSION_LENSES.
registry.category("pb_mission_lens").add("remote_work", {
    key: "remote_work",
    icon: "mapPin",
    get label() { return _t("Remote work"); },
    Component: RemoteRequests,
    groups: ["hr.group_hr_user"],
    props: { embedded: true },
    features: { department: false, week: false, person: false, day: false, search: false },
}, { sequence: 21 });
