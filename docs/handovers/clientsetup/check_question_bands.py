"""Check every catalogue question against the self-service band decisions."""

import json
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / 'pb_client_setup' / 'data'


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def main():
    expected = json.loads((HERE / 'selfserve_question_bands.json').read_text(encoding='utf-8'),
                          object_pairs_hook=unique_keys)
    seen = set()
    errors = []
    for name in ('questions.xml', 'more_questions.xml'):
        for record in ElementTree.parse(DATA / name).iterfind(".//record[@model='pb.cs.question']"):
            key = record.findtext("field[@name='bank_key']")
            if not key or key not in expected or key in seen:
                errors.append(f"{name} {record.get('id')}: missing, unknown or duplicate key {key!r}")
                continue
            seen.add(key)
            item = expected[key]
            for field, value in [('bank_key', key), ('band', item['band']), ('fill_source', item['source'])]:
                nodes = record.findall(f"field[@name='{field}']")
                attrs = {'name': field} if value else {'name': field, 'eval': 'False'}
                if len(nodes) != 1 or nodes[0].attrib != attrs or (nodes[0].text or '') != value:
                    errors.append(f'{name} {key}: expected {field} = {value!r}')
    errors.extend(f'{key}: missing from XML' for key in sorted(expected.keys() - seen))
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'All {len(seen)} questions match their bands and sources.')


if __name__ == '__main__':
    main()
