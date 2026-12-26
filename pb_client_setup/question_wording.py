"""Stock wording from the guided question catalogues, oldest first.

Keep the previous headings for identifying stale submissions. The last entry
for each language is the replacement. Never overwrite locally edited copy.
"""
from functools import lru_cache
import json
from pathlib import Path


@lru_cache(maxsize=1)
def stock_wording():
    return json.loads((Path(__file__).parent / 'migrations/question_wording.json').read_text(encoding='utf8'))


def refresh_wording(database):
    languages = set(database['res.lang'].search([]).mapped('code'))
    for key, fields in stock_wording().items():
        question = database.ref('pb_client_setup.' + key, raise_if_not_found=False)
        if not question:
            continue
        for field, translations in fields.items():
            changes = {lang: versions[-1] for lang, versions in translations.items()
                       if lang in languages and question.with_context(lang=lang)[field] in versions[:-1]}
            if changes:
                question.update_field_translations(field, changes)
