"""Translate only existing product rows whose English still matches the seed."""

import logging

from odoo import SUPERUSER_ID, api
from odoo.addons.pb_hiring.models.joining_p6 import DEFAULT_PREJOIN
from odoo.addons.pb_hiring.models.scorecards_p5 import SEEDS
from odoo.addons.pb_hiring.models.seed_translations import fill_fields, fill_xml_seed_translations, fill_shared_templates

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'en_US'})
    changed = 0
    for key, name, _, _, _, intro, parts in SEEDS:
        for card in env['pb.hiring.scorecard'].search([('seed_key', '=', key)]):
            changed += card._translate_seed(name, intro, parts)
    for _, kind, title, _, _ in DEFAULT_PREJOIN:
        rows = env['pb.hiring.prejoin.template'].search([('kind', '=', kind), ('title', '=', title)])
        for row in rows:
            changed += fill_fields(row, {'title': title})
    changed += fill_shared_templates(env)
    fill_xml_seed_translations(env)
    params = env['ir.config_parameter']
    key = 'pb_hiring.seed_translation_rows_2_41_0'
    if params.get_param(key) is False:
        params.set_param(key, str(changed))
    _logger.info('Hiring seed translations filled on %d rows during post-migration', changed)
