import { _t } from "@web/core/l10n/translation";
import { DocumentsView } from "@pb_huddle/app/documents";

const numbers = new Intl.NumberFormat("en", { maximumFractionDigits: 6 });
const answers = [["yes", _t("Yes")], ["unsure", _t("Not sure")], ["no", _t("No")]];

export class DirectionView extends DocumentsView {
    initMemory() {
        super.initMemory();
        this.briefTabs = [["plan", _t("Plan")], ["decisions", _t("Decisions")], ["minutes", _t("Minutes")],
            ["files", _t("Files")], ["parking", _t("Parking lot")]];
        this.answerChoices = answers;
        Object.assign(this.s, { period:"", briefTab: "plan", highlight: null, pulse: {}, lastCheck: null });
        this.clearDrafts();
    }
    clearDrafts() {
        this.draftRequest = (this.draftRequest || 0) + 1;
        Object.assign(this.s, { suggested: null, wordings: [], wordingIndex: 0, thinking: "", draftNotice: "" });
    }
    get forecastNames() {
        return {high:_t("On course"),medium:_t("Unsure"),low:_t("At risk")};
    }
    quarterOf(goal) {
        if (!goal.target_day) return _t("No date");
        return _t("Q%s %s",Math.ceil(Number(goal.target_day.slice(5,7))/3),goal.target_day.slice(0,4));
    }
    get quarters() {
        return [...new Set(this.rows("goal").map(g=>this.quarterOf(g)))].sort();
    }
    get periodGoals() {
        return this.rows("goal").filter(g=>!this.s.period||this.quarterOf(g)===this.s.period);
    }
    async forecast(goal,value) {
        if (await this.act("confidence",{goal_id:goal.id,confidence:goal.confidence===value?false:value})) await this.sync();
    }
    async teammate(id) {
        this.open("teammate");
        this.s.form.id=id;
        const form=this.s.form;
        form.profile=await this.act("teammate",{member_id:id});
    }
    async snapshots(save=false) {
        if (this.s.sheet!=="snapshots") {
            this.open("snapshots");
            this.s.form={title:"",list:[]};
        }
        const f=this.s.form;
        if (f.busy) return;
        f.busy=true;
        const result=await this.act("snapshots",save?{label:f.title.trim()}:{});
        if (result) Object.assign(f,{title:"",list:result});
        f.busy=false;
    }
    async viewSnapshot(id) {
        const f=this.s.form;
        f.saved=await this.act("snapshots",{snapshot_id:id});
    }
    get attentionGoals() {
        return this.rows("goal").filter(g=>g.health!=="done" && (g.confidence==="low"||g.health==="slipping"||g.health==="quiet"||!g.owner_id));
    }
    workload(id) {
        const tasks=this.rows("task").filter(t=>t.state==="open"&&this.teamHas(t,id));
        return _t("%s open · %s late · %s blocked",tasks.length,tasks.filter(t=>this.late(t)).length,tasks.filter(t=>t.progress_state==="blocked").length);
    }
    get canSuggest() {
        return !this.s.offline && this.s.room.ai_on && !this.s.room.plan_resting;
    }
    get canDraftVision() {
        return this.canSuggest && (this.documents.some(d => ["read", "part"].includes(d.state)) ||
            this.rows("decision").filter(d => d.state === "agreed").length >= 3);
    }
    goalLabel(goal) {
        if (goal.target) {
            const sign = goal.money ? this.s.room.currency_sign : "";
            return [_t("%s of %s", sign + numbers.format(goal.current || 0), sign + numbers.format(goal.target)),goal.measure].filter(Boolean).join(" ");
        }
        return goal.total_tasks ? _t("%s of %s tasks done", goal.done_tasks, goal.total_tasks) : "";
    }
    healthLabel(goal) {
        return {on_track:_t("On track"), slipping:_t("Slipping"), done:_t("Done"),
            quiet:_t("Quiet %s days", goal.quiet_days)}[goal.health];
    }
    coachLabel(goal) {
        return {no_number:_t("No number yet"), no_owner:_t("Nobody owns this yet"), no_day:_t("No day yet")}[goal.coach] || "";
    }
    get nextTasks() {
        const goals = new Set(this.rows("goal").map(g => g.id));
        return this.rows("task").filter(t => goals.has(t.goal_id) && t.state === "open")
            .sort((a,b) => (a.day || "9999").localeCompare(b.day || "9999") || a.id-b.id).slice(0,8);
    }
    planClass(matches) {
        if (!this.s.highlight || !this.desktop) return "";
        return matches ? "hud-linked" : "hud-unlinked";
    }
    tapGoal(goal) {
        if (!this.desktop) return this.editItem("goal",goal);
        this.s.highlight = this.s.highlight === goal.id ? null : goal.id;
    }
    showItem(kind,id) {
        if (kind !== "goal") return super.showItem(kind,id);
        const goal = this.rows("goal").find(g => g.id === id);
        if (goal) this.editItem(kind,goal);
    }
    editItem(kind,row=null,source=null) {
        if (kind !== "goal") return super.editItem(kind,row,source);
        this.clearDrafts();
        this.open("goalSheet");
        this.s.itemKind = kind;
        this.s.itemId = row?.id || null;
        this.s.form = {
            name:row?.name || "", owner_id:row?.owner_id || false, helper_ids:[...(row?.helper_ids || [])], measure:row?.measure || "",
            target:row?.target || "", current:row?.current || 0, money:Boolean(row?.money),
            strategy_key:this.briefRows("strategy").some(b => b.key===row?.strategy_key) ? row.strategy_key : "",
            target_day:row?.target_day || "", source_message_id:source?.id || false,
        };
    }
    teamIds(row) {
        return [row.owner_id, ...(row.helper_ids || [])].filter(Boolean);
    }
    teamHas(row, id) {
        return this.teamIds(row).includes(id);
    }
    teamNames(row) {
        const ids = this.teamIds(row);
        return ids.map((id,i) => i || ids.length === 1 ? this.who(id) : _t("%s (lead)",this.who(id))).join(", ");
    }
    pickTeam(kind, row, id, promote=false) {
        const ids = this.teamIds(row);
        const selected = ids.includes(id);
        if (!selected && ids.length >= 9) return;
        const others = ids.filter(person => person !== id);
        const next = promote ? [id,...others] : selected ? others : [...ids,id];
        const [lead = false, ...helpers] = next;
        if (kind === "file") return this.tickFinding(row,null,lead,helpers);
        row.owner_id = lead;
        row.helper_ids = helpers;
    }
    changeGoalCard(card) {
        this.editItem("goal",{name:card.text, owner_id:card.owner_id, helper_ids:card.helper_ids, target_day:card.day, measure:card.measure, target:card.target});
        this.s.form.card = card;
    }
    async saveGoal() {
        if (this.s.busy || this.s.offline) return;
        const f=this.s.form;
        const values = {owner_id:f.owner_id, helper_ids:f.helper_ids, measure:f.measure, target:f.target === "" ? false : Number(f.target),
            current:Number(f.current), money:f.money, strategy_key:f.strategy_key};
        if (f.card) return this.answerCard(f.card,"keep",{...values,text:f.name,day:f.target_day});
        await this.goalWrite("goal_save",{...values,name:f.name,target_day:f.target_day,goal_id:this.s.itemId,source_message_id:f.source_message_id});
    }
    updateGoalNumber() {
        return this.goalWrite("goal_number",{goal_id:this.s.itemId,current:Number(this.s.form.current)});
    }
    async goalWrite(op,args) {
        if (this.s.busy || this.s.offline) return;
        this.s.busy=true;
        try {
            const form=this.s.form;
            const row=await this.act(op,args);
            if (!row) return;
            this.updateRecord("goal",row);
            if (this.s.sheet==="goalSheet" && form===this.s.form) this.close();
            await this.sync();
        } finally { this.s.busy=false; }
    }
    async suggest(which) {
        if (!this.canSuggest || this.s.thinking) return;
        this.clearDrafts();
        const request=this.draftRequest;
        const form=this.s.form;
        this.s.thinking=which;
        const vision=which==="vision";
        const result = await this.act(vision ? "vision_suggest":"goal_suggest",vision ? {} : {goal_id:this.s.itemId});
        if (request!==this.draftRequest || this.s.offline || (!vision && (this.s.sheet!=="goalSheet" || this.s.form!==form))) return;
        this.s.thinking="";
        if (vision && result?.length) this.s.wordings=result;
        else if (!vision && result?.target) this.s.suggested=result;
        else this.s.draftNotice= result === undefined ? _t("Could not get a suggestion. Try again.") : vision
            ? _t("Nothing sharper to offer yet. Share your deck or plan in Chat.") : _t("No number to suggest yet.");
        await this.sync();
    }
    async useWording() {
        const wording=this.s.wordings[this.s.wordingIndex];
        if (!wording || this.s.busy || this.s.offline) return;
        this.s.busy=true;
        try {
            if (await this.act("brief_save",{kind:"vision",rows:[{text:wording.text}]})) {
                this.clearDrafts();
                await this.sync();
            }
        } finally { this.s.busy=false; }
    }
    sourceLabel(key) {
        if (key.startsWith("doc")) return this.documents.find(d=>d.id===Number(key.slice(3)))?.name || _t("File");
        return this.rows("decision").find(d=>d.id===Number(key.slice(1)))?.text || _t("Decision");
    }
    async openPlanSource(key) {
        if (!key.startsWith("doc")) return this.showItem("decision", Number(key.slice(1)));
        const id=Number(key.slice(3));
        this.open("docPassage");
        Object.assign(this.s,{docId:id,docReturn:"plan",docPassage:null});
        const result=await this.act("plan_source",{doc_id:id});
        if (this.s.sheet==="docPassage" && this.s.docId===id && !this.s.offline) this.s.docPassage=result;
    }
    get dueCheck() {
        const votes=this.s.pulse;
        if (Object.values(votes).filter(v=>v.mine).length>=3) return null;
        return this.rows("goal").filter(g=>g.health!=="done" && !votes[g.id]?.mine)
            .sort((a,b)=>(a.target_day || "9999").localeCompare(b.target_day || "9999") || a.id-b.id)[0];
    }
    get checkedGoal() {
        const goals=this.rows("goal").filter(g=>this.s.pulse[g.id]?.mine)
            .sort((a,b)=>(a.target_day || "9999").localeCompare(b.target_day || "9999") || a.id-b.id);
        return goals.find(g=>g.id===this.s.lastCheck) || goals[0];
    }
    checkQuestion(goal) {
        const aim=/^[A-Z]{2}/.test(goal.name) ? goal.name : goal.name.charAt(0).toLowerCase()+goal.name.slice(1);
        return goal.target_day ? _t("Will we %s by %s?",aim,this.dayLabel(goal.target_day,{day:"numeric",month:"short"})) : _t("Will we %s?",aim);
    }
    spread(goal) {
        const vote=this.s.pulse[goal.id];
        if (!vote || this.s.offline) return "";
        if (vote.room==="counts") {
            const c=vote.counts;
            const parts=[c.yes && _t("%s yes",c.yes),c.unsure && _t("%s not sure",c.unsure),c.no && _t("%s no",c.no)];
            return _t("At the first full check · %s",parts.filter(Boolean).join(" · "));
        }
        return _t("%s of %s answered",vote.answered,vote.total);
    }
    async answerCheck(goal,answer) {
        if (this.s.busy || this.s.offline) return;
        this.s.busy=true;
        try {
            if (await this.act("pulse_answer",{goal_id:goal.id,answer})) {
                this.s.lastCheck=goal.id;
                await this.sync();
            }
        } finally { this.s.busy=false; }
    }
}
