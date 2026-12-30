"""Keep credentials out of set-up answers, imports and reading prompts."""
import re
import unicodedata


# Match assignments and recognisable key formats, not questions about passwords.
_CREDENTIAL = re.compile(r"""(?ix)
    \b(?:password|passphrase|passwd|pwd|api[ _-]?key|private[ _-]?key|access[ _-]?key|
          key|(?:client[ _-]?)?secret|(?:access[ _-]?|refresh[ _-]?|auth[ _-]?)?token|
          mật\s+khẩu|khóa\s+api|kata\s+sandi|kunci\s+api)
       ["']?\s*(?:[:=]|\bis\b|\blà\b|\badalah\b)\s*["']?[^\s"']+
    |\b(?:bearer|authorization\s*:\s*basic)\s+[a-z0-9+/._=-]{8,}
    |-----BEGIN\s+(?:[A-Z0-9]+\s+)*PRIVATE\s+KEY-----
    |\b(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza|pk_live_|sk_live_)[a-z0-9_-]{8,}
    |\beyJ[a-z0-9_-]+\.eyJ[a-z0-9_-]+\.[a-z0-9_-]+
    |\b[a-z]+://[^\s/:@]+:[^\s/@]+@
    |(?<![\w+/=-])(?=[a-z0-9_+/=-]{28,}(?![\w+/=-]))(?=[a-z0-9_+/=-]*[0-9])(?=[a-z0-9_+/=-]*[a-z])[a-z0-9_+/=-]+
""")
_PASSWORD = re.compile(r'(?=.{8,128}\Z)(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[!@#$%^&*?+=~])\S+')


def looks_private(value):
    if isinstance(value, dict):
        return any(looks_private(item) or (
            isinstance(key, str) and key != 'key' and isinstance(item, str) and item.strip()
            and _CREDENTIAL.match(key + '=' + item)) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(looks_private(item) for item in value)
    if not isinstance(value, str):
        return False
    text = unicodedata.normalize('NFKC', value).strip()
    if _CREDENTIAL.search(text):
        return True
    return bool(_PASSWORD.fullmatch(text) and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', text))


def check_credentials(env, *values):
    if looks_private(values):
        from odoo.exceptions import UserError
        raise UserError(env._('Remove the password or key and try again.'))
