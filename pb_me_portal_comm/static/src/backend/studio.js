/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import {
  GuidedStudio,
  useGuidedStudio,
} from "@pb_guided_studio/js/guided_studio";
import {
  wallCall,
  errorText,
  kinds,
  dayName,
} from "@pb_me_portal_comm/wall/wall";
import { _t } from "@web/core/l10n/translation";
const steps = [
  ["type", _t("Content type"), _t("What are you sharing?"), "required"],
  ["message", _t("Message"), _t("What should people know?"), "required"],
  ["audience", _t("Audience"), _t("Who should see it?"), "optional"],
  ["timing", _t("Timing"), _t("When should it appear?"), "optional"],
  ["check", _t("Check and publish"), _t("Ready to publish?"), "finish"],
].map(([key, title, heading, group], i) => ({
  key,
  title,
  heading,
  group,
  n: i + 1,
}));
function fromUTC(v) {
  if (!v) return "";
  const d = new Date(v.replace(" ", "T") + "Z");
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
export class WallStudio extends Component {
  static template = "pb_me_portal_comm.WallStudio";
  static components = { GuidedStudio };
  static props = ["recordId", "onExit"];
  setup() {
    this.words = {
      needsAttention: _t("Needs attention"),
      readyToPublish: _t("Ready to publish"),
      yourTitleHere: _t("Your title here"),
      yourMessageAppearsHere: _t("Your message appears here."),
      companyWall: _t("Company wall"),
      wallAndCalendar: _t("Wall and calendar"),
      schedule: _t("Schedule"),
      publish: _t("Publish"),
      untitledItem: _t("Untitled item"),
      moveBackToDraft: _t("Move back to draft"),
      createRevisedDraft: _t("Create revised draft"),
    };
    this.s = useState({
      d: null,
      dirty: false,
      busy: false,
      error: "",
      preview: "",
      success: "",
    });
    this.kinds = kinds;
    this.dayName = dayName;
    this.flow = useGuidedStudio({
      steps,
      status: (k) => this.status(k),
      onLeaveStep: () => this.save(false),
      primary: () => this.primary(),
      dirty: () => this.s.dirty,
    });
    onWillStart(async () => {
      try {
        const d = await wallCall("editor", { key: this.props.recordId });
        d.local = d.scheduled ? fromUTC(d.send) : "";
        this.s.d = d;
        if (d.id)
          this.flow.select(
            d.state === "draft" ? (d.body ? "check" : "message") : "check",
          );
      } catch (e) {
        this.s.error = errorText(e);
      }
    });
  }
  get locked() {
    return this.s.d?.state !== "draft";
  }
  get department() {
    const d = this.s.d;
    return d?.departments.find((x) => x.id === Number(d.dept))?.name || "";
  }
  get issues() {
    const d = this.s.d;
    if (!d) return [];
    const issues = [];
    if (!d.title.trim() || !d.body.trim())
      issues.push(["message", _t("Add a title and message.")]);
    if (d.audience === "department" && !this.department)
      issues.push(["audience", _t("Choose a department.")]);
    if (d.kind !== "announcement" && !d.date)
      issues.push(["timing", _t("Choose the calendar date.")]);
    if (d.scheduled && (!d.local || new Date(d.local) <= new Date()))
      issues.push(["timing", _t("Choose a future publication time.")]);
    return issues;
  }
  status(k) {
    const d = this.s.d;
    if (!d) return { state: "todo", text: "" };
    let text = {
      type: kinds[d.kind],
      message: d.title || _t("Title needed"),
      audience:
        d.audience === "everyone"
          ? _t("Everyone")
          : this.department || _t("Choose a department"),
      timing: d.state === "sent" ? _t("Published")
        : d.scheduled ? d.local.replace("T", " ") : _t("Publish now"),
      check: d.state,
    }[k];
    return {
      text,
      state: this.issues.some((x) => x[0] === k)
        ? "warn"
        : k === "check" && !this.locked
          ? "todo"
          : "done",
    };
  }
  change(key, value) {
    this.s.d[key] = value;
    this.s.dirty = true;
    this.flow.state.saved = "unsaved";
  }
  async save(publish) {
    if (!this.s.d || this.locked || (!publish && !this.s.dirty)) return true;
    if (this.s.busy) return false;
    const d = this.s.d;
    if (d.audience === "department" && !d.dept) {
      this.s.error = _t("Choose a department first.");
      return false;
    }
    this.s.busy = true;
    this.s.error = "";
    this.flow.state.saved = "saving";
    try {
      const send =
        d.scheduled && d.local
          ? new Date(d.local).toISOString().slice(0, 19).replace("T", " ")
          : false;
      const res = await wallCall("save", {
        key: d.id,
        stamp: d.stamp,
        publish,
        data: {
          kind: d.kind,
          title: d.title,
          body: d.body,
          audience: d.audience,
          dept: d.dept,
          date: d.date,
          time: d.time,
          location: d.location,
          send,
          scheduled: d.scheduled,
        },
      });
      Object.assign(d, res);
      this.s.dirty = false;
      this.flow.state.saved = "saved";
      if (publish)
        this.s.success =
          res.state === "sent"
            ? _t("Published to the employee wall.")
            : res.state === "submitted"
              ? _t("Submitted for approval.")
              : _t("Scheduled for publication.");
      return true;
    } catch (e) {
      this.s.error = errorText(e);
      this.flow.state.saved = "failed";
      return false;
    } finally {
      this.s.busy = false;
    }
  }
  primary() {
    if (this.flow.index < 4) return this.flow.next();
    if (!this.locked && !this.issues.length) return this.save(true);
  }
  async exit() {
    if (await this.save(false)) this.props.onExit();
  }
  async revise() {
    this.s.busy = true;
    try {
      const d = await wallCall("revise", { key: this.s.d.id });
      d.local = d.scheduled ? fromUTC(d.send) : "";
      this.s.d = d;
      this.s.success = "";
      this.flow.select("message");
    } catch (e) {
      this.s.error = errorText(e);
    } finally {
      this.s.busy = false;
    }
  }
}
