/** @odoo-module **/
/**
 * RFIT F3 Part B — "Draft the debrief".
 *
 * THE HERO IS THE SHEET. One press sends the panel's own words (names
 * hidden) to the company's AI service; the answer comes back as three short
 * lists — what the panel saw, where they differ, what is still open — each
 * line editable, each with the people and round it came from. "Use this"
 * is the only thing that writes anything (the debrief notes, under a line
 * saying who checked it). Esc closes, Ctrl/⌘+Enter uses it.
 *
 * A PATCH of the board, like every phase. Nothing here decides who may do
 * what: the server refuses and says why; this file draws and asks.
 */
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { useExternalListener } from "@odoo/owl";
import { PbHiringBoard } from "@pb_hiring/js/hiring_board";

const SECTIONS = [
    { key: "saw", icon: "eye" },
    { key: "differ", icon: "arrowLeftRight" },
    { key: "open", icon: "info" },
];

patch(PbHiringBoard.prototype, {
    setup() {
        super.setup(...arguments);
        this.state.aiSheet = null;
        useExternalListener(window, "keydown", (ev) => this.aiKey(ev), { capture: true });
    },

    get aiCheck() { return (this.state.aiSheet && this.state.aiSheet.check) || null; },

    get aiRounds() {
        const s = this.state.aiSheet;
        if (!s) { return ""; }
        return (s.draft && s.draft.rounds) || (s.check && s.check.rounds) || "";
    },

    get aiSections() {
        const s = this.state.aiSheet;
        if (!s || !s.draft) { return []; }
        const label = { saw: _t("What the panel saw"), differ: _t("Where they differ"), open: _t("Still unanswered") };
        const lines = (s.draft.lines || []).map((ln, i) => Object.assign({ i, from: [] }, ln));
        return SECTIONS.map((sec) => ({
            key: sec.key, icon: sec.icon, label: label[sec.key],
            lines: lines.filter((ln) => ln.section === sec.key),
        })).filter((sec) => sec.lines.length);
    },

    aiError(e) {
        return (e && e.data && e.data.message) || (e && e.message) || _t("That did not work.");
    },

    async aiOpen({ applicant_id, interview_id, name }) {
        this.state.aiSheet = {
            applicant_id, interview_id: interview_id || false, name: name || "",
            loading: true, check: null, draft: null, busy: false, error: "", dirty: false,
        };
        const sheet = this.state.aiSheet;
        try {
            const check = await this.orm.call("pb.hiring", "act", ["debrief_check", { applicant_id, interview_id: interview_id || false }]);
            sheet.check = check;
            sheet.draft = check.draft || null;
        } catch (e) {
            sheet.error = this.aiError(e);
        } finally {
            sheet.loading = false;
        }
    },

    async aiDraft() {
        const sheet = this.state.aiSheet;
        if (!sheet || sheet.busy) { return; }
        sheet.busy = "drafting";
        sheet.error = "";
        try {
            const res = await this.orm.call("pb.hiring", "act", ["debrief_draft", {
                applicant_id: sheet.applicant_id, interview_id: sheet.interview_id,
            }]);
            if (this.state.aiSheet === sheet) {
                sheet.draft = res.draft;
                sheet.dirty = false;
            }
        } catch (e) {
            if (this.state.aiSheet === sheet) { sheet.error = this.aiError(e); }
        } finally {
            sheet.busy = false;
        }
    },

    async aiAgain() {
        const sheet = this.state.aiSheet;
        if (!sheet) { return; }
        sheet.draft = null;
        await this.aiDraft();
    },

    aiEdit(index, value) {
        const sheet = this.state.aiSheet;
        if (!sheet || !sheet.draft) { return; }
        const line = sheet.draft.lines[index];
        if (line) { line.text = value; sheet.dirty = true; }
    },

    async aiUse() {
        const sheet = this.state.aiSheet;
        if (!sheet || !sheet.draft || sheet.busy) { return; }
        sheet.busy = "saving";
        sheet.error = "";
        try {
            const res = await this.orm.call("pb.hiring", "act", ["debrief_use", {
                draft_id: sheet.draft.id, lines: sheet.draft.lines,
            }]);
            this.state.aiSheet = null;
            this.notif.add(res.note || _t("Saved as the debrief notes."), { type: "success" });
            if (this.state.compare && this.loadCompare) { await this.loadCompare(); }
            if (this.state.cand && this.openCand) { await this.openCand(this.state.cand.id, { quiet: true }); }
        } catch (e) {
            sheet.error = this.aiError(e);
            sheet.busy = false;
        }
    },

    async aiDiscard() {
        const sheet = this.state.aiSheet;
        if (!sheet || !sheet.draft || sheet.busy) { return; }
        try {
            const res = await this.orm.call("pb.hiring", "act", ["debrief_discard", { draft_id: sheet.draft.id }]);
            this.state.aiSheet = null;
            this.notif.add(res.note || _t("Draft put aside. Nothing was saved."), { type: "info" });
        } catch (e) {
            sheet.error = this.aiError(e);
        }
    },

    aiClose() {
        const sheet = this.state.aiSheet;
        if (sheet && sheet.draft && sheet.dirty && sheet.draft.state === "draft") {
            // keep the recruiter's edits on the draft; nothing reaches the notes
            this.orm.call("pb.hiring", "act", ["debrief_save", { draft_id: sheet.draft.id, lines: sheet.draft.lines }]).catch(() => {});
        }
        this.state.aiSheet = null;
    },

    aiKey(ev) {
        if (!this.state.aiSheet) { return; }
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.aiClose();
        } else if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey) && this.state.aiSheet.draft) {
            ev.preventDefault();
            ev.stopPropagation();
            this.aiUse();
        }
    },
});
