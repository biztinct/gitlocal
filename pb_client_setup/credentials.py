"""Keep credentials out of set-up answers, imports and reading prompts."""
import re
import unicodedata


# Check URL credentials before removing ordinary links from the other rules.
_LINK = re.compile(r'(?i)\b(?:[a-z][a-z0-9+.-]{0,31}://|www\.)[^\s<>]+')
_CREDENTIAL = re.compile(r"""(?ix)
    \b(?:api[ _-]?key|private[ _-]?key|access[ _-]?key|client[ _-]?secret|
          (?:access|refresh|auth)[ _-]?token|khóa\s+api|kunci\s+api)
       ["']?\s*(?:[:=]|\bis\b|\blà\b|\badalah\b)\s*["']?[^\s"']+
    |\b(?:key|secret|token)["']?\s*[:=]\s*["']?[^\s"']+
    |\b(?:bearer|authorization\s*:\s*basic)\s+[a-z0-9+/._=-]{8,}
    |-----BEGIN\s+(?:[A-Z0-9]+\s+)*PRIVATE\s+KEY-----
    |\b(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza|pk_live_|sk_live_)[a-z0-9_-]{8,}
    |\beyJ[a-z0-9_-]+\.eyJ[a-z0-9_-]+\.[a-z0-9_-]+
""")
_LONG_RUN = re.compile(r'(?i)(?<![\w+/=-])[a-z0-9_+/=-]{28,}(?![\w+/=-])')
_WORDS = re.compile(r'(?:[A-Za-z]+|[0-9]+)(?:[/_-](?:[A-Za-z]+|[0-9]+))+')
_LOGIN = re.compile(r'(?i)(?:\b[a-z][a-z0-9+.-]{0,31}://|(?<!\S))[^\s/:@]+:[^\s/@]+@[^\s/]+')
_LABEL = re.compile(r"""(?ix)\b(?:password|passphrase|passwd|pwd|pin|mật\s+khẩu|kata\s+sandi)\b["']?""")
_SEPARATOR = re.compile(r"""(?ix)
    (?:[ \t]+\(?[\w-]+\)?){0,4}?[ \t]*(?:[:=|-]|\bis\b|\blà\b|\badalah\b)
""")
_TOKEN = re.compile(r"""\s*["']?([^\s"'|]+)""")
_PASSWORD = re.compile(r'(?=.{8,128}\Z)(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*?+=~])\S+')


def _password_in(text):
    for label in _LABEL.finditer(text):
        separator = _SEPARATOR.match(text, label.end())
        token = _TOKEN.match(text, separator.end() if separator else label.end())
        if not token:
            continue
        word = token[1].rstrip('.,;:')
        if not word:
            continue
        if not word.isalpha():
            return True
        # A single word after a separator can be a password. A sentence
        # explaining the password policy is ordinary text.
        if separator and len(word) <= 64 and re.match(r"""["']*[ \t]*(?:$|[\r\n|])""", text[token.end():]):
            return True
    return False


def private_row(cells):
    """Check a label and value stored in separate cells of the same row."""
    parts = [str(cell).strip() for cell in cells if isinstance(cell, (str, int)) and str(cell).strip()]
    return len(parts) > 1 and _password_in(unicodedata.normalize('NFKC', ' | '.join(parts)))


def looks_private(value, *, row=False):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'rows' and isinstance(item, (list, tuple)):
                if any(looks_private(cells, row=True) for cells in item):
                    return True
            elif looks_private(item):
                return True
            if isinstance(key, str) and key != 'key' and isinstance(item, str) and item.strip():
                field = key + '=' + item
                if _CREDENTIAL.match(field) or (_LABEL.match(key) and _password_in(field)):
                    return True
        if row or all(str(key).isdigit() for key in value):
            return private_row(value.values())
        return False
    if isinstance(value, (list, tuple)):
        return any(looks_private(item) for item in value) or (row and private_row(value))
    if not isinstance(value, str):
        return False
    text = unicodedata.normalize('NFKC', value).strip()
    if _LOGIN.search(text) or _CREDENTIAL.search(text):
        return True
    text = _LINK.sub(' ', text).strip()
    if _password_in(text):
        return True
    for match in _LONG_RUN.finditer(text):
        run = match[0]
        if re.search('[0-9]', run) and re.search('[A-Za-z]', run) and not _WORDS.fullmatch(run):
            return True
    # An email address or two department names joined with & and a year
    # can also contain mixed case, digits and a symbol.
    ordinary = r'[^@\s]+@[^@\s]+\.[^@\s]+|[A-Za-z]+&[A-Za-z]+[0-9]{4}(?:\.[A-Za-z0-9]+)?'
    # A file can contain several lines or columns. A note includes its title.
    for part in re.split(r'[\r\n|]', text):
        cell = part.strip()
        if _PASSWORD.fullmatch(cell) and not re.fullmatch(ordinary, cell):
            return True
    return False


def check_credentials(env, *values):
    if looks_private(values):
        from odoo.exceptions import UserError
        raise UserError(env._('Remove the password or key and try again.'))
