"""Company wall. The controller resolves the employee; announcement visibility is a delivery."""

from uuid import UUID

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.mail import html_to_inner_content

KINDS = [
    ("update", "Update"),
    ("appreciation", "Appreciation"),
    ("announcement", "Announcement"),
    ("event", "Event"),
    ("reminder", "Reminder"),
]
REACTIONS = [
    ("like", "Like"),
    ("love", "Love"),
    ("applaud", "Applaud"),
    ("celebrate", "Celebrate"),
    ("thank", "Thank"),
]


def token(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError):
        raise ValidationError(_("Please reopen the composer and try again."))


class WallPost(models.Model):
    _name = "pb.wall.post"
    _description = "Company wall conversation"
    _order = "activity_at desc, id desc"

    company_id = fields.Many2one(
        "res.company", required=True, index=True, ondelete="cascade"
    )
    employee_id = fields.Many2one("hr.employee", index=True, ondelete="cascade")
    kind = fields.Selection(KINDS, required=True, index=True)
    body = fields.Text()
    recipient_id = fields.Many2one("hr.employee", ondelete="set null")
    value_id = fields.Many2one("pb.company.value", ondelete="set null")
    notice_id = fields.Many2one("pb.hr.comm.post", index=True, ondelete="cascade")
    activity_at = fields.Datetime(
        default=fields.Datetime.now, required=True, index=True
    )
    reviewed = fields.Boolean(default=False)
    submission = fields.Char(copy=False)
    _notice_unique = models.Constraint(
        "unique(notice_id)", "This announcement is already on the wall."
    )
    _submission_unique = models.Constraint(
        "unique(employee_id,submission)", "This post is already on the wall."
    )

    @api.model
    def _sync_sent(self, posts=None):
        """Also used by the install hook and upgrade migration. No copies of notice content."""
        self.env["pb.hr.comm.post"].flush_model(
            ["state", "wall_kind", "company_id", "sent_at", "send_at"]
        )
        self.env.cr.execute(
            """
            INSERT INTO pb_wall_post
                (company_id, notice_id, kind, activity_at, reviewed, create_uid, write_uid, create_date, write_date)
            SELECT company_id, id, COALESCE(wall_kind,'announcement'), COALESCE(sent_at,send_at),false,%s,%s,NOW(),NOW()
              FROM pb_hr_comm_post WHERE state='sent' AND (%s OR id=ANY(%s))
            ON CONFLICT (notice_id) DO NOTHING
        """,
            (
                self.env.uid,
                self.env.uid,
                posts is None,
                posts.ids if posts is not None else [],
            ),
        )

    @api.model
    def _hr(self):
        return self.env.user.has_group("hr.group_hr_user") or self.env.user.has_group(
            "pb_hr_comm.group_comm_user"
        )

    @api.model
    def _domain(self, emp, hr=False):
        if hr:
            if not self._hr():
                raise AccessError(_("HR access is required."))
            return [
                ("company_id", "=", self.env.company.id),
                "|",
                ("notice_id", "=", False),
                "&",
                ("notice_id.active", "=", True),
                ("notice_id.state", "=", "sent"),
            ]
        if not emp or emp.user_id.id != self.env.uid:
            raise AccessError(_("An employee login is required."))
        return [
            "|",
            "&",
            ("notice_id", "=", False),
            ("company_id", "=", emp.company_id.id),
            "&",
            "&",
            ("notice_id.state", "=", "sent"),
            ("notice_id.active", "=", True),
            ("notice_id.delivery_ids.employee_id", "=", emp.id),
        ]

    @api.model
    def _visible(self, emp, key, hr=False):
        rec = self.sudo().search(
            [("id", "=", int(key))] + self._domain(emp, hr), limit=1
        )
        if not rec:
            raise AccessError(_("This conversation is unavailable."))
        return rec

    def _discussion(self):
        self.ensure_one()
        return (
            {"post_id": self.notice_id.id} if self.notice_id else {"wall_id": self.id}
        )

    def _card(self, emp, detail=False, offset=0):
        self.ensure_one()
        src = self.notice_id
        where = list((k, "=", v) for k, v in self._discussion().items())
        comments = self.env["pb.me.notice.comment"].sudo()
        groups = (
            self.env["pb.me.notice.reaction"]
            .sudo()
            ._read_group(where, ["emoji"], ["__count"])
        )
        actor = (
            ("employee_id", "=", emp.id) if emp else ("wall_user_id", "=", self.env.uid)
        )
        mine = self.env["pb.me.notice.reaction"].sudo().search(where + [actor], limit=1)
        data = dict(
            id=self.id,
            kind=self.kind,
            title=src.subject or "",
            author=(src.create_uid.name if src else self.employee_id.name) or "",
            body=html_to_inner_content(src.body_html or "") if src else self.body or "",
            recipient=self.recipient_id.name or "",
            value=self.value_id.name or "",
            audience=(src.audience_note if src else self.company_id.name) or "",
            when=fields.Datetime.to_string(self.activity_at),
            date=fields.Date.to_string(src.wall_date) if src else False,
            time=src.wall_time or "" if src else "",
            location=src.wall_location or "" if src else "",
            reactions={k or "like": n for k, n in groups},
            mine=mine.emoji if mine else False,
            count=comments.search_count(where),
            reviewed=self.reviewed,
            notice=src.id or False,
        )
        if detail:
            rows = comments.search(
                where, order="create_date, id", offset=offset, limit=30
            )
            data["comments"] = [
                dict(
                    id=c.id,
                    author=c.employee_id.name or c.create_uid.name,
                    body=c.body,
                    parent=(
                        c.parent_id.employee_id.name or c.parent_id.wall_user_id.name
                    )
                    if c.parent_id.active
                    else False,
                )
                for c in rows
            ]
        return data

    @api.model
    def _post_message(self, emp, kind, body, submission, recipient=0, value=0):
        self._domain(emp)
        body = (body or "").strip()
        if kind not in ("update", "appreciation") or not 1 <= len(body) <= 2400:
            raise ValidationError(_("Write a message of 1 to 2,400 characters."))
        vals = dict(
            company_id=emp.company_id.id,
            employee_id=emp.id,
            kind=kind,
            body=body,
            submission=token(submission),
        )
        if kind == "appreciation":
            person = (
                self.env["hr.employee"]
                .sudo()
                .search(
                    [
                        ("id", "=", int(recipient or 0)),
                        ("company_id", "=", emp.company_id.id),
                        ("id", "!=", emp.id),
                    ],
                    limit=1,
                )
            )
            if not person:
                raise ValidationError(_("Choose a colleague in your company."))
            vals["recipient_id"] = person.id
            if value:
                val = (
                    self.env["pb.company.value"]
                    .sudo()
                    .search(
                        [
                            ("id", "=", int(value)),
                            ("company_id", "in", [False, emp.company_id.id]),
                        ],
                        limit=1,
                    )
                )
                if not val:
                    raise ValidationError(_("Choose an available company value."))
                vals["value_id"] = val.id
        self.env.cr.execute(
            "SELECT id FROM hr_employee WHERE id=%s FOR UPDATE", [emp.id]
        )
        rows = self.sudo()
        old = rows.search(
            [("employee_id", "=", emp.id), ("submission", "=", vals["submission"])],
            limit=1,
        )
        return (old or rows.create(vals)).id

    @api.model
    def _interact(
        self,
        emp,
        key,
        action,
        hr=False,
        body="",
        parent=0,
        emoji="",
        submission="",
        selected=False,
    ):
        rec = self._visible(emp, key, hr)
        self.env.cr.execute(
            "SELECT id FROM pb_wall_post WHERE id=%s FOR UPDATE", [rec.id]
        )
        fields_map = rec._discussion()
        where = [(k, "=", v) for k, v in fields_map.items()]
        if action == "review" and hr:
            rec.reviewed = bool(selected)
            return
        if emp and emp.user_id.id == self.env.uid:
            actor = {"employee_id": emp.id}
            self.env.cr.execute(
                "SELECT id FROM hr_employee WHERE id=%s FOR UPDATE", [emp.id]
            )
        elif hr:
            actor = {"wall_user_id": self.env.uid}
        else:
            raise AccessError(_("An employee profile is required."))
        actor_domain = [(k, "=", v) for k, v in actor.items()]
        if action == "reply":
            body = body.strip()
            if not 1 <= len(body) <= 2000:
                raise ValidationError(_("Write a reply of 1 to 2,000 characters."))
            model = self.env["pb.me.notice.comment"].sudo()
            parent_rec = (
                model.search(where + [("id", "=", int(parent))], limit=1)
                if parent
                else False
            )
            if parent and not parent_rec:
                raise ValidationError(_("That reply is unavailable."))
            nonce = token(submission)
            if not model.search_count(
                where + actor_domain + [("submission", "=", nonce)]
            ):
                model.create(
                    dict(
                        fields_map,
                        **actor,
                        body=body,
                        parent_id=parent_rec.id if parent_rec else False,
                        submission=nonce,
                    )
                )
        elif action == "reaction" and emoji in dict(REACTIONS):
            model = self.env["pb.me.notice.reaction"].sudo()
            current = model.search(where + actor_domain, limit=1)
            if selected:
                if current:
                    current.emoji = emoji
                else:
                    model.create(dict(fields_map, **actor, emoji=emoji))
            elif current and current.emoji == emoji:
                current.unlink()
        else:
            raise ValidationError(_("Choose a valid wall action."))


class WallComment(models.Model):
    _inherit = "pb.me.notice.comment"
    employee_id = fields.Many2one(required=False)
    wall_user_id = fields.Many2one("res.users", ondelete="cascade", index=True)
    _one_actor = models.Constraint(
        "CHECK (num_nonnulls(employee_id,wall_user_id)=1)", "Choose one author."
    )
    post_id = fields.Many2one(required=False)
    wall_id = fields.Many2one("pb.wall.post", ondelete="cascade", index=True)
    parent_id = fields.Many2one("pb.me.notice.comment", ondelete="set null")
    submission = fields.Char()
    company_id = fields.Many2one(
        "res.company", related=None, compute="_compute_wall_company", store=True
    )
    _one_thread = models.Constraint(
        "CHECK (num_nonnulls(post_id,wall_id)=1)", "Choose one conversation."
    )

    @api.depends("post_id.company_id", "wall_id.company_id")
    def _compute_wall_company(self):
        for rec in self:
            rec.company_id = rec.post_id.company_id or rec.wall_id.company_id

    @api.model_create_multi
    def create(self, vals_list):
        result = super().create(vals_list)
        threads = result.wall_id | self.env["pb.wall.post"].sudo().search(
            [("notice_id", "in", result.post_id.ids)]
        )
        threads.sudo().write({"activity_at": fields.Datetime.now(), "reviewed": False})
        return result


class WallReaction(models.Model):
    _inherit = "pb.me.notice.reaction"
    employee_id = fields.Many2one(required=False)
    wall_user_id = fields.Many2one("res.users", ondelete="cascade", index=True)
    _one_actor = models.Constraint(
        "CHECK (num_nonnulls(employee_id,wall_user_id)=1)", "Choose one author."
    )
    post_id = fields.Many2one(required=False)
    wall_id = fields.Many2one("pb.wall.post", ondelete="cascade", index=True)
    company_id = fields.Many2one(
        "res.company", related=None, compute="_compute_wall_company", store=True
    )
    emoji = fields.Selection(REACTIONS, default="like", required=True)
    _one_thread = models.Constraint(
        "CHECK (num_nonnulls(post_id,wall_id)=1)", "Choose one conversation."
    )
    _hr_notice = models.Constraint(
        "unique(post_id,wall_user_id)", "Choose one reaction per conversation."
    )
    _hr_wall = models.Constraint(
        "unique(wall_id,wall_user_id)", "Choose one reaction per conversation."
    )
    _one_on_wall = models.Constraint(
        "unique(wall_id,employee_id)", "Choose one reaction per conversation."
    )

    @api.depends("post_id.company_id", "wall_id.company_id")
    def _compute_wall_company(self):
        for rec in self:
            rec.company_id = rec.post_id.company_id or rec.wall_id.company_id


class WallNotice(models.Model):
    _inherit = "pb.hr.comm.post"

    def write(self, vals):
        result = super().write(vals)
        if vals.get("state") == "sent":
            self.env["pb.wall.post"]._sync_sent(self)
        return result


class WallCompany(models.Model):
    _inherit = "res.company"
    wall_birthdays = fields.Boolean(
        string="Birthdays on the employee wall", default=True
    )
    wall_anniversaries = fields.Boolean(
        string="Work anniversaries on the employee wall", default=True
    )


class WallEmployee(models.Model):
    _inherit = "hr.employee"
    wall_share_birthday = fields.Boolean(
        string="Share my birthday on the employee wall"
    )
    wall_share_anniversary = fields.Boolean(
        string="Share my anniversary on the employee wall"
    )
