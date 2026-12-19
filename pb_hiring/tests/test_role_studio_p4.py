# -*- coding: utf-8 -*-
"""OPENROLE P4 — step 6 "Advert" and step 7 "Application form" of Open a role.

The handover's numbered cases 1–18 (docs/handovers/openrole/
OPENROLE_P4_HANDOVER.md §6). `P3Case`'s fresh company gets the four advert
templates (`seed_p3`, the product's own seed) and, on its first role, the four
application form templates (`_ensure_templates`).
"""

from pathlib import Path

from lxml import etree

from odoo.exceptions import AccessError
from odoo.modules.module import get_module_path
from odoo.tests import tagged

from odoo.addons.pb_hiring.models.forms_p2 import FIELD_TRANSLATED, _raw
from odoo.addons.pb_hiring.models.requests_p3 import seed_p3

from .test_requests_p3 import P3Case

SHARE_SUBJECT = 'Your input on the advert'


@tagged('post_install', '-at_install', 'openrole_p4')
class TestRoleStudioP4(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.recruiter2 = Users.create({
            'name': 'Or4 Second Recruiter', 'login': 'or4.recruiter2@example.com',
            'email': 'or4.recruiter2@example.com', 'company_id': cls.co.id,
            'company_ids': [(6, 0, [cls.co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        cls.other_co = env['res.company'].create({'name': 'DEMO OR4 Other Co'})
        cls.outsider = Users.create({
            'name': 'Or4 Outside Recruiter', 'login': 'or4.outsider@example.com',
            'email': 'or4.outsider@example.com', 'company_id': cls.other_co.id,
            'company_ids': [(6, 0, [cls.other_co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        seed_p3(env)
        Tpl = env['pb.hiring.jd.template'].sudo()
        cls.tpls = Tpl.search([('company_id', '=', cls.co.id)])
        cls.tpl_sales = cls.tpls.filtered(lambda t: t.seed_key == 'sales')
        cls.tpl_tech = cls.tpls.filtered(lambda t: t.seed_key == 'tech')
        cls.Form = env['pb.hiring.form'].sudo()
        cls.Form._ensure_templates(cls.co)
        cls.f_standard = cls.Form.search([('company_id', '=', cls.co.id),
                                          ('template_key', '=', 'standard')])
        cls.f_field = cls.Form.search([('company_id', '=', cls.co.id),
                                       ('template_key', '=', 'field')])

    # ------------------------------------------------------------ helpers
    def _studio(self, user):
        return self.env['pb.hiring.role.studio'].with_user(user).with_company(self.co)

    def _new(self, user=None, **extra):
        vals = {'title': 'DEMO Advert Role', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 1,
                'recruiter_id': self.recruiter.id,
                'requested_by_id': self.manager.id}
        vals.update(extra)
        res = self._studio(user or self.recruiter).save(False, vals)
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _jds(self, req):
        return req.sudo().jd_ids.sorted('version')

    def _openable(self, **extra):
        return self._new(role_type='replacement', pb_signoff_path='none', **extra)

    def _shares(self):
        return self.env['mail.mail'].sudo().search_count(
            [('subject', 'ilike', SHARE_SUBJECT)])

    def _shape(self, form):
        return [(f.key, bool(f.required or f.locked)) for f in
                form.field_ids.sorted(lambda f: (f.sequence, f.id))]

    def _snapshot(self, form):
        flds = form.field_ids.sorted('id')
        return [(f.id, f.key, f.required, f.sequence,
                 {name: _raw(f, name).get(f.id) for name in FIELD_TRANSLATED})
                for f in flds]

    def _field(self, req, key):
        return req.sudo().pb_form_id.field_ids.filtered(lambda f: f.key == key)

    # ------------------------------------------------------------ the advert
    def test_01_advert_block_templates_and_usual(self):
        req = self._new()
        block = self._studio(self.recruiter).load(req.id)['advert']
        ids = {t['id'] for t in block['templates']}
        self.assertEqual(ids, set(self.tpls.ids), "the role's company's templates only")
        usual = [t for t in block['templates'] if t['usual']]
        self.assertEqual(len(usual), 1)
        self.assertEqual(usual[0]['id'],
                         self.env['pb.hiring.jd.template']._for_role(req).id)
        self.assertEqual(usual[0]['id'], self.tpl_sales.id, 'P3 Sales → the Sales template')
        self.assertFalse(block['draft'])
        self.assertTrue(block['can_edit'])
        self.assertEqual(block['share_to']['id'], self.manager.id)
        blank = self._studio(self.recruiter).blank()['advert']
        self.assertEqual(len([t for t in blank['templates'] if t['usual']]), 1)
        self.assertFalse(blank['draft'])

    def test_02_start_makes_one_draft_and_overwrites_it(self):
        req = self._new()
        S = self._studio(self.recruiter)
        res = S.advert_start(req.id, self.tpl_sales.id)
        self.assertTrue(res['ok'], res)
        jds = self._jds(req)
        self.assertEqual(len(jds), 1)
        self.assertEqual((jds.version, jds.state, jds.template_id), (1, 'draft', self.tpl_sales))
        self.assertEqual(req.sudo().jd_template_id, self.tpl_sales)
        self.assertTrue(res['advert']['draft']['words'] > 20)
        res = S.advert_start(req.id, self.tpl_tech.id)
        self.assertTrue(res['ok'], res)
        jds2 = self._jds(req)
        self.assertEqual(jds2, jds, 'the SAME version is overwritten')
        self.assertEqual((jds2.version, jds2.template_id), (1, self.tpl_tech))
        self.assertEqual(req.sudo().jd_template_id, self.tpl_tech)
        other = self.env['pb.hiring.jd.template'].sudo().search(
            [('company_id', '=', self.other_co.id)], limit=1)
        if other:
            no = S.advert_start(req.id, other.id)
            self.assertEqual((no['ok'], no['step'], no['field']), (False, 'advert', 'template'))

    def test_03_after_final_a_new_version(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.advert_start(req.id, self.tpl_sales.id)
        self._jds(req).sudo().action_make_final()
        S.advert_start(req.id, self.tpl_tech.id)
        jds = self._jds(req)
        self.assertEqual(jds.mapped('version'), [1, 2])
        self.assertEqual(jds.mapped('state'), ['final', 'draft'])
        self.assertEqual(jds[1].template_id, self.tpl_tech)

    def test_04_save_writes_title_and_summary_only(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.advert_start(req.id, self.tpl_sales.id)
        jd = self._jds(req)
        body = jd.body
        res = S.advert_save(req.id, {
            'title': '  DEMO Field   Seller ', 'summary': 'Sell in the field.',
            'body': '<p>hacked</p>', 'state': 'final',
            'requisition_id': self._new(title='DEMO Other').id})
        self.assertTrue(res['ok'], res)
        jd.invalidate_recordset()
        self.assertEqual((jd.title, jd.summary), ('DEMO Field Seller', 'Sell in the field.'))
        self.assertEqual((jd.body, jd.state, jd.requisition_id), (body, 'draft', req))
        no = S.advert_save(req.id, {'title': '   '})
        self.assertEqual((no['ok'], no['field']), (False, 'advert_title'))
        # a role with no advert: version 1 with an empty body
        fresh = self._new(title='DEMO Fresh')
        S.advert_save(fresh.id, {'summary': 'One line.'})
        jd = self._jds(fresh)
        self.assertEqual((len(jd), jd.summary), (1, 'One line.'))
        self.assertFalse(S._advert_text(jd.body))

    def test_05_edit_action_is_the_slim_dialog(self):
        req = self._new()
        res = self._studio(self.recruiter).advert_edit_action(req.id)
        action = res['action']
        view = self.env.ref('pb_hiring.view_pb_hiring_jd_studio_body')
        self.assertEqual((action['type'], action['res_model'], action['target']),
                         ('ir.actions.act_window', 'pb.hiring.jd', 'new'))
        self.assertEqual(action['views'], [[view.id, 'form']])
        jd = self._jds(req)
        self.assertEqual(len(jd), 1, 'a draft is made when none existed')
        self.assertEqual(action['res_id'], jd.id)
        self.assertEqual(jd.template_id, self.tpl_sales, 'from the usual template')
        self.assertFalse(set(action.get('context') or {}) - {'dialog_size'})
        again = self._studio(self.recruiter).advert_edit_action(req.id)['action']
        self.assertEqual(again['res_id'], jd.id, 'no second draft')
        src = (Path(get_module_path('pb_hiring')) / 'views' /
               'role_studio_advert_views.xml').read_bytes()
        arch = etree.fromstring(src).xpath("//record[@id='view_pb_hiring_jd_studio_body']"
                                           "/field[@name='arch']/form")[0]
        self.assertEqual([f.get('name') for f in arch.iter('field')], ['body'])
        self.assertFalse(arch.xpath('//chatter') or arch.xpath('//header'))
        self.assertEqual(sorted(b.get('special') for b in arch.iter('button')),
                         ['cancel', 'save'])
        self.assertGreater(view.priority, 16, 'never the default form of the advert')

    def test_06_share_empty_refused_then_one_mail(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.advert_save(req.id, {'title': 'DEMO Empty'})
        before = self._shares()
        no = S.advert_share(req.id, self.manager.id)
        self.assertEqual((no['ok'], no['step'], no['message']),
                         (False, 'advert', 'Write the advert first.'))
        self.assertEqual(self._shares(), before)
        S.advert_start(req.id, self.tpl_sales.id)
        res = S.advert_share(req.id, self.manager.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual((res['mailed'], res['who']), (True, self.manager.name))
        self.assertEqual(self._shares(), before + 1)
        mail = self.env['mail.mail'].sudo().search([('subject', 'ilike', SHARE_SUBJECT)],
                                                   order='id desc', limit=1)
        self.assertIn('p3.budi@example.com', mail.email_to)
        self.assertEqual(res['advert']['shared']['name'], self.manager.name)
        with self.assertRaises(AccessError):
            self._studio(self.stranger).advert_share(req.id, self.manager.id)

    def test_07_outsiders_and_open_roles_refused(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.advert_start(req.id, self.tpl_sales.id)
        out = self.env['pb.hiring.role.studio'].with_user(self.outsider)
        for call in (lambda: out.advert_start(req.id, self.tpl_sales.id),
                     lambda: out.advert_save(req.id, {'title': 'X'}),
                     lambda: out.advert_edit_action(req.id),
                     lambda: out.advert_share(req.id, self.manager.id)):
            with self.assertRaises(AccessError):
                call()
        req.sudo()._open_for_candidates()
        # OPENROLE P6 (§3.2, test 12): an open role is changed here now (edit
        # mode); it is no longer sent away ("moved") — see test_role_studio_p6.
        for res in (S.advert_start(req.id, self.tpl_tech.id),
                    S.advert_save(req.id, {'title': 'X'}),
                    S.advert_edit_action(req.id)):
            self.assertTrue(res['ok'], res)
            self.assertFalse(res.get('moved'), res)
        self.assertEqual(self._jds(req)[-1:].template_id, self.tpl_tech)

    def test_08_open_makes_a_written_draft_final_once(self):
        S = self._studio(self.recruiter)
        req = self._openable()
        S.advert_start(req.id, self.tpl_sales.id)
        jd = self._jds(req)
        nxt = S.checks(req.id)['next']
        self.assertIn('The advert you wrote becomes the advert in use.', nxt)
        res = S.open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual((jd.state, req.sudo().jd_current_id), ('final', jd))
        self.assertEqual(req.sudo().job_id.website_description, jd.body,
                         'made final before the job was made, so the job has its words')
        count, notes = len(self._jds(req)), len(req.sudo().message_ids)
        again = S.open(req.id)
        self.assertTrue(again['ok'] and again.get('already'))
        self.assertEqual((len(self._jds(req)), len(req.sudo().message_ids)), (count, notes))
        # no advert at all: opens, nothing in use. OPENROLE P5: a default Open
        # now also publishes (the usual places), and publishing writes an
        # advert — so these two open with the careers page switched off.
        bare = self._openable(title='DEMO Bare')
        S.places_save(bare.id, [])
        self.assertTrue(S.open(bare.id)['ok'])
        self.assertFalse(bare.sudo().jd_current_id)
        self.assertNotIn('The advert you wrote becomes the advert in use.',
                         S.checks(bare.id)['next'])
        # an empty draft: opens, stays a draft
        empty = self._openable(title='DEMO Empty Draft')
        S.advert_save(empty.id, {'summary': 'Nothing written yet.'})
        S.places_save(empty.id, [])
        self.assertTrue(S.open(empty.id)['ok'])
        self.assertEqual(self._jds(empty).state, 'draft')
        self.assertFalse(empty.sudo().jd_current_id)

    def test_09_old_verb_gives_the_same_body(self):
        req = self._new()
        tpl = self.tpls.filtered(lambda t: t.seed_key == 'field')
        # the pre-change output: a version created straight from the template's body
        before = self.env['pb.hiring.jd'].sudo().create({
            'requisition_id': req.id, 'title': req.title,
            'body': tpl.body or '', 'template_id': tpl.id})
        res = self._facade(self.recruiter).act(
            'jd_from_template', {'requisition_id': req.id, 'template_id': tpl.id})
        after = self.env['pb.hiring.jd'].browse(res['jd_id'])
        self.assertEqual(after.body, before.body)
        self.assertEqual((after.title, after.template_id), (req.title, tpl))
        # and Publish's writing keeps its words: template + what the person needs
        req.sudo().write({'requirements': 'DEMO Must drive.'})
        words = req.sudo()._pb_advert_from_template(tpl, needs=True)
        self.assertTrue(words['body'].startswith(tpl.body))
        self.assertIn('DEMO Must drive.', words['body'])

    # ------------------------------------------------------------ the form
    def test_10_form_block(self):
        req = self._new()
        block = self._studio(self.recruiter).load(req.id)['form']
        mine = req.sudo().pb_form_id
        self.assertEqual(block['mine']['id'], mine.id)
        self.assertEqual(block['mine']['origin_id'], self.f_standard.id)
        self.assertEqual([t for t in block['templates'] if t['usual']][0]['id'], self.f_standard.id)
        self.assertEqual([t['id'] for t in block['templates'] if t['current']], [self.f_standard.id])
        self.assertEqual(block['mine']['removed'], [])
        self.assertFalse(block['mine']['changed'])
        self.assertEqual([f['key'] for f in block['mine']['fields']],
                         [k for k, _r in self._shape(mine)])
        self.assertEqual(len([f for f in block['mine']['fields'] if f['locked']]), 6)
        self.assertTrue(block['can_shape'])
        self.assertFalse(block['can_build'])
        self.assertTrue(block['mine']['preview_url'].endswith('/%s' % mine.id))
        self.assertIn('English', block['mine']['languages'])
        self.assertTrue(self._studio(self.lead).load(req.id)['form']['can_build'])

    def test_11_pick_swaps_the_copy(self):
        req = self._new()
        old = req.sudo().pb_form_id
        tpl_before = self._snapshot(self.f_field)
        res = self._studio(self.recruiter).form_pick(req.id, self.f_field.id)
        self.assertTrue(res['ok'], res)
        new = req.sudo().pb_form_id
        self.assertNotEqual(new, old)
        self.assertFalse(old.active, 'the old copy is put away')
        self.assertEqual(new.origin_template_id, self.f_field)
        self.assertFalse(new.is_template)
        self.assertEqual(res['form']['mine']['origin_id'], self.f_field.id)
        with self.assertRaises(AccessError):
            self._studio(self.recruiter2).form_pick(req.id, self.f_standard.id)
        self.assertFalse(self._studio(self.recruiter2).load(req.id)['form']['can_shape'])
        with self.assertRaises(AccessError):
            self._facade(self.recruiter).act('form_copy_to_role', {
                'template_id': self.f_standard.id, 'requisition_id': req.id})
        self.assertEqual(self._snapshot(self.f_field), tpl_before)

    def test_12_take_a_question_out(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.form_pick(req.id, self.f_field.id)
        q = self._field(req, 'q_licence')
        res = S.form_field_off(req.id, q.id)
        self.assertTrue(res['ok'], res)
        self.assertFalse(self._field(req, 'q_licence'))
        mine = res['form']['mine']
        self.assertEqual([r['key'] for r in mine['removed']], ['q_licence'])
        self.assertTrue(mine['changed'])
        self.assertEqual(res['removed_key'], 'q_licence')
        name = self._field(req, 'name')
        no = S.form_field_off(req.id, name.id)
        self.assertEqual((no['ok'], no['step'], no['field']), (False, 'form', 'question'))
        self.assertIn('always asked', no['message'])
        self.assertTrue(self._field(req, 'name'))

    def test_13_put_it_back_with_every_language(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.form_pick(req.id, self.f_field.id)
        order = [k for k, _r in self._shape(req.sudo().pb_form_id)]
        S.form_field_off(req.id, self._field(req, 'q_provinces').id)
        src = self.f_field.field_ids.filtered(lambda f: f.key == 'q_provinces')
        res = S.form_field_on(req.id, src.id)
        self.assertTrue(res['ok'], res)
        back = self._field(req, 'q_provinces')
        self.assertEqual(len(back), 1)
        self.assertEqual([k for k, _r in self._shape(req.sudo().pb_form_id)], order,
                         'back at its place')
        for name in FIELD_TRANSLATED:
            self.assertEqual(_raw(back, name).get(back.id), _raw(src, name).get(src.id), name)
        for lang in ('vi_VN', 'id_ID'):
            self.assertEqual(back.with_context(lang=lang).label,
                             src.with_context(lang=lang).label, lang)
        self.assertEqual(back.required, src.required)
        self.assertFalse(res['form']['mine']['removed'])
        self.assertFalse(res['form']['mine']['changed'])
        no = S.form_field_on(req.id, src.id)
        self.assertEqual((no['ok'], no['field']), (False, 'question'), 'no duplicate key')
        other = self.f_standard.field_ids[:1]
        no = S.form_field_on(req.id, other.id)
        self.assertEqual(no['ok'], False, "a question of another template")

    def test_14_required_or_not(self):
        req = self._new()
        S = self._studio(self.recruiter)
        city = self._field(req, 'city')
        self.assertTrue(city.required)
        res = S.form_field_required(req.id, city.id, False)
        self.assertTrue(res['ok'], res)
        self.assertFalse(city.required)
        self.assertTrue(res['form']['mine']['changed'])
        S.form_field_required(req.id, city.id, True)
        self.assertTrue(city.required)
        email = self._field(req, 'email')
        no = S.form_field_required(req.id, email.id, False)
        self.assertEqual((no['ok'], no['field']), (False, 'question'))
        self.assertTrue(email.required or email.locked)

    def test_15_reset_back_to_the_template(self):
        req = self._new()
        S = self._studio(self.recruiter)
        S.form_field_required(req.id, self._field(req, 'city').id, False)
        S.form_field_off(req.id, self._field(req, 'linkedin').id)
        self.assertTrue(S.load(req.id)['form']['mine']['changed'])
        res = S.form_reset(req.id)
        self.assertTrue(res['ok'], res)
        self.assertFalse(res['form']['mine']['changed'])
        self.assertEqual(self._shape(req.sudo().pb_form_id), self._shape(self.f_standard))

    def test_16_open_or_answered_roles_refused(self):
        S = self._studio(self.recruiter)
        req = self._new()
        city = self._field(req, 'city')
        q_any = self.f_standard.field_ids.filtered(lambda f: f.key == 'linkedin')

        def calls(role):
            return (lambda: S.form_pick(role.id, self.f_field.id),
                    lambda: S.form_field_off(role.id, self._field(role, 'city').id),
                    lambda: S.form_field_on(role.id, q_any.id),
                    lambda: S.form_field_required(role.id, self._field(role, 'city').id, False),
                    lambda: S.form_reset(role.id))
        # a candidate applied (the role is still being set up)
        self.env['hr.applicant'].sudo().create({
            'partner_name': 'DEMO OR4 Candidate', 'email_from': 'or4.candidate@example.com',
            'company_id': self.co.id, 'pb_requisition_id': req.id})
        form = req.sudo().pb_form_id
        for call in calls(req):
            res = call()
            self.assertEqual((res['ok'], res['step']), (False, 'form'), res)
            self.assertIn('already applied', res['message'])
        self.assertEqual(req.sudo().pb_form_id, form)
        self.assertTrue(city.required)
        self.assertTrue(S.load(req.id)['form']['answered'])
        # an open role nobody applied to: OPENROLE P6 (§3.2, test 12) changes
        # it here now — it is no longer sent away ("moved")
        opened = self._new(title='DEMO Opened Form')
        opened.sudo()._open_for_candidates()
        res = S.form_pick(opened.id, self.f_field.id)
        self.assertTrue(res['ok'], res)
        self.assertFalse(res.get('moved'), res)

    def test_17_templates_never_change(self):
        before = {t.id: self._snapshot(t) for t in (self.f_standard, self.f_field)}
        req = self._new()
        S = self._studio(self.recruiter)
        S.form_field_required(req.id, self._field(req, 'city').id, False)
        S.form_field_off(req.id, self._field(req, 'linkedin').id)
        S.form_pick(req.id, self.f_field.id)
        S.form_field_off(req.id, self._field(req, 'q_licence').id)
        S.form_field_on(req.id, self.f_field.field_ids.filtered(lambda f: f.key == 'q_licence').id)
        S.form_field_required(req.id, self._field(req, 'q_provinces').id, False)
        S.form_reset(req.id)
        after = {t.id: self._snapshot(t) for t in (self.f_standard, self.f_field)}
        self.assertEqual(after, before)
        self.assertTrue(self.f_standard.is_template and self.f_field.is_template)
        self.assertTrue(self.f_standard.is_default)

    def test_18_check_rows_and_opening(self):
        S = self._studio(self.recruiter)
        req = self._new()
        rows = S.checks(req.id)['rows']
        ad = [r for r in rows if r['step'] == 'advert']
        fm = [r for r in rows if r['step'] == 'form']
        self.assertEqual([r['kind'] for r in ad + fm], ['ok', 'ok'])
        self.assertIn('not written yet', ad[0]['title'])
        self.assertIn('questions', fm[0]['title'])
        S.advert_start(req.id, self.tpl_sales.id)
        ad = [r for r in S.checks(req.id)['rows'] if r['step'] == 'advert'][0]
        self.assertIn(self.tpl_sales.name, ad['title'])
        self.assertIn('words', ad['title'])
        # the ask path and the replacement path still open (P1–P3 cover the rest)
        S.save(req.id, {'pb_signoff_path': 'ask'})
        self.assertTrue(S.checks(req.id)['can_open'])
        res = S.open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.request_state, 'asked')
        self.assertEqual(req.sudo().jd_current_id.state, 'final')
        other = self._openable(title='DEMO Replacement')
        self.assertTrue(S.open(other.id)['ok'])
