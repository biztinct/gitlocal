import { _t } from "@web/core/l10n/translation";
import { DirectionView } from "@pb_huddle/app/direction";

export class ConversationView extends DirectionView {
    initMemory() {
        super.initMemory();
        Object.assign(this.s, {tags:[], tagQuery:null, alerts:[], alertFilter:"all", pinned:[], stars:[]});
        this.reactionChoices = [
            ["agree", "👍", _t("Agree")], ["love", "❤️", _t("Love")],
            ["laugh", "😂", _t("Laugh")], ["thanks", "🙏", _t("Thanks")],
            ["celebrate", "🎉", _t("Celebrate")], ["wow", "😮", _t("Wow")],
            ["clap", "👏", _t("Applause")], ["smile", "😊", _t("Smile")],
            ["thinking", "🤔", _t("Thinking")], ["concern", "😟", _t("Concern")],
            ["sad", "😢", _t("Sad")], ["seen", "✅", _t("Got it")],
        ];
        this.alertFilters = [["all",_t("All")],["mention",_t("Mentions")],["reply",_t("Replies")],["task",_t("Tasks")],["decision",_t("Decisions")]];
        this.searchModes = [["all",_t("All")],["star",_t("Starred")],["pin",_t("Pinned")],["files",_t("Files")],["voice",_t("Voice notes")]];
    }
    async showReceipts() {
        this.open("receipts");
        const f=this.s.form;
        f.seen=await this.act("receipts",{message_id:this.s.selected.id});
    }
    async quiet(clear=false) {
        const result=await this.act("quiet",clear?{}:{start:this.s.form.start,end:this.s.form.end});
        if (result) { this.s.me=result; this.open("room"); }
    }
    pollClosed(m) {
        return Date.parse(m.poll.until.replace(" ","T")+"Z") <= Date.now();
    }
    async choosePoll(m,choice) {
        const result=await this.act("choose",{message_id:m.id,choice});
        if (result) { Object.assign(m,result);await this.sync(); }
    }
    async postPoll() {
        const f=this.s.form;
        if (f.saving) return;
        f.saving=true;
        const result=await this.act("poll",{question:f.question,options:f.options.split("\n").map(x=>x.trim()).filter(Boolean),hours:Number(f.hours)});
        f.saving=false;
        if (result) { this.close();this.s.atEnd=true;await this.sync(); }
    }
    localSchedule(value) {
        return new Date(value.replace(" ","T")+"Z").toLocaleString("en",{dateStyle:"medium",timeStyle:"short"});
    }
    async schedule(action="list",cancel=null) {
        if (this.s.sheet!=="schedule") {
            this.open("schedule");
            this.s.form={body:"",date:"",private:this.s.locked,list:[]};
        }
        const f=this.s.form;
        if (f.saving) return;
        const params={cancel};
        if (action==="save") {
            if (!f.date||!f.body.trim()) return;
            Object.assign(params,{body:f.body,private:f.private,send_at:new Date(f.date).toISOString().slice(0,19).replace("T"," ")});
        }
        f.saving=true;
        const rows=await this.act("scheduled",params);
        f.saving=false;
        if (rows) { f.list=rows; if (action==="save") { f.body="";f.date=""; } }
    }
    get progressLabels() { return {working:_t("Working on it"),waiting:_t("Waiting"),blocked:_t("Blocked")}; }
    get needsHelp() {
        return this.rows("task").filter(t=>t.state==="open" && t.progress_state && t.progress_state!=="working" &&
            [t.owner_id,t.wait_for,...t.helper_ids].includes(this.s.me.id));
    }
    async followQuestion(q,action) {
        if (await this.act("follow_up",{message_id:q.id,action})) {
            if (action==="remind") this.s.reminded=q.id;
            await this.sync();
        }
    }
    progressForm(task) {
        this.open("progress");
        this.s.form={id:task.id,status:task.progress_state||"working",person:task.wait_for||"",dependency:task.depends_on||"",note:task.obstacle||""};
    }
    async saveProgress() {
        const f=this.s.form;
        if (await this.act("task_progress",{task_id:f.id,status:f.status,person:Number(f.person)||false,dependency:Number(f.dependency)||false,note:f.note.trim()})) {
            await this.sync();
            this.showItem("task",f.id);
        }
    }
    async acceptTask(id) {
        if (await this.act("accept_task",{task_id:id})) await this.sync();
    }
    get mentionChoices() {
        if (this.s.tagQuery === null) return [];
        const q = this.s.tagQuery.toLowerCase();
        return [
            {kind:"all",id:0,text:"@everyone",hint:_t("Notify the room")},
            {kind:"me",id:0,text:"@me",hint:_t("Remind me in an hour")},
            ...this.people.filter(p=>!p.me).map(p=>({kind:"member",id:p.id,text:"@"+p.name,person:p})),
            ...this.rows("brief").filter(b=>b.kind==="strategy" && b.current && (b.owner_id||b.helper_ids.length))
                .map(b=>({kind:"pillar",id:b.id,text:"@"+b.title,hint:_t("Lead and helpers")})),
        ].filter(t=>t.text.slice(1).toLowerCase().includes(q));
    }
    suggestTag(input) {
        const m = input.value.slice(0,input.selectionStart).match(/(?:^|\s)@([^@\n]{0,70})$/);
        this.s.tagQuery = m && !this.s.edit ? m[1] : null;
        this.tagEnd = input.selectionStart;
        this.s.tags = this.s.tags.filter(t=>input.value.includes(t.text));
    }
    chooseTag(t) {
        const from = this.tagEnd-this.s.tagQuery.length-1;
        const input = this.input.el;
        input.value = this.s.draft.slice(0,from)+t.text+" "+this.s.draft.slice(this.tagEnd);
        this.onDraft({target:input});
        this.s.tags.push({kind:t.kind,id:t.id,text:t.text});
        this.s.tagQuery = null;
        input.focus();
        input.setSelectionRange(from+t.text.length+1,from+t.text.length+1);
    }
    splitTags(message) {
        let text=message.body||"";
        const parts=[];
        while (text) {
            const candidates=(message.mentions||[]).filter(t=>text.includes(t.text))
                .sort((a,b)=>text.indexOf(a.text)-text.indexOf(b.text)||b.text.length-a.text.length);
            if (!candidates.length) { parts.push({text}); break; }
            const tag=candidates[0], i=text.indexOf(tag.text);
            if (i) parts.push({text:text.slice(0,i)});
            parts.push(tag);
            text=text.slice(i+tag.text.length);
        }
        return parts;
    }
    reactionsFor(message) {
        return this.reactionChoices.filter(([key]) => message.reactions?.[key]?.length);
    }
    reactionLabel(message, choice) {
        const [key, , label] = choice;
        const ids = message.reactions?.[key] || [];
        return ids.length ? _t("%s · %s", label, ids.map(id => this.who(id)).join(", ")) : label;
    }
    async mark(m,action) {
        if (this.s.marking || this.s.offline) return;
        this.s.marking = m.id;
        try {
            const result = await this.act("message_mark",{message_id:m.id,action});
            if (result === undefined) return;
            if (action === "star") {
                this.s.stars = result ? [...this.s.stars,m.id] : this.s.stars.filter(id=>id!==m.id);
            } else {
                const row = this.s.messages.find(item=>item.id===m.id);
                if (row && !row.removed) row.reactions = result.reactions || {};
                await this.sync();
            }
            if (this.s.sheet === "message" && this.s.selected?.id === m.id) this.close();
        } finally {
            this.s.marking = null;
        }
    }
    async searchMessages(mode="all",id=null) {
        if (this.s.sheet!=="findChat") {
            this.open("findChat");
            Object.assign(this.s.form,{query:"",day:"",person:""});
        }
        const form=this.s.form;
        form.mode=mode;
        form.thread=id;
        const seq=this.searchSeq=(this.searchSeq||0)+1;
        const results=await this.act("find_messages",{mode,message_id:id,query:form.query,person:parseInt(form.person)||false,day:form.day});
        if (seq===this.searchSeq) form.results=results||[];
    }
    get filteredAlerts() {
        return this.s.alerts.filter(a=>this.s.alertFilter==="all" || a.kind===this.s.alertFilter);
    }
    async inbox(alert_id=null,opened=true) {
        const rows=await this.act("inbox",{alert_id,opened});
        if (rows) this.s.alerts=rows;
    }
    async viewNotice(item) {
        const [room,kind,id]=item.route.split("/");
        await this.inbox(item.id);
        this.close();
        await this.openAlert({room:Number(room),kind,id:Number(id)});
    }
    async remind(minutes) {
        if (await this.act("remind_me",{message_id:this.s.selected.id,minutes})) {
            this.close();
            this.s.liveNotice={room:this.s.room.id,title:_t("Reminder set"),kind:"message",id:this.s.selected.id};
            clearTimeout(this.liveNoticeTimer);
            this.liveNoticeTimer=setTimeout(()=>this.s.liveNotice=null,4000);
        }
    }
}
