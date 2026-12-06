/** @odoo-module **/
import { Component } from "@odoo/owl";
import { gsIcon } from "./icons";
import { localization } from "@web/core/l10n/localization";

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
