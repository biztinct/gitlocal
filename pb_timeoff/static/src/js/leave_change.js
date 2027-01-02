/** @odoo-module **/
import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_timeoff/js/pbto_icons";

export class LeaveChange extends Component {
    static template = "pb_timeoff.LeaveChange";
    static props = { request: Object, onClose: Function, onSaved: Function };

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.ic = ic;
        this.dialog = useRef("dialog");
        const r = this.original;
        this.state = useState({
            first: r.date_from, last: r.date_to, start: r.start, end: r.end,
            from: r.hour_from, to: r.hour_to, reason: "",
            preview: null, checking: false, saving: false, error: "",
        });
        this.sequence = 0;
        // The shell consumes Escape before the browser's native cancel event.
        const onKey = (ev) => {
            if (ev.key !== "Escape" || !this.dialog.el?.open) { return; }
            ev.preventDefault();
            ev.stopImmediatePropagation();
            this.close();
        };
        onMounted(() => {
            this.opener = this.props.request.opener || document.activeElement;
            this.dialog.el.showModal();
            window.addEventListener("keydown", onKey, true);
            if (this.cancel) { this.check(); }
        });
        onWillUnmount(() => {
            ++this.sequence;
            clearTimeout(this.timer);
            window.removeEventListener("keydown", onKey, true);
            this.dialog.el?.close();
            if (this.opener?.isConnected) { this.opener.focus({ preventScroll: true }); }
        });
    }

    get original() { return this.props.request.facts; }
    get cancel() { return this.props.request.action === "cancel"; }
    get single() { return this.state.first === this.state.last; }
    get canSave() {
        const s = this.state;
        return Boolean(s.preview && !s.checking && !s.saving && s.reason.trim());
    }
    get change() {
        if (this.cancel) { return { action: "cancel" }; }
        const s = this.state;
        const data = { action: "shorten", date_from: s.first, date_to: s.last };
        if (this.original.unit === "hour") {
            data.hour_from = s.from;
            data.hour_to = s.to;
        } else if (this.original.unit === "half_day") {
            if (this.single) {
                data.period_from = s.start === s.end ? s.start : "full";
            } else {
                data.period_from = s.start === "pm" ? "pm" : "full";
                data.period_to = s.end === "am" ? "am" : "full";
            }
        }
        return data;
    }

    edit(field, ev) {
        const s = this.state;
        const value = ev.target.value;
        if (field === "part") {
            s.start = value === "pm" ? "pm" : "am";
            s.end = value === "am" ? "am" : "pm";
        } else {
            s[field] = value;
            const r = this.original;
            if (field === "first") { s.start = value === r.date_from ? r.start : "am"; }
            if (field === "last") { s.end = value === r.date_to ? r.end : "pm"; }
        }
        ++this.sequence;
        clearTimeout(this.timer);
        s.preview = null;
        s.error = "";
        s.checking = true;
        this.timer = setTimeout(() => this.check(), 250);
    }

    errorText(err) {
        const data = err?.data;
        if (/(UserError|ValidationError|AccessError)$/.test(data?.name) && data.message
                && !/odo{2}/i.test(data.message)) {
            return data.message;
        }
        return _t("We could not check this leave. Reopen the request and check its status.");
    }

    async check() {
        const seq = ++this.sequence;
        this.state.checking = true;
        this.state.error = "";
        this.state.preview = null;
        try {
            const data = await this.orm.call("pb.timeoff", "preview_approved_change", [this.original, this.change]);
            if (seq === this.sequence) { this.state.preview = data; }
        } catch (err) {
            if (seq === this.sequence) { this.state.error = this.errorText(err); }
        } finally {
            if (seq === this.sequence) { this.state.checking = false; }
        }
    }

    close() {
        if (!this.state.saving) { this.props.onClose(); }
    }

    async save() {
        if (!this.canSave) { return; }
        const s = this.state;
        s.saving = true;
        s.error = "";
        let result;
        try {
            result = await this.orm.call("pb.timeoff", "save_approved_change",
                [this.original, this.change, s.reason.trim(), s.preview]);
        } catch (err) {
            s.error = this.errorText(err);
            s.preview = null;
            s.saving = false;
            return;
        }
        // Close the native modal before announcing the result. While it is
        // open, the shared notification area is behind it and inaccessible.
        this.dialog.el?.close();
        const className = "pbto-change-notice";
        this.notif.add(result.state === "cancel" ? _t("Leave cancelled.") : _t("Leave shortened."),
            { type: "success", className });
        if (!result.notified || !result.alerted) {
            const warning = !result.notified && !result.alerted
                ? _t("No email or alert was queued. Please tell the employee.")
                : !result.notified
                    ? _t("No email was queued. Please tell the employee.")
                    : _t("Email queued. No alert was added to the employee’s inbox.");
            this.notif.add(warning, { type: "warning", sticky: true, className });
        }
        this.props.onSaved(result);
    }
}
