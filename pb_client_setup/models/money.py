"""One amount grammar for guided forms. The browser gets these same rules.

Each rule captures the grouped whole number and, optionally, a fraction.
The browser sends the original text. Only this module decides what to save.
"""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from math import isfinite, ulp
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
    'decimal': [r'([1-9][0-9]?(?:,[0-9]{2})+,[0-9]{3})(?:\.([0-9]+))?',
                _WHOLE + r'(?:[.,]([0-9]+))?', _GROUPS,
                r'([1-9][0-9]{0,2}(?:\.[0-9]{3})+),([0-9]+)',
                r'([1-9][0-9]{0,2}(?:,[0-9]{3})+)\.([0-9]+)'],
    # Four or more whole digits cannot be a leading thousands group.
    'ambiguous': r'[1-9][0-9]{0,2}[.,][0-9]{3}',
    'paddedGroup': r'0[0-9]{1,2}[.,][0-9]{3}',
    'zeroGroup': r'0[0-9]{0,2}[ .,][0-9]{3}(?:[ .,][0-9]+)*',
    'maxLength': 64,
    'maxDigits': 12,
}


def money_labels(env):
    return dict(rules=AMOUNT_RULES, ambiguous=env._('Type 1000 or 1000.00.'),
                ambiguousThree=env._('For three decimal places, type 12.3450. For thousands, type 12345.'),
                trailingZeros=env._('Leave out extra zeros after the decimal point. For example, write 12.5 or 12500.'),
                empty=env._('Type an amount.'),
                invalid=env._('Use numbers only, like 500000.'),
                negative=env._('The amount cannot be below zero.'),
                noCents=env._('This currency has no cents. Type a whole amount, like 500000.'),
                decimals=env._('Use at most %(digits)s decimal places.'),
                oneDecimal=env._('Use at most 1 decimal place.'),
                large=env._('This amount is too large.'),
                positive=env._('Enter an amount above zero.'))


def parse_money(env, raw, digits, *, positive=False, history=False):
    messages = money_labels(env)
    if type(raw) in (int, float):
        # Numeric cells have no ambiguous punctuation. Round once, without
        # treating binary floating-point noise as digits typed by a person.
        number = Decimal(str(raw))
        if not number.is_finite():
            raise UserError(messages['invalid'])
        if number < 0:
            raise UserError(messages['negative'])
        with localcontext() as context:
            context.prec = max(context.prec, number.adjusted() + digits + 2)
            rounded = number.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
        if not history or (type(raw) is float and abs(float(rounded) - raw) <= 2 * ulp(raw)):
            number = rounded
    elif isinstance(raw, str):
        if len(raw) > AMOUNT_RULES['maxLength']:
            raise UserError(messages['large'])
        text = raw.replace('\u00a0', ' ').replace('\u202f', ' ').strip(' \t\r\n')
        if not text:
            raise UserError(messages['empty'])
        if text.startswith(('-', '−')):
            raise UserError(messages['negative'])
        # Past spreadsheets used to store Python's text form of a number.
        # Accept scientific notation only there, never in a typed limit.
        if history and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+', text):
            return parse_money(env, float(text), digits, history=True, positive=positive)
        if digits == 3 and re.fullmatch(AMOUNT_RULES['paddedGroup'], text):
            raise UserError(messages['ambiguousThree'])
        machine = history and re.fullmatch(r'(?:0|[1-9][0-9]*)\.([0-9]+)', text)
        if machine:
            tail = machine[1]
            if not digits and len(tail) == 3 and tail != '000':
                # The released file could mean a fraction or a thousands group.
                raise UserError(messages['noCents'])
            if len(tail) >= 3 and tail.endswith('0') and (digits or tail != '000'):
                # A float would not have kept this padding. Never guess a
                # decimal from an ambiguous group in an old spreadsheet.
                # The typed three-decimal hint suggests a trailing zero,
                # which is precisely what an old file cannot use here.
                raise UserError(messages['trailingZeros' if digits else 'noCents'])
            if len(tail) != 3 or digits:
                return parse_money(env, float(text), digits, history=True, positive=positive)
        if digits and re.fullmatch(AMOUNT_RULES['ambiguous'], text):
            raise UserError(messages['ambiguousThree' if digits == 3 else 'ambiguous'])
        if not digits and re.fullmatch(AMOUNT_RULES['zeroGroup'], text):
            raise UserError(messages['noCents'])
        # In a whole-unit currency try thousands first, then recognise a
        # fractional amount so the refusal explains why it cannot be used.
        patterns = ([] if digits else AMOUNT_RULES['whole']) + AMOUNT_RULES['decimal']
        for pattern in patterns:
            match = re.fullmatch(pattern, text)
            if match:
                whole = re.sub(r'[^0-9]', '', match[1])
                fraction = match[2] if match.lastindex == 2 else ''
                break
        else:
            raise UserError(messages['invalid'])
        number = Decimal(whole + '.' + fraction)
        if not history and len(whole) > AMOUNT_RULES['maxDigits']:
            raise UserError(messages['large'])
        if not digits and re.fullmatch('0{1,2}', fraction):
            fraction = ''
        if digits == 3 and len(fraction) == 4 and fraction.endswith('0'):
            fraction = fraction[:-1]
        if len(fraction) > digits:
            if not digits:
                raise UserError(messages['noCents'])
            if digits == 1:
                raise UserError(messages['oneDecimal'])
            raise UserError(messages['decimals'] % {'digits': digits})
    elif raw is None:
        raise UserError(messages['empty'])
    else:
        raise UserError(messages['invalid'])
    if not isfinite(float(number)):
        raise UserError(messages['large'])
    if positive and not number:
        raise UserError(messages['positive'])
    return float(number)
