"""Match the Settings card without replacing a locally edited title."""
from xml.etree import ElementTree

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    action = database.ref('pb_expense_allowance.action_pb_expense_allowance')
    view = database.ref('pb_expense_allowance.pb_expense_allowance_view_list')
    active = dict(database['res.lang'].get_installed())
    for lang, old, new in [
            ('vi_VN', 'Hạn mức hoàn tiền năm', 'Hạn mức chi trả hằng năm')]:
        if lang not in active:
            continue
        if action.with_context(lang=lang).name == old:
            action.update_field_translations('name', {lang: new})
        root = ElementTree.fromstring(view.with_context(lang=lang).arch_db)
        if root.get('string') == old:
            view.update_field_translations('arch_db', {lang: {'Yearly claim limits': new}})
