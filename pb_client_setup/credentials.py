"""Catch obvious credentials without treating ordinary instructions as secrets."""
import re
import unicodedata


_KEY = re.compile(r"""(?ix)
    \bbearer[ \t]+[a-z0-9+/._=-]{8,}
    |-----BEGIN[ ]+(?:[A-Z0-9]+[ ]+)*PRIVATE[ ]+KEY-----
    |\b(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza|pk_live_|sk_live_)[a-z0-9_-]{8,}
    |\beyJ[a-z0-9_-]+\.eyJ[a-z0-9_-]+\.[a-z0-9_-]+
""")
_LOGIN = re.compile(r'(?i)\b(?!mailto:)[a-z][a-z0-9+.-]{0,31}://[^\s/:@?#]+:[^\s/@?#]+@[^\s/?#@]+')
_LINK = re.compile(r'(?i)\b(?:[a-z][a-z0-9+.-]{0,31}://|www\.|mailto:)[^\s<>|]+|(?<![^\s|])[^\s<>|@]+@[^\s<>|@]+')
_LONG_RUN = re.compile(r'[^\s|<>"\',;]{28,}')
_WORDS = re.compile(r'(?:[A-Za-z]+|[0-9]+)(?:[/_-](?:[A-Za-z]+|[0-9]+))+')
_EXTENSION = re.compile(r'(?i)\.[a-z][a-z0-9]{0,8}(?=$|[\s,;|)"\'])')
_LABEL = re.compile(r"""(?ix)\b(password|passcode|pwd|pin|mật[ ]+khẩu|kata[ ]+sandi|
    (?:client[ _-]?)?secret|api[ _-]?key|(?:access[ _-]?|refresh[ _-]?|auth[ _-]?)?token)\b""")
_SEPARATOR = re.compile(r'(?i)[:=-]|\b(?:is|là|adalah)\b')
_TOKEN = re.compile(r"""[ ]*["'“‘]*([^\s|"'”’]+)""")
_ADDRESS = re.compile(r'(?i)\b(?:address|post[ ]?code|postal[ ]+code|zip(?:[ ]+code)?|street|road|district)\b')
_FIXED = frozenset(('kind', 'owner', 'days', 'id'))


def _password_in(cell):
    # A description may be arbitrarily long, but cannot run into the next
    # sentence or cell. Only the first word after a separator is its value.
    address = _ADDRESS.search(cell) or re.search(r',\s*PIN\b', cell, re.I)
    for sentence in re.split(r'(?<=[.!?;])\s+', cell):
        parts = _LABEL.split(sentence)
        for label, tail in zip(parts[1::2], parts[2::2]):
            tail = tail.lstrip('"\'')
            # A separator inside a value is part of that same token.
            positions = [sep.end() for sep in _SEPARATOR.finditer(tail)]
            if tail.startswith(' ') and not tail.lstrip().startswith((':', '=', '-')):
                positions.insert(0, 0)
            end = 0
            for position in positions:
                if position < end:
                    continue
                token = _TOKEN.match(tail, position)
                if not token:
                    continue
                end = token.end()
                word = token[1].strip('()[]{}.,;:')
                if word.isdecimal():
                    if position and label.casefold() == 'pin' and 4 <= len(word) <= 8 and not address:
                        return True
                elif len(word) >= 6 and any(c.isalpha() for c in word) and not word.isalpha():
                    return True
    return False


def _private_cell(text):
    if _KEY.search(text) or _LOGIN.search(text):
        return True
    text = _LINK.sub(' link ', text)
    for match in _LONG_RUN.finditer(text):
        run = match[0].strip('()[]{}.,;:')
        if len(run) < 28 or _EXTENSION.search(run) or _WORDS.fullmatch(run):
            continue
        if any(c.isupper() for c in run) and any(c.islower() for c in run) and any(c.isdigit() for c in run):
            return True
    return _password_in(_EXTENSION.sub('', text))


def looks_private(value):
    if isinstance(value, dict):
        return any(looks_private(item) for key, item in value.items() if key not in _FIXED)
    if isinstance(value, (list, tuple)):
        return any(looks_private(item) for item in value)
    if not isinstance(value, str):
        return False
    text = unicodedata.normalize('NFKC', value)
    # Spreadsheet extraction uses pipes between cells. Never join a label
    # in one cell with a possible value in another.
    return any(_private_cell(cell) for cell in re.split(r'[\r\n\t|]', text))


def check_credentials(env, *values):
    if looks_private(values):
        from odoo.exceptions import UserError
        raise UserError(env._('Remove the password or key and try again.'))
