"""Run on a neutralised database. All test records roll back."""
import base64
import io
import json
import re
from pathlib import Path
from uuid import uuid4

from PIL import Image

from odoo.exceptions import AccessError, UserError
from odoo.tests import BaseCase, HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..desk import DEFAULT


@tagged('post_install', '-at_install')
class TestDesk(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.desk = cls.env['pb.desk']
        cls.company = cls.env.company
        cls.desk._policy(cls.company).unlink()
        def sample(role, group):
            user = new_test_user(cls.env, login='desk-' + role + '@example.invalid', groups=group)
            return cls.desk.with_user(user)
        cls.employee = sample('staff', 'base.group_user')
        cls.admin = sample('admin', 'base.group_user,base.group_system')
        cls.access_team = sample('access-team', 'base.group_user,biz_access.group_access_manager')
        cls.lead = sample('lead', 'hr.group_hr_manager')
        cls.other = sample('other', 'hr.group_hr_manager')

    def settings(self, flags):
        self.admin._save_rules(dict(rules=DEFAULT, revision=self.desk._policy(self.company).revision or 0,
                                    changes={str(self.employee.env.uid): flags}))

    def request_data(self):
        return dict(op='create', receipt=uuid4().hex, company=self.company.id, source=0,
                    user=self.other.env.uid, rows=[dict(title='Review shift', body='Missing shift', p=1,
                    topic=2, ch=0, context=dict(module='Time', screen='Shifts', reporter='Not me'),
                    files=[dict(name='shift.txt', url='data:text/plain;base64,c2hpZnQ=')])])

    def test_independent_permissions_and_revocation(self):
        payload = self.request_data()
        for desk in (self.access_team, self.employee):
            with self.assertRaises(AccessError):
                desk._perform(False, payload)
            with self.assertRaises(AccessError):
                desk._save_rules(dict(revision=0, rules=DEFAULT))
        with self.assertRaises(AccessError):
            self.employee._snapshot(False)
        with self.assertRaises(AccessError):
            self.lead._save_rules(dict(revision=0, rules=DEFAULT))
        self.settings({'raise': True, 'company': False})
        new = self.employee._perform(False, payload)
        self.assertEqual(new, self.employee._perform(False, payload))
        self.other._perform(False, self.request_data())
        own, = self.employee._snapshot(False)['tickets']
        self.assertEqual(own['user'], self.employee.env.uid)
        self.assertEqual(own['ch'], 1)
        self.assertEqual(own['context']['reporter'], self.employee.env.user.name)
        file = own['msgs'][0]['files'][0]['id']
        self.assertEqual(self.admin._download(False, 0, self.company.id, file)[2], b'shift')
        self.settings(None)
        with self.assertRaises(AccessError):
            self.employee._download(False, 0, self.company.id, file)
        with self.assertRaises(AccessError):
            self.employee._snapshot(False)

    def test_admin_default_and_saved_restrictions(self):
        self.assertTrue(self.admin._rights()['configure'])
        self.assertTrue(self.admin._rights()['browse'])
        self.assertTrue(self.admin._perform(False, self.request_data())['ids'])
        self.assertTrue(self.lead._rights()['raiseTicket'])
        self.assertFalse(self.lead._rights()['configure'])
        self.assertNotIn('rules', self.lead._snapshot(False))
        rules = dict(DEFAULT, **{'raise': [True, False, False]})
        self.admin._save_rules(dict(revision=0, rules=rules))
        self.assertFalse(self.admin._rights()['raiseTicket'])
        self.assertTrue(self.admin._rights()['configure'])
        with self.assertRaises(AccessError):
            self.admin._perform(False, self.request_data())

    def test_tenant_administrator(self):
        profile = self.env.ref('pb_vendor_access.role_tenant_administrator', raise_if_not_found=False)
        if not profile:
            self.skipTest('Tenant roles are not installed')
        self.env['pb.role.assignment'].create(dict(user_id=self.employee.env.uid, profile_id=profile.id))
        self.assertTrue(self.employee._rights()['configure'])
        self.assertTrue(self.employee._rights()['raiseTicket'])
        self.assertFalse(self.employee._rights()['team'])
        self.employee._save_rules(dict(revision=0, rules=DEFAULT))

    def test_screen_context_survives_new_ticket_and_followup(self):
        data = self.request_data()
        ctx = data['rows'][0]['context']
        ctx.update(navigation='Workforce › Time › Shifts', company='Not here', at=1, url='private')
        ref, = self.lead._perform(False, data)['ids']
        self.lead._perform(False, dict(op='append', company=self.company.id, source=0,
            items=[dict(ref=ref, rev=1)], body='Follow up', ch=1,
            context=dict(module='Workforce', screen='Exceptions', navigation='Workforce › Time › Exceptions')))
        ticket = next(t for t in self.other._snapshot(False)['tickets'] if t['ref'] == ref)
        saved = ticket['context']
        self.assertEqual(saved['navigation'], ctx['navigation'])
        self.assertEqual(saved['company'], self.company.name)
        self.assertEqual(saved['reporter'], self.lead.env.user.name)
        self.assertGreater(saved['at'], 1)
        self.assertNotIn('url', saved)
        self.assertEqual(ticket['msgs'][-1]['context']['navigation'], 'Workforce › Time › Exceptions')

    def test_read_only_and_isolation(self):
        ref, = self.lead._perform(False, self.request_data())['ids']
        args = dict(company=self.company.id, source=0, items=[dict(ref=ref, rev=1)], body='Follow up')
        for desk in (self.other, self.admin):
            for op in ('reply', 'append'):
                with self.assertRaises(AccessError):
                    desk._perform(False, dict(args, op=op))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='change', s=1))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='reply', source=1))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='reply', company=self.company.id + 1))
        with self.assertRaises(AccessError):
            self.lead._snapshot(True)
        with self.assertRaises(AccessError):
            self.employee.env['pb.desk.ticket'].search([])
        with self.assertRaises(AccessError):
            self.lead.env['pb.desk.file'].search([])
        self.lead._perform(False, dict(args, op='reply', note=True))
        with self.assertRaises(UserError):
            self.lead._perform(False, dict(args, op='reply'))
        t = self.env['pb.desk.ticket'].browse(ref)
        self.assertFalse(t.details['msgs'][-1]['note'])
        t.details = dict(t.details, msgs=t.details['msgs'] + [dict(note=True, text='Private')])
        self.assertNotIn('Private', str(self.other._snapshot(False)['tickets']))
        item = self.env['pb.desk.file'].search([('ticket_id', '=', ref)])
        item.internal = True
        with self.assertRaises(AccessError):
            self.admin._download(False, 0, self.company.id, item.id)

    def test_file_checks(self):
        row = self.request_data()
        row['rows'][0]['files'][0]['name'] = 'wrong.png'
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.lead._perform(False, row)
        self.assertFalse(self.env['pb.desk.ticket'].search([('requester_id', '=', self.lead.env.uid)]))

    def picture(self, name='1. This screen.jpg'):
        raw = io.BytesIO()
        Image.new('RGB', (40, 30), 'white').save(raw, 'JPEG')
        return dict(name=name, url='data:image/jpeg;base64,' + base64.b64encode(raw.getvalue()).decode())

    def saved(self, ref):
        return self.env['pb.desk.ticket'].browse(ref).details

    def test_four_files_on_the_first_message_only(self):
        data = self.request_data()
        data['rows'][0]['files'] = [self.picture(f'{n}. Picture.jpg') for n in range(1, 5)]
        ref, = self.lead._perform(False, data)['ids']
        files = self.saved(ref)['msgs'][0]['files']
        self.assertEqual([f['name'][0] for f in files], ['1', '2', '3', '4'])
        self.assertTrue(all(f['image'] for f in files))
        many = self.request_data()
        many['rows'][0]['files'] = [self.picture()] * 5
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.lead._perform(False, many)
        for op in ('reply', 'append'):
            args = dict(op=op, company=self.company.id, source=0, body='More', ch=1)
            rev = self.env['pb.desk.ticket'].browse(ref).revision
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                self.lead._perform(False, dict(args, items=[dict(ref=ref, rev=rev)], files=[self.picture()] * 3))
            self.lead._perform(False, dict(args, items=[dict(ref=ref, rev=rev)], files=[self.picture()] * 2))

    def send_notes(self, notes):
        data = self.request_data()
        data['rows'][0]['context']['payai'] = notes
        ref, = self.lead._perform(False, data)['ids']
        self.env.flush_all()
        self.env.invalidate_all()
        return self.saved(ref)['context'].get('payai')

    def test_payai_notes_are_trimmed_and_plain(self):
        notes = self.send_notes(dict(
            case_id=7, record='Leave · <b>4 days</b>', found='x' * 5000, secret='no', nested={'a': 1},
            tried=['Step %d' % n for n in range(50)],
            conversation=[dict(who='Sample Person', text='Why <script>is</script> it &lt;i&gt;stuck?')]
            + [dict(who='PayAI Desk', text='Line %d' % n) for n in range(29)]))
        self.assertEqual(set(notes), {'case_id', 'record', 'found', 'tried', 'conversation'})
        self.assertEqual(notes['case_id'], '7')
        self.assertEqual(notes['record'], 'Leave · 4 days')
        self.assertEqual(len(notes['found']), 600)
        self.assertEqual((len(notes['tried']), notes['tried'][-1]), (20, 'Step 49'))
        self.assertEqual(len(notes['conversation']), 30)
        self.assertEqual(notes['conversation'][0], 'Sample Person: Why is it stuck?')
        self.assertEqual(len(self.send_notes(dict(found='a', conversation=['hi'] * 99))['conversation']), 30)
        for value in ('<<b>img src=x onerror=1>', '<img src=x', '&lt;svg onload=1&gt;'):
            self.assertNotRegex(self.send_notes(dict(found='ok ' + value))['found'], r'<[a-z/!?]')
        # Characters that are taken out, and tags inside tags, must not leave a tag behind.
        for value in ('<\x01img src=x onerror=alert(1)>', '<\x00img src=x onerror=alert(1)>',
                      '<\ud800img src=x onerror=alert(1)>', '&lt;\x01img src=x&gt;',
                      '<<b>img src=x onerror=alert(1)>', '<<\x01b>\x00img src=x>', '<i<\x02b>mg <a>src=x>',
                      '<\x01' * 3000, '<a' * 3000, '<a' * 1500 + '>' * 1500):
            for notes in (dict(found='ok ' + value), dict(found='ok', tried=[value + ' ok']),
                          dict(found='ok', conversation=[dict(who=value + 'Me', text='ok ' + value)])):
                self.assertNotRegex(str(self.send_notes(notes)), r'<[a-zA-Z/!?]')
        self.assertEqual(self.send_notes(dict(found='5 < 6 and 7 > 6'))['found'], '5 < 6 and 7 > 6')

    def test_payai_notes_never_stop_a_ticket(self):
        for bad in ('text', 5, True, [1], {}, dict(found=None), dict(case_id=3), dict(tried='no', conversation={})):
            self.assertIsNone(self.send_notes(bad))
        odd = self.send_notes(dict(found='a\x00b\ud800c', record=['x'], tried=[None, 3, {}, dict(text='Fine')],
                                   conversation=[dict(who=[], text='Hello'), 9.5, dict(who='Me')]))
        self.assertEqual(odd, dict(found='abc', tried=['3', 'Fine'], conversation=['Hello']))

    def test_payai_ticket_stays_in_its_company(self):
        data = self.request_data()
        data['rows'][0]['context']['payai'] = dict(found='Only for this company')
        data['rows'][0]['files'] = [self.picture()]
        ref, = self.lead._perform(False, data)['ids']
        file = self.saved(ref)['msgs'][0]['files'][0]['id']
        company = self.env['res.company'].create(dict(name='Second Sample Workshop'))
        stranger = new_test_user(self.env, login='desk-stranger@example.invalid', groups='hr.group_hr_manager',
                                 company_id=company.id, company_ids=[(6, 0, company.ids)])
        desk = self.desk.with_user(stranger).with_company(company)
        self.assertNotIn('Only for this company', str(desk._snapshot(False)))
        for place in (self.company.id, company.id):
            with self.assertRaises(AccessError):
                desk._download(False, 0, place, file)
        self.assertIn('Only for this company', str(self.other._snapshot(False)))


@tagged('post_install', '-at_install')
class TestDeskPage(HttpCase):
    def test_four_full_size_pictures_fit_in_one_request(self):
        user = new_test_user(self.env, login='desk-http@example.invalid', password='desk-http@example.invalid',
                             groups='hr.group_hr_manager', lang='en_US')
        self.env['pb.desk']._policy(user.company_id).unlink()
        self.authenticate(user.login, user.login)
        page = self.url_open('/my/helpdesk?view=report').text
        self.assertIn('data-lang="en"', page)
        self.assertNotIn('__LANG__', page)
        # The browser keeps each picture at 350 KB or less. Pad a real one to that size.
        raw = io.BytesIO()
        Image.new('RGB', (1600, 900), 'white').save(raw, 'JPEG')
        url = 'data:image/jpeg;base64,' + base64.b64encode(raw.getvalue().ljust(350000, b'\0')).decode()
        payload = dict(op='create', team=False, uid=user.id, user=user.id, source=0, company=user.company_id.id,
                       receipt=uuid4().hex, rows=[dict(title='Four pictures', body='Four pictures', p=2, topic=5, ch=1,
                       files=[dict(name=f'{n}. Picture.jpg', url=url) for n in range(1, 5)])])
        token = re.search(r'content="([^"]+)"\s*>\s*<link', page).group(1)
        reply = self.url_open('/my/helpdesk/command', data=dict(
            csrf_token=token, cid=user.company_id.id, payload=json.dumps(payload)))
        self.assertEqual(reply.status_code, 200, reply.text)
        details = self.env['pb.desk.ticket'].browse(reply.json()['ids']).details
        self.assertEqual(len(details['msgs'][0]['files']), 4)


@tagged('post_install', '-at_install')
class TestDeskWords(BaseCase):
    def test_words_have_a_vietnamese_twin(self):
        source = (Path(__file__).parents[1] / 'static/src/desk.js').read_text(encoding='utf-8')
        table, code = source.split('const VI = {', 1)[1].split('\n};\n', 1)
        twins = dict(re.findall(r"^  '([^'\n]+)':\s*'([^'\n]+)',$", table, re.M))
        used = set(re.findall(r"(?:\btr|\bshotError)\('([^'\n]+)'", code))
        self.assertGreater(len(used), 30)
        self.assertFalse(used - set(twins), 'Words without a Vietnamese twin')
        self.assertFalse([w for w in twins if "'" + w + "'" not in code], 'Twins nobody uses')
        self.assertFalse([w for w, vi in twins.items() if w.count('%s') != vi.count('%s')])
        self.assertNotIn('Hide details', source)
        self.assertNotRegex(source.replace("'/odoo'", ''), '(?i)odoo')
