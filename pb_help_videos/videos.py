"""Employee catalogue and private recording availability."""
import json
import logging
import re
import stat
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


def _regular_file(path):
    try:
        info = path.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_size > 0
    except OSError:
        return False


def _screen_files(root, key, screen):
    """Return the playable voices and captions timed to just this picture."""
    langs = catalogue().get(key, {}).get('langs', {})
    if (not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+', key) or
            screen not in LANGUAGES.values() or screen not in langs):
        return {}
    folder = root / key
    try:
        if not stat.S_ISDIR(folder.lstat().st_mode):
            return {}
    except OSError:
        return {}
    files = {ext: {} for ext in MIMES}
    for lang in LANGUAGES.values():
        if lang in langs:
            for ext in MIMES:
                file = folder / f'{screen}.{lang}.{ext}'
                if _regular_file(file):
                    files[ext][lang] = file
    # Never mix a new picture with legacy captions, whose timings can differ.
    if not files['mp4']:
        video = folder / f'{screen}.mp4'
        track = folder / f'{screen}.vtt'
        has_track = _regular_file(track)
        if not _regular_file(video) or (screen != 'en' and not has_track):
            return {}
        files = {'mp4': {screen: video}, 'vtt': {screen: track} if has_track else {}}
    return files


def media_file(root, key, screen, ext, language=None, *, exact=False):
    """Old URLs omit the last language and request the screen's own track."""
    if language is None:
        language = screen
    langs = catalogue().get(key, {}).get('langs', {})
    if (ext not in MIMES or screen not in LANGUAGES.values() or screen not in langs or
            language not in LANGUAGES.values() or language not in langs):
        return None
    files = _screen_files(root, key, screen)
    if not files and screen != 'en' and not exact:
        screen = 'en'
        files = _screen_files(root, key, screen)
    if not files:
        return None
    choices = files[ext]
    if exact:
        return choices.get(language)
    return choices.get(language) or choices.get(screen) or choices.get('en')


class _Availability:
    def __init__(self):
        self.lock = Lock()
        self.expires = 0
        self.files = {}

    def read(self, root):
        with self.lock:
            if monotonic() >= self.expires:
                self.files = {
                    (key, screen): files
                    for key, row in catalogue().items() for screen in row['langs']
                    if (files := _screen_files(root, key, screen))
                }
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
        if (key, 'en') not in files:
            continue
        if routes is not None:
            if routes.isdisjoint(row['pages']):
                continue
        elif not matches(row, path):
            continue
        screen = lang if (key, lang) in files else 'en'
        tracks = files[key, screen]
        text = row['langs'][lang]
        videos.append({
            'group': row['group'], 'title': text['title'], 'phrases': ' '.join(text['phrases']),
            'seconds': row['langs'][screen]['seconds'], 'lang': screen, 'page_lang': lang,
            'voices': list(tracks['mp4']), 'captions': list(tracks['vtt']),
            'src': f'/my/help-videos/media/{key}/{screen}',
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
