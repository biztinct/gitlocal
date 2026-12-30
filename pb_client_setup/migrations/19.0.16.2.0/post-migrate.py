"""Also revisit answers on sites that have already run the first upgrade."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade
from odoo.addons.pb_client_setup.question_wording import reopen_legacy_company_answers


def migrate(cr, version):
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    if version:
        reopen_legacy_company_answers(api.Environment(cr, SUPERUSER_ID, {}))
