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


def _current_company_answer(pack, value):
    # Compare structure only. No permissions, live settings or translated
    # choices can turn an earlier, valid submission back into a draft.
    if not pack or not isinstance(value, dict) or set(value) != set(pack.fields):
        return False
    if 'rows' not in value:
        return True
    rows = value['rows']
    shapes = [set(pack.columns)]
    if pack.name == 'trip_cost_types':
        shapes.append(set(pack.columns) - {'rename'})  # Earlier submitted rows.
    return isinstance(rows, list) and bool(rows) and all(
        isinstance(row, dict) and set(row) in shapes for row in rows)


def reopen_legacy_company_answers(database):
    from .models.reading import _LOCAL_COMPANY
    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', _LOCAL_COMPANY), ('state', '=', 'answered')])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in decisions}
    for answer in answers:
        if (answer.id, answer.revision) in decided:
            continue
        if not _current_company_answer(answer.question_id._pack(), answer.value):
            answer.write({'state': 'talk' if answer.file_ids or answer.clarification else 'open'})
