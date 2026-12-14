from io import BytesIO
from zipfile import ZipFile

from lxml import etree
from PIL import Image

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..controllers.requirements import word_document


@tagged('post_install', '-at_install')
class TestDocument(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Maple Lake Workshop'})
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.admin._admin_plan()
        contacts = cls.env['pb.cs.contact']
        for name in ['Maple Lake', 'Lake Ash']:
            login = name.replace(' ', '-').lower() + '@example.invalid'
            user = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
                'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
            contacts |= contacts.create({'plan_id': cls.plan.id, 'name': name, 'email': login, 'user_id': user.id})
        cls.main, cls.other = contacts
        cls.plan.main_contact_id = cls.main
        cls.plan.area_ids.filtered('enabled').owner_id = cls.main
        cls.client = cls.env['pb.cs.plan'].with_user(cls.main.user_id)
        cls.guest = cls.env['pb.cs.plan'].with_user(cls.other.user_id)
        cls.area = cls.env.ref('pb_client_setup.area_pay').id
        cls.zalo = 'chat-%s' % cls.env.ref('pb_client_setup.chat_zalo').id

    def doc(self, actor=None):
        service = self.client if actor is None else actor
        return service._document(*service._document_actor())

    def add(self, text='Receipts for claims over 500.', kind='todo'):
        self.client._change_document('add', self.doc()['token'], statement=text, area=self.area,
                                      source=self.zalo, kind=kind)
        return self.doc()['lines'][-1]

    def test_t2_files_messages_and_isolation(self):
        pdf = self.client._collect('files', upload=('demo.pdf', b'%PDF-1.4\n%%EOF'))
        self.assertFalse(pdf.attachment_id.public)
        self.assertEqual(self.admin._source_file(pdf.id).attachment_id.raw, b'%PDF-1.4\n%%EOF')
        for service in (self.guest, self.env['pb.cs.plan']):
            with self.assertRaises(AccessError):
                service._source_file(pdf.id)
        with self.assertRaises(UserError):
            self.client._collect('files', upload=('large.pdf', b'%PDF-' + b'x' * (10 * 1024 * 1024)))
        with self.assertRaises(UserError):
            self.client._collect('files', upload=('demo.pdf', b'<script>bad</script>'))
        self.client._collect(self.zalo, 'Jun', '2026-08-02', 'Message two')
        self.client._collect(self.zalo, 'Fern', '2026-08-01', 'Message one')
        items = self.env['pb.cs.source'].search([('plan_id', '=', self.plan.id), ('kind', '=', self.zalo)])
        self.assertEqual(items.mapped('body'), ['Message one', 'Message two'])
        teams = self.env['pb.cs.channel'].create({'name': 'Teams'})
        self.client._collect('chat-%d' % teams.id, 'Sam', body='A third message')

    def test_page_edit_markup_and_picture(self):
        image = BytesIO()
        Image.new('RGB', (5, 5)).save(image, 'PNG')
        picture = self.client._collect('picture', upload=('fern.png', image.getvalue()))
        html = '<h2 onclick="bad()">Tea</h2><ul><li><b>Mint</b></li></ul><script>bad()</script>'
        html += '<img src="/client-setup/source?item=%s"/>' % picture.id
        page = self.client._collect('call', 'Team', body=html)
        self.assertNotIn('bad()', page.body)
        self.assertIn('<h2>Tea</h2><ul><li><b>Mint</b></li></ul>', page.body)
        self.assertIn('src="/client-setup/source?', page.body)
        self.admin._collect('call', 'Meeting', body=html, item=page.id, revision=1)
        with self.assertRaises(UserError):
            self.client._collect('call', 'Team', item=page.id, revision=1)
        with self.assertRaises(AccessError):
            self.guest._collect('note', 'Private', body=html)
        with self.assertRaises(UserError):
            self.client._collect('note', 'Picture', body='<img src="https://example.invalid">')

    def test_t7_t9_receipt_edit_drop_and_review(self):
        row = self.add()
        self.assertEqual(row['number'], 'R-01')
        doc = self.doc()
        review = self.admin.review_settings()
        self.assertEqual(review['rows'][0]['kind'], 'todo')
        self.admin.change_review(review['token'], 'todo', review['rows'][0]['id'], 'planned')
        self.assertEqual(self.admin.review_settings()['rows'][0]['todo'], 'planned')
        self.client._change_document('edit', doc['token'], row['number'], 'Receipts above 600.')
        updated = self.doc()['lines'][0]
        self.assertEqual(updated['quote'], row['statement'])
        self.assertEqual(updated['number'], row['number'])
        self.assertTrue(updated['edited'])
        with self.assertRaises(UserError):
            self.client._change_document('drop', doc['token'], row['number'])
        self.client._change_document('drop', self.doc()['token'], row['number'])
        self.assertFalse(self.admin.review_settings()['rows'])
        self.assertTrue(self.env['pb.cs.line'].browse(row['entry']).dropped)
        self.assertEqual(self.add()['number'], 'R-02')

    def test_t10_t11_send_confirm_comment_language_and_stale(self):
        self.add('When do we pay?', 'ask')
        self.add('We pay at noon.', 'manual')
        doc = self.doc(self.admin)
        self.assertEqual(doc['sources'][self.zalo], 2)
        self.assertEqual(doc['counts']['ask'], 1)
        self.assertEqual(self.doc(self.guest)['lines'], [])
        token = doc['token']
        self.admin._change_document('send', token)
        self.assertTrue(self.doc()['asks'][0]['sent'])
        with self.assertRaises(UserError):
            self.admin._change_document('send', token)
        self.admin._change_document('share', token)
        with self.assertRaises(AccessError):
            self.admin._change_document('confirm', token)
        self.client.with_context(lang='vi_VN')._change_document('confirm', token)
        self.assertEqual(self.doc(self.admin)['confirmation'], 'confirm')
        self.client._change_document('comment', token, doc['lines'][0]['number'], 'Please check Friday.')
        self.assertEqual(self.doc(self.admin)['confirmation'], 'share')
        self.assertIn('Please check Friday.', self.doc(self.admin)['lines'][0]['comments'][0])
        self.add()
        self.assertFalse(self.doc()['confirmation'])

    def test_t12_word_and_long_document(self):
        self.env['pb.cs.line'].create([{'plan_id': self.plan.id, 'source': 'note', 'area_id': self.area,
            'author_id': self.main.user_id.id, 'statement': 'Training <line> & %d' % i,
            'quote': 'Topic %d' % i, 'kind': 'manual'} for i in range(600)])
        doc = self.doc()
        self.assertEqual(len(doc['lines']), 600)
        self.assertEqual(len({r['number'] for r in doc['lines']}), 600)
        with ZipFile(BytesIO(word_document(self.company.name, 'Requirements', doc))) as archive:
            xml = etree.fromstring(archive.read('word/document.xml'))
            self.assertIn('Training <line> & 599', ''.join(xml.itertext()))

    def test_t18_t20_live_and_referral(self):
        q = self.env.ref('pb_client_setup.q_py_02')
        self.client._save_answer(q.id, 0, 'save', {'choice': 'other', 'words': 'Private day'})
        self.client._attach_answer_file(q.id, 1, 'private.pdf', b'%PDF-1.4')
        self.assertIn('Private day', self.doc()['lines'][0]['quote'])
        item = self.plan.sudo()._topic_files(self.main)
        self.assertEqual(self.client._topic_file(item.id).name, 'private.pdf')
        self.client._pass_question(q.id, 2, self.other.id, None, None)
        for actor in (self.guest, self.client, self.admin):
            with self.assertRaises(AccessError):
                actor._topic_file(item.id)
        self.assertFalse(self.doc(self.guest)['lines'])
        self.guest._save_answer(q.id, 3, 'save', {'choice': 'last_working'})
        self.assertNotIn('private', str(self.doc(self.guest)['lines']).lower())
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'training')
        with self.assertRaises(UserError):
            self.client._collect('note', 'Live')
        with self.assertRaises(UserError):
            self.add()
