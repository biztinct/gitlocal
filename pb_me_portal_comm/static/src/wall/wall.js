/** @odoo-module **/
import {
  Component,
  onWillStart,
  onMounted,
  onWillDestroy,
  useState,
  useEffect,
  useRef,
} from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { ic } from "@pb_import_kit/js/import_icons";

export const kinds = {
  update: _t("Update"),
  appreciation: _t("Appreciation"),
  announcement: _t("Announcement"),
  event: _t("Event"),
  reminder: _t("Reminder"),
  birthday: _t("Birthday"),
  anniversary: _t("Work anniversary"),
};
export const reactions = [
  ["like", "👍", _t("Like")],
  ["love", "❤️", _t("Love")],
  ["applaud", "👏", _t("Applaud")],
  ["celebrate", "🎉", _t("Celebrate")],
  ["thank", "🙌", _t("Thank")],
];
export function wallCall(path, params = {}) {
  return rpc("/my/wall/" + path, params);
}
export function errorText(error) {
  return (
    error?.data?.message || _t("This could not be loaded. Please try again.")
  );
}
// Monday first. Initials alone cannot distinguish Tuesday and Thursday.
export function weekLabels(locale = document.documentElement.lang || undefined) {
  const fmt = new Intl.DateTimeFormat(locale, {
    weekday: "short", timeZone: "UTC",
  });
  return Array.from({ length: 7 }, (_, i) => fmt.format(Date.UTC(2024, 0, 1 + i)));
}
export function dayName(value, options = { day: "numeric", month: "short" }, locale = document.documentElement.lang || undefined) {
  return value
    ? new Date(value + "T12:00:00").toLocaleDateString(
        locale,
        options,
      )
    : "";
}
const blank = () => ({
  body: "",
  recipient: "",
  value: "",
  search: "",
  parent: 0,
  replyName: "",
  submission: crypto.randomUUID(),
});
export class EmployeeWall extends Component {
  static template = "pb_me_portal_comm.EmployeeWall";
  static props = {
    hr: { type: Boolean, optional: true },
    pageLanguage: { type: String, optional: true },
  };
  setup() {
    this.words = {
      hrWorkspace: _t("HR workspace"),
      myPortal: _t("My portal"),
      communityInbox: _t("Community inbox"),
      theWall: _t("The wall"),
      openMyCalendar: _t("Open my calendar"),
      conversations: _t("Conversations"),
      wallFeed: _t("Wall feed"),
      calendarSettings: _t("Calendar settings"),
      myMilestonePreferences: _t("My milestone preferences"),
      writeAPost: _t("Write a post"),
      giveAppreciation: _t("Give appreciation"),
      conversation: _t("Conversation"),
      chooseAReaction: _t("Choose a reaction"),
      calendar: _t("Calendar"),
      calendarPreferences: _t("Calendar preferences"),
      teamMilestone: _t("Team milestone"),
      reopenReview: _t("Reopen review"),
      markReviewed: _t("Mark reviewed"),
      thisMonth: _t("This month"),
      includeMilestonesForEmployees: _t("Include milestones for employees who choose to share them."),
      chooseWhichMilestonesColleagues: _t("Choose which milestones colleagues can see. Birthdays show only the day and month."),
      reviewed: _t("Reviewed"),
      needsReview: _t("Needs review"),
    };
    this.s = useState({
      rows: [],
      page: 0,
      size: 3,
      total: 0,
      kind: "",
      review: "",
      cal: null,
      filterDay: "",
      modal: "",
      thread: null,
      commentsPage: 0,
      details: null,
      who: "",
      company: "",
      busy: false,
      loading: true,
      error: "",
      msg: "",
      form: blank(),
      people: [],
      values: [],
      shareB: false,
      shareA: false,
    });
    this.feedTurn = 0;
    this.calTurn = 0;
    this.personTurn = 0;
    this.threadTurn = 0;
    this.alive = true;
    this.dialog = useRef("dialog");
    this.title = useRef("feedTitle");
    this.ic = ic;
    this.kinds = kinds;
    this.emoji = reactions;
    const locale = this.props.pageLanguage;
    this.dayName = (value, options) => dayName(value, options, locale);
    this.filters = [["", _t("All")], ...Object.entries(kinds).slice(0, 5)];
    this.labels = weekLabels(locale);
    onMounted(() => this.load());
    onWillDestroy(() => {
      this.alive = false;
    });
    useEffect(
      (modal) => {
        const d = this.dialog.el;
        if (!d) return;
        if (modal && !d.open) d.showModal();
        else if (!modal && d.open) d.close();
      },
      () => [this.s.modal],
    );
  }
  async run(fn) {
    if (this.s.busy) return;
    this.s.busy = true;
    this.s.error = "";
    try {
      await fn();
    } catch (e) {
      this.s.error = errorText(e);
    } finally {
      this.s.busy = false;
    }
  }
  async load() {
    this.s.loading = true;
    this.s.error = "";
    try {
      await Promise.all([this.feed(), this.calendar()]);
    } catch (e) {
      this.s.error = errorText(e);
    } finally {
      this.s.loading = false;
    }
  }
  async feed() {
    const turn = ++this.feedTurn;
    const data = await wallCall("feed", {
      page: this.s.page,
      kind: this.s.kind,
      review: this.s.review,
      hr: Boolean(this.props.hr),
    });
    if (this.alive && turn === this.feedTurn)
      Object.assign(this.s, {
        rows: data.rows,
        total: data.total,
        size: data.size,
        page: data.page,
        who: data.name,
        company: data.company,
      });
  }
  async calendar(month) {
    const turn = ++this.calTurn;
    const data = await wallCall("calendar", {
      month: month || null,
      hr: Boolean(this.props.hr),
    });
    if (this.alive && turn === this.calTurn) this.s.cal = data;
  }
  changeFilter(kind, review = this.s.review) {
    this.s.page = 0;
    this.s.kind = kind;
    this.s.review = review;
    this.run(() => this.feed());
  }
  page(delta) {
    this.run(async () => {
      this.s.page += delta;
      await this.feed();
      this.title.el?.focus();
      this.title.el?.scrollIntoView({ block: "start" });
    });
  }
  replyCount(n) {
    if (!n) return _t("Reply");
    return n === 1 ? _t("1 reply") : _t("%s replies", n);
  }
  get replyPrompt() {
    return this.s.form.replyName
      ? _t("Reply to %s", this.s.form.replyName)
      : _t("Join the conversation");
  }
  get range() {
    const n = this.s.page * this.s.size;
    return this.s.total
      ? _t("%(a)s–%(b)s of %(total)s", {
          a: n + 1,
          b: n + this.s.rows.length,
          total: this.s.total,
        })
      : "";
  }
  get days() {
    if (!this.s.cal) return [];
    const [y, m] = this.s.cal.month.split("-").map(Number);
    const pad = (new Date(y, m - 1, 1).getDay() + 6) % 7;
    const marked = new Set(this.s.cal.rows.map((x) => x.date));
    return Array.from({ length: pad + new Date(y, m, 0).getDate() }, (_, i) => {
      let num = i - pad + 1;
      let date = this.s.cal.month + "-" + String(num).padStart(2, "0");
      return { key: i, num, date, marked: marked.has(date) };
    });
  }
  month(delta) {
    const [y, m] = this.s.cal.month.split("-").map(Number);
    const d = new Date(y, m - 1 + delta, 1);
    this.s.filterDay = "";
    this.run(() =>
      this.calendar(
        d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"),
      ),
    );
  }
  initials(name) {
    return (name || "")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0])
      .join("")
      .toUpperCase();
  }
  close() {
    if (this.s.busy) return;
    this.threadTurn++;
    this.s.modal = "";
    this.s.error = "";
  }
  cancel(event) {
    event.preventDefault();
    this.close();
  }
  async people(term) {
    const turn = ++this.personTurn;
    const data = await wallCall("people", { term });
    if (this.alive && this.personTurn === turn) {
      this.s.people = data.people;
      this.s.values = data.values;
    }
  }
  lookup(ev) {
    this.s.form.search = ev.target.value;
    this.people(ev.target.value).catch((e) => {
      this.s.error = errorText(e);
    });
  }
  compose(kind, person) {
    this.s.form = blank();
    this.s.error = "";
    this.s.modal = kind;
    if (kind === "appreciation") {
      this.run(async () => {
        await this.people(person?.title || "");
        if (person) this.s.form.recipient = String(person.person);
      });
    }
  }
  submit() {
    this.run(async () => {
      const f = this.s.form;
      await wallCall("post", {
        kind: this.s.modal,
        body: f.body,
        submission: f.submission,
        recipient: f.recipient || 0,
        value: f.value || 0,
      });
      this.s.modal = "";
      this.s.page = 0;
      this.s.kind = "";
      await this.feed();
      this.s.msg = _t("Shared on the wall.");
    });
  }
  async getThread(id, page = 0) {
    const turn = ++this.threadTurn;
    const data = await wallCall("thread", {
      key: id,
      page,
      hr: Boolean(this.props.hr),
    });
    if (this.alive && this.threadTurn === turn) {
      this.s.thread = data;
      this.s.commentsPage = page;
    }
  }
  openThread(id, modal = "thread") {
    this.s.form = blank();
    this.s.error = "";
    this.run(async () => {
      await this.getThread(id);
      this.s.modal = modal;
    });
  }
  replyTo(c) {
    this.s.form.parent = c.id;
    this.s.form.replyName = c.author;
    this.dialog.el?.querySelector("textarea")?.focus();
  }
  reply() {
    this.run(async () => {
      const f = this.s.form,
        t = this.s.thread;
      await wallCall("interact", {
        key: t.id,
        hr: Boolean(this.props.hr),
        action: "reply",
        body: f.body,
        parent: f.parent,
        submission: f.submission,
      });
      this.s.form = blank();
      await this.getThread(t.id, Math.floor(t.count / 30));
      await this.feed();
      this.s.msg = _t("Reply added.");
    });
  }
  react(post, emoji) {
    this.run(async () => {
      await wallCall("interact", {
        key: post.id,
        action: "reaction",
        hr: Boolean(this.props.hr),
        selected: post.mine !== emoji,
        emoji,
      });
      if (this.s.modal === "thread")
        await this.getThread(post.id, this.s.commentsPage);
      await this.feed();
      if (this.s.modal === "reactions") this.s.modal = "";
    });
  }
  review(t) {
    this.run(async () => {
      await wallCall("interact", {
        key: t.id,
        hr: true,
        action: "review",
        selected: !t.reviewed,
      });
      await this.getThread(t.id, this.s.commentsPage);
      await this.feed();
    });
  }
  calendarDay(d) {
    this.s.filterDay = d;
    this.s.modal = "calendar";
    this.s.error = "";
  }
  event(item) {
    if (item.key) this.openThread(item.key);
    else {
      this.s.details = item;
      this.s.modal = "milestone";
    }
  }
  prefs() {
    const c = this.s.cal;
    this.s.shareB = this.props.hr ? c.birthday : c.shareBirthday;
    this.s.shareA = this.props.hr ? c.anniversary : c.shareAnniversary;
    this.s.modal = "prefs";
  }
  savePrefs() {
    this.run(async () => {
      await wallCall("preferences", {
        birthday: this.s.shareB,
        anniversary: this.s.shareA,
        hr: Boolean(this.props.hr),
      });
      await this.calendar(this.s.cal.month);
      this.s.modal = "";
      this.s.msg = _t("Calendar preferences saved.");
    });
  }
}
registry
  .category("public_components")
  .add("pb_me_portal_comm.Wall", EmployeeWall);
