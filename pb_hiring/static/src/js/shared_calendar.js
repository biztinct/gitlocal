/** @odoo-module **/
import { Component, useState, onWillStart, onMounted, onWillUnmount, useExternalListener } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { user } from "@web/core/user";
import { useFullCalendar } from "@web/views/calendar/hooks/full_calendar_hook";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { HubShell } from "@pb_hub/js/hub_shell";
import { HubBackChip, hubBack, openHub, returnCrumb } from "@pb_hub/js/hub_nav";
import { SETTINGS_CATEGORIES } from "@pb_settings/js/settings_hub";
import { COMP_GATE } from "@pb_comp_ben/js/comp_ben_palette";
import { PbPaycalBoard } from "@pb_comp_ben/js/paycal_board";
import { PbHiringBoard } from "./hiring_board";
const { DateTime } = luxon;
const SOURCES = { meetings: _t("Meetings"), interviews: _t("Interviews"), payroll: _t("Payroll"), google: _t("Google"), microsoft: _t("Microsoft"), leave: _t("Time off") };


class CalendarGrid extends Component {
    static template = "pb_hiring.CalendarGrid";
    static props = { "*": true };
    setup() {
        this.fc = useFullCalendar("calendar", {
            locale: user.lang.replace("_", "-"),
            allDayText: _t("All day"),
            initialView: { day: "timeGridDay", week: "timeGridWeek", month: "dayGridMonth" }[this.props.view],
            initialDate: this.props.date, timeZone: this.props.zone, firstDay: 1,
            headerToolbar: false, height: 650, fixedWeekCount: false, weekends: true,
            nowIndicator: true, editable: false, selectable: false, allDaySlot: true,
            scrollTime: "07:00:00", dayMaxEventRows: 4, eventMinHeight: 35,
            slotLabelFormat: { hour: "2-digit", minute: "2-digit", hour12: false },
            eventTimeFormat: { hour: "2-digit", minute: "2-digit", hour12: false },
            events: (_, done) => done(this.props.events.map(e => ({ id: e.key, title: e.title,
                start: e.allday ? e.start.slice(0,10) : e.start.replace(" ","T") + "Z",
                end: e.allday ? e.stop.slice(0,10) : e.stop.replace(" ","T") + "Z",
                allDay: e.allday, classNames: ["pbcal-fc-event", e.source, ...(e.source === "leave" ? ["pbcal-tone-" + e.tone] : [])] }))),
            eventClick: info => this.props.onSelect(this.props.events.find(e => e.key === info.event.id)),
            eventDidMount: info => { info.el.title = `${info.timeText || ""} ${info.event.title}`; },
        });
    }
}

export class SharedCalendar extends Component {
    static template = "pb_hiring.SharedCalendar";
    static components = { CalendarGrid };
    static props = { "*": true };
    get labels() {
        return {
            leaveCalendar: _t("Leave calendar"),
            interviewCalendar: _t("Interview calendar"),
            payrollCalendar: _t("Payroll calendar"),
            yourCalendar: _t("Your calendar"),
            viewLeaveRequest: _t("View leave request"),
            manageInHiring: _t("Manage in Hiring"),
            openPayrollSource: _t("Open payroll source"),
            openMeeting: _t("Open / edit meeting"),
            viewMeeting: _t("View meeting"),
        };
    }
    setup() {
        this.orm = useService("orm"); this.actions = useService("action");
        this.notification = useService("notification"); this.dialog = useService("dialog");
        this.state = useState({ busy: true, error: "", events: [], caps: {}, date: DateTime.now().toISODate(),
            zone: "UTC", view: this.props.leaveOnly ? "month" : window.innerWidth < 700 ? "agenda" : "week", query: "", hidden: [], selected: null, truncated: false, syncing: "", refreshing: false, syncError: "", googleConnection: null, signIn: "" });
        useExternalListener(window, "keydown", ev => {
            if (ev.key === "Escape" && this.state.selected) {
                ev.stopPropagation();
                this.state.selected = null;
            }
        }, { capture: true });
        // Automatic refresh reads the local feed; only the explicit Refresh
        // button contacts the provider. Leave open details and background tabs alone.
        onMounted(() => { this._refreshTimer = setInterval(() => {
            if (!document.hidden && !this.state.busy && !this.state.selected && !this.state.syncing && !this.state.refreshing) this.refreshQuietly();
        }, 60000); });
        onWillUnmount(() => { clearInterval(this._refreshTimer); this._generation++; });
        this.zones = [...new Set([DateTime.local().zoneName, "UTC", "Australia/Sydney", "Asia/Ho_Chi_Minh", "Asia/Singapore", "Asia/Kolkata", "Europe/London", "America/New_York"])];
        this.views = [{ key: "day", label: _t("Day") }, { key: "week", label: _t("Week") }, { key: "month", label: _t("Month") }, { key: "agenda", label: _t("Agenda") }];
        this.hours = Array.from({ length: 24 }, (_, i) => ({ key: i, label: String(i).padStart(2,"0") + ":00" }));
        onWillStart(async () => {
            try {
                this.state.caps = await this.orm.call("pb.shared.calendar", "capabilities", []);
                this.state.zone = this.state.caps.timezone;
                this.zones = [...new Set([this.state.zone, ...this.zones])];
                this.state.date = DateTime.now().setZone(this.state.zone).toISODate();
                await this.load();
            } catch (e) { this.fail(e); }
        });
    }
    fail(e) { this.state.busy = false; this.state.error = e.data?.message || e.message || _t("Calendar could not load. Please retry."); }
    get anchor() { return DateTime.fromISO(this.state.date, { zone: this.state.zone }); }
    get range() {
        let start = this.anchor.startOf("day"), end;
        if (this.state.view === "month") { start = start.startOf("month").startOf("week"); end = this.anchor.endOf("month").endOf("week").plus({ milliseconds: 1 }); }
        else if (this.state.view === "week") { start = start.startOf("week"); end = start.plus({ days: 7 }); }
        else { end = start.plus({ days: this.state.view === "agenda" ? 31 : 1 }); }
        return { start, end };
    }
    async load() {
        const generation = this._generation = (this._generation || 0) + 1;
        this.state.busy = true; this.state.error = ""; this.state.selected = null;
        try {
            const r = this.range;
            const payload = await this.orm.call("pb.shared.calendar", "events", [r.start.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), r.end.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), r.start.toISODate(), r.end.toISODate(), Boolean(this.props.leaveOnly)]);
            if (generation !== this._generation) return;
            this.state.events = payload.events; this.state.truncated = payload.truncated;
            this.state.busy = false;
        } catch (e) { if (generation === this._generation) this.fail(e); }
    }
    async refreshQuietly() {
        const generation = this._generation;
        try {
            if (this.props.connectionsOnly) {
                const caps = await this.orm.call("pb.shared.calendar", "capabilities", []);
                if (generation === this._generation) this.state.caps = caps;
                return;
            }
            const r = this.range;
            const [payload, caps] = await Promise.all([
                this.orm.call("pb.shared.calendar", "events", [r.start.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), r.end.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), r.start.toISODate(), r.end.toISODate(), Boolean(this.props.leaveOnly)]),
                this.orm.call("pb.shared.calendar", "capabilities", []),
            ]);
            if (generation === this._generation && !this.state.syncing && !this.state.refreshing) {
                this.state.events = payload.events; this.state.truncated = payload.truncated; this.state.caps = caps;
            }
        } catch { /* A background refresh must not interrupt an open calendar. */ }
    }
    async setView(v) { this.state.view = v; await this.load(); }
    async move(n) { this.state.date = this.anchor.plus(this.state.view === "month" ? { months: n } : { days: n * (this.state.view === "week" ? 7 : this.state.view === "agenda" ? 31 : 1) }).toISODate(); await this.load(); }
    async today() { this.state.date = DateTime.now().setZone(this.state.zone).toISODate(); await this.load(); }
    get heading() { return this.state.view === "month" ? this.anchor.toFormat("LLLL yyyy") : this.range.start.toFormat("d LLL") + " – " + this.range.end.minus({ days: 1 }).toFormat("d LLL yyyy"); }
    get sources() {
        const keys = this.props.interviewsOnly ? ["interviews"] : this.props.payrollOnly ? ["payroll"] : ["meetings", "interviews", "leave", "google", "microsoft", ...(this.state.caps.payroll ? ["payroll"] : [])];
        return keys.map(key => ({ key, label: SOURCES[key], on: !this.state.hidden.includes(key), count: this.state.events.filter(e => e.source === key).length }));
    }
    toggle(key) { this.state.hidden = this.state.hidden.includes(key) ? this.state.hidden.filter(k => k !== key) : [...this.state.hidden,key]; }
    stamp(e, end = false) { const raw = end ? e.stop : e.start; return e.allday ? DateTime.fromISO(raw.slice(0,10), { zone: this.state.zone }) : DateTime.fromSQL(raw,{ zone: "UTC" }).setZone(this.state.zone); }
    get visible() { const q = this.state.query.toLocaleLowerCase().trim(); return this.state.events.filter(e => (!this.props.interviewsOnly || e.source === "interviews") && (!this.props.payrollOnly || e.source === "payroll") && !this.state.hidden.includes(e.source) && (!q || `${e.title} ${e.subtitle} ${e.location}`.toLocaleLowerCase().includes(q))).sort((a,b) => this.stamp(a).toMillis() - this.stamp(b).toMillis()); }
    when(e) { return e.allday ? _t("All day") : this.stamp(e).toFormat("HH:mm") + "–" + this.stamp(e,true).toFormat("HH:mm"); }
    source(e) { return SOURCES[e.source]; }
    dateLabel(e) {
        const first = this.stamp(e);
        const last = this.stamp(e, true).minus({ milliseconds: 1 });
        if (e.source === "leave" && !first.hasSame(last, "day")) {
            return first.toFormat("d LLL yyyy") + " – " + last.toFormat("d LLL yyyy");
        }
        return first.toFormat("ccc, d LLL yyyy");
    }
    get leaveTypes() {
        return [...new Map(this.state.events.filter(e => e.source === "leave")
            .map(e => [e.leave_type, e])).values()].sort((a, b) => a.leave_type.localeCompare(b.leave_type));
    }
    get days() {
        const { start, end } = this.range; const days = [];
        for (let d = start; d < end; d = d.plus({ days: 1 })) {
            const events = this.visible.filter(e => this.stamp(e) < d.plus({days:1}) && this.stamp(e,true) > d);
            days.push({ key: d.toISODate(), label: d.toFormat("ccc d"), number: d.day, today: d.toISODate() === DateTime.now().setZone(this.state.zone).toISODate(), outside: d.month !== this.anchor.month, events });
        }
        return days;
    }
    async openSelected() {
        const e = this.state.selected; if (!e) return;
        try { const action = await this.orm.call("pb.shared.calendar", "open_record", [e.key]); await this.actions.doAction(action, { onClose: () => this.load() }); } catch (err) { this.notification.add(err.data?.message || err.message, { type: "danger" }); }
    }
    async newEvent() { await this.actions.doAction(await this.orm.call("pb.shared.calendar", "new_event", []), { onClose: () => this.load() }); }
    async payrollDates() { await this.actions.doAction(await this.orm.call("pb.shared.calendar", "payroll_dates_action", []), { onClose: () => this.load() }); }
    get providers() { return ["google", "microsoft"].map(key => ({ key, label: key === "google" ? "Google Calendar" : "Microsoft 365", status: this.state.caps.connections?.[key + "_calendar"] || "missing_credentials" })); }
    /** The sign-in words of one provider, in the reader's language (SETTINGSFLOW tidy). */
    signInWords(p) {
        return p.key === "google"
            ? { button: _t("Sign in with Google"), title: _t("Connect your Google account"),
                go: _t("Continue to Google"), region: _t("Sign in to %s", p.label) }
            : { button: _t("Sign in with Microsoft"), title: _t("Connect your Microsoft account"),
                go: _t("Continue to Microsoft"), region: _t("Sign in to %s", p.label) };
    }
    providerStatus(p) { return { sync_active: _t("Connected"), sync_stopped: _t("Not syncing"), sync_paused: _t("Paused by administrator"), missing_credentials: _t("Administrator setup required") }[p.status] || p.status; }
    async providerChange(p, op) {
        try {
            if (p.key === "google" && op === "resume") {
                const connection = await this.checkGoogleConnection();
                if (connection?.status !== "connected") { this.offerGoogleConnection(connection); return; }
            }
            this.state.caps = await this.orm.call("pb.shared.calendar", "provider_action", [p.key,op]);
        } catch(e) { this.notification.add(e.data?.message || e.message, { type: "warning" }); }
    }
    async checkGoogleConnection() {
        this.state.syncing = "google";
        try {
            const connection = await this.orm.call("pb.shared.calendar", "google_connection_check", []);
            this.state.googleConnection = connection;
            return connection;
        } catch (e) {
            this.notification.add(_t("Could not check your Google connection. Please try again."), { type: "warning" });
        } finally { this.state.syncing = ""; }
    }
    offerGoogleConnection(connection) {
        if (connection?.status !== "needs_auth") return;
        this.state.signIn = "google";
    }
    async continueSignIn(p) {
        this.state.signIn = "";
        if (p.key === "google") return this.authorizeGoogle();
        return this.sync(p);
    }

    async authorizeGoogle() {
        this.state.syncing = "google";
        try {
            const result = await this.orm.call("pb.shared.calendar", "google_connection_authorize", [window.location.pathname + window.location.search]);
            window.location.assign(result.url);
        } catch (e) {
            this.notification.add(e.data?.message || _t("Could not open Google sign-in. Please try again."), { type: "danger" });
        } finally { this.state.syncing = ""; }
    }
    removeGoogleConnection() {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Remove Google Calendar connection?"),
            body: _t("This stops synchronisation and removes your saved Google connection from Payobook. Existing meetings stay in both calendars. You can then connect again; no other person's connection is affected."),
            confirmLabel: _t("Remove connection"), confirm: async () => {
                this.state.syncing = "google";
                try {
                    this.state.caps = await this.orm.call("pb.shared.calendar", "google_connection_remove", []);
                    this.state.googleConnection = { status: "needs_auth" };
                    this.notification.add(_t("Connection removed. Choose Connect / reconnect when you are ready."), { type: "success" });
                } catch (e) {
                    this.notification.add(_t("Could not remove your connection. Please try again."), { type: "danger" });
                } finally { this.state.syncing = ""; }
            },
        });
    }
    async connect(p) {
        if (this.providers.some(x => x.key !== p.key && x.status === "sync_active")) { this.notification.add(_t("Pause your other calendar connection first to avoid copying meetings between accounts."), { type: "warning" }); return; }
        if (p.key === "google") { this.offerGoogleConnection(await this.checkGoogleConnection()); return; }
        this.state.signIn = p.key;
    }
    syncTime(provider) {
        const value = this.state.caps.last_sync?.[provider];
        return value ? DateTime.fromSQL(value, { zone: "UTC" }).setZone(this.state.zone).toFormat("d LLL yyyy, HH:mm:ss") + " · " + this.state.zone : "";
    }
    async refresh() {
        if (this.state.refreshing || this.state.syncing) return;
        this.state.refreshing = true; this.state.syncError = "";
        this._generation = (this._generation || 0) + 1;
        try {
            this.state.caps = await this.orm.call("pb.shared.calendar", "capabilities", []);
            const active = this.providers.filter(p => p.status === "sync_active");
            if (!this.props.leaveOnly && !this.props.payrollOnly && !this.props.interviewsOnly && active.length === 1) {
                await this.sync(active[0], { existingOnly: true });
            } else {
                if (active.length > 1) this.state.syncError = _t("Pause one calendar connection under Calendar → Connect before synchronising.");
                await this.load();
            }
        } catch (e) { this.fail(e); }
        finally { this.state.refreshing = false; }
    }
    async sync(p, { existingOnly = false } = {}) {
        if (this.state.syncing) return;
        this.state.syncing = p.key; this.state.syncError = "";
        this._generation = (this._generation || 0) + 1;
        try {
            const result = existingOnly || p.status === "sync_active"
                ? await this.orm.call("pb.shared.calendar", "sync_connected_calendar", [p.key])
                : await rpc(`/${p.key}_calendar/sync_data`, { model: "calendar.event", fromurl: window.location.href });
            if (result.status === "need_auth" && result.url && !existingOnly) { window.location.assign(result.url); return; }
            const messages = {
                need_auth: _t("Reconnect your calendar under Calendar → Connect to fetch the latest changes."),
                need_config_from_admin: _t("Ask an administrator to configure this provider in Settings → Connect → Calendars."),
                missing_credentials: _t("Ask an administrator to configure this provider in Settings → Connect → Calendars."),
                sync_stopped: _t("Your calendar connection needs attention. Open Calendar → Connect to resume or reconnect."),
                sync_paused: _t("Your administrator has paused synchronisation."),
                sync_busy: _t("A calendar sync is already running. Please try Refresh again shortly."),
            };
            if (["success", "need_refresh", "no_new_event_from_google", "no_new_event_from_microsoft"].includes(result.status)) {
                this.notification.add(_t("Calendar synchronisation completed."), { type: "success" });
            } else {
                this.state.syncError = messages[result.status] || _t("Calendar sync did not complete. Please check your connection.");
            }
            this.state.caps = await this.orm.call("pb.shared.calendar", "capabilities", []);
        } catch(e) {
            this.state.syncError = _t("Could not synchronise. Showing saved events. Check your connection under Calendar → Connect and try again.");
        } finally {
            await this.load();
            this.state.syncing = "";
        }
    }
}
class FindInterviewTime extends Component {
    static template = "pb_hiring.FindInterviewTime"; static props = { "*": true };
    setup() {
        this.actions = useService("action"); this.orm = useService("orm");
        this.state = useState({ date: DateTime.local().toISODate(), start: "09:00", end: "17:00",
            zone: DateTime.local().zoneName, duration: "30", busy: false, error: "", result: null, canHire: false });
        this.zones = [...new Set([DateTime.local().zoneName, "UTC", "Australia/Sydney", "Asia/Ho_Chi_Minh", "Asia/Singapore", "Asia/Kolkata", "Asia/Jakarta"])];
        onWillStart(async () => {
            const caps = await this.orm.call("pb.shared.calendar", "capabilities", []);
            this.state.zone = caps.timezone || this.state.zone;
            this.state.date = DateTime.now().setZone(this.state.zone).toISODate();
            this.state.canHire = caps.hiring;
            this.zones = [...new Set([this.state.zone, ...this.zones])];
        });
    }
    invalidate() { this.state.result = null; this.state.error = ""; }
    time(value) { return DateTime.fromSQL(value, { zone: "UTC" }).setZone(this.state.zone).toFormat("HH:mm"); }
    async check() {
        this.invalidate();
        const first = DateTime.fromISO(`${this.state.date}T${this.state.start}`, { zone: this.state.zone });
        const last = DateTime.fromISO(`${this.state.date}T${this.state.end}`, { zone: this.state.zone });
        if (!first.isValid || !last.isValid || last <= first || first.toFormat("HH:mm") !== this.state.start || last.toFormat("HH:mm") !== this.state.end) {
            this.state.error = _t("Choose valid start and end times for this date and timezone."); return;
        }
        this.state.busy = true;
        try {
            this.state.result = await this.orm.call("pb.shared.calendar", "own_google_availability", [
                first.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), last.toUTC().toFormat("yyyy-MM-dd HH:mm:ss"), Number(this.state.duration)]);
        } catch (e) {
            this.state.error = e.data?.message || _t("Could not check your Google calendar. Check your connection and try again.");
        } finally { this.state.busy = false; }
    }
    open() { return this.actions.doAction("pb_hiring.action_pb_hiring_hub", { additionalContext: { pb_lens: "applicants" } }); }
}
// TIMEOFF2 P3: "Leave calendar" shows Time Off's Month view when Time Off is
// installed. A registry category named by its literal on both sides (the
// MISSION_LENSES precedent; a test in each module pins the spelling) — no
// module depends on the other. Without it, the lens is as before.
const LEAVE_MONTH_VIEW = "pb_leave_month_view";
function leaveLens() {
    const views = registry.category(LEAVE_MONTH_VIEW);
    const view = views.contains("default") ? views.get("default") : null;
    return view && view.Component
        ? { key: "leave", label: _t("Leave calendar"), icon: "umbrella", Component: view.Component, props: { ...(view.props || {}) } }
        : { key: "leave", label: _t("Leave calendar"), icon: "umbrella", Component: SharedCalendar, props: { leaveOnly: true } };
}
export class CalendarHub extends Component {
    static template = "pb_hiring.CalendarHub"; static components = { HubShell }; static props = { "*": true };
    setup() { this.config = { key: "calendar", brand: { label: _t("Calendar"), icon: "calendar" }, defaultLens: "calendar", lenses: [
        { key: "calendar", label: _t("My calendar"), icon: "calendar", Component: SharedCalendar },
        leaveLens(),
        { key: "availability", label: _t("Find a time"), icon: "clock", Component: FindInterviewTime },
        { key: "connections", label: _t("Connect"), icon: "link", Component: SharedCalendar, props: { connectionsOnly: true } },
    ] }; }
}
registry.category("actions").add("pb_shared_calendar", CalendarHub);
class CalendarAdmin extends Component {
    static template = "pb_hiring.CalendarAdmin"; static props = { "*": true };
    static components = { HubBackChip };
    setup() {
        this.orm = useService("orm"); this.actions = useService("action");
        // SETTINGSFLOW P3 (SF20): the way back names the page this was opened from
        // (Calendar › Settings since P1), as every other screen opened from Settings does.
        this.backDoor = hubBack(this.props);
        this.state = useState({ providers: [], error: "", loading: true });
        onWillStart(() => this.load());
    }
    draft(p) { return { ...p, client_secret: "", busy: false, message: "", error: "", original: { ...p } }; }
    async load() {
        this.state.loading = true; this.state.error = "";
        try { this.state.providers = (await this.orm.call("pb.shared.calendar", "provider_configuration", [])).map(p => this.draft(p)); }
        catch (e) { this.state.error = e.data?.message || _t("Could not load calendar providers. Please try again."); }
        finally { this.state.loading = false; }
    }
    label(p) { return p.key === "google" ? _t("Google Calendar") : _t("Microsoft 365"); }
    /** The changing words of one provider's form, in the reader's language (SETTINGSFLOW tidy). */
    adminWords(p) {
        return {
            status: p.configured ? (p.paused ? _t("Synchronisation paused") : _t("Ready for people to connect"))
                : _t("Application setup required"),
            secret: p.secret_saved ? _t("Saved securely · leave blank to keep") : _t("Enter the application client secret"),
            save: p.busy ? _t("Saving…") : _t("Save settings"),
        };
    }
    reset(p) { Object.assign(p, this.draft(p.original)); }
    async save(p) {
        if (p.busy) return;
        p.busy = true; p.error = ""; p.message = "";
        try {
            const saved = await this.orm.call("pb.shared.calendar", "save_provider_configuration", [p.key,
                { client_id: p.client_id, client_secret: p.client_secret, paused: p.paused }, p.revision]);
            Object.assign(p, this.draft(saved)); p.message = _t("Settings saved.");
        } catch (e) { p.error = e.data?.message || _t("Could not save. Please try again."); }
        finally { p.busy = false; }
    }
    get hasBack() {
        const door = this.backDoor;
        return !door.fromStack || Boolean(returnCrumb(this.env.config?.breadcrumbs, door));
    }
    /** Opened with no way back (a direct link): Calendar › Settings, its home since P1. */
    back() { return openHub(this.actions, { tag: "pb_shared_calendar", lens: "workspace_settings" }); }

}
registry.category("actions").add("pb_calendar_admin", CalendarAdmin);
registry.category(SETTINGS_CATEGORIES).add("calendars", { key: "calendars", group: "integrations", label: _t("Calendars"), icon: "calendar", groups: ["base.group_system"], blurb: _t("Google and Microsoft application setup. Each person connects their own account."), cards: [{ id: "calendars", tag: "pb_calendar_admin", icon: "calendar", label: _t("Calendar providers"), sub: _t("Configure Google and Microsoft OAuth. This does not grant access to payroll or private meetings.") }] });
PbHiringBoard.components = { ...(PbHiringBoard.components || {}), SharedCalendar };
patch(PbHiringBoard.prototype, { setup() { super.setup(...arguments); this.state.interviewCalendar = false; } });

class PayrollCalendar extends Component {
    static template = "pb_hiring.PayrollCalendar";
    static components = { SharedCalendar, PbPaycalBoard }; static props = { "*": true };
    setup() {
        this.state = useState({ planning: false, canPlan: false });
        const orm = useService("orm");
        onWillStart(async () => { this.state.canPlan = (await orm.call("pb.shared.calendar", "capabilities", [])).payroll_planning; });
    }
}
// Keep the existing route and planning workflow; one Calendar entry per module.
const PAYCAL_GATE = ["om_hr_payroll.group_hr_payroll_user", "pb_hr_payroll_base.group_payroll_base_officer", ...COMP_GATE];
const PAYCAL_PROBE = { model: "pb.shared.calendar", method: "can_payroll" };
registry.category("pb_payhub_lens").add("paycal", { key: "paycal", label: _t("Calendar"), icon: "calendar", Component: PayrollCalendar,
    groups: PAYCAL_GATE, probe: PAYCAL_PROBE }, { sequence: 20, force: true });
// The Payroll › Calendar ⌘K row (pb_comp_ben's cb_paycal) follows the tab this
// module just replaced: same groups, same probe — the Access home ticks the
// row from them. Forced without a sequence, so it keeps its place (2800).
const paycalRow = registry.category("pb_hub_palette").get("cb_paycal", null);
if (paycalRow) {
    registry.category("pb_hub_palette").add("cb_paycal", {
        ...paycalRow, groups: PAYCAL_GATE, probe: PAYCAL_PROBE }, { force: true });
}
registry.category("pb_hub_palette").add("hiring_shared_calendar", { id: "hiring_shared_calendar", label: _t("Calendar"),
    sublabel: _t("Your meetings, interviews and permitted payroll dates"), icon: "calendar",
    requires: "pb_shared_calendar", action: { xmlid: "pb_hiring.action_shared_calendar" }, groups: ["base.group_user"] }, { sequence: 3525 });
