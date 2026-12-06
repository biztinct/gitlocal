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
    static props = ["title","line","backLabel","openLabel","onBack","onOpen"];
    icon = gsIcon;
}
