"""One amount grammar for guided forms. The browser gets these same rules.

Each rule captures the grouped whole number and, optionally, a fraction.
The browser sends the original text. Only this module decides what to save.
"""
from decimal import Decimal
import re

from odoo.exceptions import UserError


def money_digits(currency):
    return 0 if currency.name in ('VND', 'IDR') else currency.decimal_places


# A lone dot or comma can look like a thousands group in any decimal currency.
# With both marks, only the last can introduce a fractional part.
_WHOLE = r'([0-9]+|[1-9][0-9]{0,2}(?: [0-9]{3})+)'
_GROUPS = r'([1-9][0-9]{0,2}(?:\.[0-9]{3}){2,}|[1-9][0-9]{0,2}(?:,[0-9]{3}){2,})'
AMOUNT_RULES = {
    'whole': [_WHOLE, _GROUPS, r'([1-9][0-9]{0,2}[.,][0-9]{3})'],
    'decimal': [_WHOLE + r'(?:[.,]([0-9]+))?', _GROUPS,
                r'([1-9][0-9]{0,2}(?:\.[0-9]{3})+),([0-9]+)',
                r'([1-9][0-9]{0,2}(?:,[0-9]{3})+)\.([0-9]+)'],
    # Four or more whole digits cannot be a leading thousands group.
    'ambiguous': r'[0-9]{1,3}[.,][0-9]{3}',
    'maxLength': 64,
    'maxDigits': 12,
}


def money_labels(env):
    return dict(rules=AMOUNT_RULES, ambiguous=env._('Type 1000 or 1000.00.'),
                ambiguousThree=env._('Type 1000 or 1000.000.'),
                invalid=env._('Use up to 12 digits before the decimal mark. Check the decimal places.'),
                positive=env._('Enter an amount above zero.'))


def parse_money(env, raw, digits, *, positive=False):
    messages = money_labels(env)
    if type(raw) in (int, float):
        # A stored number already has a known decimal point, irrespective of language.
        number = Decimal(str(raw))
        if not number.is_finite() or number < 0 or number >= 10**AMOUNT_RULES['maxDigits']:
            raise UserError(messages['invalid'])
        whole, _point, fraction = format(number, 'f').partition('.')
        fraction = fraction.rstrip('0')
    elif isinstance(raw, str) and len(raw) <= AMOUNT_RULES['maxLength']:
        text = raw.replace('\u00a0', ' ').replace('\u202f', ' ').strip(' \t\r\n')
        if digits and re.fullmatch(AMOUNT_RULES['ambiguous'], text):
            raise UserError(messages['ambiguousThree' if digits == 3 else 'ambiguous'])
        for pattern in AMOUNT_RULES['decimal' if digits else 'whole']:
            match = re.fullmatch(pattern, text)
            if match:
                whole = re.sub(r'[^0-9]', '', match[1])
                fraction = match[2] if match.lastindex == 2 else ''
                break
        else:
            raise UserError(messages['invalid'])
        number = Decimal(whole + '.' + fraction)
    else:
        raise UserError(messages['invalid'])
    if len(whole) > AMOUNT_RULES['maxDigits'] or len(fraction) > digits:
        raise UserError(messages['invalid'])
    if positive and not number:
        raise UserError(messages['positive'])
    return float(number)
