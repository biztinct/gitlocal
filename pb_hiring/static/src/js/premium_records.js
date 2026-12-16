/** @odoo-module **/
import { Component, onWillStart, useState, useSubEnv } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { formatDate, formatDateTime } from "@web/core/l10n/dates";
import { DateTimeField, dateField, dateTimeField } from "@web/views/fields/datetime/datetime_field";
import { Notebook } from "@web/core/notebook/notebook";
import { useService } from "@web/core/utils/hooks";
import { formView } from "@web/views/form/form_view";
import { FormController } from "@web/views/form/form_controller";
import { FormRenderer } from "@web/views/form/form_renderer";
import { kanbanView } from "@web/views/kanban/kanban_view";
import { KanbanController } from "@web/views/kanban/kanban_controller";
import { SelectionField, selectionField } from "@web/views/fields/selection/selection_field";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { GuidedStudio } from "@pb_guided_studio/js/guided_studio";
import { gsIcon } from "@pb_guided_studio/js/icons";

const screens = {
    "hr.applicant": {title: _t("Candidate"), icon: "user", facts: ["partner_name","job_id","stage_id","user_id"], preview: _t("Contact details")},
    "pb.hiring.requisition": {title: _t("Hiring request"), icon: "briefcase", facts: ["title","department_id","country_id","headcount","recruiter_id"], preview: _t("Budget check")},
    "pb.hiring.jd": {title: _t("Job description"), icon: "fileText", facts: ["title","version","state","approved_by"], preview: _t("Careers page preview")},
    "pb.hiring.offer": {title: _t("Offer"), icon: "briefcase", facts: ["candidate_name","pb_role_country_id","currency_id","monthly_total","start_date"], preview: _t("Offer at a glance")},
    "pb.hiring.bgv": {title: _t("Background check"), icon: "shieldCheck", facts: ["candidate_name","requisition_id","pending_count","flag_count"], preview: _t("Evidence review")},
    "pb.hiring.cover": {title: _t("Recruiter cover"), icon: "users", add: _t("Request cover"), facts: ["recruiter_id","cover_user_id","date_from","date_to","approver_user_id"], preview: _t("Cover period")},
    "pb.hiring.criterion": {title: _t("Scorecard criteria"), icon: "star", add: _t("Add criterion"), facts: ["name","company_id","sequence","active"], preview: _t("Panel scorecard preview")},
    "pb.hiring.bgv.template": {title: _t("Background checklist"), icon: "shieldCheck", add: _t("Add check"), facts: ["name","company_id","sequence","required"], preview: _t("Recruiter checklist preview")},
    "pb.hiring.doc.template": {title: _t("Joining documents"), icon: "fileText", add: _t("Add document"), facts: ["name","company_id","sequence","required"], preview: _t("Candidate upload preview")},
    "pb.hiring.visibility.policy": {title: _t("Stage visibility"), icon: "eye", add: _t("Add visibility rule"), facts: ["stage_id","audience","group_id","company_id"], preview: _t("Visible to this audience")},
    "pb.hiring.cost.profile": {title: _t("Country offer setup"), icon: "globe", add: _t("Set up offer"), facts: ["country_id","config_id","gross_input_id","letter_template_id","company_signer_id"], preview: _t("Payroll calculation")},
};
const parts = ["profile","cv","portfolio","assignment","attachments","answers","scorecards","expected_pay"];

// Share one display format with the offer summary. The native picker still
// handles typed dates in the user's language.
function offerDate(value, withTime) {
    return withTime ? formatDateTime(value, {format: "d MMM yyyy, HH:mm"})
        : formatDate(value, {format: "d MMM yyyy"});
}

class OfferDateField extends DateTimeField {
    getFormattedValue(index) {
        return offerDate(this.values[index], this.field.type === "datetime" && this.props.showTime);
    }
}
registry.category("fields").add("pb_offer_date", {...dateField, component: OfferDateField});
registry.category("fields").add("pb_offer_datetime", {...dateTimeField, component: OfferDateField});

function display(record, name) {
    const value = record.data[name];
    const field = record.fields[name];
    if (!field) return "";
    if (field.type === "boolean") return value ? _t("Yes") : _t("No");
    if (value === false || value == null || value === "") return "";
    if (field.type === "selection") return field.selection.find(([key]) => key === value)?.[1] || "";
    if (field.type === "monetary") {
        const currency = record.data.currency_id?.display_name;
        return [currency, Number(value).toLocaleString()].filter(Boolean).join(" ");
    }
    if (record.resModel === "pb.hiring.offer" && value.isLuxonDateTime) {
        return offerDate(value, field.type === "datetime");
    }
    if (value.toLocaleString && value.isLuxonDateTime) return value.toLocaleString();
    if (value.records) return String(value.count);
    if (typeof value === "object") return value.display_name || "";
    return String(value);
}

class HiringController extends FormController {
    setup() {
        super.setup();
        useSubEnv({saveHiringRecord: () => this.saveButtonClicked(), canEditHiring: () => this.canEdit});
    }
    get className() { return {...super.className, "phr-workspace": true}; }
}

// Use the real form record and its validated widgets inside the shared studio.
// Section visibility, restored navigation and invalid-field markers stay with Notebook.
class HiringSections extends Notebook {
    static template = "pb_hiring.PremiumSections";
    static components = { GuidedStudio };
    icon = gsIcon;
    get labels() {
        return {
            criterion: _t("Criterion"),
            untitledItem: _t("Untitled item"),
            chooseAnAudience: _t("Choose an audience"),
            chooseAPayrollCalculation: _t("Choose a payroll calculation"),
            jobTitle: _t("Job title"),
            summaryHint: _t("Add a one-line summary."),
            signingHasNotStarted: _t("Signing has not started"),
            awaitingBudget: _t("Awaiting budget"),
            chooseACoveringRecruiter: _t("Choose a covering recruiter"),
            startDate: _t("Start date"),
            endDate: _t("End date"),
            candidate: _t("Candidate"),
        };
    }
    setup() {
        super.setup();
        this.feedback = useState({saved: false, comment: "", posting: false});
        this.orm = useService("orm");
    }
    get record() { return this.env.model.root; }
    get kind() { return this.record.resModel; }
    get screen() { return screens[this.kind]; }
    get compactOffer() { return this.kind === "pb.hiring.offer" && this.env.isSmall; }
    get steps() {
        return this.navItems.map(([key, page]) => ({key, title: page.title, name: page.name, fields: page.fieldNames || []}));
    }
    get current() { return this.steps.find(step => step.key === this.state.currentPage) || this.steps[0]; }
    get index() { return this.steps.findIndex(step => step.key === this.current.key); }
    get studio() {
        return {
            steps: this.steps, current: this.current, index: this.index,
            state: {step: this.state.currentPage}, status: key => this.status(key),
            locked: key => this.disabledPages.includes(key), go: key => this.go(key),
            back: () => this.go(this.steps[this.index - 1].key),
            _attach: ref => { this.root = ref; }, _detach: () => { this.root = null; },
        };
    }
    status(key) {
        const step = this.steps.find(item => item.key === key);
        if (this.invalidPages.has(key)) return {state:"warn", text:_t("Check the highlighted field")};
        const first = step.fields.find(name => this.record.fields[name]?.type !== "boolean"
            && !["html","json","text","binary","one2many","many2many"].includes(this.record.fields[name]?.type)
            && display(this.record, name));
        return {state:"", text: first ? display(this.record, first) : ""};
    }
    go(key) {
        this.activatePage(key);
        requestAnimationFrame(() => this.root?.el?.querySelector(".pbgs-stage h1")?.focus({preventScroll: true}));
    }
    get facts() {
        const labels = this.kind === "pb.hiring.offer" ? {
            candidate_email: _t("Candidate signer"), pbds_letter_lang: _t("Letter language"),
        } : {};
        const extra = Object.keys(labels).filter(name => this.current.fields.includes(name));
        return [...this.screen.facts, ...extra].filter(name => name in this.record.data)
            .map(name => ({name, label:labels[name] || this.record.fields[name].string, value:display(this.record,name)}));
    }
    value(name) { return display(this.record,name); }
    get visibleParts() { return parts.filter(name => this.record.data[name]).map(name => this.record.fields[name].string); }
    get hasChanges() { return this.record.isNew || this.record.dirty; }
    async addComment() {
        if (this.feedback.posting || !this.feedback.comment.trim()) return;
        this.feedback.posting = true;
        try {
            if (this.hasChanges && !await this.env.saveHiringRecord()) return;
            await this.orm.call(this.kind, "add_editor_comment", [[this.record.resId], this.feedback.comment]);
            this.feedback.comment = "";
            await this.record.load();
        } finally { this.feedback.posting = false; }
    }
    async save() {
        this.feedback.saved = await this.env.saveHiringRecord();
        if (!this.feedback.saved) {
            this.computeInvalidPages();
            const key = [...this.invalidPages][0];
            if (key) this.go(key);
        }
    }
}

class HiringRenderer extends FormRenderer {
    static components = {...FormRenderer.components, Notebook: HiringSections};
}
registry.category("views").add("pb_hire_record", {...formView, Controller: HiringController, Renderer: HiringRenderer});

class HiringCards extends KanbanController {
    static template = "pb_hiring.PremiumCards";
    icon = gsIcon;
    setup() {
        super.setup();
        this.markets = useState({missing: []});
        const orm = useService("orm");
        onWillStart(async () => {
            if (this.props.resModel === "pb.hiring.cost.profile") {
                this.markets.missing = await orm.call(this.props.resModel, "missing_offer_markets", []);
            }
        });
    }
    get screen() { return screens[this.props.resModel]; }
    get choices() {
        const names = this.props.resModel === "pb.hiring.cover" ? ["current","upcoming","past"] :
            this.props.resModel === "pb.hiring.visibility.policy" ? ["manager","panel","group"] : [];
        return this.env.searchModel.getSearchItems(item => names.includes(item.name));
    }
    filter(item) {
        for (const other of this.choices) {
            if (other.id !== item.id && other.isActive) this.env.searchModel.toggleSearchItem(other.id);
        }
        this.env.searchModel.toggleSearchItem(item.id);
    }
    market(market) {
        return this.actionService.doAction({
            type: "ir.actions.act_window", name: this.screen.title, res_model: this.props.resModel,
            views: [[false,"form"]], context: {default_country_id: market.country, default_company_id: market.company},
        });
    }
}
registry.category("views").add("pb_hire_cards", {...kanbanView, Controller: HiringCards});

const attributionLabels = {
    source: _t("Source"), medium: _t("Medium"), campaign: _t("Campaign"),
    term: _t("Search term"), content: _t("Ad content"), referrer: _t("Referring page"),
    landing_url: _t("Landing page"), at: _t("Recorded at (UTC)"),
    vendor_id: _t("Agency ID"), referrer_employee_id: _t("Referring employee ID"),
};

function attributionRows(touch) {
    if (typeof touch === "string") {
        try { touch = JSON.parse(touch); } catch { return []; }
    }
    if (!touch || typeof touch !== "object" || Array.isArray(touch)) return [];
    const rows = [];
    for (const [key, label] of Object.entries(attributionLabels)) {
        const raw = touch[key];
        if (typeof raw !== "string" && typeof raw !== "number") continue;
        const value = String(raw).trim();
        if (value) rows.push({key, label, value});
    }
    return rows;
}

class SourceHistory extends Component {
    static template = "pb_hiring.SourceHistory";
    static props = standardFieldProps;

    get visits() {
        const data = this.props.record.data;
        const first = attributionRows(data[this.props.name]);
        const application = attributionRows(data.pb_application_touch);
        if (first.length && first.length === application.length &&
            first.every((row, i) => row.key === application[i].key && row.value === application[i].value)) {
            return [{title: _t("First visit and application"), rows: first}];
        }
        return [
            {title: _t("First visit"), rows: first},
            {title: _t("At application"), rows: application},
        ].filter(visit => visit.rows.length);
    }
}
registry.category("fields").add("pb_source_history", {component: SourceHistory, supportedTypes: ["json"]});

// Keep the standard searchable selection and its many2one update. The
// offer supplies the whole list in the same order as the hiring board.
class HireCountry extends SelectionField {
    setup() { this.type = "many2one"; }
    get options() {
        return (this.props.record.data.pb_hire_country_options || []).map(c => [c.id, c.name]);
    }
}
registry.category("fields").add("pb_hire_country", {...selectionField, component: HireCountry});

class PayrollInputs extends Component {
    static template = "pb_hiring.PayrollInputs";
    static props = {...standardFieldProps};
    get raw() { return this.props.record.data[this.props.name] || "{}"; }
    get values() {
        try {
            const value = JSON.parse(this.raw);
            return value && typeof value === "object" && !Array.isArray(value) ? value : null;
        } catch { return null; }
    }
    get rows() {
        const catalog = this.props.record.data.pb_input_catalog || {};
        return [...new Set([...Object.keys(catalog), ...Object.keys(this.values || {})])].map(key => {
            const value = this.values?.[key];
            return {key, name: catalog[key]?.name || key, unit: catalog[key]?.unit, value: value == null ? "" :
                (typeof value === "object" ? JSON.stringify(value) : String(value)), structured: typeof value === "object" && value !== null};
        });
    }
    update(key, input) {
        const values = {...this.values};
        const text = input.value.trim();
        if (!text) delete values[key];
        else if (["text", "identifier", "date"].includes(this.props.record.data.pb_input_catalog?.[key]?.kind) || typeof values[key] === "string") values[key] = input.value;
        else if (/^-?(?:0|[1-9]\d*)(?:\.\d+)?$/.test(text)) values[key] = Number(text);
        else if (text === "true" || text === "false") values[key] = text === "true";
        else values[key] = input.value;
        return this.props.record.update({[this.props.name]: JSON.stringify(values)});
    }
}
registry.category("fields").add("pb_hire_inputs", {component: PayrollInputs, supportedTypes: ["text"]});
