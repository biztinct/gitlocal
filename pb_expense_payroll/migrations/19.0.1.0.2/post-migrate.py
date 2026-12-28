"""Match the Settings card without replacing a locally edited title."""
from xml.etree import ElementTree

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    action = database.ref('pb_expense_payroll.action_pb_expense_pay_setup')
    view = database.ref('pb_expense_payroll.pb_expense_pay_setup_view_form')
    active = dict(database['res.lang'].get_installed())
    for lang, old, new in [
            ('vi_VN', 'Cách trả yêu cầu hoàn tiền', 'Cách chi trả'),
            ('id_ID', 'Cara klaim dibayar', 'Cara pembayaran klaim')]:
        if lang not in active:
            continue
        if action.with_context(lang=lang).name == old:
            action.update_field_translations('name', {lang: new})
        root = ElementTree.fromstring(view.with_context(lang=lang).arch_db)
        if root.get('string') == old:
            view.update_field_translations('arch_db', {lang: {'How claims are paid': new}})
