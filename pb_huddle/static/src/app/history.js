import { _t } from "@web/core/l10n/translation";
import { VoiceView } from "@pb_huddle/app/voice";

export class HistoryView extends VoiceView {
    initMemory() {
        super.initMemory();
        Object.assign(this.s,{questions:[], question:"", asking:false, minutes:null, notice:"", meetingNow:Date.now()});
        this.sectionNames = {decided:_t("Decided"),done:_t("Done"),new:_t("New tasks"),
            dates:_t("Dates set"),open:_t("Still open"),ideas:_t("Ideas parked")};
    }
    get canShare() { return Boolean(navigator.share); }
    get latestAskDecision() {
        return this.rows("decision").filter(d=>d.state==="agreed" && d.ask_subject).sort((a,b)=>b.id-a.id)[0];
    }
    get starters() {
        const latest=this.latestAskDecision;
        const wording=(latest?.text || "").trim();
        const topic=wording.match(/\bpricing\b/i)?.[0].toLowerCase() ||
            wording.split(/[:;]|\s+(?:will|is|are|starts?|stays?|moves?)\s+/i)[0].slice(0,60);
        const first=topic ? _t("What did we decide on %s?",topic) : _t("What did we decide on pricing?");
        return [first,_t("What is still open for me?"),_t("What is coming up in the next two weeks?"),_t("Sum up this week")];
    }
    async ask(text=this.s.question, decisionId=false) {
        const question=String(text).trim();
        if (!question || this.s.asking) return;
        if (this.s.offline) { this.s.error=_t("Needs a connection"); return; }
        const room=this.s.room.id;
        const index=this.s.questions.length;
        this.s.questions.push({question,answer:"",chips:[],thinking:true});
        this.s.question="";
        this.s.asking=true;
        try {
            const result=await this.act("ask",{question,decision_id:decisionId});
            if (this.s.room?.id!==room || !this.s.questions[index]) return;
            Object.assign(this.s.questions[index],result || {answer:_t("Couldn’t finish. Try again."),retry:true},{thinking:false});
        } finally {
            if (this.s.room?.id===room) this.s.asking=false;
        }
    }
    async openChip(chip) {
        if (chip.kind==="doc") return this.fileSource(chip);
        if (chip.kind==="message") return this.sourceMessage(chip);
        if (chip.kind==="minutes") return this.openMinutes(chip.id);
        if (chip.kind==="brief") return this.go("vision");
        this.showItem(chip.kind,chip.id);
    }
    async refreshMinutes() {
        const rows=await this.act("minutes_list");
        if (rows) this.s.records.minutes=rows;
    }
    get minuteList() {
        return [...this.rows("minutes")].sort((a,b)=>b.day_from.localeCompare(a.day_from)||b.id-a.id);
    }
    async openMinutes(id) {
        if (this.s.offline) { this.s.error=_t("Needs a connection"); return; }
        this.open("minutesDetail");
        this.s.minutes=null;
        this.s.notice="";
        this.minutesRequest=id;
        const result=await this.act("minutes_get",{minutes_id:id});
        if (this.s.sheet==="minutesDetail" && this.minutesRequest===id) this.s.minutes=result || null;
    }
    openMinuteItem(entry) {
        if (this.rows(entry.kind).some(row => row.id===entry.id)) this.showItem(entry.kind,entry.id);
        else this.s.notice=_t("This item was removed after these minutes were written.");
    }
    newMinutes() {
        this.open("minutesWrite");
        this.s.form={day_from:this.todayKey,day_to:this.todayKey};
    }
    async writeMinutes() {
        if (this.s.busy) return;
        this.s.busy=true;
        try {
            const result=await this.act("minutes_write",this.s.form);
            if (result) {
                this.updateRecord("minutes",result);
                await this.openMinutes(result.id);
            }
        } finally { this.s.busy=false; }
    }
    get minutesText() {
        const m=this.s.minutes;
        if (!m) return "";
        const lines=[m.title,m.participants.map(id=>this.who(id)).join(", "),m.summary || ""].filter(Boolean);
        for (const [key,label] of Object.entries(this.sectionNames)) {
            const rows=m.sections[key] || [];
            if (rows.length) lines.push("",label,...rows.map(r=>r.text));
        }
        return lines.join("\n");
    }
    async exportMinutes(share=false) {
        try {
            if (share && navigator.share) {
                await navigator.share({title:this.s.minutes.title,text:this.minutesText});
            } else {
                await navigator.clipboard.writeText(this.minutesText);
                this.s.notice=_t("Copied");
            }
        } catch (err) {
            if (err.name!=="AbortError") this.s.notice=_t("Couldn’t share these minutes. Select the text to copy it.");
        }
    }
    get meeting() { return this.rows("meeting").find(m=>!m.ended_at); }
    get meetingClock() {
        if (!this.meeting) return "";
        const started=new Date(this.meeting.started_at.replace(" ","T")+"Z").getTime();
        return this.voiceTime((this.s.meetingNow-started)/1000);
    }
    async agenda(action="list",key="") {
        if (this.s.sheet!=="agenda") {
            this.open("agenda");
            this.s.form={topic:"",topics:[]};
        }
        const f=this.s.form;
        if (f.saving) return;
        f.saving=true;
        const rows=await this.act("agenda",{action,key,text:f.topic.trim()});
        f.saving=false;
        if (rows) {
            f.topics=rows;
            if (action==="add") f.topic="";
        }
    }
    get suggestedAgenda() {
        return [
            ...this.rows("task").filter(t=>t.state==="open" && (t.progress_state==="blocked" || t.progress_state==="waiting" || this.late(t))).map(t=>({kind:"task",id:t.id,text:t.name})),
            ...this.rows("goal").filter(g=>["quiet","slipping"].includes(g.health)).map(g=>({kind:"goal",id:g.id,text:g.name})),
            ...(this.s.followUps||[]).map(m=>({kind:"message",id:m.id,text:m.text})),
            ...this.rows("vote").filter(v=>v.state==="open").map(v=>({kind:"message",id:v.message_id,text:v.question})),
        ];
    }
    get meetingCommitments() {
        const ids=(this.s.minutes?.sections?.new||[]).map(entry=>entry.id);
        return this.rows("task").filter(t=>ids.includes(t.id) && t.state==="open");
    }
    async meetingAction(end=false) {
        if (this.s.busy) return;
        this.s.busy=true;
        try {
            const result=await this.act(end?"meeting_end":"meeting_start",end?{meeting_id:this.meeting?.id}:{});
            if (!result) return;
            if (end) this.updateRecord("minutes",result);
            else this.updateRecord("meeting",result);
            this.go("chat");
            await this.sync();
        } finally { this.s.busy=false; }
    }
}
