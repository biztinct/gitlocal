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


def _office_screens(row):
    return ('en', 'vi', 'id') if row['screen']['tag'] == 'pb_hiring_hub' else ('en', 'vi')


def _screen_files(root, key, screen):
    """Return the playable voices and captions timed to just this picture."""
    row = catalogue().get(key, {})
    langs = row.get('langs', {})
    office = row.get('role') == 'office'
    if office and (screen not in _office_screens(row) or not langs.get(screen, {}).get('seconds')):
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
        video = _describe(row, lang, screen, tracks)
        video['duration'] = _duration(video['seconds'], lang)
        videos.append(video)
    return videos


def _duration(seconds, lang):
    """Employee directory, page hint and Ask PayAI use the same length."""
    minutes, remainder = divmod(seconds, 60)
    minute, second = {'vi': ('phút', 'giây'), 'id': ('mnt', 'dtk')}.get(lang, ('min', 's'))
    prefix = f'{minutes} {minute} ' if minutes else ''
    return f'{prefix}{remainder} {second}'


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
    return dict(env['pb.sidebar.item'].visibility_for(env.user))


def _timeoff_menu_available(env):
    """Other ways into Time Off when the Workforce sidebar item is hidden."""
    user = env.user
    if ('pb.hiring' in env and user.has_group('pb_hiring.group_hiring_only')
            and not user.has_group('base.group_system')):
        return False
    # The search menu's wf_timeoff entry opens the Time Off lens directly.
    # Both check these groups independently of the sidebar's role settings.
    groups = ('hr_holidays.group_hr_holidays_user', 'hr.group_hr_manager',
              'om_hr_payroll.group_hr_payroll_manager')
    if (any(user.has_group(group) for group in groups)
            and env.ref('pb_mission.action_pb_workforce', raise_if_not_found=False)):
        return True

    # The standalone Time Off action also survives. Count it only if the
    # person's actual menu offers it, including any parent and section gates.
    def opens_timeoff(item):
        return not item.get('restricted') and (
            item.get('action_tag') == 'pb_timeoff'
            or item.get('action_xmlid') == 'pb_timeoff.action_pb_timeoff'
            or any(opens_timeoff(child) for child in item.get('children', ())))

    return any(opens_timeoff(item) for section in env['pb.sidebar.item'].get_sidebar_data()
               if not section.get('restricted') for item in section['items'])


def _can_change_approved_leave(env):
    # Ask the same record-level question as the buttons. A job title or
    # model permission alone cannot rule out own or still-routed requests.
    board, leave = env['pb.timeoff'], env['hr.leave']
    if (not hasattr(board, '_editable_approved') or
            not env.user.has_group('hr_holidays.group_hr_holidays_user') or
            not all(leave.has_access(mode) for mode in ('read', 'write'))):
        return False
    scope = [('state', '=', 'validate'), ('company_id', 'in', board._co_ids())]
    domain = scope
    # Stop on the first eligible batch, without loading the whole leave history.
    while True:
        ids = leave.search(domain, order='id desc', limit=64).ids
        if not ids:
            return False
        if board._editable_approved(ids):
            return True
        if len(ids) < 64:
            return False
        domain = scope + [('id', '<', ids[-1])]


def _locked_actions(env):
    # Search honours restrictions on the target action, including those
    # inherited from a section. A locked Settings cog alone does not lock Access.
    locked = set()

    def collect(items, parent_locked):
        for item in items:
            restricted = parent_locked or item.get('restricted')
            if restricted:
                locked.update((item.get('action_tag'), item.get('action_xmlid')))
                locked.update(item.get('match_action_tags') or ())
                locked.update(item.get('match_action_xmlids') or ())
            collect(item.get('children', ()), restricted)

    for section in env['pb.sidebar.item'].get_sidebar_data():
        collect(section['items'], section.get('restricted'))
    return locked


def _setup_allowed(env, row, visibility):
    access = row['access']
    rule = access['rule']
    user = env.user
    if ('pb.hiring' in env and user.has_group('pb_hiring.group_hiring_only')
            and not user.has_group('base.group_system')):
        return False
    if not any(user.has_group(group) for group in access['groups']):
        return False
    if 'locked_actions' not in visibility:
        visibility['locked_actions'] = _locked_actions(env)
    if visibility['locked_actions'].intersection((access['menu'], row['screen']['tag'])):
        return False
    if rule in ('access_manage', 'access_cover'):
        board = env['pb.access']
        board._require()
        return rule == 'access_cover' or board.can_manage()
    if rule == 'route_setup':
        return env['pb.approval.matrix']._can_config()
    if rule == 'company_setup':
        return env['pb.company.profile']._may_edit()
    if rule == 'shift_setup':
        # This studio opens through Workforce or its Settings card.
        def available(xmlid):
            item = env.ref(xmlid, raise_if_not_found=False)
            return (item and visibility['items'].get(item.id) == 'on'
                    and visibility['sections'].get(item.sudo().section_id.id) == 'on')
        workforce = (available('pb_mission.item_workforce') and
                     ('pb.tenancy' not in env or env['pb.tenancy'].feature_state('workforce')[0]))
        studio = env['pb.workforce.setup']
        return bool((workforce or available('pb_settings.item_settings')) and studio._can_read() and studio._can_edit())
    if rule == 'scheme_setup':
        return (env['pb.formula.studio']._can_edit() and
                all(env['hr.formula.config'].has_access(mode) for mode in ('read', 'create')))
    if rule == 'insurance_setup':
        env['pb.statutory.wizard']._require_manager()
        return 'vietnam.insurance.policy' in env and 'pb.statutory.proposal' in env
    if rule == 'document_setup':
        env['pb.doc.studio']._require()
        return True
    if rule == 'bank_setup':
        env['pb.bank.layout.studio']._require()
        return True
    return False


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
        rule = access['rule']
        if rule in ('access_manage', 'access_cover', 'route_setup', 'company_setup', 'shift_setup',
                    'scheme_setup', 'insurance_setup', 'document_setup', 'bank_setup'):
            return _setup_allowed(env, row, visibility)
        if rule == 'payai_report':
            # Full chat is a client action, not a sidebar item. The report
            # service checks its own role in the caller's environment.
            if 'pb.payai.report' not in env:
                return False
            if 'locked_actions' not in visibility:
                visibility['locked_actions'] = _locked_actions(env)
            if visibility['locked_actions'].intersection((access['menu'], row['screen']['tag'])):
                return False
            env['pb.payai.report']._gate()
            return True
        # A hidden Workforce item is not a lock. Leave still needs a menu
        # that actually opens Time Off, plus the normal action checks.
        leave_rule = rule in ('leave', 'leave_days', 'leave_apply', 'leave_change',
                              'leave_refuse', 'leave_setup', 'leave_policy', 'leave_holiday')
        state = visibility['items'].get(item.id)
        # Filings can be opened directly from search by a payroll officer.
        # Keep explicit locks and check the actual lens and form below.
        if rule == 'filings':
            if state == 'locked' or visibility['sections'].get(item.sudo().section_id.id) == 'locked':
                return False
            if 'locked_actions' not in visibility:
                visibility['locked_actions'] = _locked_actions(env)
            if visibility['locked_actions'].intersection((row['screen']['tag'], 'pb_compliance_hub.action_pb_compliance_hub')):
                return False
        elif (visibility['sections'].get(item.sudo().section_id.id) != 'on'
                or (state != 'on' and not (leave_rule and state == 'hidden'))):
            return False
        if (row['screen']['tag'] in ('pb_workforce', 'pb_leave_set_up', 'pb_leave_policies') and 'pb.tenancy' in env
                and not env['pb.tenancy'].feature_state('workforce')[0]):
            return False
        if leave_rule:
            if 'pb.timeoff' not in env:
                return False
            env['pb.timeoff']._require_officer()
            if state == 'hidden' and not _timeoff_menu_available(env):
                return False
        if rule in ('inbox', 'expense_inbox'):
            # Like the Inbox tab, require no payroll role. The engine decides
            # which requests a person can see and whose turn it is to act.
            return ('pb.approval.inbox' in env and 'biz.approval.request' in env and
                    env['biz.approval.request'].has_access('read') and
                    (rule == 'inbox' or 'pb.expense.claim' in env))
        if rule == 'hr_answer':
            return 'pb.ask.hr' in env and env['pb.ask.hr']._can_act()
        if rule == 'wall_publish':
            return ('pb.wall.post' in env and env.user.has_group('pb_hr_comm.group_comm_user')
                    and env['pb.hr.comm.post'].has_access('create'))
        if rule in ('report_builder', 'audit', 'filings'):
            feature = 'insights' if rule == 'report_builder' else 'compliance'
            if 'pb.tenancy' in env and not env['pb.tenancy'].feature_state(feature)[0]:
                return False
            if rule == 'report_builder':
                return ('pb.report.builder' in env and env['pb.report.builder'].can_open()
                        and env['pb.report.definition'].has_access('create'))
            if not any(env.ref(g, raise_if_not_found=False) and env.user.has_group(g) for g in access['groups']):
                return False
            if rule == 'audit':
                env['pb.audit.console']._require_manager()
                return True
            env['pb.filing.flow']._require_officer()
            return 'pb.govt.reports' in env
        if rule == 'runs':
            return 'pb.payruns' in env and env['hr.payslip.run'].has_access('read')
        if rule == 'submit':
            return ('pb.payruns' in env and 'pb.approval.inbox' in env and
                    all(env['hr.payslip.run'].has_access(mode) for mode in ('read', 'write')))
        if rule == 'inputs':
            return ('pb.import' in env and 'pb.import.wizard' in env and
                    env['hr.formula.config'].has_access('read') and
                    all(env[model].has_access(mode) for model in ('hr.payroll.import.batch', 'hr.payroll.import.line')
                        for mode in ('read', 'create', 'write')))
        if rule == 'results' and 'pb.payrun.results' in env:
            env['pb.payrun.results']._check_access()
            return True
        if rule in ('payslips', 'hold') and 'pb.payslip.review' in env:
            if not all(env[model].has_access('read') for model in ('hr.payslip.run', 'hr.payslip', 'hr.payslip.line')):
                return False
            return rule == 'payslips' or (env['pb.payslip.review']._can_hold_here() and
                                          env['pb.money.approval.mixin']._pay_groups_held())
        if rule in ('adjust', 'settle'):
            feature, ledgers = (('fullfinal', ('pb.fullfinal',)) if rule == 'settle'
                                else ('retro_proration', ('pb.retro', 'pb.proration')))
            return (('pb.tenancy' not in env or env['pb.tenancy'].feature_state(feature)[0]) and
                    all(model in env and env[env[model]._detail_model].has_access('read') for model in ledgers))
        if rule == 'bank' and 'pb.pay.delivery' in env:
            env['pb.pay.delivery']._require_access()
            return ('pb.bank.file' in env and env['pb.money.approval.mixin']._pay_groups_held()
                    and env['hr.payslip.run'].has_access('read') and
                    all(env['pb.bank.file'].has_access(mode) for mode in ('read', 'create')))
        if rule == 'hire' and 'pb.new.hire' in env:
            env['pb.new.hire']._gate()
            return True
        if rule == 'delivery' and 'pb.pay.delivery' in env:
            env['pb.pay.delivery']._require_access()
            return env['hr.payslip.run'].has_access('read')
        if rule in ('bulk', 'leave_refuse'):
            if rule == 'leave_refuse':
                # The inbox is shared. Only offer the leave example to a
                # leave officer. The live decision still requires a seat.
                if not env['hr.leave'].has_access('write'):
                    return False
            # Team is an internal inbox view. A decision still requires a
            # current seat and a process that allows group approval.
            return ('pb.approval.inbox' in env and 'biz.approval.request' in env and
                    env['biz.approval.request'].has_access('read'))
        # Tab and action groups can be narrower than the underlying model.
        if not (any(env.user.has_group(g) for g in access.get('groups', ()))
                or (leave_rule and env.user.has_group('base.group_system'))):
            return False
        if rule in ('recruit', 'add_candidate', 'move_candidate', 'raise_request'):
            if 'pb.hiring' not in env or ('pb.tenancy' in env and not env['pb.tenancy'].feature_state('lifecycle')[0]):
                return False
            board = env['pb.hiring']
            if not board.can_open():
                return False
            recruiter = board._can_recruit()
            if rule == 'raise_request':
                # Only team heads outside the recruiting team see this button.
                return not recruiter and env['pb.hiring.requisition']._can_raise()
            if rule == 'move_candidate':
                return recruiter or board._line_managers_move()
            return recruiter and (rule != 'add_candidate' or env['hr.applicant'].has_access('create'))
        if rule in ('renewal', 'probation', 'invite', 'first_day'):
            if 'pb.tenancy' in env and not env['pb.tenancy'].feature_state('lifecycle')[0]:
                return False
            if rule == 'renewal':
                board = env['pb.contractlife']
                return board._cl_may_list() and board._can_write()
            if rule == 'probation':
                board = env['pb.probation']
                return (board._pr_may_list() and board._can_write() and
                        hasattr(board, 'review_recommendation'))
            board = env['pb.joining.board']
            return board.can_open() and board._can_manage()
        if rule == 'updates':
            return env['pb.updates.desk']._gate()._may_write('hr.employee')
        if rule in ('chart', 'manager'):
            return ('pb.orgchart' in env and env['hr.employee'].has_access('read') and
                    (rule == 'chart' or (env['pb.orgchart']._may_write() and
                                         env['hr.employee'].has_access('write'))))
        if rule in ('find_person', 'document', 'promotion'):
            people = env['pb.people']
            if not (hasattr(people, 'get_employee_360') and people._vault_is_hr()
                    and env['hr.employee'].has_access('read')):
                return False
            if rule == 'promotion':
                return env['pb.job.change.board']._can()
            if rule == 'document':
                return (env['pb.employee.document.category'].has_access('read') and
                        all(env['pb.employee.document'].has_access(mode) for mode in ('read', 'create')))
            return True
        if rule == 'awards' and 'pb.incentives' in env:
            return (env['pb.incentives']._can_write() and env['pb.incentives']._can_approve()
                    and 'pb.oneoff.feed' in env)
        if rule == 'loans' and 'pb.loans' in env:
            return env['pb.loans']._can_read() and env['pb.loan'].has_access('create')
        if rule == 'today' and 'pb.today' in env:
            env['pb.today']._require_officer()
            return True
        if rule == 'patterns' and 'pb.shift.patterns' in env:
            env['pb.shift.patterns']._require_maker()
            return True
        if rule == 'request_ot' and 'pb.ot.desk' in env:
            env['pb.ot.desk']._require_manager()
            return env['hr.overtime.request'].has_access('create') and env['hr.employee'].has_access('read')
        if rule in ('hours', 'punches', 'resend', 'match_clock') and 'pb.time.hub' in env:
            env['pb.time.hub']._require_officer()
            if rule == 'hours':
                return 'pb.time.review' in env and hasattr(env['pb.time.review'], 'export_view')
            if rule == 'punches':
                if 'pb.attendance.flow' not in env or 'pb.attendance.import.wizard' not in env:
                    return False
                wizard = env['pb.attendance.import.wizard']
                wizard._require_officer()
                return any(mode['key'] == 'punches' for mode in wizard.import_modes())
            if 'pb.clock.lens' in env:
                clock = env['pb.clock.lens']
                return clock._is_officer() and (rule == 'match_clock' or clock._is_manager())
            return False
        if rule == 'overtime' and 'pb.ot.desk' in env:
            env['pb.ot.desk']._require_manager()
            return True
        if rule == 'exceptions' and 'pb.time.hub' in env:
            env['pb.time.hub']._require_officer()
            return env['pb.attendance.flow']._is_officer()
        if rule == 'schedule' and 'hr.shift.planning.grid' in env:
            env['hr.shift.planning.grid']._require_officer()
            return all(env['hr.shift.planning'].has_access(mode) for mode in ('create', 'write'))
        if rule == 'pay' and 'pb.contracts' in env:
            return (hasattr(env['pb.contracts'], '_pbpb_can_change') and
                    env['pb.contracts']._pbpb_can_change() and env['pb.job.change']._may_prepare() and
                    hasattr(env['pb.pay.builder'], 'change_send'))
        if rule == 'exits' and 'pb.exits' in env:
            return (('pb.tenancy' not in env or env['pb.tenancy'].feature_state('lifecycle')[0])
                    and env['pb.exits']._can_write() and env['pb.resignation'].has_access('write'))
        if rule in ('leave_setup', 'leave_policy', 'leave_holiday'):
            if 'pb.leave.setup' not in env or not env['pb.leave.setup']._can_write():
                return False
            if rule == 'leave_policy':
                return 'pb.leave.policy.studio' in env and env['pb.leave.policy.studio']._can_manage()
            if rule == 'leave_holiday':
                return 'pb.holidays' in env and env['pb.holidays']._can_edit()
            return True
        if rule in ('leave', 'leave_days', 'leave_apply', 'leave_change'):
            if rule == 'leave_change':
                return _can_change_approved_leave(env)
            if rule == 'leave_days':
                return env.user.has_group('hr_holidays.group_hr_holidays_user')
            if rule == 'leave_apply':
                return env['hr.leave'].has_access('create') and env['hr.employee'].has_access('read')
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
        recordings = {code: files for code in _office_screens(row) if (files := _screen_files(root, key, code))}
        if not recordings:
            continue
        if visibility is None:
            visibility = _office_visibility(env)
            if not visibility:
                return []
        if office_allowed(env, row, visibility):
            # Learn and the drawer can switch languages independently of the
            # account. Only expose recordings that passed the same access gate.
            pictures = {}
            for code, files in recordings.items():
                variant = _describe(row, code, code, files)
                pictures[code] = {field: variant[field] for field in
                                  ('lang', 'title', 'seconds', 'src', 'voices', 'captions')}
            picture = lang if lang in recordings else next(iter(recordings))
            videos.append(dict(_describe(row, lang, picture, recordings[picture]), screen=row['screen'],
                               pictures=pictures, learn=row.get('learn', [])))
    return videos


def _normalize(text):
    folded = unicodedata.normalize('NFD', text.casefold().replace('đ', 'd'))
    plain = ''.join(c for c in folded if not unicodedata.combining(c))
    return ' '.join(re.findall(r'\w+', plain))


def _matches_text(row, query):
    # Broad Inbox phrases must not bury a more specific approval task in search.
    if row['key'] == 'office.approve-from-the-inbox' and _has(query, _EXCLUDE[row['key']]):
        return False
    if row['key'] == 'answers.ask-hr' and _has(query, r'(?:answer|reply) to my hr questions?'):
        return True
    text = catalogue()[row['key']]['langs'][row['page_lang']]
    phrases = [_normalize(phrase) for phrase in [text['title'], *text['phrases']]]
    # A short search can use part of the title. A full question can
    # contain a complete catalogue phrase, e.g. "How do I approve leave?"
    words = ' '.join(phrases)
    return bool(query) and (all(word in words for word in query.split()) or
                            any(f' {phrase} ' in f' {query} ' for phrase in phrases))


# Match whole words after accent folding. Each rule names a task, not just
# a subject: "approve leave" must never become "ask for leave" when the
# viewer cannot see the approval queue.
_LEAVE = r'leave|time off|days? off|holidays?|vacation|nghi phep|don nghi|cuti'
_SLIP = r'payslips?|pay slips?|salary slips?|phieu luong|slip gaji'
_CLOCK = r'clock(?: in| out| time)?|punch|timesheet|cham cong|absen|lembar waktu'
_OTHER_WORKER = (r'for (?:one of (?:my|our|the) |an? |my |another |one )?'
                 r'(?:employees?|people|person|workers?|team members?|colleagues?|someone|staff)|'
                 r'on behalf of|cho (?:nguoi khac|nhan vien|mot nguoi trong nhom)|'
                 r'untuk (?:karyawan|pegawai|staf|orang lain|anggota tim)')
# A name may follow "add overtime for". Keep personal requests and dates separate.
_NAMED_OVERTIME = (r'add overtime for (?!(?:me|my|myself|today|tomorrow|yesterday|last|next|this|the|approval|\w+day)\b)'
                   r'[a-z]+(?: [a-z]+){0,2}$')
_HIRING_PERSON = r'candidate|applicant|ung vien|kandidat|pelamar'
# A request for headcount can contain the same words as a starter's record.
_NEW_HIRE_REQUEST = r'(?:ask for|request) a new hire|butuh karyawan baru'
# A request on someone else's behalf can contain the complete name of
# a personal task. Identify it before ranking, even when access hides it.
_LEAVE_TASKS = {
    'office.cancel-approved-leave': (
        _LEAVE + r'|ky nghi|thoi gian nghi|ngay nghi',
        r'approved|da (?:duoc )?(?:phe )?duyet|disetujui',
        r'cancel|shorten|trim|change (?:the )?(?:leave )?dates|huy|rut ngan|doi ngay|'
        r'(?:mem)?batalkan|(?:mem)?persingkat|perpendek|memperpendek|(?:meng)?ubah tanggal'),
    'office.apply-leave-for-someone': (
        _LEAVE + r'|dang ky nghi|nghi thay',
        r'apply|file|request|enter|put in|book|submit|xin|dang ky|nhap|nop|ajukan|mengajukan|buat pengajuan',
        _OTHER_WORKER + r'|thay|ho nhan vien|atas nama|(?:apply for|file|book|put in) (?:annual |sick )?leave for '
        r'(?!(?:me|my|myself|today|tomorrow|next|last|this|a|an|the|one|two|three|half|personal|family|medical|sick|health|school|christmas|\w+day)\b)[a-z]+(?: [a-z]+){0,2}$'),
    'office.check-a-leave-balance': (
        r'leave balance[s]?|leave .*left|remaining leave|so du (?:nghi )?phep|ngay phep|phep con lai|(?:sisa|saldo) cuti',
        r'employee[s]?|someone|staff|team|colleague|nhan vien|karyawan|pegawai|staf'),
    'office.see-who-is-off': (
        r'who (?:is|s) (?:off|away|on leave) this month|(?:team|staff) leave calendar|ai (?:dang )?nghi (?:phep )?(?:trong )?thang nay|'
        r'lich nghi (?:phep )?cua nhom|siapa yang cuti bulan ini|kalender cuti tim',),
    'office.add-leave-days': (
        r'leave days?|days? of leave|leave balance|ngay phep|so du phep|hari cuti|saldo cuti',
        r'add|give|correct|adjust|extra|cong|them|dieu chinh|(?:men|t)ambah(?:kan)?|perbaiki|koreksi'),
    'office.refuse-a-leave-request': (
        _LEAVE + r'|nghi om', r'refuse|reject|decline|turn down|tu choi|bac don|tolak|menolak'),
    'office.download-leave-records': (
        _LEAVE + r'|ngay phep', r'download|export|tai (?:xuong|so|bang|bao cao|du lieu)|xuat|(?:meng)?unduh|ekspor'),
    'office.add-public-holidays': (
        r'(?:public|national|bank) holidays?|ngay (?:nghi )?le|hari libur|tanggal merah',
        r'add|enter|create|them|nhap|tao|tambah|tambahkan|masukkan|buat'),
    'office.change-who-approves-leave': (
        _LEAVE + r'|nghi', r'approv(?:es|er|ers|al)|duyet|penyetuju|persetujuan|menyetujui',
        r'change|set|update|switch|doi|thiet lap|(?:meng)?ubah|ganti|atur'),
    'office.add-a-kind-of-leave': (
        r'(?:kind|type) of leave|leave (?:type|category)|loai (?:nghi|phep)|(?:jenis|kategori) cuti',
        r'add|new|create|them|tao|tambah|tambahkan|buat'),
    'office.set-leave-rules-for-a-group': (
        r'leave (?:rules|polic(?:y|ies))|(?:chinh sach|quy dinh) nghi|(?:aturan|kebijakan) cuti',
        r'set|create|make|configure|change|dat|tao|thiet lap|atur|(?:mem)?buat|(?:meng)?ubah'),
}

_SETUP_TASKS = {
    'office.give-someone-access': (
        r'give|grant|assign|cap|gan|them|(?:mem)?beri(?:kan)?|tambahkan',
        r'access|role|quyen truy cap|vai tro|akses|peran'),
    'office.hand-over-access-while-away': (
        r'hand over|lend|delegate|cover|ban giao|uy quyen|giao|alihkan|delegasikan|serahkan',
        r'access|roles?|approvals?|for me|quyen|akses|peran|persetujuan'),
    'office.change-a-sign-in': (
        r'change|update|edit|doi|sua|cap nhat|(?:meng)?ubah|ganti',
        r'sign in|login|dang nhap|email masuk|alamat masuk|nama pengguna'),
    'office.change-who-approves-something': (
        r'change|set|edit|update|switch|doi|sua|thiet lap|(?:meng)?ubah|ganti|atur',
        r'who approves|approvers?|approval (?:route|path|steps?|flow|workflow)|nguoi duyet|luong duyet|'
        r'quy trinh (?:phe )?duyet|alur persetujuan|penyetuju|siapa yang menyetujui'),
    'office.update-company-details-and-logo': (
        r'change|replace|update|edit|doi|sua|cap nhat|(?:meng)?ubah|ganti|perbarui',
        r'company|business|cong ty|perusahaan', r'name|address|details|logo|ten|dia chi|thong tin|nama|alamat|detail'),
    'office.set-up-shifts-and-working-weeks': (
        r'set up|create|define|add|tao|them|thiet lap|buat|atur|tambah',
        r'shift templates?|new shifts?|set up (?:a )?shifts?|working weeks?|'
        r'ca moi|mau ca|ca lam viec|thiet lap (?:cac |nhung )?ca|tuan lam viec|'
        r'sif baru|atur (?:beberapa )?sif|minggu kerja'),
    'office.set-up-a-pay-scheme': (
        r'copy|set up|clone|duplicate|create|sao chep|thiet lap|nhan ban|salin|buat|atur',
        r'pay(?:roll)? scheme|che do luong|cong thuc luong|skema (?:gaji|penggajian)'),
    'office.update-an-insurance-rate': (
        r'change|update|set|edit|doi|sua|cap nhat|dat|(?:meng)?ubah|perbarui|atur',
        r'insurance|statutory|bao hiem|bhxh|asuransi|jaminan sosial', r'rates?|ty le|muc dong|tarif|iuran'),
    'office.change-a-letters-wording': (
        r'change|edit|update|sua|doi|cap nhat|(?:meng)?ubah|ganti',
        r'letter|document template|mau thu|noi dung thu|mau tai lieu|templat|teks surat|isi surat',
        r'wording|template|text|mau|noi dung|templat|teks|isi'),
    'office.set-up-the-bank-file': (
        r'set up|change|configure|edit|thiet lap|sua|doi|atur|(?:meng)?ubah',
        r'bank|ngan hang', r'format|layout|columns?|set up|dinh dang|mau tep|thiet lap|tata letak|atur'),
}

_INBOX = r'inbox|hop thu|kotak masuk'
_INBOX_BATCH = _INBOX + r'|trips?|chuyen cong tac|perjalanan|requests? in one go'
_MANY = (r'several|multiple|many|at once|together|bulk|one go|selected|nhieu|cung luc|hang loat|'
         r'da chon|beberapa|sekaligus|massal|banyak')
_SPECIFIC_REQUEST = (r'leave|overtime|time off|timesheets?|time requests?|expenses?|pay runs?|payroll|nghi|tang ca|lam them|cham cong|'
                     r'chi phi|dot luong|cuti|lembur|absensi|klaim|penggajian')

_TASKS = {
    'office.approve-from-the-inbox': (
        _INBOX + r'|requests?|business trips?|yeu cau|chuyen cong tac|permintaan|perjalanan dinas', r'approve|send (?:.* )?back|return|duyet|tra lai|gui tra|setujui|menyetujui|mengembalikan|kembalikan'),
    'office.approve-several-from-the-inbox': (
        _INBOX_BATCH, _MANY,
        r'approve|duyet|setujui|menyetujui|persetujuan'),
    'office.prepare-a-government-report': (
        r'government|statutory|social insurance|nha nuoc|theo luat|bao hiem|pemerintah|wajib|bpjs',
        r'reports?|filings?|bao cao|laporan', r'prepare|create|make|monthly|file|lap|chuan bi|tao|thang|siapkan|buat|bulanan'),
    'office.download-the-payroll-report': (
        r'payroll|pay run|salary|bang luong|bao cao luong|laporan gaji|penggajian',
        r'reports?|results|excel|bao cao|ket qua|laporan|hasil', r'download|export|tai|xuat|(?:meng)?unduh|(?:meng)?ekspor'),
    'office.build-your-own-report': (
        r'reports?|bao cao|laporan', r'build|custom|own|builder|columns?|filters?|tuy chinh|tu tao|cot|loc|sendiri|khusus|kolom|filter'),
    'office.ask-payai-for-a-report': (r'payai|pay ai', r'reports?|charts?|graphs?|bao cao|bieu do|laporan|grafik|bagan'),
    'office.answer-an-hr-question': (
        r'answer|reply|respond|close (?:an? |the )?hr questions?|tra loi|phan hoi|(?:men)?jawab|(?:mem)?balas',
        r'hr|employee questions?|employee s questions?|nhan su|cau hoi cua nhan vien|pertanyaan karyawan'),
    'office.send-an-announcement': (
        r'announcements?|company notices?|staff notices?|thong bao|dang tin|pengumuman',
        r'send|publish|post|create|gui|dang|mengirim|kirim|buat|terbitkan'),
    'office.check-an-expense-claim': (
        r'expense (?:claims?|requests?)|expenses?|yeu cau hoan (?:tien|chi phi)|chi phi|klaim (?:biaya|pengeluaran)',
        r'check|review|approve|kiem tra|duyet|periksa|cek|tinjau|setujui|menyetujui'),
    'office.see-who-changed-something': (
        r'who (?:has )?(?:changed|edited|updated)|audit (?:trail|history|log)s?|change history|history of changes|'
        r'ai da (?:sua|doi|thay doi)|lich su (?:chinh sua|thay doi)|nhat ky thay doi|'
        r'siapa (?:yang )?mengubah|riwayat perubahan|jejak audit|log audit',),
    **_SETUP_TASKS,
    **_LEAVE_TASKS,
    'office.open-a-role': (r'open|create|mo|tao|(?:mem)?buka|buat', r'role|vacancy|position|vi tri|posisi|lowongan'),
    'office.add-a-candidate': (_HIRING_PERSON, r'add|enter|them|nhap|(?:men|t)ambah(?:kan)?|masukkan'),
    'office.move-a-candidate-on': (_HIRING_PERSON, r'advance|next stage|chuyen buoc|vong (?:sau|tiep theo)|'
                                  r'lanjutkan|tahap (?:berikutnya|selanjutnya)'),
    'office.arrange-an-interview': (r'interview|phong van|wawancara',
                                    r'arrange|schedule|book|set up|xep|dat lich|hen|atur|buat janji|(?:men)?jadwalkan'),
    'office.chase-interview-feedback': (r'interview|interviewer|phong van|wawancara|pewawancara',
                                        r'feedback|remind|nhan xet|danh gia|nhac|umpan balik|ingatkan|tagih|menagih|penilaian'),
    'office.send-an-offer': (r'send|gui|(?:meng|k)irim', r'offer|thu moi (?:nhan|lam) viec|de nghi lam viec|'
                             r'tawaran kerja|penawaran'),
    'office.turn-a-candidate-down': (_HIRING_PERSON + r'|lamaran', r'turn .*down|reject|tu choi|loai|(?:men|t)olak'),
    'office.publish-a-role': (r'publish|post|dang|dua tin|terbitkan|pasang|(?:men|t)ayangkan',
                              r'role|vacancy|job|tuyen dung|lowongan|halaman karier'),
    'office.confirm-someone-joined': (r'confirm|xac nhan|konfirmasi|mengonfirmasi|pastikan',
                                      r'joined|started work|da (?:di|vao) lam|da nhan viec|sudah (?:bergabung|mulai bekerja|masuk kerja)'),
    'office.ask-for-a-hiring-request': (_NEW_HIRE_REQUEST + r'|hiring request|ask to hire|(?:de xuat|yeu cau) tuyen|'
                                       r'permintaan (?:rekrutmen|perekrutan)|minta tambahan staf',),
    'office.find-someone': (r'(?:find|look up|search for) (?:an? |the )?(?:employee|staff member|someone)|'
                            r'check .*payroll readiness|(?:tim|tra cuu) (?:mot |ho so )?nhan vien|'
                            r'(?:men)?cari (?:karyawan|pegawai)',),
    'office.renew-or-end-a-contract': (r'contracts?|hop dong|kontrak',
                                       r'renew|extend|end|let .*expire|gia han|de .*het han|ket thuc|'
                                       r'(?:mem)?perpanjang|(?:meng)?akhiri|biarkan .*berakhir'),
    'office.decide-a-probation': (r'probation|thu viec|masa percobaan',
                                  r'decide|approve|confirm|review|passed probation|duyet|xac nhan|quyet dinh|'
                                  r'setujui|putuskan|menentukan|tentukan'),
    'office.promote-or-move-someone': (r'promote (?:or move )?(?:someone|an? employee|a staff member)|'
                                       r'(?:move|transfer|change) .*?(?:job title|new job|another team|new role|another department)|'
                                       r'thang chuc|dieu chuyen nhan vien|doi chuc danh|'
                                       r'promosi(?:kan)? (?:pegawai|karyawan)|mutasi (?:pegawai|karyawan)|ubah jabatan',),
    'office.change-a-manager': (r'manager|supervisor|quan ly|cap tren|atasan|manajer',
                                r'change|assign|replace|give .*new|has a new (?:manager|supervisor)|doi|thay|gan|ganti|ubah|mengganti'),
    'office.update-people-from-a-file': (
        r'spreadsheet|excel|csv|bulk update|bang tinh|cap nhat hang loat|pembaruan massal',
        r'people|employees?|staff|new phone numbers|undo|nhan vien|hoan tac|karyawan|pegawai|batalkan'),
    'office.ask-a-new-starter-for-details': (
        r'new (?:hire|starter|employee)|joiner|nguoi moi|nhan vien moi|karyawan baru|pegawai baru',
        r'invite|ask|request|send .*link|send (?:us )?(?:their )?details|moi .*dien|gui loi moi|gui .*lien ket|yeu cau|undang|minta|kirim tautan'),
    'office.prepare-for-a-joiner': (r'first day|ngay dau|hari pertama',
                                    r'prepare|ready|instructions|arrival|set|plan|chuan bi|huong dan|'
                                    r'ghi|nhap|siapkan|persiapkan|petunjuk|atur'),
    'office.see-who-reports-to-whom': (
        r'org(?:ani[sz]ation(?:al)?)? chart|who reports to (?:whom?|someone)|reporting lines?|'
        r'direct reports|so do to chuc|ai bao cao cho ai|cap duoi truc tiep|'
        r'bagan organisasi|struktur organisasi|siapa melapor|bawahan langsung',),
    'office.keep-a-document-on-file': (
        r'documents?|cv|resume|certificate|giay to|tai lieu|bang cap|dokumen|sertifikat',
        r'someone s|employees?|staff|personnel|nhan vien|karyawan|pegawai',
        r'keep|file|save|store|upload|attach|luu|tai|dinh kem|simpan|unggah|lampirkan'),
    'start.sign-in-and-home': (r'sign in|log in|login|home page|dang nhap|trang chu|masuk ke payobook|beranda',),
    'start.put-on-your-phone': (r'install|add|put|cai|them|pasang|tambahkan', r'phone|dien thoai|ponsel|layar utama'),
    'leave.ask-for-days-off': (_LEAVE, r'ask for|request (?:a |some |annual |sick )?(?:time off|leave|vacation|days? off|holiday)|apply for|take|book|need|xin|dang ky|ajukan|mengajukan|minta'),
    'leave.see-days-left': (r'leave balance|days? left|leave left|remaining (?:days? of )?leave|days? remaining|'
                            r'days? of leave i have left|con bao nhieu ngay|so du phep|sisa (?:hari )?cuti|saldo cuti',),
    'leave.ask-for-half-a-day': (r'half (?:a )?day|morning off|afternoon off|nua ngay|nghi buoi|setengah hari',),
    'leave.add-a-document': (r'sick note|medical certificate|giay nghi om|surat sakit|document|attachment|giay to|dokumen',
                             r'leave|time off|sick|medical|nghi|cuti|sakit'),
    'leave.see-where-your-request-is': (_LEAVE, r'status|been approved|still pending|track|tinh trang|duyet chua|da duyet|disetujui'),
    'leave.withdraw-a-request': (r'cancel|withdraw|retract|rut|huy|tarik|batalkan|membatalkan', _LEAVE + r'|leave request|don|pengajuan cuti'),
    'leave.holidays-and-who-is-away': (r'public holidays?|who is (?:away|off|on leave)|leave calendar|ngay le|lich nghi|ai dang nghi|hari libur|kalender cuti|siapa yang cuti',),
    'pay.open-your-payslip': (_SLIP, r'see|view|open|download|get|find|print|where|check my|xem|mo|tai|o dau|kiem tra phieu luong cua toi|'
                             r'lihat|buka|unduh|melihat|cetak|(?:cek|periksa) slip gaji saya'),
    'pay.understand-your-payslip': (_SLIP, r'understand|explain|read|mean|deductions?|taken out|what is on|hieu|khoan tru|giai thich|co gi|arti|pahami|memahami|potongan'),
    'pay.see-your-tax': (r'tax|thue|pajak', r'see|view|check|find|paid|did i pay|xem|da dong|kiem tra|lihat|cek|bayar'),
    'time.clock-in-and-out': (r'clock in|clock out|punch|cham cong|absen',),
    'time.see-and-confirm-shifts': (r'shifts?|roster|work schedule|ca lam|lich lam viec|jadwal kerja|sif|shift saya',),
    'time.read-your-timesheet': (r'timesheets?|my hours|bang cham cong|gio lam cua toi|lembar waktu|jam kerja saya',),
    'time.fix-a-clock-time': (_CLOCK, r'fix|correct|forgot|missed|missing|wrong|sua|quen|thieu|dieu chinh|lupa|perbaiki|salah'),
    'time.ask-for-overtime': (r'overtime|ot|extra hours|tang ca|lam them gio|lembur', r'ask|request|apply|submit|xin|dang ky|gui|ajukan|mengajukan|minta'),
    'answers.see-your-requests': (r'my requests|my submissions|yeu cau cua toi|permintaan saya|pengajuan saya',),
    'answers.ask-hr': (r'(?:answer|reply) to my hr questions?|ask hr|message hr|contact hr|hr reply|hoi nhan su|gui cau hoi cho nhan su|tanya hr|hubungi hr|jawaban hr',),
    'answers.read-policies': (r'policies|company rules|policy documents|chinh sach|noi quy|kebijakan|aturan perusahaan',
                              r'read|find|see|open|where|doc|xem|tim|o dau|baca|cari|lihat'),
    'office.load-pay-data': (r'load|import|upload|nhap|nap|tai (?:len|(?:tep|file) .+ len)|(?:meng)?impor|(?:meng)?unggah|muat',
                             r'pay(?:roll)? (?:data|file|inputs?)|du lieu luong|tep luong|data (?:gaji|penggajian)|(?:file|berkas) (?:gaji|penggajian)'),
    'office.check-a-payslip': (_SLIP, r'check|review|inspect|kiem tra|xem|periksa|memeriksa|(?:menge)?cek|lihat',
                               r'employee|person|someone|staff|worker|a payslip|kiem tra phieu luong|nhan vien|karyawan|pegawai'),
    'office.compare-with-last-month': (r'compare|comparison|so sanh|doi chieu|bandingkan|membandingkan',
                                       r'payroll|pay runs?|pay|compare payslips|last month|luong|thang truoc|gaji|penggajian|bulan lalu'),
    'office.send-run-for-approval': (r'pay runs?|payroll|dot luong|bang luong|penggajian|gaji untuk (?:persetujuan|disetujui)',
                                     r'approve|approval|duyet|setujui|menyetujui|persetujuan|disetujui|(?:meng)?ajukan'),
    'office.download-the-bank-file': (r'bank (?:payment )?file|(?:tep|file) ngan hang|(?:file|berkas) bank',
                                      r'prepare|download|export|generate|tao|tai|xuat|(?:meng)?unduh|siapkan|(?:mem)?buat'),
    'office.check-final-pay': (r'final (?:pay|settlement|payslip)|leaver s pay|quyet toan|luong cuoi cung|luong (?:khi )?nghi viec|'
                               r'gaji terakhir|pembayaran akhir', r'check|review|view|kiem tra|xem|(?:menge)?cek|periksa|memeriksa|lihat'),
    'office.hold-someones-pay': (r'hold|withhold|pause|giu|tahan|menahan|menunda pembayaran', r'pay|salary|wages?|luong|gaji'),
    'office.back-pay-and-part-months': (r'back pay|retro(?:active)? pay|part month|prorat(?:ion|ed pay)|'
                                       r'truy linh|luong theo ty le|hoi to|rapel|prorata|gaji sebagian bulan',
                                       r'check|review|see|view|kiem tra|xem|periksa|memeriksa|(?:menge)?cek|lihat'),
    'office.pay-a-bonus': (r'bonus|award|thuong', r'pay|give|add|create|tra|them|tao|(?:mem)?bayar|beri|tambahkan|menambahkan'),
    'office.see-who-is-late-today': (r'late|missing|absent|hasn t clocked in|chua cham cong|di tre|di muon|vang|'
                                     r'terlambat|belum absen|belum masuk',
                                     r'who|staff|employees|team|ai|nhan vien|siapa|karyawan'),
    'office.check-hours-and-download': (r'hours|timesheets?|gio lam|bang cham cong|jam kerja|lembar waktu',
                                        r'download|export|excel|tai|xuat|(?:meng)?unduh|(?:meng)?ekspor'),
    'office.approve-several-requests': (r'approve|duyet|setujui|menyetujui',
                                        r'several|multiple|at once|together|bulk|selected|nhieu|cung luc|hang loat|'
                                        r'da chon|beberapa|sekaligus|massal',
                                        r'requests?|leave|overtime|don|yeu cau|pengajuan|permintaan|cuti|lembur'),
    'office.copy-last-weeks-shifts': (r'copy|duplicate|sao chep|chep lai|chep ca|menyalin|salin|duplikasi',
                                      r'week|shifts?|roster|schedule|tuan|ca|lich lam viec|sif|shift|jadwal'),
    'office.ask-overtime-for-someone': (r'overtime|ot|extra hours|tang ca|lam them gio|lembur',
                                         r'ask|request|apply|submit|create|add|xin|dang ky|tao|gui|ajukan|mengajukan|(?:me)?minta',
                                         _OTHER_WORKER + '|' + _NAMED_OVERTIME),
    'office.make-a-shift-pattern': (r'shifts?|roster|ca|sif|shift|jadwal',
                                    r'repeat(?:ing)?|recurring|rotation|patterns?|mau (?:lich )?ca|xoay|lap lai|luan phien|pola|berulang|rotasi'),
    'office.reopen-a-locked-week': (r'reopen|unlock|open again|mo lai|mo khoa|(?:mem)?buka (?:kembali|kunci)',
                                     r'week|timesheets?|tuan|minggu'),
    'office.upload-a-punch-file': (r'upload|import|load|nhap|tai (?:len|(?:tep|file) .+ len)|(?:meng)?unggah|(?:meng)?impor',
                                   r'punch(?:es)?|clock file|attlog|luot cham|tep cham cong|file cham cong|tep tu may cham cong|absensi|mesin absen'),
    'office.time-clock-stopped': (r'time clock|clock machine|punches|may cham cong|luot cham|mesin absen(?:si)?|data absensi',
                                   r'stopped|stops|silent|offline|resend|send again|ngung|mat ket noi|gui lai|berhenti|kirim ulang|terputus'),
    'office.match-a-clock-number': (r'clock number|machine number|number on the (?:clock|machine)|ma cham cong|so tren may|so may cham cong|'
                                    r'nomor mesin|nomor absen',
                                    r'match|assign|link|map|ghep|khop|gan|lien ket|(?:men)?cocokkan|(?:meng)?hubungkan|pasangkan'),
    'office.give-a-loan': (r'loan|salary advance|pay advance|khoan vay|cho vay|tam ung luong|pinjaman|uang muka gaji',
                           r'give|add|create|set up|issue|lap|tao|cho|buat|beri|(?:mem)?berikan|mencatat'),
    'office.run-a-pay-run': (r'run (?:a |the )?(?:payroll|pay)|process (?:the )?payroll|'
                             r'(?:start|create|submit|check) (?:a |the |my )?(?:pay run|payroll)|'
                             r'chay luong|tinh luong|kiem tra dot luong|proses gaji|proses penggajian|jalankan penggajian',),
    'office.add-an-employee': (r'(?:add|create|hire|onboard) (?:(?:an?|the|new) ){0,2}(?:employee|staff member)|'
                               r'(?:them|tao)(?: ho so)? nhan vien|(?:tambah|tambahkan|menambahkan|buat)(?: data)? (?:karyawan|pegawai)',),
    'office.approve-leave': (_LEAVE + r'|don xin nghi|ngay nghi|nghi (?:mot|vai) ngay|nghi le', r'approve|duyet|setujui|menyetujui|persetujuan'),
    'office.approve-overtime': (r'overtime|ot|extra hours|tang ca|lam them gio|lembur',
                                r'approve|duyet|setujui|menyetujui'),
    'office.fix-a-clock-time': (_CLOCK + r'|gio ra|gio vao|jam pulang|jam masuk',
                                r'fix|correct|repair|sua|dieu chinh|perbaiki|koreksi'),
    'office.plan-shifts': (r'shifts?|roster|work schedule|ca|lich lam viec|sif|jadwal kerja',
                           r'plan|publish|assign|schedule (?:next week s )?shifts|xep|phan|cong khai|lap lich|atur|buat|terbitkan|susun'),
    'office.send-payslips': (_SLIP, r'send|email|deliver|publish|gui|phat hanh|kirim|mengirim|terbitkan'),
    'office.change-pay': (r'pay|salary|wages?|luong|gaji|upah',
                          r'change|increase|raise|update|pay rise|doi|dieu chinh|tang|cap nhat|ubah|mengubah|naikkan'),
    'office.record-a-leaver': (r'leaver|leaving|resign(?:s|ed|ing|ations?)?|quit(?:s|ting)?|last (?:working )?day|'
                               r'nghi viec|thoi viec|ngay lam viec cuoi cung|pengunduran diri|karyawan keluar|'
                               r'berhenti kerja|(?:karyawan|pegawai|orang) (?:yang |akan |mau )?berhenti|hari terakhir',
                               r'record|approve|register|enter|handle|process|what (?:do|should|must|can) (?:i|we) '
                               r'(?:(?:need|have) to )?do|what next|ghi nhan|duyet|nhap|xu ly|(?:phai|nen|can) lam gi|'
                               r'catat|setujui|menyetujui|apa yang (?:harus|perlu) (?:saya|kami) lakukan|bagaimana cara'),
    'office.close-the-time': (r'close|lock|chot|khoa|tutup|kunci|mengunci|menutup',
                              r'week|weekly|time|timesheets?|tuan|cong|minggu|mingguan'),
}
_GENERIC = {'leave.ask-for-days-off', 'time.clock-in-and-out'}
_PERSONAL = r'my|mine|cua toi|cua minh|toi muon tu|saya sendiri|milik saya'
_EXCLUDE = {
    'office.approve-from-the-inbox': (
        _MANY + '|' + _SPECIFIC_REQUEST + '|' + _LEAVE +
        r'|who approves|nguoi duyet|ai duyet|siapa yang menyetujui|approval path|change who|route|pay|'
        r'gio lam|luong|gaji|izin|jam kerja|hiring|hire|ot|extra hours|time|shifts?|bank|'
        r'resign(?:s|ed|ing|ations?)?|leavers?|pengunduran diri'),
    'office.approve-several-from-the-inbox': _SPECIFIC_REQUEST,
    'office.ask-payai-for-a-report': r'org(?:ani[sz]ation(?:al)?)? charts?|so do to chuc|struktur organisasi',
    'office.build-your-own-report': r'payai|pay ai|government|statutory|pemerintah|nha nuoc|direct reports?',
    'office.download-the-payroll-report': r'payai|pay ai|bank|payslips?|phieu luong|slip gaji|government|statutory',
    'office.prepare-a-government-report': r'payai|pay ai',
    'answers.ask-hr': r'answer (?:an? |the )?(?:employee|hr)|(?<!the )(?<!a )reply (?:in|to)|respond to|'
                      r'dong cau hoi|(?<!cau )tra loi|phan hoi|(?:men)?jawab|(?:mem)?balas',
    'office.answer-an-hr-question': r'my (?:hr )?questions?|from hr|read (?:the |an? )?(?:answer|reply)|cua toi|tu nhan su|doc cau tra loi|cau tra loi cua|pertanyaan saya|dari hr',
    'office.check-an-expense-claim': _MANY + r'|my (?:own )?expenses?|cua toi|saya|submit|apply|ajukan|gui yeu cau',
    'answers.see-your-requests': r'kiem tra yeu cau hoan (?:chi phi|tien)',
    'start.sign-in-and-home': r'(?:change|update|edit|doi|sua|cap nhat|(?:meng)?ubah|ganti) .*'
                              r'(?:sign in|login|dang nhap|email masuk|nama pengguna)',
    'office.change-who-approves-something': _LEAVE + r'|nghi',
    'office.update-company-details-and-logo': r'cars?|vehicles?|fleet|xe (?:hoi|cong ty)|mobil|kendaraan',
    'office.change-a-sign-in': r'my|mine|cua toi|saya|password|mat khau|sandi',
    'office.give-someone-access': r'job|vacancy|hiring|temporary|while away|tam thoi|sementara',
    'office.set-up-the-bank-file': r'account|tai khoan|rekening|download|tai xuong|unduh',
    'office.set-up-shifts-and-working-weeks': (
        r'roster|schedule|assign|phan ca|jadwal|patterns?|repeat(?:ing)?|recurring|rotation|'
        r'(?:thiet lap|tao) (?:mot |cac |nhung )?mau ca|mau ca (?:lap lai|lam viec)|xoay|luan phien|lap lai|pola|berulang|rotasi'),
    'office.ask-for-a-hiring-request': r'approve|reject|withdraw|cancel|delete|edit|duyet|huy|xoa|sua|'
                                       r'setujui|menyetujui|tolak|(?:mem)?batalkan|hapus|ubah',
    'office.open-a-role': r'permission|access|security|publish|careers|phan quyen|hak akses',
    'office.add-a-candidate': r'blacklist|note|interview|feedback|stage|ghi chu|phong van|catatan|wawancara|tahap',
    'office.arrange-an-interview': r'cancel|reschedule|feedback|huy|doi lich|nhan xet|ubah|batalkan|umpan balik',
    'office.send-an-offer': r'withdraw|accept|decline|reject|thu hoi|tu choi|tolak|tarik|terima|vendor|quotation|make an offer on',
    'office.turn-a-candidate-down': r'candidate s offer|applicant s offer',
    'office.confirm-someone-joined': r'meeting|call|cuoc hop|rapat',
    'office.find-someone': _PERSONAL + r'|pay ?slips?|contract|leave|address|email|phone|clock|spreadsheet|excel|'
        r'bank|salary|phieu luong|hop dong|nghi phep|cham cong|slip gaji|cuti|kontrak|absensi',
    'office.renew-or-end-a-contract': _PERSONAL + r'|contract saya|kontrak saya|end date|ngay het han|tanggal berakhir',
    'office.decide-a-probation': _PERSONAL + r'|i (?:have )?passed probation|masa percobaan saya|probation saya',
    'office.promote-or-move-someone': _PERSONAL + r'|jabatan saya|pay|salary|luong|gaji',
    'office.change-a-manager': _PERSONAL + r'|atasan saya|manajer saya|pay|salary|leave|password|luong|mat khau|gaji|cuti',
    'office.update-people-from-a-file': r'payroll|pay run|punch|attendance|leave|luong|cham cong|nghi phep|absensi|gaji|cuti',
    'office.ask-a-new-starter-for-details': _PERSONAL + '|' + _NEW_HIRE_REQUEST + r'|leave|overtime|time off|nghi phep|tang ca|cuti|lembur',
    'office.prepare-for-a-joiner': _PERSONAL + r'|leave|holiday|pay period|nghi phep|ky luong|cuti|bulan',
    'office.see-who-reports-to-whom': r'edit|change|move|doi|sua|ubah|ganti',
    'office.keep-a-document-on-file': _PERSONAL + r'|sick|leave|medical|nghi phep|nghi om|cuti|sakit|dokumen saya',
    'leave.ask-for-days-off': r'approve|approved|cancel|withdraw|status|duyet|huy|rut|setujui|batalkan|tarik|'
                              r'half|nua ngay|setengah|balance|upload|attach|document|medical|sick note',
    'office.see-who-is-late-today': r'missing clock|missing punch|late fee|late pay|leave|yesterday|payslips?|salary|bonus',
    'office.check-hours-and-download': r'my hours|my timesheet|cua toi|jam kerja saya|payslips?|close|closing|lock|unlock|reopen',
    'office.apply-leave-for-someone': r'approve|refuse|decline|reject|cancel|withdraw|duyet|tu choi|huy|rut|tolak|batalkan|setujui',
    'office.check-a-leave-balance': r'my (?:annual )?leave|cua toi|cuti saya',
    'office.refuse-a-leave-request': r'my (?:annual )?leave|cua toi|cuti saya',
    'office.ask-overtime-for-someone': r'approve|reject|duyet|tu choi|tolak|setujui',
    'office.approve-several-requests': r'pay runs?|payroll|bank|dot luong|penggajian|expenses?|chi phi|klaim',
    'office.reopen-a-locked-week': r'my timesheet|cua toi|saya sendiri',
    'office.make-a-shift-pattern': r'delete|remove|xoa|hapus',
    'office.copy-last-weeks-shifts': r'my shifts|my roster|cua toi|jadwal saya',
    'office.upload-a-punch-file': r'payroll|pay data|du lieu luong|data gaji',
    'office.match-a-clock-number': r'phone number|so dien thoai|nomor telepon',
    'office.time-clock-stopped': r'payslip|email|phieu luong|slip gaji',
    'office.close-the-time': r'reopen|unlock|mo khoa|mo lai|(?:mem)?buka (?:kunci|kembali)|download|export|tai|xuat|(?:meng)?unduh|(?:meng)?ekspor',
    'time.clock-in-and-out': r'upload|import|clock number|time clock|clock machine|may cham cong|mesin absen(?:si)?|nomor absen|'
                             r'bang cham cong|fix|correct|forgot|missed|missing|wrong|sua|quen|thieu|lupa|perbaiki|salah',
    'time.ask-for-overtime': _OTHER_WORKER + r'|cancel|withdraw|reject|approve|(?<!gui )duyet|huy|rut|batalkan|tarik|setujui|menyetujui',
    'time.see-and-confirm-shifts': r'copy|duplicate|repeat(?:ing)?|patterns?|rotation|recurring|sao chep|chep lai|chep ca|menyalin|mau (?:lich )?ca|xoay|lap lai|'
                                  r'luan phien|pola|berulang|salin|duplikasi|rotasi|change|swap|edit|cancel|doi ca|tukar|ubah|plan|publish|assign|schedule (?:next week s )?shifts|'
                                  r'xep|phan ca|cong khai|lap lich|atur|buat|terbitkan|susun',
    'time.read-your-timesheet': r'fix|correct|sua|perbaiki|lock|close|khoa|chot|kunci|tutup|unlock|reopen|export|download|tai|xuat|(?:meng)?unduh|(?:meng)?ekspor',
    'pay.open-your-payslip': r'employee|someone|staff|nhan vien|karyawan|pegawai|final|send|deliver|publish|gui|kirim|mengirim|understand|explain|deductions?|taken out|hieu|giai thich|arti|potongan',
    'time.fix-a-clock-time': r'employee|someone|staff|worker|team|nhan vien|karyawan|clock (?:in|out|time) for',
    'office.fix-a-clock-time': r'my (?:clock|punch|timesheet)|i forgot|ask to|request|cua toi|toi quen|yeu cau|saya|meminta',
    'office.approve-overtime': r'several|multiple|bulk|at once|nhieu|cung luc|sekaligus|beberapa|gui duyet|reject|withdraw|cancel|tu choi|huy|tolak|batalkan',
    'office.plan-shifts': r'my shifts|my roster|swap|doi ca|tukar|tang ca|copy|repeat(?:ing)?|pattern|xoay|lap lai|'
                          r'luan phien|pola|berulang|salin|rotasi',
    'office.send-payslips': r'my payslip|my pay slip|cua toi|slip gaji saya|email address|dia chi email',
    'office.change-pay': _SLIP + r'|pay run|pay day|pay date|pay period|pay schedule|pay method|bank|'
                         r'doi chieu|my pay|my salary|ky luong|ngay tra luong|gaji saya|tanggal gaji|rekening',
    'office.record-a-leaver': r'final pay|final settlement|luong khi nghi viec|'
                              r'my (?:resignation|last (?:working )?day)|i (?:(?:m|am|want to) )?(?:leaving|resign(?:ed|ing)?|quit(?:ting)?)|'
                              r'leaving early|last day of (?:the |this )?(?:week|month|year)|don nghi viec cua toi|'
                              r'toi (?:muon |sap )?(?:nghi|thoi) viec|pengunduran diri saya|saya (?:mau |ingin )?'
                              r'(?:resign|berhenti)|cancel|huy|batalkan',
    'office.add-an-employee': (
        _NEW_HIRE_REQUEST + r'|ask a new hire for|invite|joining link|send (?:us )?(?:their )?details|first day|'
        r'moi nguoi moi|gui loi moi|ngay dau|undang|minta|hari pertama|'
        r'bank|account|address|salary|wage|contract|photo|picture|avatar|manager|supervisor|'
        r'email|phone|department|job title|pay rate|tax number|dependants?|dependents?|'
        r'tai khoan|ngan hang|dia chi|luong|hop dong|anh|quan ly|cap tren|dien thoai|phong ban|'
        r'rekening|alamat|gaji|kontrak|foto|atasan|manajer|telepon|departemen'
    ),
    'office.approve-leave': r'several|multiple|bulk|at once|nhieu|cung luc|sekaligus|beberapa|duyet chua|da duyet|cho duyet cua toi|nghi viec|thoi viec',
    'office.run-a-pay-run': r'tim nhan vien|tra cuu ho so nhan vien|send time|gui gio lam|kirim jam kerja|compare|so sanh|bandingkan|membandingkan|persetujuan|disetujui|(?:meng)?ajukan|pay run for approval|payroll (?:data|file|inputs?)',
    'office.load-pay-data': r'bank|ngan hang|export|download|xuat|unduh',
    'office.check-a-payslip': r'my (?:pay|salary)|own|cua toi|slip gaji saya|send|email|deliver|gui|kirim|final|download|unduh',
    'office.compare-with-last-month': r'my pay|my salary|my payslips?|cua toi|gaji saya|slip gaji saya|headcount|attendance',
    'office.send-run-for-approval': _SLIP + r'|bank|loan|bonus|data|file|reject|withdraw|cancel|tu choi|huy|tolak|batalkan',
    'office.download-the-bank-file': r'layout|template|format|mau|thiet lap|set up|configure|upload|tai len|unggah',
    'office.check-final-pay': r'my final|cua toi|gaji terakhir saya|pembayaran akhir saya|tax return|quyet toan thue',
    'office.hold-someones-pay': r'my pay|my salary|pay run|release|lift|remove|cua toi|bo giu|giai toa|gaji saya|lepaskan',
    'office.back-pay-and-part-months': r'my|cua toi|(?:prorata|rapel|gaji) saya|loan|leave|nghi phep|cuti',
    'office.pay-a-bonus': r'my bonus|bonus hours|overtime|thuong cua toi|tang ca|bonus saya|lembur',
    'office.give-a-loan': r'my loan|apply|request|repayment|repay|khoan vay cua toi|xin vay|tra no|pinjaman saya|ajukan|cicilan',
}


def _has(query, pattern):
    return re.search(r'\b(?:' + pattern + r')\b', query) is not None


@lru_cache(maxsize=128)
def _terms(key):
    return {_normalize(phrase) for lang in catalogue()[key]['langs'].values()
            for phrase in [lang['title'], *lang['phrases']]}


def _score(key, query):
    # A specific task outranks a topic embedded in it (fix a missed punch,
    # withdraw a leave request, understand a payslip). Short catalogue tags
    # like "holiday" or "cuti" alone are too broad for recommendations.
    if key in _EXCLUDE and _has(query, _EXCLUDE[key]):
        return 0
    terms = _terms(key)
    if query in terms and ' ' in query:
        return 12
    phrase = any(' ' in term and f' {term} ' in f' {query} ' for term in terms)
    rules = _TASKS.get(key)
    if phrase or (rules and all(_has(query, pattern) for pattern in rules)):
        return (5 if key in _GENERIC else 9) + int(phrase)
    return 0


def _rank(rows, text, screen, limit):
    query = _normalize(text[:1000]) if isinstance(text, str) else ''
    if not query or limit < 1:
        return []
    # A question particle at the end and a request for help can look negative.
    query = re.sub(r' (?:duoc )?khong$', '', query)
    query = re.sub(r'^(?:i (?:don t|dont|do not) know how to|why (?:can t|cant|cannot) i) ', '', query)
    if _has(query, r'waiting (?:for me|to be)|pending (?:my|approval)|awaiting (?:my|approval)|'
                   r'what (?:do i|does my team) (?:need|have) to approve|anything (?:for me )?to approve|'
                   r'(?:is|are) there .* (?:to approve|waiting|pending)|do i have .* to approve|'
                   r'cho (?:toi|minh) duyet|nao (?:dang )?cho duyet|menunggu persetujuan'):
        return []
    query = re.sub(r'\bwho has not clocked in\b', 'who hasn t clocked in', query)
    # These describe a silent device. Keep separate refusals intact.
    query = re.sub(r'\btime clock (?:is not|isn t) sending\b', 'time clock stopped sending', query)
    query = re.sub(r'\bmay cham cong khong (?:con )?gui\b', 'may cham cong ngung gui', query)
    query = re.sub(r'\bmesin absensi tidak (?:lagi )?mengirim\b', 'mesin absensi berhenti mengirim', query)
    # Apostrophes become spaces during normalisation, including curly ones.
    query = re.sub(r' (?:who|that) (?:cannot|can t) do it (?:themselves|themself)$', '', query)
    if (_has(query, r'not|don t|dont|never|can t|cannot|won t|khong|jangan|tidak') or
            _has(unicodedata.normalize('NFC', text[:1000].casefold()), 'đừng')):
        return []
    # A reviewer wants to give a reason. An employee asking why a
    # decision was made needs an answer about their own request.
    query = re.sub(r'(?:reject|refuse|decline) (?:a )?(?:leave )?request and tell (?:the )?employee why$',
                   'refuse a leave request', query)
    if _has(query, r'why|tai sao|vi sao|kenapa|mengapa|'
                   r'entitled|eligible|entitlement|overtime rate|how many days do i get|'
                   r'how much does|how much did payroll|who approved|how many people|'
                   r'quyen loi|duoc huong|berhak|jatah cuti'):
        return []
    if _has(query, _INBOX_BATCH) and not _has(query, _SPECIFIC_REQUEST):
        rows = [row for row in rows if row['key'] != 'office.approve-several-requests']
    # Changing an approval path is distinct from asking who approves.
    # Suppress only competing actions. An unavailable editor must not redirect
    # to submitting a pay run or viewing a roster, or hide unrelated guides.
    route = _score('office.change-who-approves-something', query)
    if route:
        rows = [row for row in rows if row['key'] not in (
            'office.change-pay', 'office.send-run-for-approval', 'office.run-a-pay-run')]
    if _score('office.set-up-shifts-and-working-weeks', query):
        rows = [row for row in rows if row['key'] not in (
            'time.see-and-confirm-shifts', 'office.plan-shifts', 'office.make-a-shift-pattern')]
    change_path = _score('office.change-who-approves-leave', query) or route
    if not change_path and _has(query, r'who approves|ai duyet|siapa yang menyetujui'):
        return []
    if _has(query, 'pay rate') and not _has(query, 'change|increase|raise|update'):
        return []
    if _has(query, r'how many days of') and not _has(query, r'left|remaining'):
        return []
    if (_has(query, r'policy|policies|rules|chinh sach|noi quy|kebijakan|aturan') and
            not _score('office.set-leave-rules-for-a-group', query) and
            not _has(query, r'find|read|open|where|doc|tim|xem|o dau|baca|cari|lihat')):
        return []
    if _has(query, r'what is|what are|la gi|apa itu') and not _has(query, _SLIP + r'|home page|leave balance'):
        return []
    if _has(query, r'check (?:a )?leave balance') and any(
            row['key'] == 'office.check-a-leave-balance' for row in rows):
        query = re.sub(r'check (?:a )?leave balance', 'check an employee s leave balance', query)
    leave_tasks = {key for key in _LEAVE_TASKS if _score(key, query)}
    # A saved approval has its own officer action. Never fall back to a
    # personal withdrawal, a waiting decision or an approval path edit.
    if 'office.cancel-approved-leave' in leave_tasks:
        if _has(query, r'my (?:own |approved |annual |sick )*(?:leave|time off|request)|cua (?:toi|minh)|cuti saya'):
            return []
        leave_tasks = {'office.cancel-approved-leave'}
    elif (_has(query, r'withdraw|rut|tarik') and _has(query, r'approved|da (?:duoc )?duyet|disetujui')
          and _has(query, _LEAVE)):
        return []
    if leave_tasks:
        # Do not suggest approval, a personal request or a balance lookup
        # instead of an unavailable correction, export or set-up screen.
        rows = [row for row in rows if row['key'] in leave_tasks]
        if 'office.download-leave-records' in leave_tasks or 'office.add-leave-days' in leave_tasks:
            rows = [row for row in rows if row['key'] != 'office.check-a-leave-balance']
    # A mixed search defaults to self-service for a personal correction.
    # In the office drawer the same short question opens attendance review.
    if ({'time.fix-a-clock-time', 'office.fix-a-clock-time'} <= {row['key'] for row in rows} and
            _score('time.fix-a-clock-time', query) and query not in _terms('office.fix-a-clock-time')):
        rows = [row for row in rows if row['key'] != 'office.fix-a-clock-time']
    ranked = sorted(((_score(row['key'], query), row) for row in rows), key=lambda pair: -pair[0])
    if not ranked or not ranked[0][0]:
        # Only a request about the current screen can fall back to it. An
        # unrelated or inaccessible task must not turn into the local video.
        if screen and re.fullmatch(
                r'how (?:do|can) i (?:do this|use this(?: screen| page)?)|show me how(?: to do this)?|'
                r'explain this screen|how does this work|giai thich man hinh nay|jelaskan halaman ini|'
                r'lam (?:the nao|sao)(?: de)? (?:dung man hinh nay|lam viec nay)|'
                r'bagaimana cara (?:menggunakan halaman ini|melakukan ini)', query):
            if isinstance(screen, dict):
                local = [row for row in rows if row.get('screen') and
                         all(screen.get(k) == value for k, value in row['screen'].items())]
            else:
                local = [row for row in rows if matches(catalogue()[row['key']], screen)]
            return local[:limit] if len(local) == 1 else []
        return []
    best = ranked[0][0]
    close = [row for score, row in ranked if best - score < 3]
    if len({row['group'] for row in close}) > 1:
        return []
    return close[:limit]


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
    def _offer(self, user, text, role=None, screen=None, limit=2):
        rows = self._guides(user, role=role)
        return _rank(rows, text, screen, limit)

    @api.model
    def offer(self, text, screen=None):
        """The drawer's player supports office guides. Portal callers get only
        their own employee directory, even with a forged office screen."""
        user = self.env.user
        office = user._is_internal() and not user._pb_portal_only()
        role = 'office' if office else 'employee'
        if not isinstance(screen, dict if office else str):
            screen = None
        rows = self._offer(user, text, role=role, screen=screen)
        results = []
        for row in rows:
            guide = catalogue()[row['key']]
            languages = _office_screens(guide) if row['role'] == 'office' else ('en', 'vi')
            results.append(dict(row, titles={code: guide['langs'][code]['title'] for code in languages}))
        return results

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
