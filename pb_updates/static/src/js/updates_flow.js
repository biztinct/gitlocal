import { _t } from "@web/core/l10n/translation";
import { FilterKit } from "@pb_filter_kit/js/filter_kit";
import { patch } from "@web/core/utils/patch";
import { goBack } from "@pb_hub/js/hub_nav";
import { PbUpdatesDesk } from "./updates_desk";
import { reviewCounts, continueLabel, plural } from "./updates_review";

const STEPS = ["job", "start", "match", "review", "apply"];
const KIND = { new: "lasting", change: "lasting", oneoff: "oneoff", leave: "leave", ytd: "ytd" };
const jobOfKind = (kind) => (kind === "lasting" ? "change" : kind);

// Sheet selections belong to this update. The Records list keeps its own preferences.
class SheetFilters extends FilterKit {
    get _prefKey() { return super._prefKey + ":updates"; }
    _rememberState() { /* A fresh update always starts with everyone in scope. */ }

    refresh(options) {
        if (!this.seq) {
            // This panel opens on request and stacks inside its container on mobile.
            this.ui.narrow = false;
            this.ui.panel = true;
            const readiness = this.section("ready");
            if (readiness) { readiness.pinned = true; }
        }
        return super.refresh(options);
    }
}

patch(PbUpdatesDesk.prototype, {
    resetSheetFilters() {
        this.state.sheetKit?.destroy();
        this.state.sheetKit = null;
    },
    async toggleSheetFilters() {
        let kit = this.state.sheetKit;
        if (kit?.loaded && !kit.failed) {
            kit.togglePanel();
            return;
        }
        this.state.sheetKit = new SheetFilters({
            orm: this.orm, notification: this.notif, model: "pb.records.desk",
            noun: _t("people"), initial: { filters: {} },
        });
        kit = this.state.sheetKit;
        await kit.load();
    },
    get sheetScope() {
        const kit = this.state.sheetKit;
        if (this.state.job === "new" || !kit || !(kit.activeCount || kit.search)) {
            return undefined;
        }
        return { pbf: kit.filters, search: kit.search };
    },
    get sheetScopePending() {
        return !!this.sheetScope && this.state.heads.key !== JSON.stringify(this.optionArgs);
    },
    get emptySheetScope() {
        return !!this.sheetScope && !this.sheetScopePending && this.state.heads.emptySelection;
    },
    get sheetScopeBlocked() {
        return this.sheetScopePending || this.emptySheetScope;
    },
    get jobs() {
        return [
            {
                key: "new",
                short: _t("New employees"),
                title: _t("Add new employees"),
                line: _t("A whole intake in one sheet"),
                icon: "userPlus",
                off: !this.canHire && _t("Needs permission to add employees"),
            },
            {
                key: "change",
                short: _t("Existing people"),
                title: _t("Change existing people"),
                line: _t("Job, contract, bank, ongoing pay"),
                icon: "users",
                tip: !this.canWrite && _t("Applying needs the HR or Payroll Officer role"),
            },
            {
                key: "oneoff",
                short: _t("One-off pay"),
                title: _t("One-off pay"),
                line: _t("Bonus or deduction, in one pay month"),
                icon: "coins",
                off: !this.oneoffInfo.available && _t("No pay scheme has a one-off pay item yet"),
            },
            {
                key: "leave",
                short: _t("Leave balances"),
                title: _t("Leave opening balances"),
                line: _t("What each person has left on a date"),
                icon: "calendarRange",
                off: !this.leaveInfo.available && _t("No leave type keeps a balance yet"),
                tip: !this.mayLeave && _t("Setting them needs the HR officer role"),
            },
            {
                key: "ytd",
                short: _t("Year-to-date figures"),
                title: _t("Year-to-date figures"),
                line: _t("Pay and tax from before Payobook"),
                icon: "history",
                off: !this.ytdInfo.available && _t("Needs a payroll role"),
                tip: !this.ytdInfo.may_send && _t("Sending needs the Payroll Officer role"),
            },
        ];
    },
    get chosenJob() {
        return this.jobs.find((j) => j.key === this.state.job);
    },
    get inFlow() {
        return STEPS.includes(this.state.view) || this.state.view === "done";
    },
    get flowBusy() {
        return (
            this.state.file.busy || this.state.apply.busy || this.state.rv?.judging || this.state.switching
        );
    },
    get flowStep() {
        return this.state.view === "done" ? 5 : STEPS.indexOf(this.state.view) + 1;
    },
    get focusJob() {
        return this.state.job || this.jobs.find((job) => !job.off)?.key;
    },
    get stepLine() {
        return _t("Step %s of 5", this.flowStep);
    },
    progressLine(count) {
        return _t("%s of 5", count);
    },
    get sheetTitle() {
        return this.state.job === "new"
            ? _t("Your sheet for new employees")
            : _t("Your sheet: %s", (this.chosenJob?.short || "").toLocaleLowerCase());
    },
    newUpdate(arg) {
        if (typeof arg === "string" && (arg === "lasting" || Object.hasOwn(KIND, arg))) {
            return this.startJob(jobOfKind(arg));
        }
        this.resetFlow();
        Object.assign(this.state, { job: "", cameFrom: "" });
        this.go("job");
    },
    startJob(job, { from = "" } = {}) {
        if (!this.jobs.some((j) => j.key === job && !j.off)) {
            return;
        }
        this.resetFlow();
        this.state.cameFrom = from;
        this.setJob(job);
        this.go("start");
    },
    setJob(job) {
        if (this.state.job !== job) {
            this.resetSheetFilters();
            this._headSeq++;
            clearTimeout(this._headTimer);
            Object.assign(this.state.heads, { list: [], total: 0, people: 0, key: "", error: "" });
        }
        this.state.job = job;
        this.state.joinerSheet.open = job === "new";
        this.setKind(KIND[job]);
        if (job === "new") {
            this.openJoinerSheet();
        }
    },
    async restoreDraftJob(draft) {
        const saved = draft.choices?.job;
        this.state.job = KIND[saved] === draft.kind ? saved : jobOfKind(draft.kind);
        this.state.cameFrom = "";
        if (this.state.job === "new") { await this.openJoinerSheet(); }
    },
    async openJoinerSheet() {
        if (!this.canHire) {
            return;
        }
        this.state.joinerSheet.open = true;
        if (["job", "start"].includes(this.state.view)) {
            this.state.job = "new";
            this.setKind("lasting");
        }
        if (this.state.joinerSheet.schemes === null) {
            this._schemeChoices ||= this.orm
                .call("pb.updates.desk", "joiner_sheet_schemes", [])
                .then((res) => res.schemes)
                .finally(() => {
                    this._schemeChoices = null;
                });
            try {
                this.state.joinerSheet.schemes = await this._schemeChoices;
            } catch {
                /* The blank sheet remains available without a scheme. */
            }
        }
    },
    pickJob(job) {
        if (this.flowBusy || this.jobs.find((j) => j.key === job)?.off) {
            return;
        }
        if (this.state.view === "home") {
            return this.startJob(job);
        }
        if (this.state.job === job) {
            this.state.switchAsk = "";
            return this.go("start");
        }
        if (this.state.match) {
            this.state.switchAsk = job;
            return;
        }
        this.setJob(job);
        clearTimeout(this._advance);
        this._advance = setTimeout(() => {
            if (this.state.view === "job") {
                this.go("start");
            }
        }, 220);
    },
    async confirmSwitch() {
        const { switchAsk, cameFrom } = this.state;
        if (!switchAsk || this.state.switching) {
            return;
        }
        this.state.switching = true;
        try {
            clearTimeout(this._draftTimer);
            if (!this.canWrite) {
                this.startJob(switchAsk, { from: cameFrom });
                return;
            }
            await this._draftFirst;
            const saved = await this.saveDraft(this.state.rv ? "review" : "match", true);
            if (!saved) {
                this.notif.add(_t("Your draft could not be saved. Try again."), { type: "warning" });
                return;
            }
            this.notif.add(_t("Kept as a draft. Continue it any time."), { type: "info" });
            this.startJob(switchAsk, { from: cameFrom });
        } finally {
            this.state.switching = false;
        }
    },
    backToUpdates() {
        if (this.props.embedded) {
            this.resetFlow();
            this.go("home");
            return this.loadHome();
        }
        return this.action.doAction("pb_updates.action_pb_updates_desk", {
            stackPosition: "replaceCurrentAction",
        });
    },
    async exitFlow() {
        if (this.flowBusy) {
            return;
        }
        const studio = this.state.cameFrom === "newhire";
        clearTimeout(this._advance);
        await this._draftFirst;
        await this._draftChain;
        await this.close();
        if (studio) {
            await goBack(this.action, { fromStack: true, xmlid: "pb_new_hire.action_new_hire_studio" });
        }
    },
    tileKeys(ev) {
        if (!["ArrowLeft", "ArrowRight", "ArrowDown", "ArrowUp", "Home", "End"].includes(ev.key)) {
            return;
        }
        const buttons = [...ev.currentTarget.querySelectorAll('[role="radio"]:not(:disabled)')];
        const idx = buttons.indexOf(ev.target);
        const delta = ["ArrowLeft", "ArrowUp"].includes(ev.key) ? -1 : 1;
        const to =
            ev.key === "Home"
                ? 0
                : ev.key === "End"
                  ? buttons.length - 1
                  : (idx + delta + buttons.length) % buttons.length;
        ev.preventDefault();
        for (const b of buttons) {
            b.tabIndex = -1;
        }
        buttons[to].tabIndex = 0;
        buttons[to].focus();
    },
    get rail() {
        const s = this.state,
            m = s.match,
            rv = s.rv,
            done = s.view === "done";
        const counts = rv && reviewCounts(rv);
        const canContinue = counts && (counts.changes || counts.newPeople || counts.schemes);
        const pending = m ? this.matchCounts.guesses : 0;
        const titles = [
            _t("What to update"),
            _t("Your sheet"),
            _t("Match columns"),
            _t("Review changes"),
            _t("Apply"),
        ];
        const statuses = [
            this.chosenJob?.short || _t("Pick one"),
            s.file.busy
                ? _t("Reading your file…")
                : m
                  ? [s.file.name, this.rowCountLabel(m.rows)].join(" · ")
                  : _t("Download, fill, upload"),
            !m
                ? _t("After upload")
                : m.fromSheet
                  ? _t("Done for you")
                  : pending
                    ? _t("%s to confirm", pending)
                    : _t("All matched"),
            !rv
                ? _t("After upload")
                : counts.attention
                  ? plural(counts.attention, _t("1 needs attention"), _t("%s need attention"))
                  : _t("All clear"),
            done ? _t("Done") : s.apply.busy ? _t("Sending…") : _t("Last step"),
        ];
        const completed = [!!s.job, !!m, !!rv, s.view === "apply", false];
        const allowed = [true, !!s.job, !!m, !!m && !this.matchRefusal, !!canContinue];
        return STEPS.map((key, i) => ({
            key,
            n: i + 1,
            title: titles[i],
            status: statuses[i],
            group: [_t("Prepare"), "", _t("Check"), "", _t("Finish")][i],
            tone: done
                ? "done"
                : s.view === key
                  ? "on"
                  : key === "match" && m?.fromSheet
                    ? "auto"
                    : completed[i]
                      ? "done"
                      : "todo",
            can: allowed[i] && !done && !this.flowBusy && !s.switching,
        }));
    },
    railProgress(steps) {
        return steps.filter((s) => ["done", "auto"].includes(s.tone)).length;
    },
    railGo(key) {
        if (!this.rail.find((s) => s.key === key)?.can || this.state.view === key) {
            return;
        }
        clearTimeout(this._advance);
        this.state.switchAsk = "";
        if (key === "match" && this.state.match.fromSheet) {
            return this.changeMatching();
        }
        if (key === "review" && !this.state.rv) {
            return this.continueMatch();
        }
        if (key === "apply") {
            return this.toApply();
        }
        this.go(key);
    },
    get hasFile() {
        return !!(this.state.match && !this.state.file.error && !this.state.file.busy);
    },
    get optionArgs() {
        return {
            job: this.state.job,
            filters: this.sheetScope,
            topic_keys: this.pickedTopics.map((t) => t.key),
            config_id: Number(this.state.joinerSheet.scheme) || 0,
            month: this.state.month,
            cutover: this.isYtd ? this.state.ytdCovers : this.state.cutover,
            type_ids: this.pickedLeaveTypes.map((t) => t.id),
        };
    },
    refreshHeads() {
        const args = this.optionArgs,
            key = JSON.stringify(args),
            h = this.state.heads;
        clearTimeout(this._headTimer);
        const seq = ++this._headSeq;
        const show = (res) =>
            Object.assign(h, {
                key,
                busy: false,
                list: res.heads || [],
                total: res.total || 0,
                people: res.people || 0,
                approx: !!res.approx,
                emptySelection: !!res.empty_selection,
                error: res.ok ? "" : res.msg || _t("The preview is not available. The download still works."),
            });
        if (this._headCache.has(key)) {
            return show(this._headCache.get(key));
        }
        if (!this.sheetOptionsReady) {
            return show({ ok: true });
        }
        h.busy = true;
        this._headTimer = setTimeout(async () => {
            try {
                const res = await this.orm.call("pb.updates.desk", "sheet_headings", [], args);
                if (seq !== this._headSeq) {
                    return;
                }
                if (res.ok) {
                    this._headCache.set(key, res);
                    if (this._headCache.size > 8) {
                        this._headCache.delete(this._headCache.keys().next().value);
                    }
                }
                show(res);
            } catch {
                if (seq === this._headSeq) {
                    show({});
                }
            }
        }, 250);
    },
    get visibleHeads() {
        const all = this.state.heads.list;
        if (this.state.job === "new" && all.length > 9) {
            const featured = new Set(all.filter((h) => h.need));
            const payItem = all.find((h) => h.kind === "pay");
            if (payItem) {
                featured.add(payItem);
            }
            for (const heading of all) {
                if (featured.size === 9) {
                    break;
                }
                featured.add(heading);
            }
            return all.filter((h) => featured.has(h));
        }
        if (this.state.job !== "change") {
            return all.slice(0, 9);
        }
        const byTopic = new Map();
        return all
            .filter((h, i) => {
                if (h.kind === "identity") {
                    return i < 2;
                }
                const n = byTopic.get(h.topic) || 0;
                byTopic.set(h.topic, n + 1);
                return n < 2;
            })
            .slice(0, 9);
    },
    get sheetOptionsReady() {
        return this.state.job === "new" || this.canDownload;
    },
    get sheetWho() {
        if (this.sheetScopePending) { return _t("Counting matching people…"); }
        if (this.emptySheetScope) { return _t("No matching people. Change or clear the filters."); }
        if (this.state.heads.people === 1) { return _t("1 person, filled with today's values."); }
        return this.state.job === "new"
            ? _t("Headings only. One row per new person.")
            : _t("%s people, filled with today's values.", this.grouped(this.state.heads.people));
    },
    get columnCount() {
        const n = this.grouped(this.state.heads.total);
        return this.state.heads.approx ? _t("about %s columns", n) : _t("%s columns", n);
    },
    get switchLine() {
        const next = this.jobs.find((j) => j.key === this.state.switchAsk);
        return this.canWrite
            ? _t("Switch to %s? Your file is kept as a draft.", next?.title || "")
            : _t("Switch to %s? You will need to choose your file again.", next?.title || "");
    },
    schemeOptionLabel(scheme) {
        return _t("%(name)s · %(count)s pay items", { name: scheme.name, count: scheme.items });
    },
    monthOptionLabel(opt) {
        return opt.current ? _t("%s (this month)", opt.label) : opt.label;
    },
    chooseFile() {
        this.flowFile.el?.click();
    },
    topicLabel(topic) {
        const labels = {
            employee: _t("Personal and job details"), contract: _t("Contract"),
            bank: _t("Bank details"), component: _t("Ongoing pay items"),
        };
        return labels[topic.key] || topic.label;
    },
    topicTip(topic) {
        if (topic.key === "bank") {
            return _t("Off unless you pick it, so a shared sheet carries no account numbers");
        }
        return topic.locked ? _t("You can read these but not change them") : this.topicExamples(topic);
    },
    get flowLeavePolicy() {
        const n = this.leaveInfo.policy_people || 0;
        return n ? plural(n, _t("1 person has a permanent annual opening balance under their policy."),
                          _t("%s people have permanent annual opening balances under their policy.")) : "";
    },
    get flowPaidNote() {
        return plural(this.state.when.paid, _t("1 already paid. Runs stay closed. Add back pay separately."),
                      _t("%s already paid. Runs stay closed. Add back pay separately."));
    },
    get optionLine() {
        if (this.isLeave) {
            return (
                this.cutoverError ||
                (!this.pickedLeaveTypes.length && _t("Pick at least one.")) ||
                this.state.cutoverNote ||
                this.flowLeavePolicy
            );
        }
        if (this.isYtd) {
            return this.ytdCoversError || this.state.ytdCoversNote;
        }
        if (this.isOneoff) {
            return this.state.monthNote;
        }
        return this.state.job === "change" && !this.pickedTopics.length ? _t("Pick at least one.") : "";
    },
    async changeReadOption(handler, value) {
        if (this.flowBusy) {
            return;
        }
        this[handler](value);
        if (!this.state.file.b64) {
            return;
        }
        Object.assign(this.state.file, { busy: true, phase: "read", error: "" });
        this.state.match = null;
        this.state.rv = null;
        await this._readLoaded(!this.state.draftId);
    },
    get hiddenHeads() {
        return _t("+%s more", this.state.heads.total - this.visibleHeads.length);
    },
    rowCountLabel(count) {
        return plural(count, _t("1 row"), _t("%s rows"));
    },
    get readCounts() {
        const m = this.state.match;
        if (!m) { return ""; }
        const cols = m.columns.length;
        return [this.rowCountLabel(m.rows), plural(cols, _t("1 column"), _t("%s columns"))].join(" · ");
    },
    get nextSheetLabel() {
        return !this.hasFile
            ? _t("Upload a file to continue")
            : this.state.match.fromSheet
              ? _t("Next: review changes")
              : _t("Next: match columns");
    },
    async downloadForJob() {
        if (!this.canExport || !this.sheetOptionsReady) {
            return;
        }
        if (this.state.job !== "new") {
            return this.downloadSheet();
        }
        await this.downloadJoinerSheet();
        Object.assign(this.state.download, {
            tone: this.state.joinerSheet.tone,
            msg: this.state.joinerSheet.msg,
        });
    },
    get flowApplyRole() {
        return this.isLeave ? this.mayLeave : this.isYtd ? this.ytdInfo.may_send : this.canWrite;
    },
    get applyPermissionLine() {
        if (this.isLeave) { return _t("Setting these balances needs the HR officer role."); }
        if (this.isYtd) { return _t("Sending these figures needs the Payroll Officer role."); }
        return _t("Applying needs permission to change employee records. Ask for the HR or Payroll Officer role.");
    },
    get applyCountLine() {
        const c = this.applyCounts;
        return [plural(c.people, _t("1 person"), _t("%s people")),
                plural(c.changes, _t("1 value"), _t("%s values")),
                _t("%s left out", this.grouped(c.leftOut))].join(" · ");
    },
    get outcomeRows() {
        const s = this.state;
        const rows = [];
        const add = (key, icon, label, line, outlook, fix) => {
            const tone = { now: "ok", approval: "info", second: "warn", none: "err", nobody: "err" };
            rows.push({ key, icon, label, line, fix, busy: !outlook, tone: tone[outlook?.outcome] || "info",
                        detail: outlook?.detail || "", chip: outlook && (outlook.line || _t("Goes to approval")) });
        };
        if (this.isLasting) {
            for (const lane of s.lanes) {
                const labels = {now: _t("Applied now"), second: _t("A second person checks"), nobody: _t("Nobody can approve this")};
                let line = labels[lane.outcome] || lane.line;
                if (lane.outcome === "approval" && lane.names?.length) {
                    const names = lane.names.slice(0, 3).join(", ");
                    const who = lane.names.length > 3 ? names + " +" + this.grouped(lane.names.length - 3) : names;
                    line = _t("Goes to approval · %s", who);
                }
                add(lane.lane, lane.icon, this.laneName(lane.lane), this.laneValues(lane),
                    {outcome: lane.outcome, line, detail: lane.line}, lane.fix);
            }
            if (s.lanesBusy && !s.lanes.length && this.applyCounts.changes) {
                add("checking", "clock", _t("Changes"), "", null);
            }
            if (this.newCount) {
                add("new", "userPlus", _t("New employees"), this.joinerCount, s.joinerOutlook);
            }
            if (this.schemeCount) {
                add("scheme", "layers", _t("Pay scheme"), this.schemeCountLine, s.schemeOutlook);
            }
        } else if (this.isOneoff) {
            const totals = this.applyTotals;
            const amounts = plural(this.applyCounts.changes, _t("1 amount"), _t("%s amounts"));
            const line = _t("%(amounts)s · adds %(earn)s · takes %(take)s", {
                amounts, earn: this.money(totals.earn), take: this.money(totals.take),
            });
            add("oneoff", "coins", _t("One-off amounts"), line, {outcome: "now", line: _t("Paid once in %s", this.monthLabel)});
        } else if (this.isLeave && this.leaveApply) {
            const t = this.leaveApply;
            const parts = [plural(t.balances, _t("1 balance"), _t("%s balances")), this.leaveTotalLabel];
            if (t.policy) { parts.push(_t("%s through the absence policy", this.grouped(t.policy))); }
            add("leave", "calendarRange", _t("Opening balances"), parts.join(" · "), s.leaveOutlook);
        } else if (this.isYtd && this.ytdApply) {
            const totals = this.ytdApply.cols.map(col => [col.label, col.total].join(" "));
            add("ytd", "history", _t("Year-to-date figures"), totals.join(" · "), s.ytdOutlook);
        }
        return rows;
    },
    get applyTimingLine() {
        if (this.isOneoff) { return _t("Paid by the first %s pay run, then gone.", this.monthLabel); }
        if (this.isLeave) { return _t("Leave already taken or asked for is not touched."); }
        return _t("Covers up to %s.", this.ytdCoversLabel);
    },
    get applyHasLimit() {
        return this.newCount > 0 || this.schemeCount > 0 || !!this.leaveApply?.policy;
    },
    get reassuranceLine() {
        const parts = [];
        if (this.isOneoff) {
            parts.push(_t("Cancel any time before a pay run takes them."));
        } else if (this.isLeave) {
            const t = this.leaveApply;
            if (t?.policy && t.plain) {
                parts.push(_t("Policy balances are permanent. Undo other balances unless leave was taken or requested against them."));
            } else if (t?.policy) {
                parts.push(_t("Balances set through the absence policy are permanent."));
            } else {
                parts.push(_t("Undo from Past updates unless leave was taken or requested against the balance."));
            }
        } else if (this.isYtd) {
            parts.push(_t("Undo from Past updates, unless a finished payslip has used a figure."));
        } else {
            if (this.applyCounts.changes) {
                parts.push(_t("Undo any time from Past updates, unless a value was changed since."));
            }
            if (this.schemeCount) {
                parts.push(_t("Pay scheme changes are changed back on each person's record."));
            }
            if (this.newCount) {
                parts.push(_t("Adding a person cannot be undone here. To remove someone, end their employment."));
            }
        }
        const outcomes = this.outcomeRows;
        if (outcomes.some(row => ["info", "warn"].includes(row.tone) && !row.busy)) {
            parts.push(outcomes.some(row => row.tone === "ok") ? _t("Only the parts sent for approval wait.") : _t("Nothing changes until it is approved."));
        } else if (this.isOneoff && this.state.home.details_now?.route === "custom") {
            parts.push(_t("Amounts sent for approval wait until approved."));
        }
        return parts.join(" ");
    },
    previousFlowStep() {
        const view = this.state.view;
        if (view === "apply") {
            this.go("review");
        } else if (view === "review") {
            this.go(this.state.match.fromSheet ? "start" : "match");
        } else {
            this.go(view === "match" ? "start" : "job");
        }
    },
    matchProblem(col) {
        return (
            col.how === "guess" ||
            !!this.duplicateOf(col) ||
            ((!col.target || col.target === "ignore") && !["memory", "you"].includes(col.how))
        );
    },
    get matchNeeds() {
        const columns = this.state.match.columns;
        const needs = columns.filter(col => this.matchProblem(col) || this._touchedColumns.has(col.idx));
        // With no person or value column and no obvious candidate, expose the
        // editable choices along with the refusal.
        return !needs.length && this.matchRefusal ? columns : needs;
    },
    get matchDone() {
        const needs = new Set(this.matchNeeds.map(col => col.idx));
        return this.state.match.columns.filter(col => !needs.has(col.idx));
    },
    get matchFoldOpen() {
        return this.state.matchFold ?? (!this.matchNeeds.length && !this.state.match.originalSheet);
    },
    get flowMatchLead() {
        const cols = this.state.match.columns;
        return _t("%(matched)s of %(total)s matched for you.", {
            matched: cols.filter((c) => !this.matchProblem(c) && c.how !== "you").length,
            total: cols.length,
        });
    },
    get flowNeedLine() {
        const count = this.state.match.columns.filter((c) => this.matchProblem(c)).length;
        return count ? plural(count, _t("1 needs you."), _t("%s need you.")) : "";
    },
    get matchedFoldLabel() {
        return _t("%s matched for you", this.matchDone.length);
    },
    get flowMatchNote() {
        if (this.isOneoff) {
            return (
                this.oneoffMatchLead +
                " " +
                _t("Blank = no change. No minus signs. CLEAR takes an amount back.")
            );
        }
        if (this.isLeave) {
            return (
                this.leaveMatchLead +
                " " +
                _t("Blank = no change. Days, or hours where the type counts hours. Set once.")
            );
        }
        if (this.isYtd) {
            return (
                this.ytdMatchLead +
                " " +
                _t("Blank = no change. No currency or minus sign. Months 0 to 12. CLEAR removes.")
            );
        }
        return _t("Blank cell = no change. Type CLEAR to empty a value. Nothing is written until you apply.");
    },
    reviewChanged(change) {
        if (change?.newOff && this.state.job === "new") {
            this.state.newOptOut = true;
        }
        this.queueDraft();
    },
    get flowCanContinue() {
        const c = reviewCounts(this.state.rv);
        return !!(c.changes || c.newPeople || c.schemes);
    },
    get flowContinueLabel() {
        return continueLabel(reviewCounts(this.state.rv));
    },
    flowKey(ev) {
        if (!this.inFlow || this.flowBusy || !this.flowRoot.el?.contains(ev.target)) {
            return;
        }
        if (ev.key === "Escape") {
            this.state.switchAsk = "";
            return;
        }
        if (ev.key !== "Enter" || !(ev.ctrlKey || ev.metaKey) || ev.target.closest(".pbu-fixbox,.pbu-finder")) {
            return;
        }
        const next = this.flowRoot.el.querySelector("[data-flow-primary],.pbu-bar button.primary");
        if (next && !next.disabled) {
            ev.preventDefault();
            ev.stopPropagation();
            next.click();
        }
    },
    nextFromSheet() {
        if (!this.hasFile) {
            return;
        }
        if (this.state.match.fromSheet) {
            return this.state.rv ? this.go("review") : this.toReview(true);
        }
        this.go("match");
    },
});
