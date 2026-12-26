"""Authenticated wall routes. Employee and company identity always come from the session."""

from calendar import monthrange
from datetime import date, timedelta

from markupsafe import Markup, escape
from odoo import fields, http, _
from odoo.exceptions import AccessError, ValidationError
from odoo.http import request
from odoo.tools.mail import html_to_inner_content
from .portal import PbMeNoticesPortal
from ..models.wall import KINDS


class CompanyWall(PbMeNoticesPortal):
    @http.route()
    def home(self, **kw):
        response = super().home(**kw)
        if (
            request.httprequest.path.rstrip("/") == "/my"
            and self._ess_employee()
            and getattr(response, "template", None) == "portal.portal_my_home"
        ):
            return request.redirect("/my/wall")
        return response

    @http.route("/my/wall", type="http", auth="user", website=True, sitemap=False)
    def wall(self, **kw):
        if not self._ess_employee():
            return request.redirect("/my/home")
        return request.render(
            "pb_me_portal_comm.employee_wall", {"page_name": "company_wall"}
        )

    def _service(self):
        return request.env["pb.wall.post"]

    def _planner(self):
        if not request.env.user.has_group("pb_hr_comm.group_comm_user"):
            raise AccessError(_("Announcement publishing access is required."))
        return request.env["pb.hr.comm.post"]

    @http.route("/my/wall/feed", type="jsonrpc", auth="user", methods=["POST"])
    def feed(self, page=0, kind="", review="", hr=False):
        wall = self._service()
        emp = self._ess_employee()
        domain = wall._domain(emp, hr)
        if kind in dict(KINDS):
            domain += [("kind", "=", kind)]
        if hr and review in ("open", "reviewed"):
            domain += [("reviewed", "=", review == "reviewed")]
        rows = wall.sudo()
        total = rows.search_count(domain)
        size = 12 if hr else 3
        page = min(max(0, int(page)), max(0, (total - 1) // size))
        items = rows.search(domain, offset=page * size, limit=size)
        return dict(
            rows=[r._card(emp) for r in items],
            total=total,
            page=page,
            size=size,
            name=emp.name or request.env.user.name,
            company=(request.env.company if hr else emp.company_id).name,
        )

    @http.route("/my/wall/thread", type="jsonrpc", auth="user", methods=["POST"])
    def thread(self, key, hr=False, page=0):
        emp = self._ess_employee()
        return (
            self._service()
            ._visible(emp, key, hr)
            ._card(emp, True, offset=max(0, int(page)) * 30)
        )

    @http.route("/my/wall/people", type="jsonrpc", auth="user", methods=["POST"])
    def people(self, term=""):
        emp = self._ess_employee()
        self._service()._domain(emp)
        domain = [("company_id", "=", emp.company_id.id), ("id", "!=", emp.id)]
        if term:
            domain.append(("name", "ilike", str(term)[:100]))
        return dict(
            people=request.env["hr.employee"]
            .sudo()
            .search_read(domain, ["name"], limit=30, order="name,id"),
            values=request.env["pb.company.value"]
            .sudo()
            .search_read([("company_id", "in", [False, emp.company_id.id])], ["name"]),
        )

    @http.route("/my/wall/post", type="jsonrpc", auth="user", methods=["POST"])
    def post(self, **data):
        return self._service()._post_message(self._ess_employee(), **data)

    @http.route("/my/wall/interact", type="jsonrpc", auth="user", methods=["POST"])
    def interact(self, **data):
        self._service()._interact(self._ess_employee(), **data)
        return True

    @http.route("/my/wall/calendar", type="jsonrpc", auth="user", methods=["POST"])
    def calendar(self, month=None, hr=False):
        emp = self._ess_employee()
        wall = self._service()
        domain = wall._domain(emp, hr)
        company = request.env.company if hr else emp.company_id
        today = fields.Date.context_today(wall)
        try:
            first = date.fromisoformat(month + "-01") if month else today.replace(day=1)
            if abs(first.year - today.year) > 5:
                raise ValueError()
        except (TypeError, ValueError):
            raise ValidationError(_("Choose a month within five years."))
        end = first.replace(day=monthrange(first.year, first.month)[1])
        events = wall.sudo().search(
            domain
            + [("notice_id.wall_date", ">=", first), ("notice_id.wall_date", "<=", end)]
        )

        def event(row):
            src = row.notice_id
            return dict(
                key=row.id,
                title=src.subject,
                kind=src.wall_kind,
                date=str(src.wall_date),
                time=src.wall_time or "",
                location=src.wall_location or "",
            )

        rows = [event(row) for row in events]
        upcoming = wall.sudo().search(
            domain
            + [
                ("notice_id.wall_date", ">=", today),
                ("kind", "in", ["event", "reminder"]),
            ]
        )
        future = sorted(
            (event(row) for row in upcoming), key=lambda x: (x["date"], x["time"])
        )
        Celebration = request.env["pb.rnr.celebration"]

        def milestones(start, days):
            if not company.wall_birthdays and not company.wall_anniversaries:
                return []
            candidates = Celebration._candidates(start, days, [company.id])
            people = (
                request.env["hr.employee"]
                .sudo()
                .browse([r["employee_id"] for r in candidates])
            )
            people = {p.id: p for p in people}
            result = []
            for r in candidates:
                person = people[r["employee_id"]]
                birthday = r["kind"] == "birthday"
                if not (
                    company.wall_birthdays and person.wall_share_birthday
                    if birthday
                    else company.wall_anniversaries and person.wall_share_anniversary
                ):
                    continue
                result.append(
                    dict(
                        person=person.id,
                        title=person.name,
                        kind=r["kind"],
                        date=str(r["day"]),
                        time="",
                    )
                )
            return result

        rows += milestones(first, (end - first).days)

        def ordered(items):
            return sorted(items, key=lambda x: (x["date"], x["time"], x["title"]))

        return dict(
            month=str(first)[:7],
            today=str(today),
            rows=ordered(rows),
            upcoming=ordered(future + milestones(today, 30))[:5],
            featured=next((e for e in future if e["kind"] == "event"), False),
            reminder=next((e for e in future if e["kind"] == "reminder"), False),
            birthday=company.wall_birthdays,
            anniversary=company.wall_anniversaries,
            shareBirthday=bool(emp.wall_share_birthday),
            shareAnniversary=bool(emp.wall_share_anniversary),
        )

    @http.route("/my/wall/preferences", type="jsonrpc", auth="user", methods=["POST"])
    def preferences(self, birthday, anniversary, hr=False):
        emp = self._ess_employee()
        if hr:
            self._planner()
            request.env.company.sudo().write(
                {
                    "wall_birthdays": bool(birthday),
                    "wall_anniversaries": bool(anniversary),
                }
            )
        else:
            self._service()._domain(emp)
            emp.write(
                {
                    "wall_share_birthday": bool(birthday),
                    "wall_share_anniversary": bool(anniversary),
                }
            )
        return True

    @http.route("/my/wall/queue", type="jsonrpc", auth="user", methods=["POST"])
    def queue(self, state="", page=0):
        post = self._planner()
        domain = [("company_id", "=", request.env.company.id)]
        if state in dict(post._fields["state"].selection):
            domain.append(("state", "=", state))
        size = 12
        total = post.search_count(domain)
        page = max(0, min(int(page), max(0, (total - 1) // size)))
        return dict(
            total=total,
            page=page,
            size=size,
            rows=[
                dict(
                    id=p.id,
                    title=p.subject,
                    kind=p.wall_kind,
                    state=p.state,
                    date=str(p.wall_date or ""),
                    send=fields.Datetime.to_string(p.send_at),
                    audience=p.audience_note,
                    wall=p.wall_only,
                )
                for p in post.search(domain, offset=page * size, limit=size)
            ],
        )

    @http.route("/my/wall/editor", type="jsonrpc", auth="user", methods=["POST"])
    def editor(self, key=0):
        model = self._planner()
        p = (
            model.search(
                [("id", "=", int(key)), ("company_id", "=", request.env.company.id)],
                limit=1,
            )
            if key
            else model.browse()
        )
        if key and (not p or not p.wall_only):
            raise AccessError(
                _("Open this announcement in the announcements calendar.")
            )
        return dict(
            id=p.id or 0,
            kind=p.wall_kind or "announcement",
            title=p.subject or "",
            body=html_to_inner_content(p.body_html or ""),
            audience=p.audience_kind or "everyone",
            dept=p.department_ids[:1].id or 0,
            date=str(p.wall_date or ""),
            time=p.wall_time or "",
            location=p.wall_location or "",
            send=fields.Datetime.to_string(p.send_at),
            scheduled=bool(p.wall_schedule),
            stamp=str(p.write_date or ""),
            state=p.state or "draft",
            departments=request.env["hr.department"]
            .sudo()
            .search_read(
                [("company_id", "=", request.env.company.id)], ["name"], order="name"
            ),
        )

    @http.route("/my/wall/save", type="jsonrpc", auth="user", methods=["POST"])
    def save(self, key, stamp, data, publish=False):
        model = self._planner()
        p = (
            model.search(
                [("id", "=", int(key)), ("company_id", "=", request.env.company.id)],
                limit=1,
            )
            if key
            else model.browse()
        )
        if key:
            if not p or not p.wall_only:
                raise AccessError(_("Publication unavailable."))
            request.env.cr.execute(
                "SELECT id FROM pb_hr_comm_post WHERE id=%s FOR UPDATE", [p.id]
            )
            p.invalidate_recordset()
            if p.state != "draft" or str(p.write_date) != stamp:
                raise ValidationError(
                    _("This draft has changed. Reopen it before editing.")
                )
        if publish and data.get("scheduled") and not data.get("send"):
            raise ValidationError(_("Choose the publication time."))
        kind = data.get("kind")
        if kind not in ("announcement", "event", "reminder") or data.get(
            "audience"
        ) not in ("everyone", "department"):
            raise ValidationError(_("Choose a valid content type and audience."))
        dept = (
            request.env["hr.department"]
            .sudo()
            .search(
                [
                    ("id", "=", int(data.get("dept") or 0)),
                    ("company_id", "=", request.env.company.id),
                ],
                limit=1,
            )
            if data["audience"] == "department"
            else False
        )
        if data["audience"] == "department" and not dept:
            raise ValidationError(_("Choose a department."))
        title = str(data.get("title") or "").strip()[:200]
        body = str(data.get("body") or "").strip()[:10000]
        now = fields.Datetime.now()
        when = (
            fields.Datetime.to_datetime(data.get("send")) if data.get("send") else False
        )
        if publish and (not title or not body or (when and when <= now)):
            raise ValidationError(
                _(
                    "Enter the title, message and a future scheduled time, or choose Publish now."
                )
            )
        vals = dict(
            wall_schedule=bool(data.get("scheduled")),
            wall_only=True,
            to_email=False,
            company_id=request.env.company.id,
            wall_kind=kind,
            subject=title or _("Untitled draft"),
            body_html=Markup("<p>%s</p>") % escape(body).replace("\n", Markup("<br/>")),
            audience_kind=data["audience"],
            department_ids=[(6, 0, dept.ids if dept else [])],
            wall_date=data.get("date") or False if kind != "announcement" else False,
            wall_time=data.get("time") or False if kind != "announcement" else False,
            wall_location=data.get("location") or False if kind == "event" else False,
            send_at=when
            or (now if publish else (p.send_at or now + timedelta(days=7))),
        )
        if (
            publish
            and vals["wall_date"]
            and str((when or now).date()) > str(vals["wall_date"])
        ):
            raise ValidationError(_("Publish before the event or reminder date."))
        if key:
            p.write(vals)
        else:
            p = model.create(vals)
        if publish:
            p.action_schedule()
            if not when and p.state == "scheduled":
                request.env["pb.hr.comm.automation"].sudo()._publish_wall(p.sudo())
        return {"id": p.id, "state": p.state, "stamp": str(p.write_date)}

    @http.route("/my/wall/editorial", type="jsonrpc", auth="user", methods=["POST"])
    def editorial(self, month=None):
        model = self._planner()
        first = (
            date.fromisoformat(month + "-01")
            if month
            else fields.Date.context_today(model).replace(day=1)
        )
        last = first.replace(day=monthrange(first.year, first.month)[1])
        company = request.env.company
        domain = [
            ("company_id", "=", company.id),
            ("state", "!=", "cancelled"),
            "|",
            "&",
            ("wall_date", ">=", first),
            ("wall_date", "<=", last),
            "&",
            ("send_at", ">=", str(first)),
            ("send_at", "<", str(last + timedelta(days=1))),
        ]
        rows = []
        for p in model.search(domain):
            send = fields.Datetime.context_timestamp(p, p.send_at).date()
            for d in sorted({send, p.wall_date} - {False}):
                if first <= d <= last:
                    rows.append(
                        dict(
                            id=p.id,
                            date=str(d),
                            title=p.subject,
                            wall=p.wall_only,
                            kind=p.wall_kind,
                            state=p.state,
                        )
                    )
        return dict(
            month=str(first)[:7],
            rows=sorted(rows, key=lambda x: x["date"]),
            birthday=company.wall_birthdays,
            anniversary=company.wall_anniversaries,
        )

    @http.route("/my/wall/revise", type="jsonrpc", auth="user", methods=["POST"])
    def revise(self, key):
        model = self._planner()
        p = model.search(
            [
                ("id", "=", int(key)),
                ("wall_only", "=", True),
                ("company_id", "=", request.env.company.id),
            ],
            limit=1,
        )
        if not p:
            raise AccessError(_("Publication unavailable."))
        if p.state == "scheduled":
            p.action_back_to_draft()
        elif p.state in ("sent", "cancelled"):
            p = p.copy(
                {
                    "send_at": fields.Datetime.now() + timedelta(days=7),
                    "wall_schedule": False,
                }
            )
        else:
            raise ValidationError(_("This publication cannot be revised yet."))
        return self.editor(p.id)
