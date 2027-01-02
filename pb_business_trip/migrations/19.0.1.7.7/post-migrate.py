"""Match the Settings card without replacing a locally edited title."""
from xml.etree import ElementTree

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    action = database.ref('pb_business_trip.action_pb_trip_expense_category')
    view = database.ref('pb_business_trip.view_pb_trip_expense_category_list')
    active = dict(database['res.lang'].get_installed())
    for lang, old, new in [
            ('vi_VN', 'Hạng mục chi phí chuyến đi', 'Danh mục chi phí công tác')]:
        if lang not in active:
            continue
        if action.with_context(lang=lang).name == old:
            action.update_field_translations('name', {lang: new})
        root = ElementTree.fromstring(view.with_context(lang=lang).arch_db)
        if root.get('string') == 'Danh mục chi phí':
            view.update_field_translations('arch_db', {lang: {'Expense Categories': new}})
