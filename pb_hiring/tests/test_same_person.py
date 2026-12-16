"""RIZECALL P4. Identity, role boundaries and reversible moves."""
import ast
from datetime import timedelta
from unittest.mock import MagicMock, patch

import polib
from psycopg2.errors import SerializationFailure

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..controllers import booking as booking_controller
from ..models.application_merge import KEEP, PERSON, ROLE, SPECIAL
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

    def test_translations(self):
        for lang in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e for e in polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))}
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
            for key in ('merged_into_id', 'merged_elsewhere', 'different_ids', 'merge_history', 'separate_email'):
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
        self.app.write({'pb_location': 'DEMO West'})
        with self.assertRaises(UserError):
            self._merge(old, choices={'location': -1})
        self._merge(old, choices={'location': old.id})
        self.assertEqual(self.app.pb_location, old.pb_location)
        self.assertEqual(self.reader._pb_expected_currency(self.app), 'USD')
        self._undo()
        self.assertEqual(self.app.pb_location, 'DEMO West')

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
        self.assertEqual(self.env.cr.sql_log_count - before, 1)
        self.assertEqual(len(cards), 200)
        self.assertTrue(all(c.get('applications_label') == '2 applications' for c in cards))
