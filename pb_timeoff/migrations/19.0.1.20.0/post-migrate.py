"""TIMEOFF2 P4: give every calendar, holiday row and import batch its country
of work, by plain SQL (see ``pb.holidays._pb_backfill_countries``). Logs one
line per calendar and a summary line; idempotent."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['pb.holidays']._pb_backfill_countries()
