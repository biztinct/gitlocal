"""Passive text for the role reader and the candidate's outgoing mail."""
import re
from html import unescape
from urllib.parse import unquote, urlsplit

from babel.core import get_global
from lxml import etree, html

from odoo.tools.misc import format_datetime


def _fragment(source):
    root = html.fragment_fromstring(str(source or ''), create_parent='div')
    # Removing a comment with parent.remove() would lose the following text.
    etree.strip_elements(root, etree.Comment, etree.ProcessingInstruction,
                         'script', 'style', 'iframe', 'object', 'template', 'svg',
                         'math', 'head', 'form', 'noscript', with_tail=False)
    return root


def _safe_href(value):
    if not value or re.search(r'[\x00-\x20\x7f]', value):
        return False
    try:
        parts = urlsplit(value)
        return ((parts.scheme in ('https', 'http') and bool(parts.hostname))
                or (parts.scheme == 'mailto' and bool(parts.path)))
    except ValueError:
        return False


def job_description(req):
    # The role has passed its read rule. Requesters need not have JD rights.
    # Never follow a current-version pointer belonging to a different role.
    req = req.sudo()
    versions = req.jd_ids
    current = versions & req.jd_current_id
    jd = current or versions.sorted(lambda j: (j.version, j.id), reverse=True)[:1]
    if not jd:
        return False
    root = _fragment(jd.body)
    allowed = set(('p div span strong b i em u s br h1 h2 h3 h4 h5 h6 ul ol li '
                   'blockquote pre table thead tbody tfoot tr th td caption').split())
    for node in list(root.iterdescendants()):
        href = (node.get('href') or '').strip()
        node.attrib.clear()
        if node.tag == 'a' and _safe_href(href):
            node.attrib.update({'href': href, 'target': '_blank', 'rel': 'noopener noreferrer'})
        elif node.tag not in allowed:
            node.drop_tag()
        elif node.tag == 'table':
            # Only this generated wrapper can scroll. Never keep source classes.
            wrapper = html.Element('div', {'class': 'pbhr-description-table', 'tabindex': '0'})
            node.addprevious(wrapper)
            wrapper.tail, node.tail = node.tail, None
            wrapper.append(node)
    text = ' '.join(' '.join(root.itertext()).split()).casefold()
    continuous = ' '.join(root.text_content().split()).casefold()
    if not text:
        return False
    requirements = (req.requirements or '').strip()
    check = ' '.join(requirements.split()).casefold()
    return {
        'title': jd.title or req.title, 'version': jd.version,
        'body': html.tostring(root, encoding='unicode', method='html'),
        'current': bool(current), 'final': jd.state == 'final',
        'since': format_datetime(req.env, jd.approved_on, dt_format='d MMM y') if current else '',
        'requirements': '' if check in text or check in continuous else requirements,
    }


# Compare decoded copies only. Percent signs and HTML entities in subjects
# and ordinary prose must not be interpreted as encoded URLs.
_URL = re.compile(
    r'(?i)(?:\b(?:mailto|tel):|\bhttps?(?:://|%3a%2f%2f)|www\.|//|(?:/|%2f)(?:hiring|join)(?:/|%2f)|'
    r"""\b[\w.-]+\.[a-z]{2,}[/?]|[/?][^\s<>?"']*\?[\w-]*token=)[^\s<>"']+""")
_PRIVATE = re.compile(r'/(hiring/(?:o|d|book|l|b|w|f|r|j)|join)/([\w-]+)')
_TOKEN = re.compile(r'(?i)(?:[?&#](?:[\w-]*token|signature|sig|auth|key|code|secret)=|/token/)([^&#/\s]+)')
# Match the separators in the original string, including a literal entity
# in a plain subject. Never normalise the displayed text just to find a code.
_SPACE = r'(?:[^\S\r\n]|&nbsp;)'
_DIGITS = (
    r'(?!(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}-\d{1,2}-\d{4})\b)'
    rf'(?!\d{{1,3}}(?:{_SPACE}\d{{3}}){{2,}}\b)'
    rf'\d(?:(?:{_SPACE}|-)?\d){{3,7}}'
)
_VALUE = rf'(?:{_DIGITS}|(?=[A-Za-z0-9]*[A-Za-z])(?=[A-Za-z0-9]*\d)[A-Za-z0-9]+)'
_CODE = re.compile(
    r'(?i)(?<!postal )(?<!zip )\b(?:otp|pin|code|passcode|mã(?: xác minh| xác nhận| bảo mật| otp)?(?: của bạn)?|'
    r'kode(?: verifikasi| keamanan| otp)?(?: anda)?)\b'
    rf'(?=[:\s]|&nbsp;)(?:{_SPACE}*(?:is|là|adalah|yaitu)\b)?(?:{_SPACE}*:)?'
    rf'(?:\s|&nbsp;)*(?P<value>{_VALUE})(?![\w-]|(?:{_SPACE}|[.,:/])\d)')
_CURRENCY = re.compile(rf'{_SPACE}+([A-Z]{{3}})\b')
_ALONE = re.compile(rf'(?im)^{_SPACE}*(?P<value>{_VALUE}){_SPACE}*$')


# The three stock joining-code subjects. Joining normally deletes these
# messages. Recognise an older retained copy without guessing from numbers.
_CODE_SUBJECT = re.compile(
    rf'(?i)(?:({_VALUE}) is your code|(?:mã của bạn là|kode anda adalah) ({_VALUE}))[.!]?')


def mail_text(subject, body, marker, tokens=(), *, code_email=False):
    """Plain display text and internal evidence for private-link checks."""
    root = _fragment(body)
    subject = re.sub(r'(?is)<code\b[^>]*>.*?(?:</code\s*>|$)', '••••', str(subject or ''))
    code_subject = _CODE_SUBJECT.fullmatch(subject.strip())
    code_email = code_email or bool(code_subject)
    known = {token for token in tokens if token}
    links = set()
    if code_email:
        # A historical one-time code cannot be safely queued a second time.
        links.add(('code', ''))

    def private(value):
        decoded = unquote(unescape(value))
        paths = _PRIVATE.findall(decoded)
        links.update(paths)
        keys = _TOKEN.findall(decoded)
        known.update(token for _, token in paths)
        known.update(keys)
        if keys and not paths:
            # No validator for a third-party secret. Do not offer a retry.
            links.add(('unknown', ''))
        return bool(paths or keys or any(
            token in decoded and (len(token) >= 12 or re.search(r'(?<!\w)' + re.escape(token) + r'(?!\w)', decoded))
            for token in known))

    for code in root.iter('code'):
        code.clear(keep_tail=True)
        code.text = '••••'
    for anchor in root.iter('a'):
        target = anchor.get('href') or ''
        if private(target) and not any(private(m[0]) for m in _URL.finditer(anchor.text_content())):
            anchor.tail = ' ' + marker + (anchor.tail or '')
    for node in root.iter('p', 'br', 'div', 'li', 'tr', 'td', 'th', 'pre', 'h1', 'h2', 'h3'):
        if node is root:
            continue
        if node.tag != 'br' and node.getprevious() is None and node.getparent().text:
            node.getparent().text += '\n'
        node.tail = '\n' + (node.tail or '')
    plain = root.text_content()
    for match in _URL.finditer(subject + '\n' + plain):
        private(match[0])

    def hide(match):
        currency = _CURRENCY.match(match.string, match.end('value'))
        if currency and currency[1] in get_global('all_currencies'):
            return match[0]
        return match[0][:match.start('value') - match.start()] + '••••'

    def clean(value):
        value = _URL.sub(lambda m: marker if private(m[0]) else m[0], value)
        for secret in sorted(known, key=len, reverse=True):
            if len(secret) >= 12:
                value = value.replace(secret, marker)
            else:
                value = re.sub(r'(?<!\w)' + re.escape(secret) + r'(?!\w)', lambda _: marker, value)
        if code_subject:
            code = code_subject[1] or code_subject[2]
            value = re.sub(r'(?<!\w)' + re.escape(code) + r'(?!\w)', '••••', value)
        value = _CODE.sub(hide, value)
        return _ALONE.sub(hide, value) if code_email else value

    return clean(subject), clean(plain.strip()), links
