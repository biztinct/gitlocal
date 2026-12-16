"""Passive text for the role reader and the candidate's outgoing mail."""
import re
from html import unescape
from urllib.parse import unquote

from lxml import html

from odoo.tools.misc import format_datetime


def _fragment(source):
    root = html.fragment_fromstring(str(source or ''), create_parent='div')
    for node in root.xpath('//script|//style|//iframe|//object|//template|//svg|//math|//head|//form|//noscript'):
        node.drop_tree()
    return root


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
    # Keep only prose structure. No event handlers, URLs, styles or embeds.
    allowed = set('p div span strong b i em u s br h1 h2 h3 h4 h5 h6 ul ol li blockquote pre'.split())
    for node in list(root.iterdescendants()):
        if not isinstance(node.tag, str):
            node.getparent().remove(node)
        elif node.tag not in allowed:
            node.drop_tag()
        else:
            node.attrib.clear()
    text = ' '.join(' '.join(root.itertext()).split()).casefold()
    continuous = ' '.join(root.text_content().split()).casefold()
    if not text:
        return False
    requirements = (req.requirements or '').strip()
    check = ' '.join(requirements.split()).casefold()
    return {
        'title': jd.title or req.title, 'version': jd.version,
        'body': html.tostring(root, encoding='unicode', method='html'),
        'current': bool(current),
        'since': format_datetime(req.env, jd.approved_on, dt_format='d MMM y') if current else '',
        'requirements': '' if check in text or check in continuous else requirements,
    }


# Candidate templates repeat the button URL in plain text, sometimes in the
# subject. Never return the original HTML, even when the link is no longer live.
_URL = re.compile(
    r'(?i)(?:\b[a-z][a-z0-9+.-]*://|mailto:|tel:|www\.|//|/(?:hiring|join)/|'
    r"""\b[\w.-]+\.[a-z]{2,}/)[^\s<>"']+""")
_DIGITS = re.compile(r'(?<!\w)\d(?:[\s-]?\d){5,7}(?!\w)')
_CODE = re.compile(
    r'(?i)\b(?:otp|pin|code|passcode|password|token|mã(?: xác minh)?|kode)\b\s*'
    r'(?:(?:(?:is|là|adalah)\s*[:=]?|[:=])\s*[\w-]{3,}|(?=[\w-]*\d)[\w-]{4,})'
    r'|(?<!\w)[a-z0-9_-]{24,}(?!\w)')
_PRIVATE = re.compile(r'/(hiring/[\w-]+|join)/([\w-]+)')


def mail_text(subject, body, marker, tokens=()):
    """Return display text and internal link evidence for the retry check."""
    root = _fragment(body)
    targets = []
    for code in root.iter('code'):
        code.clear(keep_tail=True)
        code.text = '••••'
    for anchor in root.iter('a'):
        target = anchor.get('href')
        if target:
            targets.append(target)
        if not _URL.search(anchor.text_content()):
            anchor.tail = ' ' + marker + (anchor.tail or '')
    for node in root.iter('p', 'br', 'div', 'li', 'tr', 'h1', 'h2', 'h3'):
        node.tail = '\n' + (node.tail or '')
    plain = root.text_content()
    raw = unquote(unescape('\n'.join([str(subject or ''), plain, *targets])))
    links = set(_PRIVATE.findall(raw))
    secrets = set(tokens) | {token for _, token in links}
    secrets.update(unquote(unescape(target)) for target in targets if len(target) > 1)
    secrets = sorted(secrets, key=len, reverse=True)

    def clean(value):
        value = unquote(unescape(str(value or '')))
        value = _URL.sub(marker, value)
        for secret in secrets:
            value = value.replace(secret, marker)
        return _CODE.sub('••••', _DIGITS.sub('••••', value)).strip()

    return clean(subject), clean(plain), links
