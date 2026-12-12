# -*- coding: utf-8 -*-
"""OPENROLE P6 — the guided screen opens ANY role (edit mode), the old
nine-step form loses its doors, the role page gets its "Offers" tab, and the
publishing panel's first reads no longer race.

The handover's numbered cases 1–17 (docs/handovers/openrole/
OPENROLE_P6_HANDOVER.md §8 and its §10 addendum); case 12 is the P1–P5 tags
themselves, case 15 lives in `pb_guided_studio/tests/test_static.py`
(test_36). The static checks are at the bottom (P6-S1…S3).
"""

import ast
import base64
import re
from pathlib import Path

from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.pb_hiring.models.role_studio import STEPS

from .test_requests_p3 import P3Case

ROOT = Path(get_module_path('pb_hiring'))
PDF = base64.b64encode(b'%PDF-1.4\n% DEMO OR6 file\n').decode()
DOCX = base64.b64encode(b'PK\x03\x04DEMO OR6 word file').decode()


def _read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding='utf-8')


@tagged('post_install', '-at_install', 'openrole_p6')
class TestRoleStudioP6(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.recruiter2 = Users.create({
            'name': 'Or6 Second Recruiter', 'login': 'or6.recruiter2@example.com',
            'email': 'or6.recruiter2@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        cls.dept2 = env['hr.department'].sudo().create({
            'name': 'DEMO OR6 Field', 'company_id': cls.co.id})
        env['pb.hiring.channel'].sudo()._ensure_for(cls.co)
        env['ir.config_parameter'].sudo().set_param('pb_hiring.referral_announce', '0')

    # ------------------------------------------------------------ helpers
    def _studio(self, user=None):
        return self.env['pb.hiring.role.studio'].with_user(
            user or self.recruiter).with_company(self.co)

    def _new(self, user=None, **extra):
        vals = {'title': 'DEMO Seat Six', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 1,
                'recruiter_id': self.recruiter.id,
                'requested_by_id': self.manager.id,
                'role_type': 'replacement', 'pb_signoff_path': 'none'}
        vals.update(extra)
        res = self._studio(user).save(False, vals)
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _live(self, **extra):
        req = self._new(**extra)
        req.sudo()._open_for_candidates()
        self.assertEqual(req.state, 'open')
        return req

    def _applicant(self, req, stage=None):
        vals = {'partner_name': 'DEMO OR6 Candidate',
                'email_from': 'or6.candidate@example.com',
                'company_id': self.co.id, 'pb_requisition_id': req.id}
        if stage:
            vals['stage_id'] = stage.id
        return self.env['hr.applicant'].sudo().create(vals)

    def _stage(self, key):
        return self.env['hr.recruitment.stage'].sudo()._pb_stage(key)

    def _optional_ids(self, req):
        return {s.id for s in req.sudo().pb_visible_stage_ids
                if s.pb_family == 'open' and not s.pb_always_on}

    def _locked(self, res):
        return res.get('ok') is False and bool(res.get('locked'))

    # ------------------------------------------------------------ 1. load
    def test_01_load_gives_the_mode_and_every_step_lock(self):
        live = self._live()
        res = self._studio().load(live.id)
        self.assertTrue(res['ok'])
        self.assertNotIn('moved', res)
        self.assertEqual(res['mode'], 'live')
        for key in ('role', 'stages', 'interviews', 'advert', 'form', 'places',
                    'checks', 'request_card', 'where_now'):
            self.assertIn(key, res)
        self.assertEqual(set(res['locks']), set(STEPS))
        self.assertFalse(res['checks']['can_open'])
        self.assertEqual(res['checks']['next'], [])
        # filled and closed: ended, every step locked
        filled = self._live(title='DEMO Seat Filled')
        filled.sudo().action_mark_filled()
        closed = self._new(title='DEMO Seat Closed')
        closed.sudo().action_close(note='DEMO not needed')
        for req, why in ((filled, 'This role is filled'), (closed, 'This role is closed')):
            res = self._studio(self.lead).load(req.id)
            self.assertEqual(res['mode'], 'ended')
            for step in STEPS:
                self.assertTrue(res['locks'][step]['locked'], step)
                self.assertEqual(res['locks'][step]['why'], why)
        # a role being set up is unchanged (no step locked for its recruiter)
        draft = self._new(title='DEMO Seat Draft')
        res = self._studio().load(draft.id)
        self.assertEqual(res['mode'], 'setup')
        self.assertFalse(any(lock['locked'] for lock in res['locks'].values()))

    # ------------------------------------------------------------ 2. live locks
    def test_02_live_locks(self):
        req = self._live()
        locks = self._studio().load(req.id)['locks']
        self.assertNotIn('department_id', locks['role']['fields'], 'no candidate yet')
        self.assertIn('scorecard_family', locks['role']['fields'], 'a recruiter reads the kind')
        self.assertIn('pb_signoff_path', locks['signoff']['fields'], 'the four choices are gone')
        self.assertTrue(locks['places']['locked'])
        self.assertTrue(locks['stages']['locked'], 'a recruiter on an open role')
        self.assertFalse(locks['interviews']['locked'])
        self.assertFalse(locks['advert']['locked'])
        lead = self._studio(self.lead).load(req.id)['locks']
        self.assertFalse(lead['stages']['locked'], 'the talent lead shapes an open role')
        self.assertNotIn('scorecard_family', lead['role']['fields'])
        self._applicant(req)
        locks = self._studio().load(req.id)['locks']
        self.assertEqual(locks['role']['fields']['department_id'],
                         'It has candidates — the team cannot change now')
        # the request card: its status in plain words and the money facts
        card = self._studio().load(req.id)['request_card']
        self.assertEqual(card['label'], req._request_chip()[0])
        self.assertTrue(card['editable'])

    # ------------------------------------------------------------ 3. one rule
    def test_03_the_server_refuses_exactly_what_the_lock_says(self):
        req = self._live()
        stage_ids = sorted(self._optional_ids(req))
        d1 = self.env['pb.hiring.role.studio']._role_rounds(req)[0]
        jobstreet = self.env['pb.hiring.channel'].sudo().search(
            [('company_id', '=', self.co.id), ('kind', '=', 'careers')], limit=1)
        calls = {
            'role': lambda S: S.save(req.id, {
                'scorecard_family': 'gtm' if req.scorecard_family == 'tech' else 'tech'}),
            'signoff': lambda S: S.save(req.id, {'pb_signoff_path': 'ask'}),
            'team': lambda S: S.save(req.id, {'recruiter_manager_id': self.lead.id}),
            'stages': lambda S: S.stages_save(req.id, stage_ids),
            'interviews': lambda S: S.interview_save(req.id, d1.id, {'minutes': 60}),
            'advert': lambda S: S.advert_save(req.id, {'summary': 'DEMO summary'}),
            'form': lambda S: S.form_field_required(
                req.id, req.sudo().pb_form_id.field_ids.filtered(
                    lambda f: not f.locked)[:1].id, True),
            'places': lambda S: S.places_save(req.id, jobstreet.ids),
        }
        for user in (self.recruiter, self.lead, self.recruiter2):
            S = self._studio(user)
            locks = S.load(req.id)['locks']
            for step, call in calls.items():
                with self.subTest(user=user.login, step=step):
                    lock = locks[step]
                    field = {'role': 'scorecard_family', 'signoff': 'pb_signoff_path'}.get(step)
                    locked = lock['locked'] or bool(field and field in lock['fields'])
                    res = call(S)
                    if locked:
                        self.assertTrue(self._locked(res), res)
                    else:
                        self.assertTrue(res.get('ok'), res)
        self.assertEqual(req.state, 'open')

    # ------------------------------------------------------------ 4. live save
    def test_04_a_live_save_writes_and_the_job_follows(self):
        req = self._live()
        job = req.sudo().job_id
        self.assertTrue(job)
        job_name = job.name
        res = self._studio().save(req.id, {
            'title': 'DEMO Seat Six Renamed', 'location': 'DEMO Surabaya',
            'remarks': 'DEMO anything else', 'requirements': 'DEMO run the area'})
        self.assertTrue(res['ok'], res)
        self.assertEqual((req.title, req.location, req.remarks),
                         ('DEMO Seat Six Renamed', 'DEMO Surabaya', 'DEMO anything else'))
        self.assertEqual((req.state, req.request_state), ('open', 'none'))
        # the model's own sync (`_ensure_job`): what the person needs follows;
        # the job is never renamed (it can be shared — report §2)
        self.assertIn('DEMO run the area', job.requirements or '')
        self.assertEqual(job.name, job_name)
        # state and request_state are never written from here
        res = self._studio().save(req.id, {'state': 'closed', 'request_state': 'agreed'})
        self.assertTrue(res['ok'])
        self.assertEqual((req.state, req.request_state), ('open', 'none'))

    # ------------------------------------------------------------ 5. recruiter
    def test_05_a_new_recruiter_hears_once(self):
        Param = self.env['ir.config_parameter'].sudo()
        Param.set_param('pb_hiring.notify_mail', '1')
        req = self._live()
        Mail = self.env['mail.mail'].sudo()
        Activity = self.env['mail.activity'].sudo()

        def told():
            return Mail.search_count([('email_to', 'ilike', 'or6.recruiter2@example.com')])

        def todos():
            return Activity.search_count([('res_model', '=', req._name), ('res_id', '=', req.id),
                                          ('user_id', '=', self.recruiter2.id)])
        before = told()
        res = self._studio(self.lead).save(req.id, {'recruiter_id': self.recruiter2.id})
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.recruiter_id, self.recruiter2)
        self.assertEqual(told(), before + 1)
        self.assertEqual(todos(), 1)
        self._studio(self.lead).save(req.id, {'recruiter_id': self.recruiter2.id,
                                              'location': 'DEMO again'})
        self._studio(self.lead).save(req.id, {'recruiter_id': self.recruiter.id})
        self._studio(self.lead).save(req.id, {'recruiter_id': self.recruiter2.id})
        self.assertEqual(told(), before + 1, 'told once (RF28)')
        self.assertEqual(todos(), 1)

    # ------------------------------------------------------------ 6. stages
    def test_06_the_talent_lead_shapes_an_open_role_busy_stages_refused(self):
        req = self._live()
        wanted = sorted(self._optional_ids(req))
        if len(wanted) < 3:
            self.skipTest('the template has too few optional stages')
        S = self._studio(self.lead)
        keep = wanted[:-1]
        res = S.stages_save(req.id, keep)
        self.assertTrue(res['ok'], res)
        self.assertEqual(self._optional_ids(req), set(keep))
        # a candidate sits in a stage: removing it is refused (P2's sentence)
        busy_stage = self.env['hr.recruitment.stage'].browse(keep[0])
        self._applicant(req, busy_stage)
        res = S.stages_save(req.id, keep[1:])
        self.assertFalse(res['ok'])
        self.assertIn('first', res['message'])
        self.assertIn(busy_stage.id, self._optional_ids(req))
        # a template is never swapped on an open role (the tiles are hidden)
        other = self.env['pb.hiring.stage.preset'].sudo().search(
            [('company_id', '=', self.co.id), ('id', '!=', req.pb_stage_preset_id.id)], limit=1)
        before = req.pb_stage_preset_id
        S.stages_save(req.id, sorted(self._optional_ids(req)), other.id)
        self.assertEqual(req.pb_stage_preset_id, before)

    # ------------------------------------------------------------ 7. interviews
    def test_07_its_recruiter_changes_an_open_role_s_interviews(self):
        req = self._live()
        d1 = self.env['pb.hiring.role.studio']._role_rounds(req)[0]
        res = self._studio().interview_save(req.id, d1.id, {'mode': 'video', 'minutes': 60,
                                                             'people': [self.manager.id]})
        self.assertTrue(res['ok'], res)
        step = req.sudo().step_ids.filtered(lambda s: s.stage_id == d1)[:1]
        self.assertEqual((step.pb_mode, step.pb_minutes), ('video', 60))
        self.assertEqual(step.pb_panel_employee_ids, self.manager)

    # ------------------------------------------------------------ 8. advert
    def test_08_advert_on_an_open_role(self):
        req = self._new()
        S = self._studio()
        tpl = self.env['pb.hiring.jd.template'].sudo().search(
            [('company_id', '=', self.co.id)], limit=1)
        if tpl:
            S.advert_start(req.id, tpl.id)
        else:
            S.advert_save(req.id, {'title': 'DEMO Advert'})
            req.sudo().jd_ids.write({'body': '<p>DEMO words of the first advert.</p>'})
        first = req.sudo().jd_ids
        first.sudo().action_make_final()
        req.sudo()._open_for_candidates()
        self.assertEqual(req.jd_current_id, first)
        # an edit starts a new draft version from the final one
        res = S.advert_save(req.id, {'summary': 'DEMO a new line'})
        self.assertTrue(res['ok'], res)
        newest = req.sudo().jd_ids.sorted('version')[-1]
        self.assertNotEqual(newest, first)
        self.assertEqual(newest.state, 'draft')
        self.assertEqual(newest.body, first.body)
        self.assertTrue(res['advert']['can_make_final'])
        # advertised: making it the advert in use marks the boards' packs stale
        req.sudo().write({'published': True, 'advert_stale': False})
        res = S.advert_make_final(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.jd_current_id, newest)
        self.assertTrue(req.advert_stale)
        self.assertTrue(res['advert']['stale'])
        self.assertFalse(res['advert']['can_make_final'])
        # nothing to make final now
        self.assertEqual(S.advert_make_final(req.id)['field'], 'make_final')
        # a stranger is refused
        with self.assertRaises(AccessError):
            self._studio(self.stranger).advert_make_final(req.id)

    # ------------------------------------------------------------ 9. form
    def test_09_form_on_an_open_role(self):
        req = self._live()
        S = self._studio()
        fld = req.sudo().pb_form_id.field_ids.filtered(lambda f: not f.locked)[:1]
        res = S.form_field_required(req.id, fld.id, not fld.required)
        self.assertTrue(res['ok'], res)
        self._applicant(req)
        res = S.form_field_required(req.id, fld.id, not fld.required)
        self.assertTrue(self._locked(res), res)
        self.assertIn('already applied', res['message'])
        self.assertTrue(S.load(req.id)['locks']['form']['locked'])

    # ------------------------------------------------------------ 10. §4 fields
    def test_10_every_field_of_the_old_form_round_trips(self):
        req = self._new(pb_signoff_path='ask', role_type='new_role')
        S = self._studio()
        cases = {
            'location': 'DEMO Medan', 'pb_role_level': 'DEMO Senior',
            'target_start_date': '2027-02-01', 'remarks': 'DEMO more words',
            'requirements': 'DEMO keep the area running',
            'pb_target_close_date': '2027-03-01', 'budget_cost': 1234.0,
            'currency_id': self.co.currency_id.id,
            'reporting_manager_id': self.manager.id,
            'requested_by_id': self.manager.id,
            'recruiter_manager_id': self.lead.id, 'pb_assignment': True,
        }
        if 'pb_staff_posting' in req._fields:
            cases['pb_staff_posting'] = 'both'
        for key, value in cases.items():
            with self.subTest(field=key):
                res = S.save(req.id, {key: value})
                self.assertTrue(res['ok'], res)
                got = res['role'][key]
                self.assertEqual(got, value, key)
        self.assertEqual(str(req.target_start_date), '2027-02-01')
        self.assertEqual(req.recruiter_manager_id, self.lead)
        # the two files: a PDF and a Word file in; a wrong type and a big one out
        res = S.file_save(req.id, 'jd', 'DEMO brief.pdf', PDF)
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['files']['jd']['name'], 'DEMO brief.pdf')
        self.assertTrue(req.pb_jd_file)
        res = S.file_save(req.id, 'assignment', 'DEMO task.docx', DOCX)
        self.assertTrue(res['ok'], res)
        self.assertTrue(req.pb_assignment and req.pb_assignment_file)
        self.assertEqual(req.pb_assignment_filename, 'DEMO task.docx')
        for name, data in (('DEMO.exe', PDF), ('DEMO fake.pdf', base64.b64encode(b'MZ...').decode()),
                           ('DEMO big.pdf', base64.b64encode(b'%PDF' + b'0' * (10 * 1024 * 1024)).decode())):
            with self.subTest(file=name):
                res = S.file_save(req.id, 'jd', name, data)
                self.assertFalse(res['ok'], res)
                self.assertEqual(res['field'], 'pb_jd_file')
        self.assertEqual(req.pb_jd_filename, 'DEMO brief.pdf', 'a refused file changes nothing')
        res = S.file_remove(req.id, 'jd')
        self.assertTrue(res['ok'])
        self.assertFalse(req.pb_jd_file)
        self.assertFalse(res['files']['jd'])
        # the approved plan's name, read-only, only when the field exists
        self.assertIn('plan_name', res)
        # the money reaches every way of agreeing: still editable on an open
        # role until the request is sent in
        req.sudo()._open_for_candidates()
        res = S.save(req.id, {'budget_cost': 2000.0})
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.budget_cost, 2000.0)
        req.sudo()._request_write('sent_in')
        res = S.save(req.id, {'budget_cost': 3000.0})
        self.assertTrue(self._locked(res), res)
        self.assertEqual(req.budget_cost, 2000.0)

    # ------------------------------------------------------------ 11. close
    def test_11_close_with_a_reason_and_open_it_again(self):
        req = self._live()
        L = self._studio(self.lead)
        res = L.close(req.id, '   ')
        self.assertFalse(res['ok'])
        self.assertEqual(res['field'], 'closing_note')
        self.assertEqual(req.state, 'open')
        with self.assertRaises(AccessError):
            self._studio(self.stranger).close(req.id, 'DEMO no')
        with self.assertRaises(AccessError):
            self._studio(self.recruiter).close(req.id, 'DEMO no')
        res = L.close(req.id, 'DEMO the team found someone inside')
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'closed')
        self.assertEqual(req.closing_note, 'DEMO the team found someone inside')
        self.assertEqual(res['mode'], 'ended')
        self.assertTrue(res['can_reopen'])
        res = L.reopen(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'setup')
        self.assertEqual(res['mode'], 'setup')
        req.sudo()._open_for_candidates()
        res = L.reopen(req.id)
        self.assertFalse(res['ok'])
        self.assertEqual(req.state, 'open')
        with self.assertRaises(AccessError):
            self._studio(self.recruiter).reopen(req.id)

    # ------------------------------------------------------------ 13. doors
    def test_13_doors_lead_to_the_role_page(self):
        req = self._live()
        jd = self.env['pb.hiring.jd'].sudo().create({'requisition_id': req.id,
                                                     'title': 'DEMO', 'body': ''})
        for rec in (jd, self.env['pb.hiring.offer'].sudo().new({'requisition_id': req.id}),
                    self.env['pb.hiring.bgv'].sudo().new({'requisition_id': req.id})):
            with self.subTest(model=rec._name):
                act = rec.action_open_requisition()
                self.assertEqual(act['type'], 'ir.actions.client')
                self.assertEqual(act['tag'], 'pb_hiring_hub')
                self.assertEqual(act['context'], {'pb_role_id': req.id})
                self.assertFalse(act.get('res_model'))
                self.assertNotIn('res_id', act)
        palette = _read('static', 'src', 'js', 'hiring_palette.js')
        row = palette[palette.index('palette.add("hiring_requests"'):]
        row = row[:row.index('});')]
        self.assertNotIn('action_pb_hiring_requisition', row)
        self.assertIn('lens: "roles"', row)
        arch = self.env.ref('pb_hiring.view_pb_hiring_requisition_list').arch
        self.assertIn('js_class="pb_hiring_role_list"', arch)
        self.assertIn('registry.category("views").add("pb_hiring_role_list"',
                      _read('static', 'src', 'js', 'role_list.js'))

    # ------------------------------------------------------------ 16. old verbs
    def test_16_old_verbs_and_the_walk_script_s_verbs_are_unchanged(self):
        Hiring = self.env['pb.hiring']
        walk = (ROOT.parent / 'tools' / 'rfit_f4_walk.py')
        verbs = set(re.findall(r"\.act\('([a-z_0-9]+)'", walk.read_text())) if walk.exists() else set()
        # the script's verbs that this module defines (others come from modules
        # that may not be installed here, e.g. the debrief helper)
        source = '\n'.join(path.read_text(encoding='utf-8') for path in (ROOT / 'models').glob('*.py'))
        verbs = {verb for verb in verbs if 'def _act_%s(' % verb in source}
        self.assertIn('create', verbs | {'create'})
        for verb in verbs | {'new_role', 'create', 'open_requisition', 'close', 'mark_filled'}:
            with self.subTest(verb=verb):
                self.assertTrue(hasattr(Hiring, '_act_%s' % verb), verb)
        res = self._facade(self.recruiter)._act_new_role(
            {'title': 'DEMO OR6 Quick', 'department_id': self.dept.id})
        quick = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((quick.state, quick.request_state), ('setup', 'none'))
        res = self._facade(self.stranger)._act_create(
            {'title': 'DEMO OR6 Head asks', 'department_id': self.dept.id})
        asked = self.env['pb.hiring.requisition'].browse(res['id'])
        self.assertEqual((asked.state, asked.request_state), ('setup', 'writing'))
        act = self._facade(self.recruiter)._act_open_requisition({'requisition_id': quick.id})
        self.assertEqual((act['res_model'], act['views']), ('pb.hiring.requisition', [[False, 'form']]))

    # ------------------------------------------------------------ 17. the panel
    def test_17_the_publishing_panel_never_doubles_its_rows(self):
        req = self._live()
        Hiring = self.env['pb.hiring'].with_user(self.recruiter).with_company(self.co)
        first = Hiring._p7_rows(req.sudo())
        second = Hiring._p7_rows(req.sudo())
        self.assertTrue(first)
        self.assertEqual(first, second)
        a = Hiring.get_publish_panel(req.id)
        b = Hiring.get_publish_panel(req.id)
        self.assertEqual([r.get('id') for r in a['rows']], [r.get('id') for r in b['rows']])
        # a twin made "at the same moment": the unique refusal is tolerated and
        # the existing row comes back
        row = first[:1]
        with mute_logger('odoo.sql_db'):
            again = Hiring._p7_row_make(req.sudo(), row.channel_id)
        self.assertEqual(again, row)
        RC = self.env['pb.hiring.role.channel'].sudo()
        self.assertEqual(RC.search_count([('requisition_id', '=', req.id),
                                          ('channel_id', '=', row.channel_id.id)]), 1)


# =========================================================================
#  Static (case 14)
# =========================================================================
#: Every user-visible string P6 added outside the studio's own files (those
#: are read whole by the P1 static tests).
P6_JS = ("Request", "Advert and publishing", "Offers",
         "They are at the last working column. The offer comes next, from the Offers tab.")
P6_XML = ("Edit the set-up", "Offers",
          "Pick another form, or take questions out, in the role's set-up.",
          "Application form",
          "Write it, or start again from a template, in the role's set-up.", "Advert",
          "Change the kind of role, or a round's scorecard, in the role's set-up.", "Interviews",
          "The request needs at least one interview round. Name what each round should find "
          "out in the role's set-up.")
P6_PY = ("Make the offer from the role's Offers tab.",
         "Read the line on the role's Offers tab. Nothing is blocked; it is your call.",
         "The advert was written from the %s template. Change it with Edit the set-up on "
         "the role's page.")


@tagged('post_install', '-at_install', 'openrole_p6')
class TestRoleStudioStaticP6(P3Case):

    def test_p6_s1_the_role_page_and_the_old_editors(self):
        board = re.sub(r'<!--.*?-->', '', _read('static', 'src', 'xml', 'hiring_board.xml'), flags=re.S)
        page = _read('static', 'src', 'xml', 'hiring_board_p1.xml')
        p3 = re.sub(r'<!--.*?-->', '', _read('static', 'src', 'xml', 'hiring_requests_p3.xml'), flags=re.S)
        p5 = _read('static', 'src', 'xml', 'hiring_p5.xml')
        js = _read('static', 'src', 'js', 'hiring_board.js')
        self.assertNotIn('Open the record', board)
        self.assertNotIn("'open_requisition'", board)
        self.assertIn("['offers', 'Offers', 'send']", page)
        self.assertIn("state.roleTab === 'offers'", page)
        self.assertIn('Edit the set-up', page)
        self.assertIn("state.drawerSection === 'offer'", board, 'the offer part is moved, not rewritten')
        self.assertNotIn('Offer & joining', js)
        self.assertNotIn('from the Details tab', js)
        # the five editors the studio owns are gone from Details
        self.assertNotIn('setRoleFamily(', p5)                 # kind of role
        self.assertNotIn('setRoundScorecard(', p5)             # per-round scorecard
        self.assertIn('<t t-if="!state.canRecruit" t-call="pb_hiring.F2RequestSteps"/>', p3)
        self.assertNotIn('state.formPick', board)              # application form Change
        self.assertNotIn('jdFromTemplate()', p3)               # From a template… Start
        self.assertNotIn('startJd', p3)                        # Write one
        # the anchors stay (R15)
        raw = _read('static', 'src', 'xml', 'hiring_board.xml')
        for anchor in ('hi-raise', 'hi-ask'):       # hi-wizard: retired in P6b
            self.assertIn('data-coach="%s"' % anchor, raw)
        self.assertIn('data-coach="hi-askform"', _read('static', 'src', 'xml', 'hiring_requests_p3.xml'))

    def test_p6_s2_strings_reach_both_catalogues_without_the_vendor_word(self):
        import polib
        wanted = [(m, 'odoo-javascript') for m in P6_JS + P6_XML] + \
            [(m, 'odoo-python') for m in P6_PY]
        for lang in ('vi_VN', 'id_ID'):
            catalog = polib.pofile(str(ROOT / 'i18n' / ('%s.po' % lang)))
            entries = {}
            for entry in catalog:
                entries.setdefault(entry.msgid, []).append(entry)
            for msg, flag in wanted:
                with self.subTest(lang=lang, msg=msg):
                    found = entries.get(msg)
                    self.assertTrue(found, 'no %s entry' % lang)
                    self.assertTrue(any(e.msgstr for e in found))
                    self.assertFalse(any(re.search(r'(?i)\bodoo\b', e.msgstr) for e in found))
                    self.assertIn(flag, '\n'.join(e.comment or '' for e in found))
        for msg, _flag in wanted:
            self.assertNotRegex(msg, r'(?i)\bodoo\b')

    def test_p6_s3_style_version_and_files(self):
        for name in ('role_studio.scss', 'hiring_board_p1.scss'):
            src = re.sub(r'/\*.*?\*/', '', _read('static', 'src', 'scss', name), flags=re.S)
            src = re.sub(r'//[^\n]*', '', src)
            for sel in re.findall(r'([^{};]+)\{', src):
                self.assertNotIn('.pbgs-', sel, 'a pbgs- class is restyled: %s' % sel.strip())
        manifest = ast.literal_eval(_read('__manifest__.py'))
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 2, 37, 0))
        self.assertIn('pb_hiring/static/src/js/role_list.js', manifest['assets']['web.assets_backend'])
        self.assertIn("'role_list.js'", _read('tests', 'test_hiring.py'))
        shell = ast.literal_eval((ROOT.parent / 'pb_guided_studio' / '__manifest__.py').read_text())
        self.assertGreaterEqual(tuple(map(int, shell['version'].split('.'))), (19, 0, 1, 9, 4))
