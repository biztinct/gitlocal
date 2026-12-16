# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3: the "Leave" pill of the My work menu read "Rời" (to depart) in
Vietnamese on databases that already had a translation stored. An upgrade
keeps stored page translations, so set this ONE term of this ONE menu to
"Nghỉ phép". Other uses of the word are not touched. (The stored term is
the pill's whole label, "<span>Leave</span>".)"""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if not env['res.lang']._lang_get('vi_VN'):
        return
    view = env.ref('pb_ess_workforce.work_nav', raise_if_not_found=False)
    if view:
        view.update_field_translations('arch_db', {'vi_VN': {'<span>Leave</span>': '<span>Nghỉ phép</span>'}})
