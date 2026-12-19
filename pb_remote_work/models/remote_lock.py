# -*- coding: utf-8 -*-
"""PORTAL3 P4 — one row per person that every send changes.

Odoo runs each request in REPEATABLE READ. A ``SELECT ... FOR UPDATE``
taken after the transaction's snapshot only makes a second send wait: once
the first commits, the second carries on with its OLD snapshot and does not
see the first request, so the limits can be beaten by sending at the same
moment. An UPDATE (or an INSERT that meets the other one's new row) of a row
another transaction changed after our snapshot fails instead with a
serialization error, which Odoo's request loop rolls back and replays in
full; the replay sees the first request and counts it.

The row is written with raw SQL only (``pb.me.remote._rw_lock``); nobody
reads it from a screen. It never touches ``hr_employee``."""

from odoo import fields, models


class PbRemoteSendLock(models.Model):
    _name = 'pb.remote.send.lock'
    _description = 'Remote work: one send at a time per person'
    _log_access = False

    employee_id = fields.Many2one('hr.employee', required=True, ondelete='cascade')
    sends = fields.Integer(default=0)

    _employee_uniq = models.UniqueIndex('(employee_id)')
