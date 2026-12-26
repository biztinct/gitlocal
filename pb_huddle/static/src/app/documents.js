import { _t } from "@web/core/l10n/translation";
import { ProfileView } from "@pb_huddle/app/profile";

export class DocumentsView extends ProfileView {
    initMemory() {
        super.initMemory();
        Object.assign(this.s,{fileQuery:"",fileKind:"all",fileMatches:null,libraryQuery:"",fileTab:"original"});
        this.fileTypes=[["all",_t("All")],["pinned",_t("Pinned")],["pdf",_t("PDF")],["photo",_t("Images")],
                        ["word",_t("Documents")],["sheet",_t("Sheets")],["slides",_t("Slides")]];
        this.fileTabs=[["original",_t("Original")],["summary",_t("Summary")],["actions",_t("Actions")],["ask",_t("Ask")]];
    }
    get libraryFiles() {
        const query=this.s.fileQuery.trim().toLowerCase();
        return this.documents.filter(d=>(this.s.fileKind==="all" || (this.s.fileKind==="pinned" ? d.pinned : d.kind===this.s.fileKind)) &&
            (!query || (this.s.libraryQuery===query && this.s.fileMatches?.includes(d.id)) ||
                [d.name,d.collection,this.person(d.sender_id)?.name,d.uploaded].join(" ").toLowerCase().includes(query)))
            .sort((a,b)=>Number(b.pinned)-Number(a.pinned));
    }
    async fileSearch() {
        const query=this.s.fileQuery.trim().toLowerCase();
        const matches=query ? await this.act("file_search",{query}) : null;
        if (query===this.s.fileQuery.trim().toLowerCase()) Object.assign(this.s,{libraryQuery:query,fileMatches:matches});
    }
    fileTab(tab,doc) {
        if (tab==="original") return this.openOriginal(doc);
        if (tab==="actions") return this.openDocument(doc);
        this.open("docInfo");
        this.s.docId=doc.id;
        this.s.fileTab=tab;
        this.s.form={ask:"",busy:false};
        if (tab==="summary") this.refreshDocument();
    }
    async askFile(doc,compare=false) {
        const form=this.s.form;
        const question=compare?_t("Compare these two versions. What changed? Cite both versions."):form.ask.trim();
        if (!question || form.busy) return;
        form.busy=true;
        form.answer=await this.act("ask",{question,doc_id:doc.id,compare});
        form.busy=false;
    }
    async fileSource(chip) {
        const source=await this.act("file_source",{doc_id:chip.id,number:chip.number});
        if (!source || this.s.offline) return;
        this.open("docInfo");
        this.s.docId=chip.id;
        this.s.fileTab="source";
        this.s.form.source=source;
    }
    async newVersion(event,doc) {
        if (!event.target.files.length) return;
        this.go("chat");
        await this.pickFile(event,doc);
    }
    async organiseFile(doc) {
        const f=this.s.form;
        if (await this.act("file_details",{doc_id:doc.id,pinned:f.pin,collection:f.collection.trim(),
            previous_id:Number(f.previous)||false,goal_id:Number(f.goal)||false,pillar_key:f.pillar})) {
            await this.sync();
            this.close();
        }
    }
    get documents() {
        return [...this.rows("doc")].sort((a,b) => b.id-a.id);
    }
    get currentDocument() {
        return this.documents.find(doc => doc.id === this.s.docId);
    }
    get pendingDocuments() {
        return this.documents.filter(doc => this.findCount(doc) || doc.counts.clash);
    }
    findCount(doc) {
        const {date, owe, task, decision} = doc.counts;
        return date + owe + task + decision + (doc.counts.goal || 0) + (doc.counts.strategy || 0);
    }
    clashSummary(row) {
        const decision = this.rows("decision").find(d => d.id === row.decision_id);
        const statement = text => (text || "").trimEnd().replace(/\.+$/, "");
        return _t("The file says %s. You decided %s.", statement(row.text), statement(decision?.text));
    }
    fileTotal(doc) {
        const names = {
            page: [_t("page"), _t("pages")], part: [_t("part"), _t("parts")], slide: [_t("slide"), _t("slides")],
            sheet: [_t("sheet"), _t("sheets")], photo: [_t("photo"), _t("photos")],
        };
        return _t("%s of %s %s", doc.places_read, doc.places_total, names[doc.unit][doc.places_total === 1 ? 0 : 1]);
    }
    fileStamp(doc) {
        if (doc.state === "forgotten") return _t("Forgotten · what you kept stays");
        if (doc.state === "old") return _t("Not read · sent before Huddle could read files");
        if (doc.state === "private") return doc.locked_message ? _t("Not read") : _t("Not read · %s locked it", this.person(doc.sender_id)?.name || _t("The sender"));
        if (doc.state === "unreadable") return doc.kind === "pdf" ? _t("Could not read this scan · take photos of the pages instead") : _t("Could not read this file.");
        if (doc.state === "failed") return _t("Could not read this just now.");
        if (doc.resting) return _t("Huddle will read this tomorrow.");
        if (doc.state === "waiting" || doc.state === "reading") return doc.kind === "photo" ? _t("Reading this photo") : _t("Reading");
        const when = doc.read_at && this.dateTime(doc.read_at,{year:"numeric",month:"numeric",day:"numeric"}) === this.dateTime(new Date().toISOString().slice(0,19),{year:"numeric",month:"numeric",day:"numeric"}) ? _t("Read today") : _t("Read");
        const stamp = _t("%s · %s · %s kept", when, this.fileTotal(doc), doc.kept);
        return this.findCount(doc) ? _t("%s · %s to review",stamp,this.findCount(doc)) : stamp;
    }
    readingPlace(doc, progress) {
        const labels = {page:_t("Page"), slide:_t("Slide"), part:_t("Part"), sheet:_t("Sheet")};
        return _t("%s %s of %s", labels[doc.unit], progress.number, progress.total);
    }
    docTitle(doc) {
        if (this.s.lookingAgain === doc.id || this.s.docProgress[doc.id]?.lookingAgain) return _t("Looking again…");
        if (doc.state === "part") return _t("I read the first %s.", this.fileTotal(doc));
        if (doc.state === "unreadable") return _t("Could not read this file. Take photos of the pages instead.");
        if (doc.state === "private") return _t("Not read");
        if (doc.state === "read" && !(this.findCount(doc) || doc.counts.clash || doc.kept)) return _t("Nothing I could turn into goals or tasks.");
        if (doc.state === "read") return _t("I read it · %s", this.fileTotal(doc));
        return this.fileStamp(doc);
    }
    docChips(doc) {
        const {clash, date, owe, task, decision} = doc.counts;
        return [[clash, clash === 1 ? _t("1 clash") : _t("%s clashes", clash)], [date, date === 1 ? _t("1 date") : _t("%s dates", date)],
            [owe,_t("%s you owe", owe)], [task,task === 1 ? _t("1 task") : _t("%s tasks",task)],
            [doc.counts.goal,doc.counts.goal === 1 ? _t("1 goal") : _t("%s goals", doc.counts.goal)],
            [doc.counts.strategy,doc.counts.strategy === 1 ? _t("1 strategy point") : _t("%s strategy points",doc.counts.strategy)],
            [decision,decision === 1 ? _t("1 decision") : _t("%s decisions",decision)]].filter(pair=>pair[0]);
    }
    docPermission(doc) {
        return this.admin || doc.sender_id === this.s.me.id;
    }
    canReadFile(doc) {
        return !this.s.offline && this.s.room.ai_on && !doc.locked_message && this.docPermission(doc)
            && (doc.state !== "private" || doc.sender_id === this.s.me.id);
    }
    docType(name) {
        return (name.split(".").pop() || "").slice(0,5).toUpperCase();
    }
    get foundRows() {
        return this.s.docReview?.finds || [];
    }
    get tickedFinds() {
        return this.foundRows.filter(r => r.state === "new" && r.ticked && r.kind !== "clash");
    }
    findKind(row) {
        return {strategy:_t("Strategy"),goal:_t("Goal"),owe:_t("You owe"), task:_t("Task"), date:_t("Date"), decision:_t("Decision")}[row.kind];
    }
    async refreshDocument() {
        const id = this.s.docId;
        if (this.s.offline || !this.authorized || !id) return;
        const seq = (this.docRequest || 0) + 1;
        this.docRequest = seq;
        const result = await this.act("doc_found", {doc_id:id});
        if (seq === this.docRequest && !this.s.offline && this.s.docId === id && this.s.sheet?.startsWith("doc")) {
            this.s.docReview = result || null;
        }
    }
    openOriginal(doc) {
        this.open("docOriginal");
        this.s.fileTab="original";
        this.s.form={pin:doc.pinned,collection:doc.collection||"",previous:doc.previous_id||"",goal:doc.goal_id||"",pillar:doc.pillar_key||""};
        this.s.docId = doc.id;
    }
    async openDocument(doc, clash=false) {
        this.s.fileTab="actions";
        this.open("docReview");
        Object.assign(this.s,{docId:doc.id, docReview:null, docPassage:null, docMore:false, docPeople:null, docClashId:null});
        await this.refreshDocument();
        if (clash && this.s.sheet === "docReview") {
            const row = this.foundRows.find(r => r.kind === "clash" && r.state === "new");
            if (row) this.showDocClash(row);
        }
    }
    showDocClash(row) {
        this.s.docClashId = row.id;
        this.s.sheet = "docClash";
    }
    backFromPassage() {
        if (this.s.docReturn === "plan") return this.close();
        this.s.sheet = this.s.docReturn;
        this.s.error = "";
        return this.refreshDocument();
    }
    async openPassage(row) {
        this.s.docReturn = this.s.sheet;
        this.s.docPassage = null;
        this.s.sheet = "docPassage";
        const id = this.s.docId;
        if (this.s.offline) return;
        const result = await this.act("doc_passage",{find_id:row.id});
        if (!this.s.offline && this.s.sheet === "docPassage" && this.s.docId === id) this.s.docPassage = result;
    }
    async lookAgain(doc) {
        if (this.s.busy || this.s.offline) return;
        this.s.lookingAgain = doc.id;
        this.s.busy = true;
        try {
            const review = await this.act("doc_look_again",{doc_id:doc.id,focus:this.s.form.focus||""});
            if (review && !this.s.offline && this.s.docId === doc.id) this.s.docReview = review;
            if (review?.read_failed) this.s.error = _t("Couldn’t read this again. Your previous results are still here.");
            await this.sync();
        } finally {
            this.s.busy = false;
            this.s.lookingAgain = null;
        }
    }
    async tickFinding(row, day, owner, helpers) {
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            const result = await this.act("doc_tick",{find_id:row.id,ticked:day || owner !== undefined ? true : !row.ticked,...(owner !== undefined ? {owner_id:owner,helper_ids:helpers} : {}),...(day ? {day} : {})});
            if (result && this.s.sheet === "docReview") this.s.docReview = result;
        } finally { this.s.busy=false; }
    }
    async docAction(op, args, notice) {
        if (this.s.busy || this.s.offline) return;
        this.s.busy = true;
        try {
            const result = await this.act(op,args);
            if (result) {
                if (this.s.sheet?.startsWith("doc") || this.s.form?.docClash) this.close();
                await this.sync();
                if (notice) {
                    this.s.docNotice=notice(result);
                    clearTimeout(this.docNoticeTimer);
                    this.docNoticeTimer=setTimeout(()=>{if (!this.dead) this.s.docNotice="";},4200);
                }
            }
            return result;
        } finally { this.s.busy=false; }
    }
    keepFindings() {
        return this.docAction("doc_keep",{doc_id:this.s.docId},r => r.already ? _t("Already kept.") : _t("Kept %s. Calendar and tasks are updated.",r.kept));
    }
    toggleFile(doc, fromSwitch=false) {
        if (["private","old","forgotten"].includes(doc.state) || (doc.state === "failed" && !fromSwitch)) {
            return this.docAction("doc_read",{doc_id:doc.id});
        }
        return this.docAction("doc_forget",{doc_id:doc.id},()=>_t("Forgotten. Huddle holds nothing from this file now."));
    }
    standByDecision(row) {
        return this.docAction("doc_clash",{find_id:row.id,action:"stand"},()=>_t("Your decision stands. Huddle will not raise this again."));
    }
    editClashVote(row) {
        this.proposeVote(this.rows("decision").find(d=>d.id===row.decision_id));
        this.s.form = {docClash:row.id,question:row.question,new_text:row.new_text};
    }
    async startVote() {
        if (!this.s.form.docClash) return super.startVote();
        const {docClash,question,new_text} = this.s.form;
        const result = await this.docAction("doc_clash",{find_id:docClash,action:"vote",question,new_text},
            ()=>_t("Vote opened. It closes in 48 hours."));
        if (result) this.go("chat");
    }
}
