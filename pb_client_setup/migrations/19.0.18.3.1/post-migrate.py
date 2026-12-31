"""Older sites marked even the stock administrator-only menu as customised."""
from odoo import Command, SUPERUSER_ID, api
from odoo.addons.biz_access.models.role_assignments import INTERNAL


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    item = env.ref('pb_client_setup.item_setup_plan')
    if (item.active and item.access_customized and not item.role_ids
            and item.groups_id == env.ref('base.group_system')):
        # Keep the existing lock, message and all current users unchanged.
        item.with_context(_pb_access_internal=INTERNAL).write({
            'groups_id': [Command.link(env.ref('pb_client_setup.group_cs_' + level).id)
                          for level in ('viewer', 'manager')]})
