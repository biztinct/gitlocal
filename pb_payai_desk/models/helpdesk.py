# -*- coding: utf-8 -*-
"""The one way the support note leaves the Desk: into a Helpdesk ticket.

`pb.desk` asks on the server while a ticket is made. The case number comes from
the browser and proves nothing; `_support_note` answers only for the person's
own case. Showing it to the support team alone is the Helpdesk's own rule (D8).
"""
from odoo import models


class Desk(models.AbstractModel):
    _inherit = 'pb.desk'

    def _desk_support_note(self, case_id, uid):
        parent = getattr(super(), '_desk_support_note', None)
        other = parent(case_id, uid) if parent else {}
        return self.env['payai.desk']._support_note(case_id, uid) or other or {}
