/** @odoo-module **/
/**
 * RFIT F1 — "How did the interview go?" (REC-019, ruling RF-D1).
 *
 * THE HERO MOMENT. A recruiter drags a candidate forward whose last interview
 * is over and still "Arranged". The server moves nobody and answers `locked`
 * with one row per interview; the card slides back, and a small dialog asks
 * the one question the lock exists for, with the client's three answers:
 * Attended, Candidate didn't come, Interviewer didn't come. When every row is
 * answered the dialog makes the ORIGINAL move itself and the normal "Moved"
 * toast with Undo appears — one decision, no second drag.
 *
 * Keyboard: ↑/↓ choose a row, 1 / 2 / 3 answer it, Esc leaves the candidate
 * where they were (answers already given stay given: they are facts).
 *
 * The board, both registers (they are tabs of the board, `moveTo` is shared)
 * and the drawer's "Move to a stage" form all go through this one dialog.
 */
import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { useExternalListener } from "@odoo/owl";
import { PbHiringBoard } from "./hiring_board";

const ANSWERS = ["attended", "candidate", "interviewer"];

patch(PbHiringBoard.prototype, {
    setup() {
        super.setup(...arguments);
        this.state.rfLock = null;
        this.state.rfSendAsk = null;
        useExternalListener(window, "keydown", (ev) => this.rfKey(ev), { capture: true });
    },

    /** The board's own keys stand still while the question is asked. */
    get anyDialog() {
        return super.anyDialog || !!this.state.rfLock;
    },

    // -------------------------------------------------------------- moving
    async moveTo(ids, key, extra = {}) {
        const res = await super.moveTo(ids, key, extra);
        if (res && res.locked && res.locked.length) {
            this.rfOpenLock(res, () => this.moveTo(ids, key, extra));
        }
        return res;
    },

    async saveStageMove() {
        const payload = { ...this.state.stageMove };
        const res = await this.act("journey_stage", payload);
        if (res && res.locked && res.locked.length) {
            this.rfOpenLock(res, async () => {
                const again = await this.act("journey_stage", payload);
                if (again && !again.locked) { this.state.stageMove = null; }
                return again;
            });
            return;
        }
        if (res) { this.state.stageMove = null; }
    },

    // -------------------------------------------------------------- the dialog
    rfOpenLock(res, retry) {
        this.state.rfLock = {
            rows: res.locked.map((r) => ({ ...r, answer: "", busy: false })),
            focus: 0,
            retry,
            retrying: false,
        };
    },

    rfCancelLock() {
        const lock = this.state.rfLock;
        this.state.rfLock = null;
        if (lock && lock.rows.some((r) => r.answer)) {
            // Answers are facts and stay recorded; only the move is left undone.
            this.refresh();
        }
    },

    rfFocus(index) {
        if (this.state.rfLock) { this.state.rfLock.focus = index; }
    },

    rfAnswerWords(answer) {
        return {
            attended: _t("Attended"),
            candidate: _t("Candidate didn't come"),
            interviewer: _t("Interviewer didn't come"),
        }[answer] || "";
    },

    rfInitials(name) {
        return (name || "?").split(/\s+/).filter(Boolean).slice(0, 2)
            .map((w) => w[0].toUpperCase()).join("") || "?";
    },

    async rfSendAnswer(interviewId, answer) {
        if (answer === "attended") {
            return this.orm.call("pb.hiring", "act", ["mark_done", { interview_id: interviewId }]);
        }
        return this.orm.call("pb.hiring", "act", ["no_show", { interview_id: interviewId, by: answer }]);
    },

    async rfAnswer(row, answer) {
        const lock = this.state.rfLock;
        if (!lock || row.busy || row.answer) { return; }
        row.busy = true;
        try {
            await this.rfSendAnswer(row.interview_id, answer);
            row.answer = answer;
        } catch (e) {
            this.fail(e);
        } finally {
            row.busy = false;
        }
        const next = lock.rows.findIndex((r) => !r.answer);
        if (next > -1) {
            lock.focus = next;
            return;
        }
        if (lock.retrying) { return; }
        lock.retrying = true;
        this.state.rfLock = null;
        await lock.retry();
    },

    rfKey(ev) {
        const lock = this.state.rfLock;
        if (!lock) { return; }
        if (ev.key === "Escape") {
            ev.preventDefault();
            ev.stopPropagation();
            this.rfCancelLock();
            return;
        }
        if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
            ev.preventDefault();
            ev.stopPropagation();
            const n = lock.rows.length;
            lock.focus = (lock.focus + (ev.key === "ArrowDown" ? 1 : n - 1)) % n;
            return;
        }
        const i = ["1", "2", "3"].indexOf(ev.key);
        if (i > -1 && !ev.metaKey && !ev.ctrlKey && !ev.altKey) {
            const row = lock.rows[lock.focus];
            if (row && !row.answer) {
                ev.preventDefault();
                ev.stopPropagation();
                this.rfAnswer(row, ANSWERS[i]);
            }
        }
    },

    // ------------------------------------------------ the interview card
    async rfAnswerInterview(interviewId, answer) {
        if (answer === "attended") {
            await this.act("mark_done", { interview_id: interviewId });
        } else {
            await this.act("no_show", { interview_id: interviewId, by: answer });
        }
    },

    // ------------------------------------- sign-offs that never hold (B)
    /** Lines stay editable until the offer goes when sign-offs are advisory
     *  (the sign-off is asked again on the next send). */
    rfLinesOpen(offer) {
        if (!offer || offer.money_locked) { return false; }
        if (offer.state === "draft") { return true; }
        return !!offer.advisory && ["submitted", "manager_ok", "hr_ok"].includes(offer.state);
    },

    /** Send asks once — in words — when the sign-off is open or objected. */
    rfSendOffer(offer) {
        if (offer && offer.send_question) {
            this.state.rfSendAsk = { offer_id: offer.id, text: offer.send_question };
            return;
        }
        return this.sendOffer(false);
    },

    async rfSendConfirmed() {
        this.state.rfSendAsk = null;
        await this.sendOffer(true);
    },

    colEmptyText(col) {
        if (col.key === "offer" && this.board.signoff_advisory) {
            return _t("The person you want to make an offer to. Sign-offs are recorded; they never hold the offer.");
        }
        return super.colEmptyText(col);
    },
});
