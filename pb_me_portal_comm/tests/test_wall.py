from datetime import timedelta
from uuid import uuid4

from odoo import fields
from odoo.tests import TransactionCase, tagged
from odoo.addons.pb_me_portal.tests.test_portal_accounts import _make_share


@tagged("post_install", "-at_install")
class TestEmployeeWall(TransactionCase):
    def test_publish_snapshot_and_social_history(self):
        employee, emp = _make_share(
            self.env, "test-wall-person", "Wall person", str(uuid4())
        )
        emp.work_email = False
        post = self.env["pb.hr.comm.post"].create(
            {
                "subject": "Wall event",
                "body_html": "<p>Team workshop</p>",
                "wall_only": True,
                "wall_kind": "event",
                "wall_date": fields.Date.today(),
                "send_at": fields.Datetime.now() - timedelta(seconds=1),
            }
        )
        post._hc_ready_to_schedule()
        post._hc_move("scheduled")
        job = self.env["pb.hr.comm.automation"]
        job._publish_wall(post)
        self.assertFalse(job._publish_wall(post))
        walls = self.env["pb.wall.post"].with_user(employee)
        row = walls.sudo().search([("notice_id", "=", post.id)])
        self.assertTrue(walls._visible(emp, row.id))
        self.assertFalse(post.delivery_ids.mail_id)
        submission = str(uuid4())
        walls._interact(
            emp, row.id, "reply", body="See you there", submission=submission
        )
        walls._interact(
            emp, row.id, "reply", body="See you there", submission=submission
        )
        self.assertEqual(row._card(emp, True)["count"], 1)
        walls._interact(emp, row.id, "reaction", emoji="applaud", selected=True)
        self.assertEqual(row._card(emp)["reactions"], {"applaud": 1})
        self.assertEqual(
            self.env["pb.me.notices"]
            .with_user(employee)
            .get_my_notice(emp, post.id)["comments"][0]["body"],
            "See you there",
        )

    def test_retry_keeps_one_employee_post(self):
        user, emp = _make_share(
            self.env, "test-wall-compose", "Wall colleague", str(uuid4())
        )
        walls = self.env["pb.wall.post"].with_user(user)
        key = str(uuid4())
        first = walls._post_message(emp, "update", "Team update", key)
        self.assertEqual(first, walls._post_message(emp, "update", "Team update", key))
