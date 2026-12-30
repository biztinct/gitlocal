"""Replace stock translations only. Keep each company's own wording."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.question_wording import stock_wording


def migrate(cr, version):
    if not version:
        return
    db = api.Environment(cr, SUPERUSER_ID, {})
    question = db.ref('pb_client_setup.q_hi_01')
    active = set(dict(db['res.lang'].get_installed()))
    cr.execute('SELECT * FROM pg_temp.cs_hiring_term_copy')
    previous = cr.dictfetchone()
    if previous:
        for field, words in stock_wording()['q_hi_01'].items():
            changes = {}
            for lang, old in (previous[field] or {}).items():
                if old and lang in active:
                    versions = words.get(lang, ())
                    changes[lang] = versions[-1] if old in versions else old
            if changes:
                question.update_field_translations(field, changes)
    cr.execute('DROP TABLE pg_temp.cs_hiring_term_copy')
