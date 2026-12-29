"""Locale-independent formatting shared by all outputs."""
from decimal import Decimal, ROUND_HALF_UP, localcontext

SYMBOLS = {'USD': '$', 'AUD': 'A$', 'SGD': 'S$', 'IDR': 'Rp'}
FORMATS = ('text', 'integer', 'number', 'decimal', 'percent', 'money')


def format_value(value, spec, lang='en_US'):
    if value is None:
        return '—'
    kind = spec.get('format', spec.get('type', 'number'))
    if kind == 'text':
        return str(value)
    currency = spec.get('currency', '')
    places = spec.get('decimals', {'integer': 0, 'percent': 1,
                                   'money': 0 if currency == 'VND' else 2}.get(kind, 2))
    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP
        amount = Decimal(str(value))
        ctx.prec = max(32, len(amount.as_tuple().digits) + 3)
        if kind == 'percent':
            amount *= 100
        number = f'{abs(amount):,.{places}f}'
    sign = '−' if amount < 0 and any(c in '123456789' for c in number) else ''
    if lang[:2].lower() in ('vi', 'id'):
        number = number.translate(str.maketrans('.,', ',.'))
    if kind == 'money':
        if currency == 'VND':
            number += ' ₫'
        else:
            number = SYMBOLS.get(currency, currency + ' ' if currency else '') + number
    if kind == 'percent':
        number += '%'
    return sign + number


def short_number(value, lang='en_US'):
    """Keep quarter steps exact and promote the unit before rounding to 1000."""
    amount = Decimal(str(value))
    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP
        for power, suffix in ((12, 'T'), (9, 'B'), (6, 'M'), (3, 'K'), (0, '')):
            scaled = amount.scaleb(-power)
            if abs(scaled) >= Decimal('0.99995') or not power:
                break
        text = f'{scaled:.2f}'.rstrip('0').rstrip('.')
        if amount and text in ('0', '-0'):
            mantissa, exponent = f'{amount:.2E}'.split('E')
            text = mantissa.rstrip('0').rstrip('.') + 'E' + exponent
    if lang[:2] in ('vi', 'id'):
        text = text.replace('.', ',')
    return text.replace('-', '−') + suffix


def figure_text(doc, id):
    figure = doc['figures'][id]
    return format_value(figure['value'], figure, doc['meta'].get('lang', 'en_US'))
