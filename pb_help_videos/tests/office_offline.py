"""Run directly with python3. No database, framework or third-party packages."""
import importlib.util
import sys
import xml.etree.ElementTree as ET
import unittest
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1]
RUN = 'office.run-a-pay-run'
HIRE = 'office.add-an-employee'
LEAVE = 'office.approve-leave'
CLOSE = 'office.close-the-time'
EMP = 'leave.ask-for-days-off'


def load(name):
    spec = importlib.util.spec_from_file_location('offline.' + name, MODULE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


request = Obj(not_found=lambda: 404, httprequest=Obj(environ={}))
http = Obj(request=request, route=lambda *a, **kw: lambda f: f)
with patch.dict(sys.modules, {
    'odoo': Obj(api=Obj(model=lambda f: f), models=Obj(AbstractModel=object), http=http),
    'odoo.http': http, 'odoo.tools': Obj(config={}), 'odoo.exceptions': Obj(AccessError=PermissionError),
    'odoo.addons.pb_me_portal.models.pb_me_home': Obj(portal_path=lambda path: path),
    'odoo.addons.pb_me_portal.controllers.portal': Obj(PbMePortal=object),
}):
    v = load('videos')
    sys.modules['offline.videos'] = v
    controllers = load('controllers')
    routes = controllers.HelpVideos()


class Env(dict):
    lang = 'en_US'
    uid = 42
    internal = True
    portal_only = False
    allowed = True
    cr = Obj(savepoint=lambda flush: nullcontext())

    def __init__(self):
        super().__init__()
        self.groups = set()
        self.user = Obj(id=self.uid, _is_internal=lambda: self.internal, _pb_portal_only=lambda: self.portal_only,
                        has_group=self.groups.__contains__)
        self.visibility = {'items': {1: 'on'}, 'sections': {2: 'on'}}
        self.sidebar = []
        self['pb.sidebar.item'] = Obj(visibility_for=lambda user: self.visibility,
                                      get_sidebar_data=lambda: self.sidebar)
        for name in ('hr.employee', 'hr.overtime.request', 'biz.approval.request'):
            self[name] = Obj(has_access=lambda mode: self.allowed)
        ok = lambda: self.allowed
        self.recruiter = True
        self['pb.hiring'] = Obj(can_open=ok, _can_recruit=lambda: self.recruiter, _line_managers_move=lambda: False)
        self['pb.hiring.requisition'] = Obj(_can_raise=ok)
        self['hr.applicant'] = Obj(has_access=lambda mode: self.allowed and mode == 'create')
        self['pb.people'] = Obj(get_employee_360=self.check, _vault_is_hr=ok)
        self['pb.employee.document.category'] = self['pb.employee.document'] = Obj(has_access=lambda mode: self.allowed)
        self['pb.contractlife'] = Obj(_cl_may_list=ok, _can_write=ok)
        self['pb.probation'] = Obj(_pr_may_list=ok, _can_write=ok, review_recommendation=self.check)
        self['pb.job.change.board'] = Obj(_can=ok)
        self['pb.orgchart'] = Obj(_may_write=ok)
        self['pb.joining.board'] = Obj(can_open=ok, _can_manage=ok)
        self['pb.updates.desk'] = Obj(_gate=lambda: Obj(_may_write=lambda model: self.allowed and model == 'hr.employee'))
        self['pb.today'] = Obj(_require_officer=self.check)
        self['pb.time.review'] = Obj(export_view=self.check)
        self['pb.shift.patterns'] = Obj(_require_maker=self.check)
        self['pb.clock.lens'] = Obj(_is_officer=lambda: self.allowed, _is_manager=lambda: self.allowed)
        self['pb.attendance.import.wizard'] = Obj(_require_officer=self.check, import_modes=lambda: [{'key': 'punches'}])
        self['pb.payruns'] = Obj()
        self['pb.approval.inbox'] = self['pb.import'] = self['pb.import.wizard'] = Obj()
        for name in ('hr.payslip.run', 'hr.formula.config', 'hr.payroll.import.batch', 'hr.payroll.import.line',
                     'hr.payslip', 'hr.payslip.line', 'pb.bank.file', 'pb.loan', 'hr.full.final.settlement',
                     'hr.payroll.retro.adjustment', 'hr.payroll.proration.line'):
            self[name] = Obj(has_access=lambda mode: self.allowed)
        self['pb.payrun.results'] = Obj(_check_access=self.check)
        self['pb.payslip.review'] = Obj(_can_hold_here=lambda: self.allowed)
        self['pb.money.approval.mixin'] = Obj(_pay_groups_held=lambda: self.allowed)
        self['pb.incentives'] = Obj(_can_write=lambda: self.allowed, _can_approve=lambda: self.allowed)
        self['pb.oneoff.feed'] = Obj()
        self['pb.loans'] = Obj(_can_read=lambda: self.allowed)
        self['pb.fullfinal'] = Obj(_detail_model='hr.full.final.settlement')
        self['pb.retro'] = Obj(_detail_model='hr.payroll.retro.adjustment')
        self['pb.proration'] = Obj(_detail_model='hr.payroll.proration.line')
        self['pb.new.hire'] = Obj(_gate=self.check)
        self['hr.leave'] = Obj(has_access=lambda mode: self.allowed, search=lambda *a, **kw: Obj(ids=[42]))
        self['pb.leave.setup'] = Obj(_can_write=ok)
        self['pb.leave.policy.studio'] = Obj(_can_manage=ok)
        self['pb.holidays'] = Obj(_can_edit=ok)
        self['pb.close'] = Obj(_require_officer=self.check)
        self['pb.timeoff'] = Obj(_require_officer=self.check, _co_ids=lambda: [7],
                                 _editable_approved=lambda ids: 42 in ids)
        self['pb.ot.desk'] = Obj(_require_manager=self.check)
        self['pb.time.hub'] = self['hr.shift.planning.grid'] = Obj(_require_officer=self.check)
        self['pb.attendance.flow'] = Obj(_is_officer=lambda: self.allowed)
        self['hr.shift.planning'] = self['pb.resignation'] = Obj(has_access=lambda mode: self.allowed)
        self['pb.pay.delivery'] = Obj(_require_access=self.check)
        self['pb.contracts'] = Obj(_pbpb_can_change=lambda: self.allowed)
        self['pb.job.change'] = Obj(_may_prepare=lambda: self.allowed)
        self['pb.pay.builder'] = Obj(change_send=self.check)
        self['pb.exits'] = Obj(_can_write=lambda: self.allowed)
        self['pb.wf.lock'] = Obj(_pb_can_manage=lambda: self.allowed)

    def check(self):
        if not self.allowed:
            raise PermissionError

    def ref(self, name, raise_if_not_found=False):
        return Obj(id=1, sudo=lambda: Obj(section_id=Obj(id=2)))


class EmployeeHelp(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = v.HelpVideos()
        self.env = self.model.env = Env()
        self.env._ = lambda message: message
        self.env.cr = Obj(savepoint=lambda flush: nullcontext(), dbname='test')
        self.env['pb.help.videos'] = self.model
        self.http = Obj(path='/my/wall', environ={})
        self.enterContext(patch.object(v, 'request', Obj(httprequest=self.http)))
        self.employee = self.enterContext(patch.object(v, 'is_employee', return_value=True))
        self.enterContext(patch.object(v, 'media_root', return_value=self.root))
        self.pages = self.enterContext(patch.object(v, '_registered_pages', return_value={
            '/my/wall', '/my/home', '/my/more', '/my/payslips', '/my/security',
        }))

    def record(self, *keys):
        for key in keys:
            (self.root / key).mkdir()
            (self.root / key / 'en.en.mp4').write_bytes(b'example')

    def test_one_lookup_and_correct_first_guide(self):
        first = 'start.sign-in-and-home'
        self.record(first, 'start.put-on-your-phone', 'pay.open-your-payslip', EMP, RUN)
        for path in ('/my', '/my/wall', '/my/home', '/my/more'):
            self.http.path = path
            data = self.model._employee_help()
            self.assertIs(data, self.model._employee_help())
            self.assertEqual(data['page'][0]['key'], first)
            self.assertEqual(data['page'][0]['duration'], '30 s')
            self.assertEqual(data['groups']['Start here'][0]['duration'], '30 s')
            self.assertEqual(list(data['groups']), ['Start here', 'Pay'])
            self.assertEqual(len(data['groups']['Start here']), 2)
        self.assertEqual(self.employee.call_count, 4)
        self.assertEqual(self.pages.call_count, 4)
        self.assertEqual(v.catalogue()[first]['order'], 1)
        self.assertIn('/my', v.catalogue()[first]['pages'])
        self.assertIn('/my/wall', v.catalogue()[first]['pages'])

    def test_employee_lengths(self):
        for lang, short, long in [('en', '32 s', '1 min 41 s'), ('vi', '32 giây', '1 phút 41 giây'),
                                  ('id', '32 dtk', '1 mnt 41 dtk')]:
            self.assertEqual(v._duration(32, lang), short)
            self.assertEqual(v._duration(101, lang), long)

    def test_nonmatching_page_and_full_library(self):
        self.record('pay.open-your-payslip')
        for path in ('/my/security', '/my/help-videos'):
            self.http.path = path
            result = self.model._employee_help()
            self.assertFalse(result['page'])
            self.assertEqual(result['groups']['Pay'][0]['key'], 'pay.open-your-payslip')
            self.assertEqual(result['is_library'], path == '/my/help-videos')
        self.employee.return_value = False
        self.env.uid += 1
        self.assertFalse(self.model._employee_help())

    def test_empty_or_failed_help_stays_off_the_page(self):
        self.assertFalse(self.model._employee_help())
        self.assertFalse(self.model._employee_help())
        self.employee.assert_called_once()
        self.pages.assert_not_called()
        self.http.environ = {}
        self.employee.side_effect = RuntimeError('unavailable')
        with self.assertLogs(v.__name__, level='WARNING'):
            self.assertFalse(self.model._employee_help())

    def test_header_link_and_shared_directory(self):
        xml = ET.parse(MODULE / 'views/videos.xml')
        insert = xml.find(".//template[@id='page_help']/xpath")
        self.assertEqual(insert.get('position'), 'after')
        self.assertIn('o_pbme_topbar', insert.get('expr'))
        strip = insert.find("div[@t-if='video_help']")
        self.assertIsNotNone(strip.find("t[@t-if='page_videos']"))
        self.assertIsNotNone(strip.find("a[@href='/my/help-videos']"))
        self.assertEqual(len(xml.findall(".//t[@t-call='pb_help_videos.directory']")), 2)
        self.assertEqual(len(xml.findall('.//dialog')), 1)
        self.assertEqual(len(xml.findall(".//input[@type='search']")), 1)


class Office(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = request.env = Env()
        self.model = v.HelpVideos()
        self.model.env = self.env
        self.model.with_user = lambda user: self.model
        for module in (v, controllers):
            self.enterContext(patch.object(module, 'media_root', return_value=self.root))
        self.rows = v.catalogue()

    def put(self, key, *names):
        folder = self.root / key
        folder.mkdir(exist_ok=True)
        for name in names:
            (folder / name).write_bytes(b'file')
        return folder

    def test_across_areas_search_phrases(self):
        def matches(key, query, lang='en'):
            return v._matches_text({'key': key, 'page_lang': lang}, v._normalize(query))
        inbox = 'office.approve-from-the-inbox'
        self.assertTrue(matches(inbox, 'How do I approve a request?'))
        self.assertTrue(matches(inbox, 'duyệt yêu cầu', 'vi'))
        self.assertTrue(matches(inbox, 'setujui permintaan', 'id'))
        for kind in ('leave', 'overtime', 'time off', 'a pay run'):
            self.assertFalse(matches(inbox, 'approve a request for ' + kind))
        self.assertTrue(matches('answers.ask-hr', 'How do I see the answer to my HR question?'))

    def test_across_areas_permissions_and_direct_links(self):
        rows = deepcopy(self.rows)
        self.enterContext(patch.object(v, 'catalogue', return_value=rows))
        self.enterContext(patch.object(routes, '_stream', return_value=206))
        self.enterContext(patch.object(v, 'is_employee', return_value=False))
        batch = [r for r in rows.values() if 92 <= r['order'] <= 101]
        self.assertEqual(len(batch), 10)
        env = self.env
        env.update({
            'pb.expense.claim': Obj(), 'pb.wall.post': Obj(), 'pb.govt.reports': Obj(),
            'pb.hr.comm.post': Obj(has_access=lambda mode: env.allowed and mode == 'create'),
            'pb.ask.hr': Obj(_can_act=lambda: env.allowed),
            'pb.payai.report': Obj(_gate=env.check),
            'pb.filing.flow': Obj(_require_officer=env.check),
            'pb.audit.console': Obj(_require_manager=env.check),
            'pb.report.builder': Obj(can_open=lambda: env.allowed),
            'pb.report.definition': Obj(has_access=lambda mode: env.allowed and mode == 'create'),
        })
        for row in batch:
            row['langs']['en']['seconds'] = 80
            self.put(row['key'], 'en.en.mp4', 'en.id.vtt')
        for row in batch:
            key, rule = row['key'], row['access']['rule']
            with self.subTest(key=key):
                env.groups.clear()
                for group in row['access'].get('groups') or ['base.group_user']:
                    env.groups.add(group)
                    if rule == 'filings':
                        env.visibility['items'][1] = 'hidden'
                    self.assertTrue(v.office_allowed(env, row))
                    self.assertIn(key, [r['key'] for r in v._office_videos(env, row['screen'])])
                    self.assertEqual(routes.office_video_media(key, 'en.id.vtt'), 206)
                    self.assertEqual([r['key'] for r in self.model.offer(row['langs']['en']['title'])], [key])
                    env.groups.clear()
                if rule in ('wall_publish', 'filings', 'audit'):
                    self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 404)
                env.groups.update(row['access'].get('groups', ()))
                env.allowed = False
                self.assertFalse(v.office_allowed(env, row))
                self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 404)
                env.allowed = True
                if rule == 'filings':
                    env.visibility['sections'][2] = 'hidden'
                    self.assertTrue(v.office_allowed(env, row))
                    env.visibility['sections'][2] = 'locked'
                    self.assertFalse(v.office_allowed(env, row))
                    env.visibility['sections'][2] = 'on'
                    env.sidebar = [{'restricted': True, 'items': [{'action_tag': row['screen']['tag']}]}]
                    self.assertFalse(v.office_allowed(env, row))
                    env.sidebar = []
                env.portal_only = True
                self.assertFalse(v.office_allowed(env, row))
                env.portal_only = False
                env.visibility['items'][1] = 'locked'
                env.sidebar = [{'restricted': True, 'items': [{'action_tag': row['screen']['tag']}]}]
                self.assertFalse(v.office_allowed(env, row))
                env.sidebar = []
                env.visibility['items'][1] = 'on'
                if rule in ('report_builder', 'filings', 'audit'):
                    env['pb.tenancy'] = Obj(feature_state=lambda name: (False, ''))
                    self.assertFalse(v.office_allowed(env, row))
                    del env['pb.tenancy']
        del env['pb.expense.claim']
        self.assertFalse(v.office_allowed(env, rows['office.check-an-expense-claim']))
        self.assertTrue(v.office_allowed(env, rows['office.approve-from-the-inbox']))
        del env['pb.payai.report']
        self.assertFalse(v.office_allowed(env, rows['office.ask-payai-for-a-report']))

    def test_setup_permissions_search_and_private_media(self):
        rows = deepcopy(self.rows)
        self.enterContext(patch.object(v, 'catalogue', return_value=rows))
        setup = [row for row in rows.values() if 82 <= row['order'] <= 91]
        self.assertEqual(len(setup), 10)
        env = self.env
        allowed = lambda: env.allowed
        def require_template_write():
            if not env.template_writer:
                raise PermissionError
            env.check()

        env.update({
            'pb.access': Obj(_require=env.check, can_manage=lambda: 'biz_access.group_access_manager' in env.groups),
            'pb.approval.matrix': Obj(_can_config=allowed),
            'pb.company.profile': Obj(_may_edit=allowed),
            'pb.workforce.setup': Obj(_can_read=allowed, _can_edit=allowed),
            'pb.formula.studio': Obj(_can_edit=allowed),
            'pb.statutory.wizard': Obj(_require_manager=env.check),
            'vietnam.insurance.policy': Obj(), 'pb.statutory.proposal': Obj(),
            'pb.doc.studio': Obj(_require=require_template_write), 'pb.bank.layout.studio': Obj(_require=env.check),
        })
        env.template_writer = False
        self.enterContext(patch.object(v, 'is_employee', return_value=False))
        stream = self.enterContext(patch.object(routes, '_stream', return_value=206))
        for row in setup:
            key = row['key']
            row['langs']['en']['seconds'] = 80
            self.put(key, 'en.en.mp4', 'en.id.vtt')
        cover = 'office.hand-over-access-while-away'
        for group in ('om_hr_payroll.group_hr_payroll_user', 'hr.group_hr_user',
                      'hr.group_hr_manager', 'base.group_portal'):
            env.groups.clear()
            env.groups.add(group)
            env.portal_only = group == 'base.group_portal'
            if not env.portal_only:
                env.groups.add('base.group_user')
            with self.subTest(group=group):
                self.assertEqual([r['key'] for r in self.model.office_guides()], [] if env.portal_only else [cover])
                for row in setup:
                    if row['key'] != cover or env.portal_only:
                        self.assertFalse(self.model.offer(row['langs']['en']['title']))
                        self.assertEqual(routes.office_video_media(row['key'], 'en.en.mp4'), 404)
        stream.assert_not_called()
        env.portal_only = False
        letter = rows['office.change-a-letters-wording']
        env.groups.update(('base.group_user', 'pb_hiring.group_hiring_admin'))
        hiring_model = env['pb.hiring']
        for hiring in (True, False):
            if not hiring:
                del env['pb.hiring']
                env.groups.remove('pb_hiring.group_hiring_admin')
            for env.template_writer in (False, True):
                with self.subTest(hiring=hiring, write=env.template_writer):
                    for guides in (self.model.office_guides(), v._office_videos(env, letter['screen']),
                                   self.model.offer(letter['langs']['en']['title'])):
                        self.assertEqual(letter['key'] in [g['key'] for g in guides], env.template_writer)
                    self.assertEqual(routes.office_video_media(letter['key'], 'en.en.mp4'),
                                     206 if env.template_writer else 404)
        env['pb.hiring'] = hiring_model
        for row in setup:
            key = row['key']
            with self.subTest(key=key):
                env.groups.clear()
                env.groups.add(row['access']['groups'][0])
                if row['access']['rule'] == 'access_manage':
                    env.groups.add('biz_access.group_access_manager')
                self.assertTrue(v.office_allowed(env, row))
                self.assertIn(key, [r['key'] for r in v._office_videos(env, row['screen'])])
                self.assertEqual(routes.office_video_media(key, 'en.id.vtt'), 206)
                with patch.object(env, 'ref', return_value=False):
                    self.assertFalse(v.office_allowed(env, row))
                env.sidebar = [{'restricted': True, 'items': [{'match_action_tags': [row['screen']['tag']]}]}]
                self.assertFalse(v.office_allowed(env, row))
                env.sidebar = []
                env.groups.add('pb_hiring.group_hiring_only')
                self.assertFalse(v.office_allowed(env, row))
                env.groups.remove('pb_hiring.group_hiring_only')
                env.allowed = False
                self.assertFalse(v.office_allowed(env, row))
                self.assertEqual(routes.office_video_media(key, 'en.id.vtt'), 404)
                env.allowed = True
        env.groups.update(('base.group_user', 'hr_attendance.group_hr_attendance_officer'))
        env.visibility['items'][1] = 'locked'
        self.assertTrue(v.office_allowed(env, rows[cover]))
        self.assertFalse(v.office_allowed(env, rows['office.set-up-shifts-and-working-weeks']))
        env.portal_only = True
        self.assertFalse(any(v.office_allowed(env, row) for row in setup))

    def test_setup_never_falls_back_to_another_task(self):
        for question, key in [('Change who approves a pay run', 'office.change-who-approves-something'),
                              ('Change who approves leave', 'office.change-who-approves-leave'),
                              ('Change the bank file format', 'office.set-up-the-bank-file'),
                              ('Change a colleague’s sign-in email', 'office.change-a-sign-in')]:
            with self.subTest(question=question):
                self.assertFalse(v._rank([r for k, r in self.rows.items() if k != key], question, None, 2))

    def test_new_office_gates_and_private_media(self):
        rows = deepcopy(self.rows)
        new = [row for row in rows.values() if 24 < row['order'] <= 81]
        self.assertEqual(len(new), 57)
        self.enterContext(patch.object(v, 'catalogue', return_value=rows))
        for row in new:
            key = row['key']
            with self.subTest(key=key):
                self.put(key, 'en.en.mp4')
                row['langs']['en']['seconds'] = None
                self.assertFalse(v._screen_files(self.root, key, 'en'))
                row['langs']['en']['seconds'] = 90
                self.env.groups.clear()
                self.env.recruiter = row['access']['rule'] != 'raise_request'
                if row['access'].get('groups'):
                    self.assertFalse(v.office_allowed(self.env, row))
                    self.env.groups.add(row['access']['groups'][0])
                self.assertTrue(v.office_allowed(self.env, row))
                self.assertEqual([g['key'] for g in v._office_videos(self.env, row['screen'])], [key])
                for bucket, item in [('items', 1), ('sections', 2)]:
                    self.env.visibility[bucket][item] = 'locked'
                    self.assertFalse(v.office_allowed(self.env, row))
                    self.env.visibility[bucket][item] = 'on'
                self.env.allowed = False
                self.assertFalse(v.office_allowed(self.env, row))
                self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 404)
                self.env.allowed = True
                self.env.portal_only = True
                self.assertFalse(v.office_allowed(self.env, row))
                self.env.portal_only = False
                (self.root / key / 'en.en.mp4').unlink()

    def test_leave_officer_without_attendance(self):
        # visibility_for keeps a hidden item when its attendance groups are missing.
        self.env.visibility['items'][1] = 'hidden'
        self.env.groups.update(('hr_holidays.group_hr_holidays_user', 'hr_holidays.group_hr_holidays_manager'))
        batch = [r for r in self.rows.values() if 71 <= r['order'] <= 81]
        self.assertEqual(len(batch), 11)
        batch.append(self.rows[LEAVE])
        for row in batch:
            self.put(row['key'], 'en.en.mp4')
        visible = lambda: {r['key'] for r in self.model.office_guides()}
        self.assertEqual(visible(), {r['key'] for r in batch})
        self.assertTrue(v.office_allowed(self.env, self.rows[LEAVE]))
        self.assertFalse(v.office_allowed(self.env, self.rows['office.approve-several-requests']))
        key = 'office.check-a-leave-balance'
        with patch.object(routes, '_stream', return_value=206):
            self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 206)
            self.assertEqual(routes.office_video_media(LEAVE, 'en.en.mp4'), 206)
            with patch.object(self.env['pb.timeoff'], '_require_officer', side_effect=PermissionError):
                self.assertFalse(visible())
                self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 404)
        self.env.groups.clear()
        self.env.groups.add('base.group_system')
        self.assertFalse(visible())  # Officer rights alone do not open the lens.
        self.env.sidebar = [{'items': [{'action_tag': 'pb_timeoff'}]}]
        self.assertIn(key, visible())
        self.assertNotIn('office.add-leave-days', visible())
        self.assertNotIn('office.cancel-approved-leave', visible())
        self.env.portal_only = True
        self.assertFalse(visible())

    def test_role_hidden_workforce_requires_another_time_off_menu(self):
        self.env.visibility['items'][1] = 'hidden'
        self.env.groups.update(('hr_attendance.group_hr_attendance_manager',
                                'hr_holidays.group_hr_holidays_user'))
        self.put(LEAVE, 'en.en.mp4')
        self.assertTrue(self.model.office_guides())  # Search opens the lens.
        self.env.groups.add('pb_hiring.group_hiring_only')
        self.assertFalse(self.model.office_guides())
        self.env.groups.remove('pb_hiring.group_hiring_only')
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (False, 'hidden'))
        self.assertFalse(self.model.office_guides())
        del self.env['pb.tenancy']
        ref = self.env.ref
        def no_lens(name, **kwargs):
            return None if name == 'pb_mission.action_pb_workforce' else ref(name, **kwargs)
        with patch.object(self.env, 'ref', side_effect=no_lens):
            self.assertFalse(self.model.office_guides())
            self.assertFalse(self.model.offer('How do I approve leave?'))
            self.assertEqual(routes.office_video_media(LEAVE, 'en.en.mp4'), 404)
            child = {'action_xmlid': 'pb_timeoff.action_pb_timeoff'}
            parent = {'children': [child]}
            section = {'items': [parent]}
            self.env.sidebar = [section]
            self.assertTrue(self.model.office_guides())
            for entry in (section, parent, child):
                entry['restricted'] = True
                self.assertFalse(self.model.office_guides())
                entry['restricted'] = False
            self.env.visibility['items'][1] = 'locked'
            self.assertFalse(self.model.office_guides())

    def test_leave_screens_and_write_rights(self):
        allowed = lambda key: v.office_allowed(self.env, self.rows['office.' + key])
        self.env.groups.add('hr_holidays.group_hr_holidays_user')
        self.assertTrue(allowed('add-leave-days'))
        self.assertTrue(allowed('cancel-approved-leave'))
        self.assertTrue(allowed('refuse-a-leave-request'))
        self.assertFalse(allowed('change-who-approves-leave'))
        self.env['hr.leave'].has_access = lambda mode: mode == 'read'
        self.assertFalse(allowed('apply-leave-for-someone'))
        self.assertFalse(allowed('cancel-approved-leave'))
        self.assertFalse(allowed('refuse-a-leave-request'))
        self.assertTrue(allowed('check-a-leave-balance'))
        self.env.groups.add('hr_holidays.group_hr_holidays_manager')
        self.assertTrue(allowed('add-a-kind-of-leave'))
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (False, ''))
        self.assertFalse(allowed('add-a-kind-of-leave'))
        self.assertFalse(allowed('add-leave-days'))
        del self.env['pb.tenancy']
        self.env['pb.holidays']._can_edit = lambda: False
        self.env['pb.leave.policy.studio']._can_manage = lambda: False
        self.assertFalse(allowed('add-public-holidays'))
        self.assertFalse(allowed('set-leave-rules-for-a-group'))
        del self.env['pb.leave.setup']
        self.assertFalse(allowed('add-a-kind-of-leave'))
        del self.env['pb.timeoff']
        self.assertFalse(allowed('download-leave-records'))
        self.assertFalse(allowed('see-who-is-off'))
        self.assertTrue(allowed('approve-several-requests'))

    def test_approved_change_requires_an_editable_request(self):
        key = 'office.cancel-approved-leave'
        allowed = lambda: v.office_allowed(self.env, self.rows[key])
        self.env.groups.add('hr.group_hr_manager')
        self.assertFalse(allowed())
        self.env.groups.add('hr_holidays.group_hr_holidays_user')
        def search(domain, order, limit):
            self.assertIn(('company_id', 'in', [7]), domain)
            self.assertIn(('state', '=', 'validate'), domain)
            self.assertEqual(order, 'id desc')
            return Obj(ids=[42] if ('id', '<', 43) in domain else list(range(106, 42, -1)))
        self.env['hr.leave'].search = search
        self.assertTrue(allowed())
        with patch.object(routes, '_stream', return_value=206) as stream:
            self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 206)
            self.env['pb.timeoff']._editable_approved = lambda ids: False
            self.assertFalse(allowed())
            self.assertEqual(routes.office_video_media(key, 'en.en.mp4'), 404)
            stream.assert_called_once()
        del self.env['pb.timeoff']._editable_approved
        self.assertFalse(allowed())

    def test_leave_neighbours_when_the_office_guide_is_hidden(self):
        personal = [r for r in self.rows.values() if r['role'] != 'office']
        for q in ['cancel approved leave', 'rút ngắn kỳ nghỉ đã duyệt', 'batalkan cuti yang disetujui',
                  'apply for leave for someone', 'reject a leave request', 'add leave days',
                  'correct an employee leave balance', 'who is off this month', 'change who approves leave']:
            self.assertEqual(v._rank(personal, q, None, 2), [], q)
        self.assertEqual(v._rank(personal, 'check leave balance', None, 1)[0]['key'], 'leave.see-days-left')

    def test_hiring_permissions_and_indonesian_media(self):
        rows = deepcopy(self.rows)
        self.enterContext(patch.object(v, 'catalogue', return_value=rows))
        hiring = {k: r for k, r in rows.items() if r.get('screen', {}).get('tag') == 'pb_hiring_hub'}
        self.assertEqual(len(hiring), 10)
        self.env.groups.add('base.group_user')
        visible = lambda: {k for k, r in hiring.items() if v.office_allowed(self.env, r)}
        manager = 'office.ask-for-a-hiring-request'
        offer = 'office.send-an-offer'
        self.assertEqual(visible(), set(hiring) - {manager})
        self.env.lang = 'id_ID'
        folder = self.put(offer, 'id.id.mp4', 'id.vi.vtt')
        # A screen language with no recorded length is not offered.
        hiring[offer]['langs']['id']['seconds'] = 0
        self.assertFalse(v._screen_files(self.root, offer, 'id'))
        hiring[offer]['langs']['id']['seconds'] = 80
        guide, = v._office_videos(self.env)
        self.assertEqual((guide['lang'], guide['voices'], guide['captions']), ('id', ['id'], ['vi']))
        suggestion, = self.model.offer('Kirim tawaran kerja')
        self.assertEqual(suggestion['titles']['id'], hiring[offer]['langs']['id']['title'])
        self.assertEqual(v.media_file(self.root, offer, 'id', 'mp4', 'id', exact=True), folder / 'id.id.mp4')
        self.env['hr.applicant'].has_access = lambda mode: False
        self.assertNotIn('office.add-a-candidate', visible())
        self.env.recruiter = False
        self.assertEqual(visible(), {manager})
        self.assertEqual(routes.office_video_media(offer, 'id.id.mp4'), 404)
        self.env['pb.hiring.requisition']._can_raise = lambda: False
        self.assertFalse(visible())
        self.env['pb.hiring']._line_managers_move = lambda: True
        self.assertEqual(visible(), {'office.move-a-candidate-on', 'office.turn-a-candidate-down'})
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (key != 'lifecycle',))
        self.assertFalse(visible())
        del self.env['pb.tenancy'], self.env['pb.hiring']
        self.assertFalse(visible())

    def test_people_tabs_and_action_rights(self):
        rows = {r['access']['rule']: r for r in self.rows.values() if 50 < r['order'] <= 60}
        self.assertEqual(len(rows), 10)
        for row in rows.values():
            self.env.groups.update(row['access']['groups'])
        visible = lambda: {k for k, row in rows.items() if v.office_allowed(self.env, row)}
        self.assertEqual(visible(), set(rows))
        self.env['pb.orgchart']._may_write = lambda: False
        self.env['pb.employee.document'].has_access = lambda mode: mode == 'read'
        self.env['pb.job.change.board']._can = lambda: False
        self.env['pb.joining.board']._can_manage = lambda: False
        self.assertEqual(visible(), {'chart', 'find_person', 'updates', 'renewal', 'probation'})
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (key != 'lifecycle', 'lock', ''))
        self.env['pb.joining.board']._can_manage = lambda: True
        self.assertEqual(visible(), {'chart', 'find_person', 'updates'})
        for model in ('pb.orgchart', 'pb.people', 'pb.updates.desk'):
            del self.env[model]
        self.assertFalse(visible())

    def test_time_permissions_and_optional_tools(self):
        self.env.groups.update(['hr_attendance.group_hr_attendance_officer',
                                'hr_attendance.group_hr_attendance_manager'])
        allowed = lambda key: v.office_allowed(self.env, self.rows['office.' + key])
        self.env['pb.clock.lens']._is_manager = lambda: False
        self.assertTrue(allowed('match-a-clock-number'))
        self.assertFalse(allowed('time-clock-stopped'))
        self.env['pb.attendance.import.wizard'].import_modes = lambda: [{'key': 'days'}]
        self.assertFalse(allowed('upload-a-punch-file'))
        del self.env['pb.shift.patterns']
        self.assertFalse(allowed('make-a-shift-pattern'))
        self.env['hr.overtime.request'].has_access = lambda mode: mode != 'create'
        self.assertFalse(allowed('ask-overtime-for-someone'))
        self.assertTrue(allowed('approve-overtime'))
        self.assertTrue(allowed('check-hours-and-download'))
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (key != 'workforce', 'lock', ''))
        self.assertFalse(any(v.office_allowed(self.env, row) for row in self.rows.values() if 40 < row['order'] <= 50))

    def test_pay_features_and_action_rights(self):
        allowed = lambda key: v.office_allowed(self.env, self.rows['office.' + key])
        for key, feature in [('check-final-pay', 'fullfinal'), ('back-pay-and-part-months', 'retro_proration')]:
            self.env['pb.tenancy'] = Obj(feature_state=lambda name: (name != feature, 'lock', ''))
            self.assertFalse(allowed(key))
        self.env['hr.payslip.run'] = Obj(has_access=lambda mode: mode == 'read')
        self.assertTrue(allowed('run-a-pay-run'))
        self.assertFalse(allowed('send-run-for-approval'))
        self.env['hr.payroll.import.line'] = Obj(has_access=lambda mode: mode != 'create')
        self.assertFalse(allowed('load-pay-data'))
        self.env['pb.bank.file'] = Obj(has_access=lambda mode: mode == 'read')
        self.assertFalse(allowed('download-the-bank-file'))
        self.env['pb.money.approval.mixin'] = Obj(_pay_groups_held=lambda: False)
        self.assertFalse(allowed('download-the-bank-file'))
        self.assertFalse(allowed('hold-someones-pay'))
        self.assertTrue(allowed('check-a-payslip'))

    def test_shared_pay_screen_filters_each_recording(self):
        rows = deepcopy(self.rows)
        self.enterContext(patch.object(v, 'catalogue', return_value=rows))
        keys = ['office.check-a-payslip', 'office.hold-someones-pay']
        for key in keys:
            rows[key]['langs']['en']['seconds'] = 80
            self.put(key, 'en.en.mp4')
        screen = rows[keys[0]]['screen']
        guides = lambda: [g['key'] for g in v._office_videos(self.env, screen)]
        self.assertEqual(guides(), keys)
        self.env['pb.payslip.review'] = Obj(_can_hold_here=lambda: False)
        self.assertEqual(guides(), keys[:1])
        self.assertEqual(routes.office_video_media(keys[1], 'en.en.mp4'), 404)

    def test_disabled_exit_feature(self):
        self.env.groups.add('pb_lifecycle.group_lifecycle_manager')
        self.env['pb.tenancy'] = Obj(feature_state=lambda key: (False, 'lock', ''))
        self.assertFalse(v.office_allowed(self.env, self.rows['office.record-a-leaver']))

    def test_role_neighbours(self):
        for question, work, personal in [
            ('Find an employee', 'office.find-someone', None),
            ('Invite a new hire', 'office.ask-a-new-starter-for-details', None),
            ('Create an employee', 'office.add-an-employee', None),
            ('Change an employee’s salary', 'office.change-pay', None),
            ('Record a leaver', 'office.record-a-leaver', None),
            ('End a contract', 'office.renew-or-end-a-contract', None),
            ('Change my manager', None, None),
            ('Upload my CV', None, None),
            ('Attach a document to my leave request', None, 'leave.add-a-document'),
            ('How do I fix a clock time?', 'office.fix-a-clock-time', 'time.fix-a-clock-time'),
            ('How do I approve an overtime request?', 'office.approve-overtime', None),
            ('How do I request overtime?', None, 'time.ask-for-overtime'),
            ('How do I request overtime for a colleague?', 'office.ask-overtime-for-someone', None),
            ('How do I approve several leave requests?', 'office.approve-several-requests', None),
            ("Copy last week's shifts", 'office.copy-last-weeks-shifts', None),
            ('Reopen the locked week', 'office.reopen-a-locked-week', None),
            ('How do I make a repeating shift pattern?', 'office.make-a-shift-pattern', None),
            ('Upload a punch file', 'office.upload-a-punch-file', None),
            ('Who has not clocked in today?', 'office.see-who-is-late-today', None),
            ('Match a clock number', 'office.match-a-clock-number', None),
            ('Download team timesheets', 'office.check-hours-and-download', None),
            ('My time clock stopped sending', 'office.time-clock-stopped', None),
            ('Where can I send payslips?', 'office.send-payslips', None),
            ('Where can I open my payslip?', None, 'pay.open-your-payslip'),
            ("How do I check an employee's payslip?", 'office.check-a-payslip', None),
            ('How do I check final pay?', 'office.check-final-pay', None),
            ('How do I approve a pay run?', 'office.send-run-for-approval', None),
        ]:
            for role, key in [('employee', personal), ('office', work)]:
                with self.subTest(question=question, role=role):
                    rows = [r for r in self.rows.values() if r['role'] == role]
                    self.assertEqual([r['key'] for r in v._rank(rows, question, None, 2)], [key] if key else [])

    def test_hiring_requests_and_recruiter_questions_respect_the_visible_guides(self):
        self.env.groups.add('base.group_user')
        for key, row in self.rows.items():
            if row['role'] == 'office':
                self.put(key, 'en.en.mp4')
        for recruiter in (False, True):
            self.env.recruiter = recruiter
            for question, task in [
                ('how do I ask for a new hire', 'ask-for-a-hiring-request'),
                ('I want to hire someone', 'ask-for-a-hiring-request'),
                ('I need a new person for my team', 'ask-for-a-hiring-request'),
                ('saya butuh karyawan baru', 'ask-for-a-hiring-request'),
                ('tôi cần tuyển thêm người', 'ask-for-a-hiring-request'),
                ('how do I decline a candidate', 'turn-a-candidate-down'),
                ('how do I shortlist a candidate', 'move-a-candidate-on'),
                ('how do I make an offer', 'send-an-offer'),
                ('how do I create a job opening', 'open-a-role'),
                ('someone started today', 'confirm-someone-joined'),
                ('put the job on our careers site', 'publish-a-role'),
            ]:
                with self.subTest(recruiter=recruiter, question=question):
                    for_recruiter = task != 'ask-for-a-hiring-request'
                    expected = ['office.' + task] if recruiter == for_recruiter else []
                    self.assertEqual([r['key'] for r in self.model.offer(question)], expected)

    def test_pattern_makers_with_and_without_setup(self):
        pattern = self.rows['office.make-a-shift-pattern']
        setup = self.rows['office.set-up-shifts-and-working-weeks']
        for rows in ([pattern], [setup, pattern], [setup]):
            for query in ('set up a shift pattern', 'add a new shift pattern', 'create a new shift pattern',
                          'set up shift patterns', 'thiết lập các mẫu ca', 'atur pola sif',
                          'thiết lập mẫu ca', 'tạo mẫu ca', 'Buat pola sif baru'):
                with self.subTest(query=query, setup=setup in rows, planner=pattern in rows):
                    self.assertEqual(v._rank(rows, query, None, 2), [pattern] if pattern in rows else [])

    def test_offer_corpus(self):
        rows = list(self.rows.values())
        cases = (MODULE / 'tests/offers.tsv').read_text('utf-8').splitlines()
        for key, row in self.rows.items():
            if row['order'] > 30:
                self.assertGreaterEqual(sum(case.startswith(key + '\t') for case in cases), 8, key)
        self.assertEqual({case.split('\t')[0] for case in cases}, set(self.rows) | {'-'})
        with patch.object(self.model, '_guides', return_value=rows):
            for case in cases:
                expected, question = case.split('\t')
                with self.subTest(question=question):
                    found = self.model._offer(self.env.user, question)
                    self.assertEqual([r['key'] for r in found], [] if expected == '-' else [expected])

    def test_office_recordings_follow_access_and_available_tracks(self):
        self.put(HIRE, 'en.en.mp4', 'vi.vi.vtt')
        guide, = self.model.office_guides()
        self.assertEqual(list(guide['pictures']), ['en'])
        self.put(HIRE, 'vi.vi.mp4')
        guide, = self.model.offer('How do I add an employee?')
        en, vi = guide['pictures']['en'], guide['pictures']['vi']
        self.assertEqual((en['seconds'], vi['seconds']), (106, 117))
        self.assertEqual((vi['voices'], vi['captions']), (['vi'], ['vi']))
        self.assertEqual(vi['src'], f'/help-videos/media/{HIRE}/vi')
        (self.root / HIRE / 'en.en.mp4').unlink()
        fallback, = self.model.office_guides()
        self.assertEqual((fallback['page_lang'], fallback['lang']), ('en', 'vi'))
        self.assertEqual(list(fallback['pictures']), ['vi'])
        self.env.allowed = False
        self.assertFalse(self.model.office_guides())
        self.assertFalse(self.model.offer('How do I add an employee?'))

    def test_all_translated_titles_and_multiword_phrases(self):
        rows = list(self.rows.values())
        self.assertEqual(set(self.rows), set(v._TASKS))
        for row in rows:
            for lang in row['langs'].values():
                for term in [lang['title'], *lang['phrases']]:
                    if ' ' in term:
                        with self.subTest(term=term):
                            self.assertEqual(v._rank(rows, term, None, 2), [row])

    def test_offer_screen_limits_and_access(self):
        for key in (LEAVE, CLOSE, HIRE):
            self.put(key, 'en.en.mp4')
        self.env.groups.update(['hr_holidays.group_hr_holidays_user', 'hr_attendance.group_hr_attendance_manager'])
        screen = self.rows[HIRE]['screen']
        self.assertEqual(self.model.offer('How do I do this?', screen)[0]['key'], HIRE)
        self.assertEqual(self.model.offer('How do I approve leave?', screen)[0]['key'], LEAVE)
        self.assertFalse(self.model.offer('How do I change a bank account?', screen))
        self.assertFalse(self.model.offer('Explain this screen', dict(self.rows[LEAVE]['screen'], tab='reports')))
        self.assertFalse(self.model.offer('How do I run payroll?'))  # no recording
        self.assertEqual(self.model.office_guides()[0]['learn'], ['employees'])
        question = 'How do I approve leave and lock the week?'
        self.assertEqual([r['key'] for r in self.model.offer(question)], [LEAVE, CLOSE])
        self.assertEqual(len(self.model._offer(self.env.user, question, role='office', limit=1)), 1)
        self.assertFalse(self.model._offer(self.env.user, question, role='office', limit=0))
        self.env.visibility['items'][1] = 'hidden'
        self.assertEqual(self.model.offer('How do I approve leave?', screen)[0]['key'], LEAVE)
        self.assertEqual([r['key'] for r in self.model.office_guides()], [LEAVE])
        self.put(EMP, 'en.en.mp4')
        self.env.internal = False
        with patch.object(v, 'is_employee', return_value=True), patch.object(
                v, '_registered_pages', return_value={'/my/work/leave'}):
            self.assertFalse(self.model.offer('How do I approve leave?', screen))
            self.assertEqual(self.model.offer('How do I request time off?')[0]['key'], EMP)

    def test_menu_and_model_checks(self):
        self.env.groups.update(['hr_holidays.group_hr_holidays_user', 'hr_attendance.group_hr_attendance_manager'])
        for key in (RUN, HIRE, LEAVE, CLOSE):
            self.put(key, 'en.en.mp4')
        self.assertEqual([r['key'] for r in self.model.office_guides()], [RUN, HIRE, LEAVE, CLOSE])
        self.env.portal_only = True
        self.assertFalse(self.model.office_guides())
        self.assertEqual(routes.office_video_media(RUN, 'en.en.mp4'), 404)
        self.env.portal_only = False
        for prop in ('internal', 'allowed'):
            setattr(self.env, prop, False)
            self.assertFalse(self.model.office_guides())
            setattr(self.env, prop, True)
        for bucket, key in [('items', 1), ('sections', 2)]:
            for state in ('hidden', 'locked'):
                self.env.visibility[bucket][key] = state
                expected = [LEAVE] if bucket == 'items' and state == 'hidden' else []
                self.assertEqual([r['key'] for r in self.model.office_guides()], expected)
            self.env.visibility[bucket][key] = 'on'
        del self.env['pb.new.hire']
        self.assertFalse(v.office_allowed(self.env, self.rows[HIRE]))
        with patch.object(self.env, 'ref', return_value=None):
            self.assertFalse(self.model.office_guides())

    def test_workforce_tabs(self):
        self.put(LEAVE, 'en.vi.mp4')
        self.put(CLOSE, 'en.vi.mp4')
        self.assertFalse(self.model.office_guides())
        self.env.groups.add('hr_holidays.group_hr_holidays_user')
        self.assertEqual([r['key'] for r in self.model.office_guides()], [LEAVE])
        self.env.groups = {'hr_attendance.group_hr_attendance_manager'}
        self.env.user.has_group = self.env.groups.__contains__
        self.assertEqual([r['key'] for r in self.model.office_guides()], [CLOSE])

    def test_no_media_links_and_fallback(self):
        folder = self.put(RUN, 'en.mp4', 'en.id.vtt', 'id.id.mp4', 'en.silent.mp4')
        (folder / 'en.en.mp4').touch()
        (folder / 'vi.en.mp4').symlink_to(folder / 'en.mp4')
        self.assertFalse(self.model.office_guides())
        self.put(RUN, 'en.id.mp4', 'en.vi.mp4')
        self.env.lang = 'id_ID'
        row, = self.model.office_guides()
        self.assertEqual((row['lang'], row['page_lang']), ('en', 'id'))
        self.assertEqual(row['title'], self.rows[RUN]['langs']['id']['title'])
        self.assertEqual(row['voices'], ['vi', 'id'])
        self.assertEqual(row['captions'], ['id'])
        self.assertEqual(v.media_file(self.root, RUN, 'id', 'mp4', 'id'), folder / 'en.id.mp4')
        self.assertIsNone(v.media_file(self.root, RUN, 'id', 'mp4', 'id', exact=True))
        self.assertIsNone(v.media_file(self.root, RUN, 'vi', 'mp4', 'en', exact=True))
        for key, screen, ext in [('../' + RUN, 'en', 'mp4'), (RUN, '../en', 'mp4'), (RUN, 'en', 'json')]:
            self.assertIsNone(v.media_file(self.root, key, screen, ext))
        self.env.lang = 'vi_VN'
        self.assertEqual(self.model.office_guides()[0]['lang'], 'en')
        self.put(RUN, 'vi.id.mp4')
        vi, = self.model.office_guides()
        self.assertEqual((vi['lang'], vi['captions']), ('vi', []))
        self.env.lang = 'fr_FR'
        self.assertEqual(self.model.office_guides()[0]['lang'], 'en')
        (self.root / HIRE).symlink_to(folder)
        self.assertFalse(v._screen_files(self.root, HIRE, 'en'))

    def test_search_and_open(self):
        self.put(LEAVE, 'en.vi.mp4')
        self.env.lang = 'vi_VN'
        self.env.groups.add('hr_holidays.group_hr_holidays_user')
        search = lambda **kw: self.model._guides(self.env.user, role='office', **kw)
        result, = search(text='don cho duyet', screen=self.rows[LEAVE]['screen'])
        self.assertEqual(result['open'], {'service': 'pb_help_videos', 'method': 'open', 'key': LEAVE})
        self.assertFalse(search(text='payroll'))
        self.env.lang = 'en_US'
        self.assertEqual(search(text='How do I approve leave?')[0]['key'], LEAVE)
        self.assertFalse(search(screen=self.rows[CLOSE]['screen']))
        self.put(EMP, 'en.mp4')
        with patch.object(v, 'is_employee', return_value=True):
            employee, = self.model._guides(self.env.user, screen='/my/work/leave')
            self.assertEqual(employee['open']['url'], '/my/help-videos#' + EMP)
            self.assertFalse(v.matches(self.rows[LEAVE], '/my/work/leave'))

    def test_routes_recheck_permissions(self):
        self.put(RUN, 'en.vi.mp4')
        with patch.object(routes, '_stream', return_value=206):
            self.assertEqual(routes.office_video_media(RUN, 'en.vi.mp4'), 206)
            self.assertEqual(routes.help_video_media(RUN, 'en.vi.mp4'), 404)
            self.assertEqual(routes.office_video_media(EMP, 'en.en.mp4'), 404)
            self.env.allowed = False
            self.assertEqual(routes.office_video_media(RUN, 'en.vi.mp4'), 404)
        self.env.allowed = True
        for filename in ('en...mp4', 'en.vi.json', 'en.xx.mp4', '../en.vi.mp4', 'vi.vi.mp4'):
            self.assertEqual(routes.office_video_media(RUN, filename), 404)
        with patch.dict(request.httprequest.environ, RAW_URI='/help-videos/media/a%2Fb/en.vi.mp4'):
            self.assertEqual(routes.office_video_media(RUN, 'en.vi.mp4'), 404)


if __name__ == '__main__':
    unittest.main()
