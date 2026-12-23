"""Update English defaults that noupdate protects, after all modules are loaded."""
import logging
import re

from lxml import etree

from odoo import SUPERUSER_ID, api
from odoo.tools import file_open

_logger = logging.getLogger(__name__)

# Only shipped records. Never touch copies, issued letters or employee history.
FILES = (
    'pb_approval_config/data/processes.xml',
    'pb_contract_rules/data/contract_rule_data.xml',
    'pb_doc_contracts/data/contract_templates.xml',
    'pb_lifecycle/data/journey_template_data.xml',
    'pb_probation/data/letter_template_data.xml',
    'pb_probation/data/mail_template_data.xml',
    'pb_probation/data/probation_policy_data.xml',
    'pb_probation/data/training_data.xml',
    'pb_training/data/mail_template_assignments.xml',
)
FIELDS = {'subject', 'body_html', 'description', 'note', 'counts_note'}


def _rename(text):
    text = text.replace('A trial (probation) agreement', 'A probation agreement')
    text = text.replace('a trial or improvement period', 'a probation or improvement period')
    return re.sub(r'\b[Tt]rial(?=\s+periods?\b)',
                  lambda m: 'Probation' if m[0] == 'Trial' else 'probation', text)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {'lang': 'en_US', 'tracking_disable': True})
    installed = set(env['ir.module.module'].search([('state', 'in', ['installed', 'to upgrade'])]).mapped('name'))
    for path in FILES:
        module = path.split('/')[0]
        if module not in installed:
            continue
        with file_open(path, 'rb') as source:
            root = etree.parse(source)
        for node in root.iter('record'):
            xmlid = module + '.' + node.get('id')
            record = env.ref(xmlid, raise_if_not_found=False)
            if not record or record._name != node.get('model') or not record.exists():
                continue
            values = {}
            for field in node.findall('field'):
                name = field.get('name')
                if name not in FIELDS or name not in record._fields:
                    continue
                current = str(record[name] or '')
                updated = _rename(current)
                if current == updated:
                    continue
                # Compare the entire result with the shipped field, using the
                # same HTML serialization and sanitization as an XML import.
                default = field.text or ''
                if field.get('type') == 'html':
                    default = ''.join(etree.tostring(child, method='html', encoding='unicode')
                                      for child in field)
                    default = record._fields[name].convert_to_cache(default, record)
                if updated.strip() != str(default).strip():
                    _logger.info('Kept custom wording on %s.%s', xmlid, name)
                    continue
                values[name] = updated
            if values:
                record.write(values)
                _logger.info('Updated standard probation wording on %s', xmlid)
