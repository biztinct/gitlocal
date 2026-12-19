import { Component } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";

export const memoryKinds = ["task", "event", "decision", "goal", "idea", "brief", "capture", "vote", "meeting", "minutes", "doc"];
const dateKey = (date) => date.toISOString().slice(0, 10);
function isoDay(year, month, day) {
    return dateKey(new Date(Date.UTC(year, month, day)));
}
const byDay = (a, b) => (a.day || "9999").localeCompare(b.day || "9999") || a.id - b.id;

export class MemoryView extends Component {
    initMemory() {
        Object.assign(this.s, {
            records: {},
            briefKinds: [],
            itemKind: "",
            itemId: null,
            history: [],
            catchUp: null,
            taskFilter: "open",
            goalFilter: null,
            ownerFilter: null,
            calendarMonth: "",
            calendarDay: "",
            taskDays: true,
            replacedOpen: false,
            ideaToTask: null,
        });
        this.taskFilters = [
            ["open", _t("Open")],
            ["mine", _t("Mine")],
            ["late", _t("Late")],
            ["done", _t("Done")],
        ];
        this.kindNames = {
            task: _t("Task"),
            event: _t("Date"),
            decision: _t("Decision"),
            goal: _t("Goal"),
            idea: _t("Idea"),
            vision: _t("Vision"),
            strategy: _t("Strategy"),
        };
        this.makeItems = [
            ["task", _t("Make a task")],
            ["event", _t("Make a date")],
            ["decision", _t("Make a decision")],
            ["idea", _t("Park as an idea")],
        ];
    }
    rows(kind) {
        return this.s.records[kind] || [];
    }
    get todayKey() {
        return new Intl.DateTimeFormat("en-CA", {
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
            timeZone: this.s.room.tz,
        }).format(new Date());
    }
    dayLabel(day, options = { weekday: "short", day: "numeric", month: "short" }) {
        return day
            ? new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" }).format(
                  new Date(day + "T12:00:00Z"),
              )
            : "";
    }
    get greeting() {
        const hour = Number(
            new Intl.DateTimeFormat("en-GB", {
                timeZone: this.s.room.tz,
                hour: "2-digit",
                hourCycle: "h23",
            }).format(new Date()),
        );
        return hour < 12 ? _t("Good morning") : hour < 18 ? _t("Good afternoon") : _t("Good evening");
    }
    get mine() {
        return this.rows("task")
            .filter((t) => this.teamHas(t,this.s.me.id) && t.state === "open")
            .sort(byDay);
    }
    get upcoming() {
        return this.rows("event")
            .filter((e) => e.day >= this.todayKey)
            .sort(byDay);
    }
    get calendarOpenTasks() {
        return this.s.taskDays ? this.rows("task").filter((task) => task.state === "open" && task.day).sort(byDay) : [];
    }
    get calendarUpcoming() {
        const today = this.todayKey;
        return [
            ...this.upcoming.map((row) => ({ kind: "event", row })),
            ...this.calendarOpenTasks.filter((row) => row.day >= today).map((row) => ({ kind: "task", row })),
        ].sort((a, b) => byDay(a.row, b.row));
    }
    late(task) {
        return task.state === "open" && task.day && task.day < this.todayKey;
    }
    totals(tasks) {
        const done = tasks.filter((t) => t.state === "done").length;
        return {
            done,
            all: tasks.length,
            percent: tasks.length ? Math.round((100 * done) / tasks.length) : 0,
            late: tasks.some((t) => this.late(t)),
        };
    }
    get ring() {
        return this.totals(this.rows("task").filter(t => this.teamHas(t,this.s.me.id)));
    }
    get teamSummary() {
        const late = this.rows("task").filter((t) => this.late(t)).length;
        const bits = late
            ? [late === 1 ? _t("1 task late in the team") : _t("%s tasks late in the team", late)]
            : [];
        const day = this.upcoming[0]?.day;
        if (day) {
            const tomorrow = new Date(this.todayKey + "T12:00:00Z");
            tomorrow.setUTCDate(tomorrow.getUTCDate() + 1);
            bits.push(
                day === dateKey(tomorrow) ? _t("next date tomorrow") : _t("next date %s", this.dayLabel(day)),
            );
        }
        return bits.join(" · ");
    }
    get decisionsThisMonth() {
        return this.rows("decision").filter((d) => d.kept_at?.slice(0, 7) === this.todayKey.slice(0, 7))
            .length;
    }
    get item() {
        return this.rows(this.s.itemKind).find((r) => r.id === this.s.itemId);
    }
    get visibleTasks() {
        return this.rows("task")
            .filter(
                (t) =>
                    t.state === (this.s.taskFilter === "done" ? "done" : "open") &&
                    (this.s.taskFilter !== "mine" || this.teamHas(t,this.s.me.id)) &&
                    (this.s.taskFilter !== "late" || this.late(t)) &&
                    (!this.s.goalFilter || t.goal_id === this.s.goalFilter) &&
                    (!this.s.ownerFilter || this.teamHas(t,this.s.ownerFilter)),
            )
            .sort(byDay);
    }
    showTasks(filter = "open", goal = null, owner = null) {
        this.go("tasks");
        Object.assign(this.s, { taskFilter: filter, goalFilter: goal, ownerFilter: owner });
    }
    goGoals() {
        this.go(this.desktop ? "plan" : "brief");
        requestAnimationFrame(() => {
            const section = this.root.el?.querySelector(".hud-goals");
            section?.scrollIntoView({ block: "center" });
            section?.querySelector("button")?.focus({ preventScroll: true });
        });
    }
    showItem(kind, id) {
        this.open("record");
        this.s.itemKind = kind;
        this.s.itemId = id;
    }
    async sourceMessage(message) {
        this.go("chat");
        await this.jump(message.id);
    }
    editItem(kind, row = null, source = null) {
        this.open("recordEdit");
        this.s.itemKind = kind;
        this.s.itemId = row?.id || null;
        this.s.ideaToTask = null;
        this.s.form = {
            name: row?.name || source?.body?.slice(0, 120) || "",
            text: row?.text || source?.body?.slice(0, 400) || "",
            helper_ids: [...(row?.helper_ids || [])],
            owner_id:
                row?.owner_id ||
                (this.people.some((p) => p.id === source?.author) ? source.author : this.s.me.id),
            day: row?.day || (kind === "event" ? this.s.calendarDay || this.todayKey : ""),
            target_day: row?.target_day || "",
            milestone: !!row?.milestone,
            goal_id: row?.goal_id || "",
            time: row?.time || "",
            note: row?.note || "",
            attendee_ids: row?.attendee_ids || this.people.map((p) => p.id),
            source_message_id: source?.id || false,
        };
    }
    toggleAttendee(id) {
        const ids = this.s.form.attendee_ids;
        this.s.form.attendee_ids = ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id];
    }
    convertIdea() {
        const idea = this.item;
        this.editItem("task");
        this.s.ideaToTask = idea.id;
        this.s.form.name = idea.text.slice(0, 120);
        this.s.form.owner_id = this.people.some((p) => p.id === idea.said_by) ? idea.said_by : this.s.me.id;
    }
    taskWhen(task) {
        const day = task.day ? this.dayLabel(task.day) : "";
        const clock = task.time && new Intl.DateTimeFormat(undefined,{hour:"numeric",minute:"2-digit",hour12:true}).format(new Date("2000-01-01T"+task.time));
        return [day,clock].filter(Boolean).join(" · ");
    }
    async mergeTasks(ids) {
        if (!await this.act("task_merge",{keep_id:ids[0],other_ids:ids.slice(1)})) return;
        await this.sync();
        if (!this.s.taskGroups.length) this.close();
    }
    async saveItem() {
        if (this.s.busy) return;
        const f = this.s.form,
            kind = this.s.itemKind,
            id = this.s.itemId;
        let method = kind + "_save",
            args;
        if (kind === "task") {
            args = {
                name: f.name,
                owner_id: Number(f.owner_id), helper_ids:f.helper_ids,
                day: f.day,
                goal_id: Number(f.goal_id) || false,
                time: f.time,
                anyway: f.anywayName === f.name,
            };
            if (this.s.ideaToTask) {
                method = "idea_to_task";
                args.idea_id = this.s.ideaToTask;
            } else Object.assign(args, {milestone:f.milestone, task_id: id, source_message_id: f.source_message_id });
        } else if (kind === "event") {
            args = {
                name: f.name,
                day: f.day,
                time: f.time,
                note: f.note,
                attendee_ids: f.attendee_ids,
                event_id: id,
                source_message_id: f.source_message_id,
            };
        } else if (kind === "decision") {
            method = id ? "decision_replace" : "decision_add";
            args = id ? { decision_id: id, new_text: f.text } : { text: f.text, source_message_id: f.source_message_id };
        } else if (kind === "goal") args = { name: f.name, target_day: f.target_day, goal_id: id };
        else args = { text: f.text, idea_id: id, source_message_id: f.source_message_id };
        this.s.busy = true;
        try {
            const row = await this.act(method, args);
            if (row?.matched_existing && kind === "task") {
                f.matchName=row.name;
                f.checkedName=f.name;
                return;
            }
            if (row) {
                this.updateRecord(kind, row);
                await this.sync();
                this.showItem(kind, row.id);
            }
        } finally {
            this.s.busy = false;
        }
    }
    updateRecord(kind, row) {
        this.s.records[kind] = [...this.rows(kind).filter((r) => r.id !== row.id), row];
    }
    async toggleTask(row) {
        const updated = await this.act("task_done", { task_id: row.id, done: row.state !== "done" });
        if (updated) {
            this.updateRecord("task", updated);
            await this.sync();
        }
    }
    async agree(row) {
        const updated = await this.act("decision_agree", { decision_id: row.id });
        if (updated) {
            this.updateRecord("decision", updated);
            await this.sync();
        }
    }
    decisionChange(row) {
        const day = this.dateTime(row.kept_at, {
            day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
            timeZone: this.s.room.tz,
        });
        return _t("Changed by %s · %s", row.change_author_name, day);
    }
    agreement(row) {
        const agreed = this.people.filter((p) => row.agree_ids.includes(p.id)).length;
        return agreed === 4 && this.people.length === 4
            ? _t("all four agreed")
            : _t("%s of %s agreed", agreed, this.people.length);
    }
    async removeItem() {
        const kind = this.s.itemKind,
            id = this.s.itemId;
        const method = kind === "idea" ? "idea_drop" : kind + "_remove";
        if (await this.act(method, { [kind + "_id"]: id })) {
            this.s.records[kind] = this.rows(kind).filter((r) => r.id !== id);
            this.close();
            await this.sync();
        }
    }
    briefRows(kind) {
        return this.rows("brief")
            .filter((r) => r.current && r.kind === kind)
            .sort((a, b) => a.sequence - b.sequence);
    }
    historyLabel(row) {
        if (!row || row.version === 1) return _t("Wording history");
        const last = this.dayLabel(row.written_at.slice(0, 10), { day: "numeric", month: "short" });
        if (row.version === 2) return _t("Reworded once · last on %s", last);
        if (row.version === 3) return _t("Reworded twice · last on %s", last);
        return _t("Reworded %s times · last on %s", row.version - 1, last);
    }
    editBrief(kind) {
        this.open("briefEdit");
        this.s.itemKind = kind;
        const rows = this.briefRows(kind);
        this.s.form.rows = rows.length
            ? rows.map((r) => ({ key:r.key, title:r.title || "", text:r.text, owner_id:r.owner_id, helper_ids:[...(r.helper_ids || [])] }))
            : [{ title: "", text: "" }];
    }
    async saveBrief() {
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            const kind = this.s.itemKind;
            const saved = await this.act("brief_save", { kind, rows: this.s.form.rows });
            if (saved) {
                this.s.records.brief = [...this.rows("brief").filter((r) => r.kind !== kind), ...saved];
                this.close();
                await this.sync();
            }
        } finally {
            this.s.busy = false;
        }
    }
    async briefHistory(kind) {
        const rows = await this.act("brief_history", { kind });
        if (rows) {
            this.open("briefHistory");
            this.s.itemKind = kind;
            this.s.history = rows;
        }
    }
    get monthStart() {
        return new Date((this.s.calendarMonth || this.todayKey.slice(0, 7)) + "-01T12:00:00Z");
    }
    get monthTitle() {
        return this.dayLabel(dateKey(this.monthStart), { month: "long", year: "numeric" });
    }
    monthTouchEnd(event) {
        const distance = event.changedTouches[0].clientX - this.monthX;
        if (Math.abs(distance) > 70) this.moveMonth(distance > 0 ? -1 : 1);
    }
    moveMonth(delta) {
        const d = this.monthStart;
        d.setUTCMonth(d.getUTCMonth() + delta);
        this.s.calendarMonth = dateKey(d).slice(0, 7);
        this.s.calendarDay = "";
    }
    get daysOfMonth() {
        const start = this.monthStart,
            y = start.getUTCFullYear(),
            m = start.getUTCMonth();
        const offset = (start.getUTCDay() + 6) % 7,
            last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
        return Array.from({ length: Math.ceil((offset + last) / 7) * 7 }, (_, i) => {
            const n = i - offset + 1,
                day = isoDay(y, m, n);
            return {
                day,
                n,
                inMonth: n > 0 && n <= last,
                events: this.rows("event").some((e) => e.day === day),
                tasks: this.s.taskDays && this.rows("task").some((t) => t.state === "open" && t.day === day),
            };
        });
    }
    get catchTitle() {
        const since = this.s.catchUp?.since;
        if (!since) return "";
        const d = new Date(since.replace(" ", "T") + "Z");
        const fmt = (options) =>
            new Intl.DateTimeFormat("en-GB", { ...options, timeZone: this.s.room.tz }).format(d);
        const age = Math.floor(
            (Date.parse(this.todayKey + "T12:00:00Z") -
                Date.parse(fmt({ year: "numeric", month: "short", day: "numeric" }) + " 12:00 GMT")) /
                86400000,
        );
        return age === 0
            ? _t("Since this morning")
            : age === 1
              ? _t("Since yesterday")
              : _t("Since %s", fmt(age <= 6 ? { weekday: "long" } : { day: "numeric", month: "short" }));
    }
    get catchParts() {
        const c = this.s.catchUp || {};
        const labels = {
            decision: (n) => (n === 1 ? _t("1 decision") : _t("%s decisions", n)),
            task: (n) => (n === 1 ? _t("1 task for you") : _t("%s tasks for you", n)),
            event: (n) => (n === 1 ? _t("1 date") : _t("%s dates", n)),
            vote: (n) => n===1?_t("1 vote"):_t("%s votes",n),
            late: (n) => (n === 1 ? _t("1 late task") : _t("%s late tasks", n)),
        };
        return Object.keys(labels)
            .filter((k) => c[k]?.length)
            .map((k) => labels[k](c[k].length))
            .join(" · ");
    }
    async dismissCatchUp() {
        const result = await this.act("catch_up", { dismiss: true });
        if (result !== undefined) {
            this.s.catchUp = null;
            this.close();
            this.persist();
        }
    }
}
