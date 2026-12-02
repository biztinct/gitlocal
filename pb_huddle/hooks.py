from odoo import _
from odoo.exceptions import UserError
from odoo.tools import config


def pre_init_hook(env):
    database = env.cr.dbname
    # Automated tests install on disposable local clones. The named tenant
    # databases are always excluded, including when a test runner is active.
    if database in {'payobook_template', 'p0clone', 'rize', 'sudima', 'abm'} or (
        database != 'payobook' and not config['test_enable']
    ):
        raise UserError(_('Huddle is available only on the Payobook team database.'))
