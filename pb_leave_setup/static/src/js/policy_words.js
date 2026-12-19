/** @odoo-module **/
import { localization } from "@web/core/l10n/localization";
import { _t } from "@web/core/l10n/translation";

export const categoryNames = () => ({
    annual: _t("Annual leave"),
    wellness: _t("Sick leave"),
    hospitalization: _t("Hospital stay"),
    maternity: _t("Maternity"),
    paternity: _t("Paternity"),
    miscarriage: _t("Miscarriage"),
    adoption: _t("Adoption"),
    childcare: _t("Childcare"),
    bereavement: _t("Bereavement"),
    marriage: _t("Marriage"),
    menstrual: _t("Menstrual"),
    child_marriage: _t("Child's marriage"),
    family_death: _t("Death in the family"),
    household_death: _t("Death in the household"),
    baptism: _t("Child's baptism or khitan"),
    surrogacy: _t("Surrogacy"),
    unpaid: _t("Unpaid leave")
});
export function policySteps() {
    return [
        {key: "who", group: "required", title: _t("Who it covers"),
         heading: _t("Who does this policy cover, and from when?"), lead: _t("The first day of leave determines which rules apply."), lockHint: _t("Finish step 1 first")},
        {key: "yearly", group: "required", title: _t("Yearly leave"),
         heading: _t("How many days a year, and what does a new joiner get?"), lead: _t("Type the yearly days, then pick how the first year is shared out."), lockHint: _t("Finish step 1 first")},
        {key: "unused", group: "required", title: _t("Unused days"),
         heading: _t("What happens to days nobody took?"), lead: _t("Set how many days move into next year. The rest are lost on 31 December."), lockHint: _t("Finish step 1 first")},
        {key: "exit", group: "required", title: _t("When someone leaves"),
         heading: _t("What is paid out when someone leaves?"), lead: _t("Unused days are paid in the final pay, up to a limit."), lockHint: _t("Finish step 1 first")},
        {key: "kinds", group: "required", title: _t("Other kinds of leave"),
         heading: _t("Which other kinds of leave are there?"), lead: _t("One line per kind. Open a line to change it."), lockHint: _t("Finish step 1 first")},
        {key: "overtime", group: "optional", title: _t("Overtime limits"),
         heading: _t("Should overtime be capped?"), lead: _t("When on, hours above the cap cannot be paid as overtime."), lockHint: _t("Finish step 1 first")},
        {key: "request", group: "optional", title: _t("How people ask"),
         heading: _t("How do people ask for leave?"), lead: _t("This is what an approver must see before saying yes."), lockHint: _t("Finish step 1 first")},
        {key: "check", group: "finish", title: _t("Check and publish"),
         heading: _t("Ready to go live?"), lead: _t("Nothing changes for anyone until you publish."), lockHint: _t("Finish step 1 first")}
    ];
}
export const joinChoices = () => [
    {value: "review", title: _t("HR decides each time"), line: _t("HR types the days for each mid-year joiner.")},
    {value: "daily", title: _t("By the day"), line: _t("A share of the year, counted in days.")},
    {value: "monthly", title: _t("Whole months only"), line: _t("Only someone starting on the 1st earns that month.")},
    {value: "half_month", title: _t("Half-month rule"), line: _t("Start by the cutoff day: the whole month. Later: half.")}
];
export const exitChoices = () => [
    {value: "review", title: _t("HR decides each time"), line: _t("HR types the months worked for a part month.")},
    {value: "half_month", title: _t("Half-month rule"), line: _t("Leave by the cutoff day: half the month. Later: the whole month.")}
];
export const carryChoices = () => [
    {value:"fixed", title:_t("The same for everyone"), line:_t("One limit, whatever the length of service.")},
    {value:"service", title:_t("More with each year of service"), line:_t("The limit grows every January.")},
];
export const workflowChoices = () => [
    {value:"email_form", title:_t("Email and leave form"), line:_t("The manager's email and the signed form are kept as proof.")},
    {value:"portal", title:_t("In Payobook"), line:_t("People ask and managers approve on screen.")},
];
export function undecided(kind) {
    return kind.pay_treatment === "unconfigured" || kind.pay_funding === "unconfigured";
}
export function payWord(kind) {
    if (undecided(kind)) return _t("Pay to decide");
    if (kind.pay_treatment === "unpaid") return _t("Unpaid");
    if (kind.pay_treatment === "partial") return _t("Part paid (%s%%)", Math.round(kind.paid_fraction*100));
    if (kind.pay_funding === "mixed") return _t("Paid by company and benefit");
    if (kind.pay_funding === "external") return _t("Paid by an outside benefit");
    return _t("Paid by the company");
}
export function shortDate(iso) {
    if (!iso) return _t("Not set");
    const locale = (localization.code || "en_US").replace("_","-");
    const date = luxon.DateTime.fromISO(iso).setLocale(locale);
    return locale.startsWith("en") ? date.toFormat("d LLL yyyy") : date.toLocaleString({day:"numeric",month:"short",year:"numeric"});
}
export function statusChip(status, starts, ends) {
    if (status === "live") return {tone:"ok",label:_t("Live since %s",shortDate(starts))};
    if (status === "starts") return {tone:"primary",label:_t("Starts %s",shortDate(starts))};
    if (status === "ended") return {tone:"muted",label:_t("Ended %s",shortDate(ends))};
    return {tone:"muted",label:_t("Draft")};
}
export const limits = () => ({
    working:_t("Working days"),calendar:_t("Calendar days"),months:_t("Months"),
    year:_t("Each year"),event:_t("Each time"),
    paid:_t("Paid"),partial:_t("Part paid"),unpaid:_t("Unpaid"),unconfigured:_t("Decide later"),
    employer:_t("The company"),external:_t("An outside benefit"),mixed:_t("Both"),
});

export const fieldLabels = () => ({
    name: _t("Name"),
    country_id: _t("Country"),
    company_id: _t("Company"),
    effective_from: _t("Starts on"),
    effective_to: _t("Ends on"),
    full_time_only: _t("Full-time people only"),
    source_reference: _t("Document"),
    source_effective_date: _t("Date on the document"),
    annual_days: _t("Days of annual leave in a full year"),
    month_cutoff: _t("Cutoff day of the month"),
    carry_cap: _t("Days carried at most"),
    opening_cap: _t("Most days anyone can start a year with"),
    exit_divisor: _t("A day of pay = monthly pay ÷"),
    exit_cashout_cap: _t("Most days paid out"),
    quantity: _t("How many"),
    counting: _t("Counted in"),
    limit_period: _t("Limit applies"),
    max_request_days: _t("Most days in one request"),
    medical_after_days: _t("Doctor's note after"),
    pay_treatment: _t("Pay"),
    pay_funding: _t("Who pays"),
    paid_fraction: _t("Share of pay kept (%)"),
    employer_paid_fraction: _t("Company's share (%)"),
    event_evidence_required: _t("Proof of the event needed"),
    review_reason: _t("Open question"),
    source_pages: _t("Page in the document"),
    overtime_policy_enabled: _t("Cap overtime hours"),
    overtime_monthly_limit: _t("Most hours a month"),
    overtime_annual_limit: _t("Most hours a year"),
    overtime_extended_limit_authority: _t("Who allowed 300 hours"),
    workflow_authority_ref: _t("Who agreed to drop the email and form"),
    notice_from_days: _t("Longer annual leave needs notice on record"),
    interpretation_notes: _t("Notes for HR")
});

export function peopleCount(n) {
    return n === 1 ? _t("1 person") : _t("%s people",n);
}
export function kindCount(n) {
    return n === 1 ? _t("1 kind of leave") : _t("%s kinds of leave",n);
}
export function payDecisions(n) {
    return n === 1 ? _t("1 kind needs a pay decision") : _t("%s kinds need a pay decision",n);
}
