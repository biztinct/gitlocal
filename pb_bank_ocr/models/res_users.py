# -*- coding: utf-8 -*-
"""BANKOWN — a login never changes a bank account through its own user record.

The base system lets every login write `employee_bank_account_ids` on itself,
and does it as superuser: the change then skips the bank change request and the
second person, and can name an account that is not theirs. Taking the field off
the list leaves HR, who may write users, exactly as before.
"""
from odoo import _, models
from odoo.exceptions import AccessError

BANK_FIELD = 'employee_bank_account_ids'


class ResUsers(models.Model):
    _inherit = 'res.users'

    @property
    def SELF_WRITEABLE_FIELDS(self):
        return [f for f in super().SELF_WRITEABLE_FIELDS if f != BANK_FIELD]

    def write(self, vals):
        """A login writing its own record is served as superuser. A command
        that carries further commands inside it (a new tag that also edits an
        employee, say) would reach other people's records that way: refuse."""
        if not self.env.su and self == self.env.user and vals:
            own = set(self.SELF_WRITEABLE_FIELDS)
            for name, value in vals.items():
                if name in own and _nested(value):
                    raise AccessError(_(
                        "This change is not allowed from your own account. "
                        "Nothing was saved."))
        return super().write(vals)


def _nested(value):
    """True when an x2many command list holds values that are commands too."""
    if not isinstance(value, (list, tuple)):
        return False
    for command in value:
        if (isinstance(command, (list, tuple)) and len(command) == 3
                and isinstance(command[2], dict)
                and any(isinstance(v, (list, tuple)) for v in command[2].values())):
            return True
    return False
