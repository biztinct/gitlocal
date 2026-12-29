"""Shared catalogue and private recording availability."""
import json
import logging
import re
import stat
import unicodedata
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import monotonic

from odoo import api, models
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.tools import config
from odoo.addons.pb_me_portal.models.pb_me_home import portal_path


LANGUAGES = {'en_US': 'en', 'vi_VN': 'vi', 'id_ID': 'id'}
MIMES = {'mp4': 'video/mp4', 'vtt': 'text/vtt'}
_logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def catalogue():
    rows = json.loads(Path(__file__).with_name('data').joinpath('catalog.json').read_text('utf-8'))
    guides = (row for row in rows
              if (row['role'], row['shape']) in {('employee', 'tall'), ('office', 'wide')}
              and 'odoo' not in json.dumps(row, ensure_ascii=False).lower())
    return {row['key']: row for row in sorted(guides, key=lambda row: row['order'])}


def matches(row, path):
    if row.get('role') == 'office':
        return False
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
    row = catalogue().get(key, {})
    langs = row.get('langs', {})
    office = row.get('role') == 'office'
    if office and screen not in ('en', 'vi'):
        return {}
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
        if office:  # No legacy or silent masters for back-office guides.
            return {}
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
                    for key, row in catalogue().items() if row['role'] == 'employee'
                    for screen in row['langs']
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
    # The full directory only advertises guides for installed employee pages.
    routes = _registered_pages(env) if path is None else None
    lang = LANGUAGES.get(env.lang, 'en')
    videos = []
    for key, row in catalogue().items():
        if row['role'] != 'employee' or (key, 'en') not in files:
            continue
        if routes is not None:
            if routes.isdisjoint(row['pages']):
                continue
        elif not matches(row, path):
            continue
        screen = lang if (key, lang) in files else 'en'
        tracks = files[key, screen]
        videos.append(_describe(row, lang, screen, tracks))
    return videos


def _describe(row, lang, screen, tracks):
    key, role = row['key'], row['role']
    text = row['langs'][lang]
    base = '/my/help-videos' if role == 'employee' else '/help-videos'
    return {
        'key': key, 'role': role, 'group': row['group'], 'title': text['title'],
        'phrases': ' '.join(text['phrases']), 'seconds': row['langs'][screen]['seconds'],
        'lang': screen, 'page_lang': lang, 'voices': list(tracks['mp4']),
        'captions': list(tracks['vtt']), 'src': f'{base}/media/{key}/{screen}',
        'open': {'url': f'{base}#{key}'} if role == 'employee' else {
            'service': 'pb_help_videos', 'method': 'open', 'key': key,
        },
    }


def _office_visibility(env):
    # Some internal employee accounts are limited to the employee pages too.
    if not env.user._is_internal() or env.user._pb_portal_only():
        return {}
    return env['pb.sidebar.item'].visibility_for(env.user)


def office_allowed(env, row, visibility=None):
    """Use the same door and screen checks for discovery and every media request."""
    if not row or row['role'] != 'office':
        return False
    access = row['access']
    try:
        if visibility is None:
            visibility = _office_visibility(env)
        if not visibility:
            return False
        item = env.ref(access['menu'], raise_if_not_found=False)
        if not item:
            return False
        if (visibility['items'].get(item.id) != 'on' or
                visibility['sections'].get(item.sudo().section_id.id) != 'on'):
            return False
        rule = access['rule']
        if rule == 'runs':
            return 'pb.payruns' in env and env['hr.payslip.run'].has_access('read')
        if rule == 'hire' and 'pb.new.hire' in env:
            env['pb.new.hire']._gate()
            return True
        # The two Workforce tabs are narrower than the menu and may
        # exclude even an administrator who can call the underlying model.
        if not any(env.user.has_group(g) for g in access.get('groups', ())):
            return False
        if rule == 'leave' and 'pb.timeoff' in env:
            env['pb.timeoff']._require_officer()
            return True
        if rule == 'close' and 'pb.close' in env:
            env['pb.close']._require_officer()
            return env['pb.wf.lock']._pb_can_manage()
    except (AccessError, KeyError, ValueError):
        return False
    return False


def _office_videos(env, screen=None):
    if not env.user._is_internal():
        return []
    root = media_root(env)
    lang = LANGUAGES.get(env.lang, 'en')
    visibility = None
    videos = []
    for key, row in catalogue().items():
        if row['role'] != 'office' or (screen is not None and row['screen'] != screen):
            continue
        picture = 'vi' if lang == 'vi' else 'en'
        tracks = _screen_files(root, key, picture)
        if not tracks and picture == 'vi':
            picture = 'en'
            tracks = _screen_files(root, key, picture)
        if not tracks:
            continue
        if visibility is None:
            visibility = _office_visibility(env)
            if not visibility:
                return []
        if office_allowed(env, row, visibility):
            videos.append(dict(_describe(row, lang, picture, tracks), screen=row['screen']))
    return videos


def _normalize(text):
    folded = unicodedata.normalize('NFD', text.casefold().replace('đ', 'd'))
    plain = ''.join(c for c in folded if not unicodedata.combining(c))
    return ' '.join(re.findall(r'\w+', plain))


def _matches_text(row, query):
    text = catalogue()[row['key']]['langs'][row['page_lang']]
    phrases = [_normalize(phrase) for phrase in [text['title'], *text['phrases']]]
    # A short search can use part of the title. A full question can
    # contain a complete catalogue phrase, e.g. "How do I approve leave?"
    words = ' '.join(phrases)
    return bool(query) and (all(word in words for word in query.split()) or
                            any(f' {phrase} ' in f' {query} ' for phrase in phrases))


class HelpVideos(models.AbstractModel):
    _name = 'pb.help.videos'
    _description = 'Help videos'

    @api.model
    def _guides(self, user, text=None, screen=None, role=None):
        """Trusted server callers only. A portal path or an office screen dict."""
        model = self.with_user(user)
        if user.id != self.env.uid:
            model = model.with_context(lang=model.env.user.lang, allowed_company_ids=[model.env.user.company_id.id])
        rows = []
        if role in (None, 'employee') and (screen is None or isinstance(screen, str)):
            rows.extend(model._videos(screen))
        if role in (None, 'office') and (screen is None or isinstance(screen, dict)):
            rows.extend(_office_videos(model.env, screen))
        if text:
            query = _normalize(text)
            rows = [row for row in rows if _matches_text(row, query)]
        return rows

    @api.model
    def office_guides(self):
        # Never accept a user id, menu or access decision from the browser.
        return self._guides(self.env.user, role='office')

    @api.model
    def _employee_help(self):
        """One authorised directory for the header, More and library on this request."""
        try:
            http = request.httprequest
            cache = http.environ.setdefault('pb_help_videos.directory', {})
            key = (self.env.cr.dbname, self.env.uid, self.env.lang, http.path)
            if key in cache:
                return cache[key]
            with self.env.cr.savepoint(flush=False):
                videos = _available_videos(self.env, None)
                if not videos:
                    cache[key] = {}
                    return {}
                _ = self.env._
                names = {
                    'Get an answer': _('Get an answer'), 'Leave': _('Leave'), 'Pay': _('Pay'),
                    'Start here': _('Start here'), 'Time': _('Time'),
                }
                path = portal_path(http.path)
                groups, page = {}, []
                for video in videos:
                    group = video['group']
                    groups.setdefault(names.get(group, group), []).append(video)
                    if matches(catalogue()[video['key']], path):
                        page.append(video)
                cache[key] = {
                    'groups': groups, 'page': page, 'is_library': path == '/my/help-videos',
                }
                return cache[key]
        except Exception:
            _logger.warning('Could not load employee help', exc_info=True)
            return {}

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
