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
_LINK = re.compile(r'(?i)\b(?:[a-z][a-z0-9+.-]{0,31}://|www\.|mailto:)[^\s<>|]+|(?<!\S)[^\s<>|@]+@[\w-]+(?:\.[\w-]+)+')
_LONG_RUN = re.compile(r'[^\s|<>"\',;]{28,}')
_WORDS = re.compile(r'(?:[A-Za-z]+|[0-9]+)(?:[/_-](?:[A-Za-z]+|[0-9]+))+')
_EXTENSION = re.compile(r'(?i)\.[a-z][a-z0-9]{0,8}(?=$|[\s,;|)"\'])')
# A hyphen touching the label can introduce a value. Inside a description
# only a spaced hyphen counts, so "step-by-step" never introduces a value.
_ASSIGNMENT = re.compile(r"""(?ix)
    \b(?P<label>password|passcode|pwd|pin|mật[ ]+khẩu|kata[ ]+sandi|
        (?:api|secret)[ _-]?key|(?:access|api)[ _-]?token)\b["']?
    (?: - | (?:[ ]+\w+(?:['’-]\w+)*|[ ]*\([^()]*\)){0,6}?
        [ ]*(?:[:=]|(?<=[ ])-|-(?=[ ])|\b(?:is|là|adalah)\b) )
    [ ]*["'“‘]*(?P<value>[^\s|"'”’]+)
""")
_ADDRESS = re.compile(r'(?i)\b(?:address|post[ ]?code|postal[ ]+code|zip(?:[ ]+code)?|street|road|district)\b')
_FIXED = frozenset(('kind', 'owner', 'days', 'id'))


def _password_in(cell):
    address = _ADDRESS.search(cell) or re.search(r',\s*PIN\b', cell, re.I)
    for sentence in re.split(r'(?<=[.!?;])\s+', cell):
        for match in _ASSIGNMENT.finditer(sentence):
            word = match['value'].strip('()[]{}.,;:')
            if word.isdecimal():
                if match['label'].casefold() == 'pin' and 4 <= len(word) <= 8 and not address:
                    return True
            elif len(word) >= 6 and not re.fullmatch(r'\d+-digits?', word, re.I):
                if any(c.islower() for c in word) and any(
                        c.isdigit() or (not c.isalnum() and c not in '-._/') for c in word):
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
