/** @odoo-module **/
import { Component, onMounted, useRef, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { gsIcon } from "./icons";
import { localization } from "@web/core/l10n/localization";
import { gsParseNumber } from "./list_editor";

export class GsChoiceTiles extends Component {
    static template = "pb_guided_studio.Choices";
    static props = ["options","value","onChange","usual?","disabled?"];
}
/** SETTINGSFLOW P3 — one on/off row: a title, an optional one-line meaning and a real switch
 *  (role="switch"). New part: nothing else in the shell uses it, so no other screen changes. */
export class GsSwitchRow extends Component {
    static template = "pb_guided_studio.SwitchRow";
    static props = ["label","value","onChange","line?","disabled?","saved?"];
    icon = gsIcon;
}
export class GsBigNumber extends Component {
    static template = "pb_guided_studio.BigNumber";
    static props = ["label","value","suffix","onChange","disabled?","step?","error?"];
}
export class GsChecklist extends Component {
    static template = "pb_guided_studio.Checklist";
    static props = ["rows","onJump?"];
    icon = gsIcon;
}
export class GsExample extends Component {
    static template = "pb_guided_studio.Example";
    static props = ["title","busy?","failed?","onRetry?","slots?"];
    icon = gsIcon;
}
export class GsYearStrip extends Component {
    static template = "pb_guided_studio.YearStrip";
    static props = ["months"];
    month(index) {
        return new Intl.DateTimeFormat(localization.code?.replace("_","-") || undefined, {month:"narrow"}).format(new Date(2024,index,1));
    }
}
export class GsSplitBar extends Component {
    static template = "pb_guided_studio.SplitBar";
    static props = ["parts"];
    width(value) {
        const total = this.props.parts.reduce((n,p) => n+p.value,0);
        return (total ? value/total*100 : 0) + "%";
    }
}
export class GsDone extends Component {
    static template = "pb_guided_studio.Done";
    // SETTINGSFLOW P4: the second (outline) button is optional; every screen that passes it is unchanged.
    static props = ["title","line","backLabel","openLabel?","onBack","onOpen?"];
    icon = gsIcon;
}
/** SETTINGSFLOW P4 — a small progress ring (a menu's set-up on the Settings page). `value` of `max`; a
 *  `max` of 0 counts as complete. New part: nothing else in the shell draws `.pbgs-mring`. */
export class GsRing extends Component {
    static template = "pb_guided_studio.Ring";
    static props = ["value","max","label?","size?"];
    get ratio() { return this.props.max ? Math.max(0, Math.min(1, this.props.value / this.props.max)) : 1; }
    get full() { return this.ratio >= 1; }
    get dash() { return `${(113.1 * this.ratio).toFixed(1)} 113.1`; }
}

let fieldSeq = 0;
/** SETTINGSFLOW P6 — one setting answered as a field: text, number, select, colour, a write-only secret
 *  ("Set · Replace": the saved value never comes back to the browser) or a picture with its preview.
 *  `onCommit(value)` is called once per change (blur, Enter, a pick or an upload) and may return `false`
 *  (or a promise of it) to put the box back. New part: nothing else in the shell draws `.pbgs-fld`. */
export class GsField extends Component {
    static template = "pb_guided_studio.Field";
    static props = ["label","value?","onCommit","type?","line?","options?","placeholder?","saved?","error?","disabled?",
        "suffix?","isSet?","preview?","accept?","min?","max?","step?","busy?","readonly?"];
    icon = gsIcon;
    setup() {
        this.id = `pbgs-fld-${++fieldSeq}`;
        this.state = useState({ replacing: false, secret: "", bad: "" });
    }
    get type() { return this.props.type || "text"; }
    get shown() { return this.props.value === null || this.props.value === undefined || this.props.value === false ? "" : String(this.props.value); }
    get optionLabel() {
        const hit = (this.props.options || []).find(o => String(o.value) === this.shown);
        return hit ? hit.label : this.shown;
    }
    parse(raw) {
        if (this.type !== "number") return raw.trim();
        return gsParseNumber(raw);
    }
    /** The field's own refusal (a number the browser cannot read), else the screen's. */
    get error() { return this.props.error || this.state.bad; }
    async commit(ev) {
        const el = ev.target;
        this.state.bad = "";
        const value = this.parse(el.value);
        // a typo ("40,5", "1.000.000") is refused in plain words and the saved value stays: never saved as 0
        // or as another number (gsParseNumber)
        if (this.type === "number" && (!Number.isFinite(value) || value < (this.props.min ?? 0))) {
            this.state.bad = _t("Type a number, %s or more.", this.props.min ?? 0);
            el.value = this.shown;
            return;
        }
        if (String(value) === this.shown) return;
        const ok = await this.props.onCommit(value);
        if (ok === false && el.isConnected) el.value = this.shown;
    }
    onKey(ev) {
        if (ev.key === "Enter" && ev.target.tagName === "INPUT") {
            ev.preventDefault();
            ev.target.blur();
        } else if (ev.key === "Escape") {
            ev.target.value = this.shown;
        }
    }
    // ---- write-only secret
    replace() {
        this.state.replacing = true;
        this.state.secret = "";
    }
    cancelSecret() {
        this.state.replacing = false;
        this.state.secret = "";
    }
    async saveSecret() {
        const text = this.state.secret.trim();
        if (!text) return;
        const ok = await this.props.onCommit(text);
        this.state.secret = "";
        if (ok !== false) this.state.replacing = false;
    }
    onSecretInput(ev) { this.state.secret = ev.target.value; }
    onSecretKey(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.saveSecret();
        } else if (ev.key === "Escape" && this.props.isSet) {
            this.cancelSecret();
        }
    }
    // ---- picture
    onFile(ev) {
        const file = ev.target.files && ev.target.files[0];
        ev.target.value = "";
        if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
            const data = String(reader.result || "");
            this.props.onCommit(data.slice(data.indexOf(",") + 1), file);
        };
        reader.readAsDataURL(file);
    }
}

/** SETTINGSFLOW P7b — a side panel for ONE row of a list (the prototype's approval-matrix side panel): a title,
 *  an optional line, the screen's content in the default slot, and — when `onSave` is given — Cancel / Save at the
 *  foot (an optional `footer` slot sits beside them). The host wraps the list and the panel in
 *  `<div class="pbgs-rp-wrap is-open">`: 340px beside the list on a wide screen, a drawer on a narrower one and a
 *  full-width sheet under 700px (`wide`: 460px, for a list inside the panel). Escape or the cross closes it (`onClose`). New part: nothing else draws `.pbgs-rp`. */
export class GsRowPanel extends Component {
    static template = "pb_guided_studio.RowPanel";
    static props = ["title","onClose","line?","eyebrow?","onSave?","saving?","canSave?","wide?","slots?"];
    icon = gsIcon;
    setup() {
        this.head = useRef("head");
        onMounted(() => this.head.el?.focus());
    }
    get closeLabel() { return _t("Close"); }
    close() { if (!this.props.saving) this.props.onClose(); }
    /** Escape closes the panel, except while a box, a choice or a text inside it is being edited: that Escape
     *  belongs to the box (a list cell puts its value back) and the panel stays open with its unsaved changes;
     *  the focus moves to the panel's title, so the next Escape closes it. */
    onKey(ev) {
        if (ev.key !== "Escape") return;
        ev.stopPropagation();
        const t = ev.target;
        if (t && t !== this.head.el && (t.isContentEditable || (t.closest && t.closest("input, textarea, select")))) {
            this.head.el?.focus();
            return;
        }
        this.close();
    }
}
