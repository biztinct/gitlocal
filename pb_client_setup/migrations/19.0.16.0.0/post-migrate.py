"""Preserve old submissions as history. Never infer a new instruction from a file."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade
from odoo.addons.pb_client_setup.question_wording import refresh_wording, reopen_legacy_company_answers, stock_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    active = {'en_US', *dict(database['res.lang'].get_installed())}
    cr.execute("SELECT to_regclass('pg_temp.cs_company_copy')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pg_temp.cs_company_copy")
        for old in cr.dictfetchall():
            question = database.ref('pb_client_setup.' + old['key'])
            for field, translations in stock_wording().get(old['key'], {}).items():
                custom = {lang: value for lang, value in (old[field] or {}).items()
                          if lang in active and value and value not in translations.get(lang, ())}
                if custom:
                    question.update_field_translations(field, custom)
        cr.execute("DROP TABLE pg_temp.cs_company_copy")
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    reopen_legacy_company_answers(database)
