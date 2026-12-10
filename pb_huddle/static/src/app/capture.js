import { _t } from "@web/core/l10n/translation";
import { MemoryView } from "@pb_huddle/app/memory";

export class CaptureView extends MemoryView {
    initMemory() {
        super.initMemory();
        this.cardIcons = {
            goal: "target", task: "tasks", date: "cal", decision: "flag", done: "check",
            idea: "bulb", vision: "target", strategy: "layers", conflict: "alert",
        };
        this.cardNames = {
            goal: _t("Goal spotted"), task: _t("Task caught"), date: _t("Date caught"), decision: _t("Decision caught"),
            done: _t("Marked done"), idea: _t("Idea caught"), vision: _t("Change to the vision"),
            strategy: _t("Change to the strategy"), conflict: _t("This would change a decision"),
        };
    }
    get waitingCards() {
        return this.rows("capture").filter(c => c.state === "new" && !c.auto_pending).sort((a,b) => b.id-a.id);
    }
    cardLine(card) {
        if (card.kind === "conflict") {
            const decision = this.rows("decision").find(d => d.id === card.decision_id);
            if (decision) return _t("%s — agreed on %s · %s", decision.text,
                this.dayLabel(decision.kept_at.slice(0,10), {day:"numeric",month:"short"}), this.agreement(decision));
        }
        const parts = [card.text];
        if (card.kind === "goal" && card.target) parts.push([card.target, card.measure].filter(Boolean).join(" "));
        if (card.kind === "task") parts.push(this.teamNames(card));
        if (card.day_unclear) parts.push(_t("which day?"));
        else if (card.day || card.time) parts.push(this.taskWhen(card));
        return parts.join(" · ");
    }
    cardNotKept(card) {
        const labels = {goal:_t("Goal not kept"),task:_t("Task not kept"),date:_t("Date not kept"),decision:_t("Decision not kept"),
            idea:_t("Idea not kept"),done:_t("Task change not kept"),vision:_t("Vision change not kept"),
            strategy:_t("Strategy change not kept")};
        return labels[card.kind];
    }
    async answerCard(card, action, values = {}) {
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            const result = await this.act("capture_answer", {capture_id:card.id, action, values});
            if (!result) return;
            this.updateRecord("capture", result);
            this.close();
            this.sync();
            if (result.already) this.s.error = _t("Someone already answered this one.");
        } finally {
            this.s.busy = false;
        }
    }
    async restoreCard(card) {
        const restored = await this.act("capture_answer", {capture_id:card.id, action:"restore"});
        if (!restored) return;
        this.updateRecord("capture", restored);
        if (restored.state !== "new") {
            this.close();
            await this.sync();
        } else if (restored.day_unclear) {
            this.editCard(restored);
        } else {
            await this.answerCard(restored, "keep");
        }
    }
    editCard(card) {
        const kind = card.kind === "date" ? "event" : card.kind;
        this.open(kind === "conflict" ? "voteEdit" : "cardEdit");
        this.s.selected = card;
        this.s.form = {text:card.text, owner_id:card.owner_id, helper_ids:[...(card.helper_ids || [])], day:card.day || "", time:card.time || "",
            no_date:false, goal_id:"", note:"", attendee_ids:this.people.map(p=>p.id),
            question:card.question || "", new_text:card.new_text || "", title:card.text};
    }
    keepEditedCard() {
        const f = this.s.form;
        return this.answerCard(this.s.selected, "change", {...f, owner_id:Number(f.owner_id),
            goal_id:Number(f.goal_id) || false});
    }
    openKept(card) {
        if (card.result_model === "brief") return this.go("vision");
        if (card.result_model === "vote") return this.openVote(card.result_id);
        this.showItem(card.result_model, card.result_id);
    }
    canUndo(card) {
        if (!card.auto || card.answered_by !== this.s.me.id || !card.answered_at) return false;
        const stamp = new Date(card.answered_at.replace(" ","T")+"Z");
        return new Intl.DateTimeFormat("en-CA", {year:"numeric",month:"2-digit",day:"2-digit",timeZone:this.s.room.tz}).format(stamp) === this.todayKey;
    }
    proposeVote(decision) {
        this.open("voteEdit");
        this.s.selected = null;
        this.s.itemId = decision.id;
        this.s.form = {question:"", new_text:""};
    }
    async startVote() {
        const {question,new_text} = this.s.form;
        if (this.s.selected) return this.answerCard(this.s.selected, "vote", {question,new_text});
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            const vote = await this.act("vote_start", {decision_id:this.s.itemId, question,new_text});
            if (vote) {
                this.updateRecord("vote",vote);
                this.go("chat");
                await this.sync();
                await this.jump(vote.message_id);
            }
        } finally {
            this.s.busy=false;
        }
    }
    openVote(id) {
        const vote = this.rows("vote").find(v=>v.id===id);
        if (vote) {
            this.go("chat");
            this.jump(vote.message_id);
        }
    }
    async answerVote(vote,answer) {
        const changed = await this.act("vote_answer",{vote_id:vote.id,answer});
        if (changed) { this.updateRecord("vote",changed); await this.sync(); }
    }
    votesAnswered(vote) { return Object.keys(vote.ballots).length; }
    votePercent(vote) { return vote.total ? Math.round(this.votesAnswered(vote)*100/vote.total) : 0; }
}
