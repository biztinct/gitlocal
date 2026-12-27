"""Employee catalogue and private recording availability."""
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import monotonic

from odoo import api, models
from odoo.http import request
from odoo.tools import config
from odoo.addons.pb_me_portal.models.pb_me_home import portal_path


LANGUAGES = {'en_US': 'en', 'vi_VN': 'vi', 'id_ID': 'id'}
MIMES = {'mp4': 'video/mp4', 'vtt': 'text/vtt'}
_logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def catalogue():
    rows = json.loads(Path(__file__).with_name('data').joinpath('catalog.json').read_text('utf-8'))
    guides = (row for row in rows if row['role'] == 'employee' and row['shape'] == 'tall')
    return {row['key']: row for row in sorted(guides, key=lambda row: row['order'])}


def matches(row, path):
    page = portal_path(path)
    return page in row['pages'] or (page == '/my' and '/my/home' in row['pages'])


def media_root(env):
    folder = env['ir.config_parameter'].sudo().get_param('pb_help_videos.media_dir')
    return Path(folder) if folder else Path(config['data_dir']) / 'help-videos'


def _file(root, key, lang, ext):
    # The root is administrator-controlled. Refuse links below it, including
    # links to other recordings. All four components are checked before use.
    if (ext not in MIMES or lang not in LANGUAGES.values() or
            not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+', key) or
            lang not in catalogue().get(key, {}).get('langs', {})):
        return None
    folder = root / key
    file = folder / f'{lang}.{ext}'
    try:
        if not folder.is_symlink() and not file.is_symlink() and file.is_file() and file.stat().st_size:
            return file
    except OSError:
        pass
    return None


def media_file(root, key, lang, ext):
    if lang not in catalogue().get(key, {}).get('langs', {}) or ext not in MIMES:
        return None
    # Resolve the pair together even for a direct request to a single file.
    if lang != 'en':
        pair = {kind: _file(root, key, lang, kind) for kind in MIMES}
        if all(pair.values()):
            return pair[ext]
    return _file(root, key, 'en', ext)


class _Availability:
    def __init__(self):
        self.lock = Lock()
        self.expires = 0
        self.files = frozenset()

    def read(self, root):
        with self.lock:
            if monotonic() >= self.expires:
                self.files = frozenset(
                    (key, lang, ext) for key, row in catalogue().items()
                    for lang in row['langs'] for ext in MIMES if _file(root, key, lang, ext)
                )
                self.expires = monotonic() + 60
            return self.files


@lru_cache(maxsize=32)
def _index(root):
    # No user or database records in this per-worker cache.
    return _Availability()


def is_employee(env):
    return not env.user._is_public() and bool(env['hr.employee'].sudo().search_count(
        [('user_id', '=', env.uid)], limit=1))


def _registered_pages(env):
    # A generic website catch-all can match a missing page. Only count actual
    # employee GET routes from this database's routing map.
    return {rule.rule.rstrip('/') for rule in env['ir.http'].routing_map().iter_rules()
            if rule.rule.startswith('/my/') and (not rule.methods or 'GET' in rule.methods)}


def _available_videos(env, path):
    if not is_employee(env):
        return []
    root = media_root(env)
    files = _index(root).read(root)
    if not files:
        return []
    # The header is already on a registered page. Only the directory and
    # its More link need to check the routes of other installed modules.
    routes = _registered_pages(env) if path is None else None
    lang = LANGUAGES.get(env.lang, 'en')
    videos = []
    for key, row in catalogue().items():
        if (key, 'en', 'mp4') not in files:
            continue
        if routes is not None:
            if routes.isdisjoint(row['pages']):
                continue
        elif not matches(row, path):
            continue
        audio = lang if all((key, lang, ext) in files for ext in MIMES) else 'en'
        text = row['langs'][lang]
        videos.append({
            'group': row['group'], 'title': text['title'], 'phrases': ' '.join(text['phrases']),
            'seconds': row['langs'][audio]['seconds'], 'lang': audio,
            'captions': (key, audio, 'vtt') in files,
            'src': f'/my/help-videos/media/{key}/{audio}',
        })
    return videos


class HelpVideos(models.AbstractModel):
    _name = 'pb.help.videos'
    _description = 'Help videos'

    @api.model
    def _videos(self, path=None):
        # Help is optional. A failed query must not abort the host page's
        # transaction, and a broken catalogue must not block navigation.
        try:
            with self.env.cr.savepoint(flush=False):
                return _available_videos(self.env, path)
        except Exception:
            _logger.warning('Employee help videos unavailable', exc_info=True)
            return []


class EmployeeHome(models.AbstractModel):
    _inherit = 'pb.me.home'

    @api.model
    def shell_data(self):
        shell = super().shell_data()
        try:
            if request and portal_path(request.httprequest.path) == '/my/help-videos':
                for tab in shell['tabs']:
                    tab['active'] = tab['key'] == 'more'
        except Exception:
            _logger.warning('Could not select More for help videos', exc_info=True)
        return shell
