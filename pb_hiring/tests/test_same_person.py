"""RIZECALL P4. Identity, role boundaries and reversible moves."""
import ast
from datetime import timedelta
from time import perf_counter
from unittest.mock import MagicMock, patch

import polib
from lxml import etree
from psycopg2.errors import SerializationFailure

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.addons.biz_approval_workflow.models.guard import engine_writes

from ..controllers import booking as booking_controller, candidate_file
from ..models.application_merge import KEEP, PERSON, ROLE, SPECIAL
from ..models.comms_p8 import HiringMessageTemplateP8
from ..models.same_person import Hiring, _name_key
from .test_privacy_p4 import PrivacyCase
from .test_role_studio_static import ROOT, VENDOR, _js_strings, _py_strings, _xml_texts


def _applicant_fields(root):
    """Scan uninstalled addons too. A registry alone misses optional modules."""
    for manifest in root.glob('*/__manifest__.py'):
        for path in manifest.parent.rglob('*.py'):
            if 'tests' in path.parts:
                continue
            data = path.read_bytes()
            if b'hr.applicant' not in data and b'.applicant_id' not in data:
                continue
            for cls in ast.parse(data, filename=str(path)).body:
                if not isinstance(cls, ast.ClassDef):
                    continue
                assignments = {a.targets[0].id: a.value for a in cls.body if isinstance(a, ast.Assign)
                               and isinstance(a.targets[0], ast.Name)}
                model = assignments.get('_name', assignments.get('_inherit'))
                for key, call in assignments.items():
                    if not isinstance(call, ast.Call) or getattr(call.func, 'attr', '') not in (
                            'Many2one', 'Many2many', 'One2many'):
                        continue
                    args = {kw.arg: getattr(kw.value, 'value', '') for kw in call.keywords}
                    target = getattr(call.args[0], 'value', '') if call.args else args.get('comodel_name')
                    if target == 'hr.applicant' or args.get('related', '').endswith('.applicant_id'):
                        yield getattr(model, 'value', None), key, str(path.relative_to(root))


@tagged('post_install', '-at_install', 'rizecall_p4')
class TestApplicationInventory(TransactionCase):

    def test_every_pointer_has_a_policy(self):
        policies = {(model, key) for table in (KEEP, PERSON, ROLE, SPECIAL)
                    for model, names in table.items() for key in names.split()}
        found = list(_applicant_fields(ROOT.parent))
        self.assertIn(('pb.hiring.interview', 'applicant_id'), {(m, k) for m, k, _ in found})
        self.assertFalse([r for r in found if r[:2] not in policies])

    def test_generic_pointers_and_optional_survey(self):
        self.assertTrue({'mail.followers', 'biz.approval.request', 'mail.scheduled.message',
                         'mail.message.schedule'} <= SPECIAL.keys())
        self.assertTrue({'rating.rating', 'pb.workflow.record.stage', 'pb.workflow.stage.visit',
                         'pb.hiring.cv.review'} <= KEEP.keys())
        self.assertIn('pointer not in self.env[model]._fields',
                      (ROOT / 'models/application_merge.py').read_text())

    def test_name_and_visible_components(self):
        self.assertEqual(_name_key('DEMO Đặng Ánh'), _name_key('anh demo DANG'))
        self.assertNotEqual(_name_key('DEMO Alex'), _name_key('DEMO Alexa'))
        # Two visible cards on a shared address have no qualifying email edge.
        rows = [(1, 1, None, 99, None, [3]), (2, 1, None, 99, None, []),
                (3, 1, 'other', None, None, []), (4, 1, 'other', None, 3, []),
                (5, 2, 'other', 1, None, [])]
        self.assertEqual(Hiring._person_components([1, 2], rows, False)[1], {1, 3, 4})
        self.assertEqual(Hiring._person_components([1, 2], rows, True)[1], {1, 3})
        self.assertEqual(Hiring._person_components([1, 2], rows, True)[2], {2})

    def test_panel_has_independent_checks_and_a_message_summary(self):
        tree = etree.parse(str(ROOT / 'static/src/xml/candidate_applications.xml'))
        for choice in ("tick('names'", "tick('confirmed'"):
            self.assertTrue(tree.xpath('//input[contains(@t-on-change, $choice)]', choice=choice))
        for text in ('nameWarning(row)', 'row.future', 'waitingSummary', 'moveSummary'):
            self.assertTrue(tree.xpath('//*[@t-esc=$text]', text=text))
        self.assertTrue(tree.xpath('//button[@t-on-click="merge" and @t-att-disabled="!ready"]'))

        for opener in ('mergeButton', 'undoButton'):
            self.assertTrue(tree.xpath('//button[@t-ref=$name]', name=opener))
        for key in ('date', 'stage', 'source'):
            self.assertTrue(tree.xpath('//label[.//input[@name="keep_application"]]//*[@t-esc=$name]',
                                       name='row.' + key))
        drawer = etree.parse(str(ROOT / 'static/src/xml/hiring_board_p1.xml'))
        self.assertIn('read_only_recruiter', drawer.xpath('//div[contains(., "Ask the recruiter for the CV")'
                                                          ' and @class="pbhr-p4-lockline"]/@t-if')[0])
        self.assertIn('read_only_recruiter', drawer.xpath('//span[contains(@t-att-class, "cand.locked")]/@t-elif')[0])

    def test_duration_is_a_number_before_the_template_adds_its_unit(self):
        template = MagicMock()
        for typed in ('30', 30, '30 minutes', ' 30 MIN ', '30 phút', '30 menit'):
            tokens = HiringMessageTemplateP8._pb_tokens(template, None, {'duration': typed})
            self.assertEqual(tokens['duration'], '30')
        board = (ROOT / 'static/src/xml/hiring_board.xml').read_text()
        self.assertIn('t-esc="messageFieldLabel(field)"', board)

    def test_small_labels_in_light_mode(self):
        def luminance(rgb):
            channels = [int(rgb[i:i+2], 16) / 255 for i in (0, 2, 4)]
            return sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
                       for w, v in zip((.2126, .7152, .0722), channels))

        css = (ROOT / 'static/src/scss/hiring_board_p1.scss').read_text()
        for key, backgrounds in [('amber', ('FEF3C7', 'FFFFFF')), ('muted', ('F4F5FB', 'EDEAF8')),
                                 ('cyan', ('E5EDFD',)), ('green', ('E3F2E9',)), ('rose', ('FCE7EF',))]:
            ink = css.rsplit('--pbim-' + key + ': #', 1)[1][:6]
            for bg in backgrounds:
                self.assertGreaterEqual((luminance(bg) + .05) / (luminance(ink) + .05), 4.5)
        self.assertIn('.pbhub-rail__b[data-lens="jobboards"]', css)
        self.assertRegex((ROOT / 'static/src/scss/hiring_p3.scss').read_text(),
                         r'\.pbhr-reqchip\s*\{[^}]*text-transform: none')

    def test_translations(self):
        for lang in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e for e in polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))}
            for key in ('Manual entry / import', 'Access', 'Duration (minutes)', 'Scheduling link', 'Address blocked'):
                self.assertTrue(entries[key].msgstr)
                self.assertNotEqual(entries[key].msgstr, key)
            if lang == 'id_ID':
                self.assertEqual(entries['Set-up'].msgstr, 'Penyiapan')
                self.assertEqual(entries['Settings'].msgstr, 'Pengaturan')
            for path, extract in (('models/same_person.py', _py_strings),
                                  ('models/application_merge.py', _py_strings),
                                  ('static/src/xml/candidate_applications.xml', _xml_texts),
                                  ('static/src/js/candidate_applications.js', _js_strings)):
                words = extract((ROOT / path).read_text())
                self.assertTrue(words)
                for word in words:
                    entry = entries[word]
                    self.assertTrue(entry.msgstr, (lang, word))
                    self.assertNotRegex(word + ' ' + entry.msgstr, VENDOR)
                    self.assertIn('module: pb_hiring', entry.comment)
                    self.assertIn('odoo-python' if path.endswith('.py') else 'odoo-javascript', entry.comment)
                    self.assertIn(('code:addons/pb_hiring/' + path, '0'), entry.occurrences, word)
            self.assertIn(('code:addons/pb_hiring/models/email_log.py', '0'),
                          entries['The applications were merged.'].occurrences)
            self.assertIn(('model:ir.model.fields,field_description:pb_hiring.field_mail_mail__pb_merge_stopped', ''),
                          entries['Stopped when applications were merged'].occurrences)
            for key in ('merged_into_id', 'merged_elsewhere', 'different_ids', 'merge_history', 'separate_email',
                        'name_key', 'confirmed_ids', 'bank_from_merge'):
                ref = 'model:ir.model.fields,field_description:pb_hiring.field_hr_applicant__pb_' + key
                self.assertTrue(any((ref, '') in e.occurrences and e.msgstr for e in entries.values()))
            for key in ('referral__state', 'agency_submission__coarse_stage'):
                ref = 'model:ir.model.fields.selection,name:pb_hiring.selection__pb_hiring_' + key + '__merged'
                self.assertIn((ref, ''), entries['Merged'].occurrences)


@tagged('post_install', '-at_install', 'rizecall_p4')
class TestSamePerson(PrivacyCase):

    def setUp(self):
        super().setUp()
        self.reader = self.facade.with_user(self.recruiter)
        self.admin = self.facade.with_user(self.lead)
        self.app.write({'partner_name': 'DEMO Alex', 'email_from': 'alex@example.test'})

    def _role(self, **extra):
        role = self.env['pb.hiring.requisition'].sudo().create(dict({
            'title': 'DEMO Editor', 'company_id': self.company.id, 'department_id': self.dept.id,
            'requested_by_id': self.head.id, 'recruiter_id': self.recruiter.id,
            'requirements': 'DEMO Editing', 'headcount': 1}, **extra))
        role._chain_state_write('open')
        role._on_opened()
        return role

    def _new(self, role=None, **extra):
        role = role or self.req
        return self.env['hr.applicant'].sudo().with_context(pb_no_automation=True).create(dict({
            'partner_name': 'DEMO Alex', 'company_id': role.company_id.id,
            'pb_requisition_id': role.id, 'job_id': role.job_id.id,
            'email_from': 'alex@example.test'}, **extra))

    def _list(self, app=None):
        return self.reader.get_candidate((app or self.app).id)['applications']

    def _link(self, a, b, undo=False):
        return self.reader.act('same_person', {'applicant_id': a.id, 'other_id': b.id, 'undo': undo})

    def _merge(self, others, **options):
        return self.reader.act('merge_applications', dict(keep=self.app.id, ids=others.ids, **options))

    def _undo(self):
        return self.admin.act('take_apart', {'keep': self.app.id})

    def _count(self, req):
        return sum(row['applicants'] for row in self.env['pb.hiring.analytics']._sources(req))

    def test_visible_matches_repeat_and_denials(self):
        second = self._new(email_from='ALEX@example.test')
        secret = self._new(self._role(is_confidential=True, recruiter_id=self.other_recruiter.id))
        second.write({'pb_possible_duplicate_id': secret.id})
        self.assertEqual({r['id'] for r in self._list()['rows']}, {self.app.id, second.id})
        self.assertTrue(self._list()['again'])
        self.assertFalse(self.reader.get_candidate(second.id)['duplicate'])
        self.assertFalse(self.facade.with_user(self.lm).get_candidate(self.app.id).get('applications'))
        portal = self.env['res.users'].sudo().create({
            'name': 'DEMO Agency', 'login': 'demo.agency.%s' % self.app.id,
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        with self.assertRaises(AccessError):
            self.facade.with_user(portal).get_candidate(self.app.id)
        with self.assertRaises(AccessError):
            self._merge(secret)
        co = self.env['res.company'].sudo().create({'name': 'DEMO Outside'})
        outside = self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO Outside', 'company_id': co.id, 'email_from': self.app.email_from})
        self.assertNotIn(outside.id, [r['id'] for r in self._list()['rows']])
        with self.assertRaises(AccessError):
            self._merge(outside)
        self._link(self.app, second, True)
        self.assertEqual(len(self._list()['rows']), 1)
        self.assertFalse(self._list(second)['possible'])

    def test_missing_and_hidden_numbers_have_the_same_answer(self):
        secret = self._new(self._role(is_confidential=True, recruiter_id=self.other_recruiter.id))
        missing = self.env['hr.applicant'].browse(2147483647)
        self.assertFalse(missing.exists())
        for app in (secret, missing):
            with self.assertRaises(AccessError) as error:
                self._merge(app)
            self.assertEqual(str(error.exception), 'This application is not available.')
            with self.assertRaises(AccessError) as error:
                self._link(self.app, app)
            self.assertEqual(str(error.exception), 'This application is not available.')
        with self.assertRaisesRegex(UserError, 'There is nothing to take apart'):
            self._undo()

    def test_drawer_and_timeline_use_the_same_local_application_day(self):
        local = self.reader.with_context(tz='Australia/Sydney', lang='en_US')
        # Audit timestamps cannot be assigned by write(). Only this test's fixture moves.
        self.app.flush_recordset()
        self.env.cr.execute('UPDATE hr_applicant SET create_date = %s WHERE id = %s',
                            ('2026-12-16 23:00:00', self.app.id))
        self.app.invalidate_recordset(['create_date'])
        drawer = local.get_candidate(self.app.id)
        event = next(item for item in local.get_timeline(self.app.id) if item['kind'] == 'applied')
        self.assertEqual(drawer['applied_on'], '2026-12-17')
        self.assertEqual(event['local_day'], drawer['applied_on'])

    def test_local_interview_date_and_same_role_details(self):
        # A late UTC start falls on the following morning in Sydney.
        local = self.reader.with_context(tz='Australia/Sydney', lang='en_US')
        self.assertEqual(local._board_when('2026-12-17 23:00:00'), 'Fri 18 Dec, 10:00')
        old = self._new(salary_expected=1500, pb_form_answers={
            'expected_pay': {'amount': 1500, 'currency': 'IDR'}})
        iv = self._schedule(applicant_id=old.id, start=self._tomorrow(23))
        local_day = (iv.start + timedelta(days=1)).date()
        with patch.object(fields.Date, 'context_today', return_value=local_day):
            self.assertEqual(local._interview_row(iv)['bucket'], 'today')
        drawer = local.get_candidate(old.id)
        row = next(r for r in drawer['applications']['rows'] if r['id'] == old.id)
        self.assertIn(local._board_when(iv.start), drawer['next']['text'])
        self.assertIn(local._board_when(iv.start, 'EEE d MMM y, HH:mm'), row['future'])
        self.assertTrue(row['date'] and row['stage'] and row['source'])
        self.assertEqual(row['values']['pay'], '1,500 IDR')

    def test_transitive_and_legacy_links_and_suggestions(self):
        self.app.write({'partner_phone': '+61400000011'})
        b = self._new(email_from='b@example.test', partner_phone=self.app.partner_phone,
                      pb_linkedin='https://www.linkedin.com/in/demo-example')
        c = self._new(email_from='c@example.test', linkedin_profile=b.pb_linkedin + '/')
        self.assertEqual([r['id'] for r in self._list()['possible']], b.ids)
        self._link(self.app, b)
        self._link(b, c)
        for app in (self.app, b, c):
            self.assertEqual(len(self._list(app)['rows']), 3)
        self._link(c, b, True)
        self.assertEqual(len(self._list()['rows']), 2)
        self.assertFalse(self._list(b)['possible'])
        self.assertFalse(self._list(c)['possible'])
        d = self._new(email_from='d@example.test', pb_same_person_id=c.id)
        self.assertIn(d.id, [r['id'] for r in self._list()['rows']])
        with self.assertRaises(UserError):
            self._merge(b)

    def test_move_every_role_pointer_and_restore_only_those_items(self):
        old = self._new(pb_location='DEMO Town', pb_consent_on=fields.Datetime.now(),
                        pb_consent_text='DEMO Later', pb_form_answers={'q_notice': 'DEMO One month'})
        iv = self._schedule(applicant_id=old.id)
        booking = self.env['pb.hiring.booking'].sudo().create({
            'applicant_id': old.id, 'panel_ids': [(6, 0, self.panel_one.ids)], 'state': 'booked',
            'interview_id': iv.id})
        token = booking.token
        stage = self.env['pb.hiring.stage.log'].sudo().create({
            'applicant_id': old.id, 'requisition_id': self.req.id, 'to_stage_id': old.stage_id.id})
        note = self.env['pb.hiring.note'].sudo().create({'applicant_id': old.id, 'body': 'DEMO Private'})
        file = self.cv.copy({'res_id': old.id, 'name': 'DEMO CV.pdf'})
        share = self.env['pb.hiring.share'].sudo()
        share._grant(self.app, self.lm, 'cv')
        share._grant(old, self.lm, 'profile')
        other_share = share._grant(old, self.stranger, 'cv')[0]
        activity = old.activity_schedule('mail.mail_activity_data_todo', summary='DEMO Call')
        event = self.env['calendar.event'].sudo().create({
            'name': 'DEMO Interview', 'start': self._tomorrow(), 'stop': self._tomorrow(11),
            'applicant_id': old.id})
        rule = self.env['pb.hiring.automation.rule'].sudo().create({
            'event': 'applied', 'action': 'todo', 'recipient': 'recruiter', 'todo_text': 'DEMO Call'})
        run = self.env['pb.hiring.automation.run'].sudo().create({
            'applicant_id': old.id, 'rule_id': rule.id, 'state': 'done', 'event': 'applied',
            'res_model': 'hr.applicant', 'res_id': old.id})
        conn = self.env['pb.hiring.connection'].sudo()
        conn = conn._for_company('cv', self.company) or conn.create({'provider': 'cv'})
        receipt = self.env['pb.hiring.board.event'].sudo().create({
            'applicant_id': old.id, 'state': 'done', 'connection_id': conn.id, 'external_id': 'DEMO-%s' % old.id})
        self.req.sudo().write({'selected_applicant_id': old.id})
        mail = self.env['mail.mail'].sudo().create({
            'model': 'hr.applicant', 'res_id': old.id, 'email_to': old.email_from, 'auto_delete': False,
            'subject': 'DEMO Letter', 'body_html': '<p>DEMO Hello</p>', 'state': 'sent'})
        before = self._mails().ids
        runs = run.search_count([])
        self._merge(old)
        self.assertCountEqual(self._mails().ids, before)
        self.assertEqual(run.search_count([]), runs)
        self.assertEqual(self.req.selected_applicant_id, self.app)
        for row in (iv, booking, stage, note, run, receipt, event, other_share):
            self.assertEqual(row.applicant_id, self.app, row._name)
        self.assertEqual(iv.feedback_ids.applicant_id, self.app)
        self.assertEqual((file.res_id, activity.res_id, run.res_id), (self.app.id,) * 3)
        self.assertEqual(booking.token, token)
        self.assertEqual(share.search_count([('applicant_id', '=', self.app.id), ('user_id', '=', self.lm.id)]), 1)
        self.assertEqual(mail.res_id, old.id)
        self.assertIn(mail.id, [r['id'] for r in self.reader.get_candidate_emails(self.app.id)['rows']])
        self.assertEqual(self._count(self.req), 1)
        self.assertEqual(self.app.pb_consent_text, 'DEMO Later')
        self.assertEqual(self.app.pb_form_answers['q_notice'], 'DEMO One month')
        self.assertFalse(old.active)
        new = note.create({'applicant_id': self.app.id, 'body': 'DEMO Later'})
        self.app.write({'pb_form_answers': dict(self.app.pb_form_answers, q_later='DEMO Later')})
        self._undo()
        self.assertTrue(old.active)
        self.assertFalse(self.app.pb_location)
        self.assertFalse(self.app.pb_consent_text)
        self.assertEqual(self.app.pb_form_answers, {'q_later': 'DEMO Later'})
        self.assertEqual(new.applicant_id, self.app)
        for row in (iv, booking, stage, note, run, receipt, event, other_share):
            self.assertEqual(row.applicant_id, old, row._name)
        self.assertEqual((file.res_id, activity.res_id, run.res_id), (old.id,) * 3)
        self.assertEqual(self.req.selected_applicant_id, old)

    def test_claims_choose_earliest(self):
        old = self._new()
        referrals = self.env['pb.hiring.referral'].sudo()
        agencies = self.env['pb.hiring.agency.submission'].sudo()
        for a, employee in ((old, self.head), (self.app, self.boss)):
            vals = {'applicant_id': a.id, 'requisition_id': self.req.id, 'candidate_name': 'DEMO Alex'}
            referrals |= referrals.create(dict(vals, employee_id=employee.id))
            vendor = self.env['pb.vendor'].sudo().create({'name': 'DEMO Agency %s' % a.id,
                                                          'company_id': self.company.id})
            agencies |= agencies.create(dict(vals, vendor_id=vendor.id))
            a.write({'pb_agency_vendor_id': vendor.id})
        self._merge(old)
        self.assertEqual(referrals.applicant_id, self.app)
        self.assertEqual(agencies.applicant_id, self.app)
        self.assertEqual(referrals.filtered('credit'), referrals[:1])
        self.assertEqual(self.app.pb_agency_vendor_id, agencies[0].vendor_id)
        self.assertEqual(len(self._list()['agencies']), 2)
        self._undo()
        self.assertTrue(all(referrals.mapped('credit')))
        self.assertEqual(self.app.pb_agency_vendor_id, agencies[1].vendor_id)

    def test_other_role_keeps_the_interview_and_the_result(self):
        role = self._role()
        old = self._new(role, pb_location='DEMO East', pb_form_answers={'q_notice': 'DEMO Soon'})
        iv = self._schedule(applicant_id=old.id, requisition_id=role.id)
        booking = self.env['pb.hiring.booking'].sudo().create({
            'applicant_id': old.id, 'panel_ids': [(6, 0, self.panel_one.ids)], 'state': 'ready'})
        note = self.env['pb.hiring.note'].sudo().create({'applicant_id': old.id, 'body': 'DEMO Note'})
        file = self.cv.copy({'res_id': old.id, 'name': 'DEMO File.pdf'})
        preview = next(r for r in self._list()['rows'] if r['id'] == old.id)
        self.assertEqual((preview['notes'], preview['files']), (1, 1))
        future = preview['future']
        self.assertIn(role.title, future)
        self.assertIn(str(iv.start.year), future)
        with self.assertRaises(UserError) as error:
            self._merge(old, acknowledged=old.ids)
        self.assertEqual(str(error.exception), future)
        iv.write({'start': fields.Datetime.now() - timedelta(days=1)})
        with self.assertRaises(UserError):
            self._merge(old)
        self._merge(old, acknowledged=old.ids)
        self.assertEqual(iv.applicant_id, old)
        self.assertEqual(file.res_id, self.app.id)
        self.assertEqual(note.applicant_id, self.app)
        self.assertEqual(self.app.pb_location, old.pb_location)
        self.assertEqual(self._count(role), 1)
        self.assertEqual(self.reader._candidates(role), [])
        self.assertEqual(sum(s['count'] for s in self.reader._funnel(role)), 0)
        self.assertEqual(next(r['result'] for r in self._list()['rows'] if r['id'] == old.id), 'Merged')
        drawer = self.reader.get_candidate(old.id)
        self.assertTrue(drawer['read_only_recruiter'])
        self.assertTrue(self.admin.get_candidate(old.id)['read_only_recruiter'])
        self.assertFalse(drawer['can_recruit'])
        self.assertTrue(drawer['interviews'])
        self.assertTrue(drawer['answers'])
        self.assertFalse(drawer['can_move'])
        with self.assertRaisesRegex(UserError, 'merged'):
            self.reader.act('candidate_note', {'applicant_id': old.id, 'body': 'DEMO Too late'})
        with self.assertRaisesRegex(UserError, 'expired'):
            booking._book(0)
        with patch.object(booking_controller, 'request', new=MagicMock()) as http:
            http.env = self.env
            http.render.return_value = ''
            booking_controller.InterviewBooking().book(booking.token)
            http.render.assert_called_once_with('pb_hiring.booking_closed', {})
        self._undo()
        self.assertEqual(booking.applicant_id, old)
        self.assertFalse(old.pb_merged_into_id)

    def test_document_link_stays_on_kept_offer_and_blocks_putting_it_away(self):
        docs = self.env['pb.hiring.docreq'].sudo().open_for(self.offer())
        old = self._new()
        before = docs._request_for_token(docs.token)
        with self.assertRaisesRegex(UserError, 'offer'):
            self.reader.act('merge_applications', {'keep': old.id, 'ids': self.app.ids})
        self._merge(old)
        self.assertEqual(docs._request_for_token(docs.token), before)
        self.assertEqual(docs.applicant_id, self.app)

    def test_old_interview_mail_keeps_its_own_address_and_cannot_be_retried(self):
        old = self._new(email_from='another@example.test', pb_same_person_id=self.app.id)
        iv = self._schedule(applicant_id=old.id)
        mail, staff = self.env['mail.mail'].sudo().create([
            {'model': iv._name, 'res_id': iv.id, 'email_to': address, 'state': 'exception',
             'subject': 'DEMO Interview', 'body_html': '<p>DEMO Appointment</p>', 'auto_delete': False}
            for address in (old.email_from, self.app.email_from)])
        self._merge(old)
        rows = {r['id']: r for r in self.reader.get_candidate_emails(self.app.id)['rows']}
        self.assertNotIn(staff.id, rows)
        self.assertFalse(rows[mail.id]['retry'])
        self.assertEqual(rows[mail.id]['to'], old.email_from)
        with self.assertRaises(AccessError):
            self.reader.retry_candidate_email(self.app.id, mail.id, self.app.email_from)
        self._undo()
        self.assertEqual(iv.applicant_id, old)
        self.assertNotIn(mail.id, [r['id'] for r in self.reader.get_candidate_emails(self.app.id)['rows']])
        self.assertIn(mail.id, [r['id'] for r in self.reader.get_candidate_emails(old.id)['rows']])

    def test_twelve_applications_expiry_and_erasure(self):
        others = self.env['hr.applicant'].sudo()
        for i in range(11):
            others |= self._new(pb_location='DEMO North')
        self._merge(others)
        self.assertEqual(len(self._list()['rows']), 12)
        self.assertEqual(self._count(self.req), 1)
        with self.assertRaises(AccessError):
            self.reader.act('take_apart', {'keep': self.app.id})
        history = [dict(self.app.pb_merge_history[0],
                        at=fields.Datetime.to_string(fields.Datetime.now() - timedelta(days=31)))]
        self.app.write({'pb_merge_history': history})
        with self.assertRaises(UserError):
            self._undo()
        self.app._pb_anonymise()
        for a in self.app | others:
            self.assertTrue(a.pb_anonymised_on)
            self.assertFalse(a.email_from or a.pb_form_answers or a.pb_merge_history)

    def test_refusals_and_boundary(self):
        old = self._new()
        for values in ({'pb_anonymised_on': fields.Datetime.now()}, {'employee_id': self.head.id},
                       {'stage_id': self.env['hr.recruitment.stage']._pb_stage('joined').id}):
            with self.assertRaisesRegex(UserError, str(old.id)), self.env.cr.savepoint():
                old.write(values)
                self._merge(old)
        for model in ('pb.hiring.bgv', 'pb.hiring.offer'):
            with self.assertRaisesRegex(UserError, str(old.id)), self.env.cr.savepoint():
                if model == 'pb.hiring.offer':
                    self.req.sudo().write({'selected_applicant_id': old.id})
                    self.env[model].draft_for(self.req.id)
                else:
                    self.env[model].sudo().create({'applicant_id': old.id, 'requisition_id': self.req.id})
                self._merge(old)
        with self.assertRaises(UserError):
            self.reader.act('merge_applications', {'keep': self.app.id, 'ids': list(range(1, 26))})
        with self.assertRaises(AccessError):
            self.facade.with_user(self.lm).act('merge_applications', {'keep': self.app.id, 'ids': old.ids})
        with self.assertRaises(AccessError):
            old.with_user(self.recruiter).write({'pb_merged_into_id': self.app.id})

    def test_two_confirmations_one_winner(self):
        old = self._new()
        with patch.object(type(self.req), '_pb_lock_reach', side_effect=SerializationFailure()):
            with self.assertRaisesRegex(UserError, 'Someone else'):
                self._merge(old)
        # Interleave the two confirmations inside the test transaction. The
        # lead has already read both rows when the recruiter wins the lock.
        lock = type(old)._pb_lock_people

        def recruiter_first(apps):
            if apps.env.uid == self.lead.id:
                self._merge(old)
            lock(apps)

        with patch.object(type(old), '_pb_lock_people', recruiter_first):
            with self.assertRaisesRegex(UserError, 'already been merged'):
                self.admin.act('merge_applications', {'keep': old.id, 'ids': self.app.ids})
        self.assertEqual(old.pb_merged_into_id, self.app)
        self.assertEqual(len(self.app.pb_merge_history), 1)
        self.assertEqual(self.app.pb_merge_history[0]['by'], self.recruiter.id)

    def test_conflicting_fields_cannot_be_invented(self):
        old = self._new(pb_location='DEMO East', salary_expected=1800,
                        pb_form_answers={'expected_pay': {'amount': 1800, 'currency': 'USD'}})
        bonus = {'amount': 250, 'currency': 'EUR'}
        self.app.write({'pb_location': 'DEMO West', 'pb_form_id': self.req.pb_form_id.id,
                        'pb_form_answers': {'a_bonus': bonus}})
        with self.assertRaises(UserError):
            self._merge(old, choices={'location': -1})
        self._merge(old, choices={'location': old.id})
        self.assertEqual(self.app.pb_location, old.pb_location)
        self.assertEqual(self.app.pb_form_answers['a_bonus'], bonus)
        self.assertEqual(self.app.pb_form_answers['expected_pay'], {'amount': 1800, 'currency': 'USD'})
        self.assertEqual(self.reader._pb_expected_currency(self.app), 'USD')
        self._undo()
        self.assertEqual(self.app.pb_location, 'DEMO West')
        self.assertEqual(self.app.pb_form_answers, {'a_bonus': bonus})
        self.app.write({'pb_form_id': False})
        self._merge(old, choices={'location': old.id})
        self.assertEqual(self.app.salary_expected, 1800)
        self.assertEqual(self.app.pb_form_answers, {'a_bonus': bonus})
        self._undo()
        self.assertFalse(self.app.salary_expected)

    def test_two_hundred_cards_one_group_query(self):
        apps = self.env['hr.applicant'].sudo().with_context(pb_no_automation=True).create([
            {'partner_name': 'DEMO Example %s' % i, 'email_from': 'demo%s@example.test' % (i // 2),
             'company_id': self.company.id, 'job_id': self.req.job_id.id, 'pb_requisition_id': self.req.id}
            for i in range(200)])
        cards = [{'id': key} for key in apps.ids]
        self.reader._person_marks(cards[:1])  # warm record rules and language caches
        self.env.flush_all()
        before = self.env.cr.sql_log_count
        self.reader._person_marks(cards)
        self.assertEqual(self.env.cr.sql_log_count - before, 2)  # the jit switch and one read
        self.assertEqual(len(cards), 200)
        self.assertTrue(all(c.get('applications_label') == '2 applications' for c in cards))

    def test_shared_email_requires_confirmation_and_is_bounded(self):
        self.app.write({'partner_name': 'DEMO Đặng Ánh'})
        variant = self._new(partner_name='ANH demo Dang')
        other = self._new(partner_name='DEMO Mel')
        self.assertEqual(len(self._list()['rows']), 3)
        with self.assertRaisesRegex(UserError, 'Đặng Ánh.*DEMO Mel'):
            self._merge(other)
        self._merge(other, names=other.ids)
        self._undo()
        third = self._new(partner_name='DEMO Lee')
        self.assertEqual([r['id'] for r in self._list()['rows']], self.app.ids)
        self.assertSetEqual({r['id'] for r in self._list()['possible']}, {variant.id, other.id, third.id})
        with self.assertRaisesRegex(UserError, 'Link these'):
            self._merge(other, names=other.ids)
        self._link(self.app, other)
        with self.assertRaisesRegex(UserError, 'same person'):
            self._merge(other, acknowledged=other.ids)
        self._merge(other, names=other.ids)
        self._undo()
        self._link(self.app, third, True)
        self.assertNotIn(third.id, [r['id'] for r in self._list()['possible']])

    def test_busy_shared_address_board_budget(self):
        apps = self.env['hr.applicant'].sudo().with_context(
            tracking_disable=True, pb_no_automation=True, mail_create_nosubscribe=True).create([
                {'partner_name': 'DEMO Shared %s' % i,
                 'email_from': 'shared@example.test' if i < 500 else 'demo-many-%s@example.test' % i,
                 'company_id': self.company.id, 'job_id': self.req.job_id.id, 'pb_requisition_id': self.req.id}
                for i in range(5000)])
        self.env.flush_all()
        cards = [{'id': key} for key in apps[:200].ids]
        self.reader._person_marks(cards)
        timings = []
        for _ in range(3):
            before = self.env.cr.sql_log_count
            start = perf_counter()
            self.reader._person_marks(cards)
            timings.append(perf_counter() - start)
            self.assertEqual(self.env.cr.sql_log_count - before, 2)  # the jit switch and one read
        self.assertLess(sorted(timings)[1], 0.1, timings)
        self.assertFalse(any(c.get('applications_label') for c in cards))
        panel = self._list(apps[0])
        self.assertEqual(len(panel['rows']), 1)
        self.assertEqual(len(panel['possible']), 25)

    def test_both_legacy_pointers_outside_the_reader_scope_survive(self):
        confidential = self._role(is_confidential=True, recruiter_id=self.other_recruiter.id)
        hidden = self._new(confidential, email_from='hidden@example.test')
        other_hidden = self._new(confidential, email_from='elsewhere@example.test')
        self.app.write({'pb_same_person_id': hidden.id, 'partner_phone': '+61400000021'})
        other = self._new(email_from='else@example.test', pb_same_person_id=other_hidden.id,
                          partner_phone=self.app.partner_phone)
        self._link(self.app, other)
        self.assertEqual({r['id'] for r in self._list()['rows']}, {self.app.id, other.id})
        self.assertEqual(self.app.pb_same_person_id, hidden)
        self.assertEqual(other.pb_same_person_id, other_hidden)
        self._link(self.app, other, True)
        self.assertEqual(len(self._list()['rows']), 1)
        self.assertFalse(self._list()['possible'])
        self.assertEqual(self.app.pb_same_person_id, hidden)
        self.assertEqual(other.pb_same_person_id, other_hidden)

    def test_pools_skills_tags_and_later_edits(self):
        role = self._role()
        old = self._new(role, priority='3', pb_screen='future_fit')
        self.app.write({'priority': '1'})
        pools = self.env['hr.talent.pool'].sudo().create([{'name': 'DEMO Pool %s' % i} for i in range(3)])
        tags = self.env['hr.applicant.category'].sudo().create([{'name': 'DEMO Tag %s' % i} for i in range(3)])
        self.app.write({'categ_ids': [fields.Command.link(tags[0].id)]})
        old.write({'talent_pool_ids': [fields.Command.set((pools[0] | pools[2]).ids)],
                   'categ_ids': [fields.Command.set(tags[:2].ids)]})
        kind = self.env['hr.skill.type'].sudo().create({
            'name': 'DEMO Languages',
            'skill_ids': [fields.Command.create({'name': 'DEMO Skill %s' % i}) for i in range(3)],
            'skill_level_ids': [fields.Command.create({'name': 'DEMO Basic', 'level_progress': 10,
                                                       'default_level': True}),
                                fields.Command.create({'name': 'DEMO Fluent', 'level_progress': 100})]})
        low, high = kind.skill_level_ids.sorted('level_progress')
        a, b, c = kind.skill_ids
        for app, skill, level in ((self.app, a, low), (old, a, high), (old, b, high), (old, c, high)):
            self.env['hr.applicant.skill'].sudo().create({
                'applicant_id': app.id, 'skill_type_id': kind.id, 'skill_id': skill.id, 'skill_level_id': level.id})
        preview = {r['id']: r for r in self._list()['rows']}
        self.assertEqual(set(preview[old.id]['tags']) - set(preview[self.app.id]['tags']), {tags[1].id})
        self.assertEqual(set(preview[old.id]['pools']), {pools[0].id, pools[2].id})
        review = self.env['pb.hiring.cv.review'].sudo().create({'applicant_id': old.id})
        old.write({'pb_cv_skill_ids': [fields.Command.link(c.id)]})
        self._merge(old)
        self.assertEqual(review.applicant_id, old)
        self.assertEqual(self.app.priority, '1')
        self.assertIn(self.app, pools[0].talent_ids)
        self.assertEqual(self.app.categ_ids, tags[:2])
        self.assertEqual(self.app.pb_cv_skill_ids, c)
        self.assertEqual(len(self.app.applicant_skill_ids), 3)
        self.assertEqual(self.app.applicant_skill_ids.filtered(lambda s: s.skill_id == a).skill_level_id, low)
        self.app.applicant_skill_ids.filtered(lambda s: s.skill_id == b).write({'skill_level_id': low.id})
        self.app.write({'talent_pool_ids': [fields.Command.unlink(pools[0].id)],
                        'categ_ids': [fields.Command.link(tags[2].id)]})
        self.assertIn(self.app.id, [r['id'] for r in self.reader.search_bank({'tag_ids': tags[2].ids})['rows']])
        self.app.write({'talent_pool_ids': [fields.Command.link(pools[1].id), fields.Command.link(pools[0].id)]})
        self._undo()
        self.assertEqual(self.app.talent_pool_ids, pools[:2])
        self.assertEqual(old.talent_pool_ids, pools[0] | pools[2])
        self.assertEqual(self.app.categ_ids, tags[0] | tags[2])
        self.assertFalse(self.app.pb_cv_skill_ids)
        self.assertEqual(self.app.applicant_skill_ids.skill_id, a | b)
        self.assertEqual(self.app.applicant_skill_ids.skill_level_id, low)
        self.assertEqual(len(old.applicant_skill_ids), 3)
        self.assertFalse(self.app.pb_bank_from_merge)

    def test_future_fit_without_a_pool_stays_in_the_bank(self):
        old = self._new(pb_screen='future_fit')
        self._merge(old)
        self.assertFalse(self.app.talent_pool_ids)
        self.assertIn(self.app.id, [r['id'] for r in self.reader.search_bank({'q': self.app.email_from})['rows']])
        self._undo()
        self.assertNotIn(self.app.id, [r['id'] for r in self.reader.search_bank({'q': self.app.email_from})['rows']])

    def test_stops_only_waiting_candidate_mail_and_never_requeues(self):
        old = self._new()
        to = self.env['res.partner'].sudo().create({'name': 'DEMO Alex', 'email': old.email_from})
        at = self._tomorrow()
        Mail = self.env['mail.mail'].sudo()
        queued, staff, sent, kept = Mail.create([
            {'model': 'hr.applicant', 'res_id': app.id, 'email_to': email, 'state': state,
             'subject': 'DEMO Message', 'body_html': '<p>DEMO Hello</p>', 'auto_delete': False}
            for app, email, state in ((old, old.email_from, 'outgoing'), (old, 'staff@example.test', 'outgoing'),
                                      (old, old.email_from, 'sent'), (self.app, self.app.email_from, 'outgoing'))])
        post, internal = self.env['mail.scheduled.message'].sudo().create([
            {'model': 'hr.applicant', 'res_id': old.id, 'subject': 'DEMO Scheduled',
             'scheduled_date': at, 'author_id': self.recruiter.partner_id.id,
             'partner_ids': [fields.Command.link(partner.id)], 'is_note': partner != to}
            for partner in (to, self.panel_user.partner_id)])
        msg = self.env['mail.message'].sudo().create({
            'model': 'hr.applicant', 'res_id': old.id, 'subject': 'DEMO Notice',
            'message_type': 'comment', 'partner_ids': [fields.Command.link(to.id)]})
        notice = self.env['mail.message.schedule'].sudo().create({
            'mail_message_id': msg.id, 'scheduled_datetime': at})
        self.assertEqual(next(r['waiting'] for r in self._list()['rows'] if r['id'] == old.id), 3)
        result = self._merge(old)
        self.assertEqual(result['stopped'], 3)
        self.assertIn('Emails stopped (3)', result['note'])
        self.assertEqual(len(self.app.pb_merge_history[-1]['stopped']), 3)
        self.assertFalse(post.exists() or notice.exists())
        self.assertTrue(internal.exists() and msg.exists())
        self.assertEqual((staff.state, sent.state, kept.state), ('outgoing', 'sent', 'outgoing'))
        for app in (self.app, old):
            rows = self.reader.get_candidate_emails(app.id)['rows']
            stopped = [r for r in rows if r['state'] == 'cancel']
            self.assertEqual(len(stopped), 3)
            self.assertTrue(all(r['label'] == 'Stopped' and r['reason'] == 'The applications were merged.'
                                and not r['retry'] for r in stopped))
            self.assertEqual(queued.state, 'cancel')
            if app == self.app:
                self._undo()
        self.assertFalse(post.exists() or notice.exists())

    def test_future_interview_keeps_its_own_waiting_invitation(self):
        old = self._new()
        iv = self._schedule(applicant_id=old.id)
        invite, ordinary = self.env['mail.mail'].sudo().create([
            {'model': doc._name, 'res_id': doc.id, 'email_to': old.email_from, 'state': 'outgoing',
             'subject': 'DEMO Interview', 'body_html': '<p>DEMO Invitation</p>', 'auto_delete': False}
            for doc in (iv, old)])
        partner = self.env['res.partner'].sudo().create({'name': 'DEMO Alex', 'email': old.email_from})
        post = self.env['mail.scheduled.message'].sudo().create({
            'model': iv._name, 'res_id': iv.id, 'subject': 'DEMO Scheduled',
            'scheduled_date': iv.start - timedelta(hours=1), 'author_id': self.recruiter.partner_id.id,
            'partner_ids': [fields.Command.link(partner.id)]})
        self.assertEqual(next(r['waiting'] for r in self._list()['rows'] if r['id'] == old.id), 1)
        self.assertEqual(self._merge(old)['stopped'], 1)
        self.assertEqual(iv.applicant_id, self.app)
        self.assertEqual((iv.state, invite.state, ordinary.state), ('scheduled', 'outgoing', 'cancel'))
        self.assertTrue(post.exists())
        self._undo()
        self.assertEqual(iv.applicant_id, old)
        self.assertEqual((invite.state, ordinary.state), ('outgoing', 'cancel'))

    def test_feedback_alone_never_opens_a_drawer(self):
        role = self._role(default_share_with='nobody')
        old = self._new(role)
        iv = self._schedule(applicant_id=old.id, requisition_id=role.id)
        iv.write({'start': fields.Datetime.now() - timedelta(days=1)})
        panel = self.facade.with_user(self.panel_user)
        mine = iv.feedback_ids.filtered(lambda f: f.panel_user_id == self.panel_user)
        with self.assertRaises(AccessError):
            panel.get_candidate(old.id)
        self._merge(old, acknowledged=old.ids)
        with self.assertRaises(AccessError):
            panel.get_candidate(old.id)
        with patch.object(candidate_file, 'request', new=MagicMock()) as http:
            http.env = panel.env
            http.redirect.return_value = ''
            candidate_file.CandidateFile().my_feedback(mine.id)
            http.redirect.assert_called_once_with('/hiring/f/%s' % mine.token)
        self.assertEqual(mine._request_for_token(mine.token)[1], 'ok')
        self.assertTrue(mine.submit([], 'yes', 'DEMO Feedback'))

    def test_panel_keeps_only_the_original_view_and_feedback(self):
        role = self._role()
        old = self._new(role)
        iv = self._schedule(applicant_id=old.id, requisition_id=role.id)
        iv.write({'start': fields.Datetime.now() - timedelta(days=1)})
        original = self.cv.copy({'res_id': old.id, 'name': 'DEMO CV.pdf'})
        self.env['pb.hiring.share'].sudo()._grant(old, self.panel_user, 'profile,cv')
        panel = self.facade.with_user(self.panel_user)
        before = panel.get_candidate(old.id)
        mine = iv.feedback_ids.filtered(lambda f: f.panel_user_id == self.panel_user)
        self._merge(old, acknowledged=old.ids)
        after = panel.get_candidate(old.id)
        self.assertEqual(before['parts'], after['parts'])
        self.assertFalse(after.get('applications') or after.get('money') or after['can_move'] or after['can_recruit'])
        self.assertEqual([d['id'] for d in after['documents']], original.ids)
        self.assertIn('application=%s' % old.id, after['documents'][0]['url'])
        self.assertEqual([r['id'] for r in after['my_feedback']], mine.ids)
        with patch.object(candidate_file, 'request', new=MagicMock()) as http:
            http.env = panel.env
            controller = candidate_file.CandidateFile()
            http.redirect.return_value = http.make_response.return_value = http.not_found.return_value = ''
            controller.my_feedback(mine.id)
            http.redirect.assert_called_once_with('/hiring/f/%s' % mine.token)
            controller.file(original.id, str(old.id))
            http.make_response.assert_called_once()
            controller.file(self.cv.id, str(old.id))
            http.not_found.assert_called_once()
            controller.my_feedback((iv.feedback_ids - mine)[:1].id)
            self.assertEqual(http.not_found.call_count, 2)
        self.assertEqual(mine._request_for_token(mine.token)[1], 'ok')
        self.assertTrue(mine.submit([], 'yes', 'DEMO Feedback'))
        self.assertFalse(panel.get_candidate(old.id)['my_feedback'])
        with self.assertRaises(AccessError):
            self.facade.with_user(self.stranger).get_candidate(old.id)
        original.write({'name': 'DEMO Replacement.pdf'})
        self.assertFalse(panel.get_candidate(old.id)['documents'])
        self.env['pb.hiring.share'].sudo()._grant(old, self.panel_user, '')
        with self.assertRaises(AccessError):
            panel.get_candidate(old.id)

    def test_followers_must_already_be_allowed_on_the_kept_role(self):
        old = self._new(self._role())
        self.app = self._new(self._role(is_confidential=True))
        barred = self.stranger.partner_id | self.other_recruiter.partner_id
        old.message_subscribe(partner_ids=(barred | self.lead.partner_id).ids)
        self.assertFalse(barred & self.app.message_partner_ids)
        self._merge(old)
        self.assertFalse(barred & self.app.message_partner_ids)
        self.assertIn(self.lead.partner_id, self.app.message_partner_ids)
        self.assertTrue(barred <= old.message_partner_ids)
        self.assertFalse(self.env['mail.notification'].sudo().search_count([
            ('mail_message_id.model', '=', 'hr.applicant'), ('mail_message_id.res_id', '=', self.app.id),
            ('res_partner_id', 'in', barred.ids)]))

    def test_internal_followers_and_open_approval(self):
        old = self._new()
        internal = self.lead.partner_id
        external = self.env['res.partner'].sudo().create({'name': 'DEMO External', 'email': 'outside@example.test'})
        old.message_subscribe(partner_ids=(internal | external | self.panel_user.partner_id).ids)
        self.app.message_subscribe(partner_ids=self.panel_user.partner_id.ids)
        # a fixture: approval rows change only with the engine's guard open
        with engine_writes():
            approval = self.env['biz.approval.request'].sudo().create({
                'res_model': 'hr.applicant', 'res_id': old.id, 'title': 'DEMO Check',
                'company_id': self.company.id, 'process_id': self.env['biz.approval.process'].sudo().search([], limit=1).id,
                'state': 'pending'})
        with self.assertRaisesRegex(UserError, 'approval'):
            self._merge(old)
        with engine_writes():
            approval.write({'state': 'blocked'})
        with self.assertRaisesRegex(UserError, 'approval'):
            self._merge(old)
        with engine_writes():
            approval.write({'state': 'applied'})
        self._merge(old)
        self.assertEqual(approval.res_id, old.id)
        self.assertIn(internal, self.app.message_partner_ids)
        self.assertNotIn(external, self.app.message_partner_ids)
        self.app.message_subscribe(partner_ids=self.other_recruiter.partner_id.ids)
        self._undo()
        self.assertNotIn(internal, self.app.message_partner_ids)
        self.assertIn(internal, old.message_partner_ids)
        self.assertIn(self.panel_user.partner_id, self.app.message_partner_ids)
        self.assertIn(self.other_recruiter.partner_id, self.app.message_partner_ids)
