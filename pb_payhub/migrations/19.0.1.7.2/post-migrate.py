"""Add Payroll Officer to the existing Payroll entry once, after the XML load."""
from odoo import SUPERUSER_ID, Command, api


def migrate(cr, version):
    if not version:
        return
    # biz_access marked all existing entries as customised in 19.0.1.5.0.
    # Its install-mode write ignores groups_id on those entries. Use a normal
    # write here without clearing that protection for subsequent upgrades.
    env = api.Environment(cr, SUPERUSER_ID, {})
    item = env.ref('pb_payhub.item_pay_run')
    legacy = env.ref('om_hr_payroll.group_hr_payroll_user')
    officer = env.ref('pb_hr_payroll_base.group_payroll_base_officer')
    # Leave entries where an administrator removed the old payroll gate alone.
    if legacy in item.groups_id and officer not in item.groups_id:
        item.write({'groups_id': [Command.link(officer.id)]})
