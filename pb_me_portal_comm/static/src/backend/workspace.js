/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { HOME_LENSES } from "@pb_home_hub/js/home_hub";
import { PbRnrWall } from "@pb_rnr/js/rnr_wall";
import { PbHrCommAnnounceLens } from "@pb_hr_comm/js/comm_announce_lens";
import { PbHrCommCalendar } from "@pb_hr_comm/js/comm_calendar";
import {
  EmployeeWall,
  wallCall,
  errorText,
  kinds,
  dayName,
  weekLabels,
} from "@pb_me_portal_comm/wall/wall";
import { WallStudio } from "@pb_me_portal_comm/backend/studio";
import "@pb_rnr/js/rnr_palette";
import "@pb_hr_comm/js/comm_palette";

class Inbox extends Component {
  static template = "pb_me_portal_comm.Inbox";
  static components = { EmployeeWall, PbRnrWall };
  static props = ["*"];
  setup() {
    this.s = useState({ hr: false, recognition: false });
    onWillStart(async () => {
      this.s.hr =
        (await user.hasGroup("hr.group_hr_user")) ||
        (await user.hasGroup("pb_hr_comm.group_comm_user"));
    });
  }
}
class Planner extends Component {
  static template = "pb_me_portal_comm.Planner";
  static components = { WallStudio, PbHrCommAnnounceLens, PbHrCommCalendar };
  static props = ["*"];
  setup() {
    this.action = useService("action");
    this.s = useState({
      can: false,
      tab: "wall",
      editor: null,
      queue: [],
      total: 0,
      page: 0,
      state: "",
      error: "",
      cal: null,
      day: "",
      prefs: false,
      b: false,
      a: false,
    });
    this.kinds = kinds;
    this.dayName = dayName;
    this.labels = weekLabels();
    this.states = {
      "": _t("All"),
      draft: _t("Draft"),
      submitted: _t("Awaiting approval"),
      scheduled: _t("Scheduled"),
      sent: _t("Published"),
    };
    this.filters = Object.entries(this.states);
    this.turn = 0;
    onWillStart(async () => {
      this.s.can = await user.hasGroup("pb_hr_comm.group_comm_user");
      if (this.s.can) await this.load();
    });
  }
  async load(month) {
    const t = ++this.turn;
    this.s.error = "";
    try {
      const [d, cal] = await Promise.all([
        wallCall("queue", { state: this.s.state, page: this.s.page }),
        wallCall("editorial", { month: month || this.s.cal?.month || null }),
      ]);
      if (t !== this.turn) return;
      Object.assign(this.s, {
        queue: d.rows,
        total: d.total,
        page: d.page,
        cal,
      });
    } catch (e) {
      this.s.error = errorText(e);
    }
  }
  filter(st) {
    this.s.state = st;
    this.s.page = 0;
    this.load();
  }
  page(delta) {
    this.s.page += delta;
    this.load();
  }
  shift(delta) {
    const [y, m] = this.s.cal.month.split("-").map(Number),
      d = new Date(y, m - 1 + delta, 1);
    this.s.day = "";
    this.load(
      d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"),
    );
  }
  get days() {
    if (!this.s.cal) return [];
    const [y, m] = this.s.cal.month.split("-").map(Number),
      pad = (new Date(y, m - 1, 1).getDay() + 6) % 7;
    return Array.from({ length: pad + new Date(y, m, 0).getDate() }, (_, i) => {
      const n = i - pad + 1;
      const d = this.s.cal.month + "-" + String(n).padStart(2, "0");
      return { i, n, d, hit: this.s.cal.rows.some((x) => x.date === d) };
    });
  }
  open(row) {
    if (row.wall) {
      this.s.editor = row.id;
    } else {
      this.action.doAction({
        type: "ir.actions.act_window",
        res_model: "pb.hr.comm.post",
        res_id: row.id,
        views: [[false, "form"]],
        target: "current",
      });
    }
  }
  finish() {
    this.s.editor = null;
    this.load();
  }
  prefs() {
    this.s.b = this.s.cal.birthday;
    this.s.a = this.s.cal.anniversary;
    this.s.prefs = true;
  }
  async savePrefs() {
    try {
      await wallCall("preferences", {
        hr: true,
        birthday: this.s.b,
        anniversary: this.s.a,
      });
      this.s.prefs = false;
      await this.load();
    } catch (e) {
      this.s.error = errorText(e);
    }
  }
}
const lenses = registry.category(HOME_LENSES);
for (const [key, C] of [
  ["wall", Inbox],
  ["coming_up", Planner],
]) {
  const old = lenses.get(key);
  lenses.add(
    key,
    { ...old, Component: C },
    { force: true, sequence: key === "wall" ? 20 : 50 },
  );
}
