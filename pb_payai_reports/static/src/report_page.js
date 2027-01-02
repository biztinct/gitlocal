import { Component, onWillUnmount, useEffect, useExternalListener, useRef, useState } from "@odoo/owl";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { _t } from "@web/core/l10n/translation";

const MARKS = "[data-fig], [data-ds]";
const POLL_MS = 1500;
const TIMEOUT_MS = 5 * 60 * 1000;

export function groupInsights(items) {
    return [
        { kind: "finding", title: _t("Main findings") },
        { kind: "unusual", title: _t("Unusual values") },
        { kind: "check", title: _t("Worth checking") },
    ].map((group) => ({
        ...group, items: items.filter((item) => item.kind === group.kind),
    })).filter((group) => group.items.length);
}

export class ReportPage extends Component {
    static template = "pb_payai_reports.ReportPage";
    static props = {
        report: Object, full: Boolean, call: Function, ask: Function,
        open: Function, refresh: Function, explain: Function, close: Function, refuse: Function,
    };

    setup() {
        this.report = useState(this.props.report);
        this.shell = useRef("sheet");
        this.sheetTitle = useRef("sheetTitle");
        this.body = useRef("document");
        this.details = useRef("details");
        this.controls = useRef("controls");
        this.explainButton = useRef("explainButton");
        this.insightsTitle = useRef("insightsTitle");
        const phone = window.matchMedia("(max-width: 600px)");
        this.ui = useState({
            sheet: !this.props.full || phone.matches, step: 0, menu: "", mine: null,
            detail: null, draft: "", preparing: false, fileStep: "",
            dismissedInsights: null, insightStatus: "",
        });
        this.labels = {
            report: _t("Report"), back: _t("Back to chat"), close: _t("Close report"),
            mine: _t("My reports"), empty: _t("You have no saved reports yet."),
            opening: _t("Opening your report…"), loading: _t("Loading…"),
            update: _t("Update figures"), updating: _t("Updating the figures…"),
            stale: _t("These figures were made for other companies or before your access changed. Update figures."),
            download: _t("Download"), preparing: _t("Preparing your file…"),
            fileError: _t("I could not get the file. Please try again."),
            behind: _t("What is behind this"), closeDetails: _t("Close details"),
            noRows: _t("There is nothing more to show for this."),
            more: _t("There are more rows. Ask for a shorter period to see fewer at a time."),
            changing: _t("Changing this report"), stop: _t("Stop changing this report"),
            prompt: _t("What would you like to change?"), send: _t("Send"),
            explain: _t("Explain this report"), explaining: _t("Reading the report…"),
            insights: _t("What this report shows"), ai: _t("AI"),
            closeInsights: _t("Close report explanation"), explained: _t("Report explained"),
            insightsSource: _t("Written by AI from the figures in this report. Every number comes from the report itself."),
        };
        this.formats = { pdf: _t("PDF"), xlsx: _t("Excel"), docx: _t("Word"), pptx: _t("Slides") };
        this.steps = [
            _t("Reading your question"), _t("Working out the figures"),
            _t("Drawing the charts"), _t("Writing the summary"),
        ];

        useExternalListener(phone, "change", () => {
            this.ui.sheet = !this.props.full || phone.matches;
        });
        // A native modal escapes the helper's transformed, clipped host and
        // keeps keyboard focus on the sheet. Desktop chat stays interactive.
        useEffect((sheet) => {
            const el = this.shell.el;
            if (sheet) {
                el.showModal();
                this.sheetTitle.el.focus({ preventScroll: true });
            } else {
                // show() would take the cursor from the chat composer.
                el.open = true;
            }
            return () => el.close();
        }, () => [this.ui.sheet]);
        useExternalListener(window, "keydown", this.onEscape, true);
        useExternalListener(window, "pointerdown", (ev) => {
            if (!this.controls.el?.contains(ev.target)) {
                this.ui.menu = "";
            }
        });

        useEffect((pending) => {
            this.ui.step = 0;
            if (pending) {
                this.ui.insightStatus = "";
            }
            if (pending === "rpc_ask") {
                const timer = setInterval(() => {
                    if (this.ui.step < this.steps.length - 1) {
                        this.ui.step++;
                    } else {
                        clearInterval(timer);
                    }
                }, 1800);
                return () => clearInterval(timer);
            }
        }, () => [this.report.pending]);

        useEffect((page) => {
            this.stopFile();
            this.ui.menu = "";
            this.ui.dismissedInsights = null;
            this.closeDetails();
            if (!page || page.hidden) {
                return;
            }
            this.body.el.scrollTop = 0;
            this.prepareSources();
            if (page.explained && this.insightsTitle.el) {
                if (page.focusInsights) {
                    this.insightsTitle.el.focus({ preventScroll: true });
                }
                this.insightsTitle.el.scrollIntoView({ block: "nearest" });
                this.ui.insightStatus = this.labels.explained;
            }
            if (page.file) {
                this.startFile(page.file);
            }
        }, () => [this.report.page]);
        onWillUnmount(() => {
            this.disposed = true;
            this.stopFile();
            this.details.el?.close();
        });
    }

    get progressText() {
        if (this.report.pending === "rpc_open") {
            return this.labels.opening;
        }
        if (this.report.pending === "rpc_explain") {
            return this.labels.explaining;
        }
        return this.report.pending === "rpc_refresh" ? this.labels.updating : this.steps[this.ui.step];
    }

    get showExplain() {
        const page = this.report.page;
        return page && !page.hidden && !page.stale;
    }

    get canSuggestExplanation() {
        return this.showExplain && !this.report.pending && !this.report.page.insights?.length;
    }

    get insightGroups() {
        const page = this.report.page;
        if (!page?.insights?.length || this.ui.dismissedInsights === page) {
            return [];
        }
        return groupInsights(page.insights);
    }

    closeInsights() {
        this.ui.dismissedInsights = this.report.page;
        this.ui.insightStatus = "";
        (this.explainButton.el || this.controls.el.querySelector("button"))?.focus();
    }

    get availableFormats() {
        return this.report.page.formats.filter((fmt) => Object.hasOwn(this.formats, fmt));
    }

    onEscape(ev) {
        if (ev.key !== "Escape" || (!this.ui.sheet && !this.shell.el.contains(ev.target))) {
            return;
        }
        // The helper itself listens for Escape on document capture.
        ev.preventDefault();
        ev.stopPropagation();
        if (this.ui.detail) {
            this.closeDetails();
        } else if (this.ui.menu) {
            this.toggleMenu(this.ui.menu);
        } else {
            this.props.close();
        }
    }

    async toggleMenu(menu) {
        if (this.ui.menu === menu) {
            this.ui.menu = "";
            this.controls.el.querySelector("[aria-expanded=true]")?.focus();
            return;
        }
        this.ui.menu = menu;
        if (menu !== "mine") {
            return;
        }
        this.ui.mine = null;
        try {
            const items = await this.props.call("rpc_mine", [30]);
            this.ui.mine = items.map((item) => ({
                ...item, when: item.when ? formatDateTime(deserializeDateTime(item.when)) : "",
            }));
        } catch {
            if (!this.disposed && this.ui.menu === "mine") {
                this.ui.menu = "";
                this.props.refuse([_t("I could not open your list of reports. Please try again.")]);
            }
        }
    }

    openSaved(id) {
        this.ui.menu = "";
        this.ui.draft = "";
        this.props.open(id);
    }

    submitChange(ev) {
        ev.preventDefault();
        const text = this.ui.draft.trim();
        if (text && !this.report.pending) {
            this.ui.draft = "";
            this.props.ask(text);
        }
    }

    prepareSources() {
        // The workshop already makes chart and table scroll boxes tabbable.
        // Reuse that stop for the first source, even on a chart with many marks.
        this.sourceStops = new WeakMap();
        const groups = new Map();
        for (const mark of this.body.el.querySelectorAll(MARKS)) {
            mark.setAttribute("title", this.labels.behind);
            const group = mark.closest(".brk-chart, .brk-scroll") || mark.ownerSVGElement;
            let stop = mark;
            let label;
            if (group) {
                const ref = this.sourceRef(mark);
                if (!groups.has(group)) {
                    groups.set(group, new Set());
                    stop = group;
                }
                const seen = groups.get(group);
                if (seen.has(ref)) {
                    continue;
                }
                seen.add(ref);
                label = mark.tagName === "TABLE" ? _t("See what is behind this table")
                    : _t("See what is behind this chart");
            } else {
                label = mark.textContent.trim() ? _t("What is behind %s?", mark.textContent.trim())
                    : this.labels.behind;
            }
            this.sourceStops.set(stop, mark);
            stop.setAttribute("tabindex", "0");
            // Keep native table semantics inside the scroll region.
            stop.setAttribute("role", mark.tagName === "TABLE" ? "region" : "button");
            stop.setAttribute("aria-label", label);
        }
    }

    sourceRef(mark) {
        return mark.dataset.fig ? "fig:" + mark.dataset.fig : "ds:" + mark.dataset.ds;
    }

    async inspect(ev) {
        if (ev.type === "keydown" && !["Enter", " "].includes(ev.key)) {
            return;
        }
        const mark = ev.type === "keydown" ? this.sourceStops.get(ev.target) : ev.target.closest(MARKS);
        if (!mark || this.report.pending) {
            return;
        }
        ev.preventDefault();
        const ref = this.sourceRef(mark);
        const page = this.report.page;
        this.ui.detail = { loading: true };
        const detail = this.ui.detail;
        this.details.el.showModal();
        let result;
        try {
            result = await this.props.call("rpc_behind", [page.report_id, ref]);
        } catch {
            result = { ok: false, messages: [_t("I could not open the details. Please try again.")] };
        }
        if (this.disposed || detail !== this.ui.detail || page !== this.report.page) {
            return;
        }
        if (!result.ok) {
            this.props.refuse(result.messages, false);
        }
        const rows = result.ok ? result.rows : [];
        const titles = new Map(result.about?.columns || []);
        const keys = new Set(rows.flatMap((row) => Object.keys(row)));
        // Use the server's order first, then any unlabelled keys in row order.
        const ordered = [...titles.keys()].filter((key) => keys.delete(key));
        this.ui.detail = {
            rows, titles, keys: [...ordered, ...keys],
            more: result.more, message: result.messages?.join("\n") || this.labels.noRows,
        };
    }

    closeDetails() {
        this.details.el?.close();
        this.ui.detail = null;
    }

    stopFile(message) {
        clearTimeout(this.poll);
        clearTimeout(this.deadline);
        this.fileRequest = null;
        this.ui.preparing = false;
        this.ui.fileStep = message || "";
    }

    async startFile(file, fmt) {
        this.ui.menu = "";
        if (this.ui.preparing) {
            return;
        }
        this.report.error = "";
        this.ui.preparing = true;
        this.ui.fileStep = "";
        const page = this.report.page;
        const request = this.fileRequest = {};
        const current = () => request === this.fileRequest && page === this.report.page;
        this.deadline = setTimeout(() => {
            this.stopFile(_t("This file is taking too long. Please ask for it again."));
        }, TIMEOUT_MS);
        try {
            const job = file || await this.props.call("rpc_file", [page.report_id, fmt]);
            if (!current()) {
                return;
            }
            if (!job.job_id) {
                this.stopFile();
                this.props.refuse(job.messages);
                return;
            }
            const check = async () => {
                let status;
                try {
                    status = await this.props.call("rpc_status", [job.job_id], "biz.report.job");
                } catch {
                    if (current()) {
                        this.stopFile(this.labels.fileError);
                    }
                    return;
                }
                if (!current()) {
                    return;
                }
                if (status.state === "done" && status.download_url) {
                    this.stopFile(status.step);
                    const link = document.createElement("a");
                    link.href = status.download_url;
                    link.download = status.filename || "";
                    link.click();
                } else if (status.state === "failed" || status.state === "done") {
                    this.stopFile((status.state === "failed" && status.step) || this.labels.fileError);
                } else {
                    this.ui.fileStep = status.step;
                    this.poll = setTimeout(check, POLL_MS);
                }
            };
            await check();
        } catch {
            if (current()) {
                this.stopFile(this.labels.fileError);
            }
        }
    }
}
