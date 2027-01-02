# -*- coding: utf-8 -*-
"""APPROVALS P8 — "HR lead" accepts several people; any one of them decides.

`data/roles.xml` is `noupdate`, so the flag is set here, once, together with
each row's group filled from its current holder (`make_hr_lead_a_group`, which
says why nothing changes for anybody until an administrator adds a person, and
why a stored backup is kept but no longer used). Idempotent. The counts go to
the log so the release note can name them per database.
"""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.pb_approval_config.models.hr_lead_pool import (
    make_hr_lead_a_group,
)

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    counts = make_hr_lead_a_group(env)
    _logger.info('pb_approval_config: HR lead is a group now — flag set %s, '
                 '%s row(s), %s filled from their holder, %s active row(s) '
                 'carry a backup the group will not use',
                 counts['flag_set'], counts['rows'], counts['filled'],
                 counts['with_backup'])
