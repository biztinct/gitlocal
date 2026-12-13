# -*- coding: utf-8 -*-
"""OPENROLE P5 — step 8 "Where it goes", "Open and publish" and the
read-only "After the offer" card of Open a role.

The handover's numbered cases 1–18 and 10b (docs/handovers/openrole/
OPENROLE_P5_HANDOVER.md §6 and its §8 addendum). `P3Case`'s fresh company
gets its places the way the publishing panel seeds them (`_ensure_for`).
"""

from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.pb_hiring.models.role_studio import STEPS

from .test_requests_p3 import P3Case

ANNOUNCE_SUBJECT = 'Know someone for'


@tagged('post_install', '-at_install', 'openrole_p5')
class TestRoleStudioP5(P3Case):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)
        cls.other_co = env['res.company'].create({'name': 'DEMO OR5 Other Co'})
        cls.outsider = Users.create({
            'name': 'Or5 Outside Recruiter', 'login': 'or5.outsider@example.com',
            'email': 'or5.outsider@example.com', 'company_id': cls.other_co.id,
            'company_ids': [(6, 0, [cls.other_co.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('pb_hiring.group_hiring_user').id])]})
        Channel = env['pb.hiring.channel'].sudo()
        Channel._ensure_for(cls.co)
        Channel._ensure_for(cls.other_co)
        cls.ch = {ch.key: ch for ch in Channel._for_company(cls.co)}
        cls.vn = env.ref('base.vn')
        # one board that can be emailed (`can_send`) — ready, and never sent
        cls.ch['jobstreet']._set_contact('or5.jobstreet@example.com')
        Param = env['ir.config_parameter'].sudo()
        Param.set_param('pb_hiring.referral_auto', '1')
        Param.set_param('pb_hiring.referral_announce', '0')

    # ------------------------------------------------------------ helpers
    def _studio(self, user=None):
        return self.env['pb.hiring.role.studio'].with_user(
            user or self.recruiter).with_company(self.co)

    def _new(self, user=None, **extra):
        vals = {'title': 'DEMO Seat Five', 'department_id': self.dept.id,
                'country_id': self.country.id, 'headcount': 1,
                'recruiter_id': self.recruiter.id,
                'requested_by_id': self.manager.id,
                'role_type': 'replacement', 'pb_signoff_path': 'none'}
        vals.update(extra)
        res = self._studio(user).save(False, vals)
        self.assertTrue(res.get('ok'), res)
        return self.env['pb.hiring.requisition'].browse(res['role']['id'])

    def _rows(self, block):
        return {row['key']: row for row in block['rows']}

    def _write_advert(self, req):
        tpl = self.env['pb.hiring.jd.template'].sudo().search(
            [('company_id', '=', self.co.id)], limit=1)
        if tpl:
            res = self._studio().advert_start(req.id, tpl.id)
        else:
            res = self._studio().advert_save(req.id, {'title': 'DEMO Advert'})
            self.env['pb.hiring.jd'].sudo().search(
                [('requisition_id', '=', req.id)]).write(
                    {'body': '<p>DEMO words for the advert of this seat.</p>'})
        self.assertTrue(res['ok'], res)

    def _mails(self):
        return self.env['mail.mail'].sudo().search_count([])

    def _open_delta(self, req):
        """(opened?, mails made by the Open) for one role."""
        before = self._mails()
        res = self._studio().open(req.id)
        return res, self._mails() - before

    def _postings(self, req):
        return self.env['pb.hiring.posting'].sudo().search(
            [('requisition_id', '=', req.id)])

    # ------------------------------------------------------------ the block
    def test_01_rows_apply_to_the_country_and_ready_ones_come_first(self):
        req = self._new()
        rows = self._studio().load(req.id)['places']['rows']
        keys = [row['key'] for row in rows]
        self.assertIn('jobstreet', keys, 'an Indonesia board for an Indonesia role')
        self.assertNotIn('vietnamworks', keys, 'a Vietnam-only board is never listed')
        for row in rows:
            ch = self.env['pb.hiring.channel'].sudo().browse(row['channel_id'])
            self.assertEqual(ch.company_id, self.co)
            self.assertTrue(ch._applies_to(req))
        ready = [row['ready'] for row in rows]
        self.assertEqual(ready, sorted(ready, reverse=True), 'ready rows first')
        self.assertEqual(keys[:2], ['careers', 'referral'])
        self.assertTrue(self._rows({'rows': rows})['jobstreet']['ready'], 'can_send')
        # OPENROLE P8 (D3): a board posted by hand (LinkedIn) is ready without an
        # email; a feed-only board (Careerjet) stays as P5 made it
        self.assertTrue(self._rows({'rows': rows})['linkedin']['ready'])
        careerjet = self._rows({'rows': rows})['careerjet']
        self.assertFalse(careerjet['ready'])
        self.assertTrue(careerjet['why_not'].startswith('Not set up for'))
        for row in rows:
            for word in ('connection', 'API', 'feed', 'token'):
                self.assertNotIn(word.lower(), (row['why_not'] + row['does']).lower())
        # a Vietnam role: VietnamWorks may be listed, JobStreet never
        vn = self._new(title='DEMO Seat VN', country_id=self.vn.id)
        vkeys = [row['key'] for row in self._studio().load(vn.id)['places']['rows']]
        self.assertIn('vietnamworks', vkeys)
        self.assertNotIn('jobstreet', vkeys)

    def test_02_the_usual_plan_on_a_fresh_role(self):
        req = self._new()
        block = self._studio().load(req.id)['places']
        on = sorted(row['key'] for row in block['rows'] if row['on'])
        self.assertEqual(on, ['careers', 'referral'])
        self.assertTrue(block['usual'] and block['has_careers'])
        self.assertFalse(req.pb_plan_set)
        self.assertFalse(req.pb_plan_channel_ids, 'nothing stored')
        blank = self._studio().blank()['places']
        self.assertEqual(sorted(r['key'] for r in blank['rows'] if r['on']),
                         ['careers', 'referral'])

    def test_03_save_keeps_only_applying_ready_unlocked_places(self):
        req = self._new()
        other = self.env['pb.hiring.channel'].sudo().search(
            [('company_id', '=', self.other_co.id), ('key', '=', 'careers')])
        res = self._studio().places_save(req.id, [
            self.ch['careers'].id, self.ch['jobstreet'].id,
            self.ch['careerjet'].id,            # not ready (feed only; OPENROLE P8)
            self.ch['vietnamworks'].id,         # does not apply to Indonesia
            other.id, 999999])                  # another company's, and nothing
        self.assertTrue(res['ok'], res)
        self.assertEqual(set(req.pb_plan_channel_ids.ids),
                         {self.ch['careers'].id, self.ch['jobstreet'].id})
        self.assertTrue(req.pb_plan_set)
        self.assertFalse(res['places']['usual'])
        self.assertEqual(res['places']['planned_n'], 2)

    def test_04_a_quiet_role_is_never_advertised(self):
        for extra in ({'is_confidential': True},
                      {'role_type': 'sensitive_replacement'}):
            req = self._new(title='DEMO Quiet Seat', **extra)
            block = self._studio().load(req.id)['places']
            self.assertTrue(block['confidential'])
            self.assertTrue(all(row['locked'] for row in block['rows']))
            self.assertFalse(any(row['on'] for row in block['rows']))
            self.assertTrue(block['quiet_line'].endswith('never advertised'))
            self._studio().places_save(req.id, [self.ch['careers'].id])
            self.assertFalse(req.pb_plan_channel_ids, 'stores nothing')
            self.assertFalse(req.pb_plan_set)
            self.assertTrue(self._studio().open(req.id)['ok'])
            self.assertEqual(req.state, 'open')
            self.assertFalse(req.published)
            self.assertFalse(req.sudo().job_id.website_published)
            self.assertFalse(req.referral_open)

    def test_05_gates(self):
        req = self._new()
        for verb, args in (('places_save', [req.id, []]),
                           ('places_reset', [req.id]),
                           ('after_offer', [req.id])):
            with self.subTest(verb=verb):
                with self.assertRaises(AccessError):
                    getattr(self._studio(self.stranger), verb)(*args)
                with self.assertRaises(AccessError):
                    getattr(self._studio(self.outsider).with_company(self.other_co),
                            verb)(*args)
        req.sudo()._open_for_candidates()
        for res in (self._studio().places_save(req.id, [self.ch['careers'].id]),
                    self._studio().places_reset(req.id)):
            # OPENROLE P6: read-only on an open role (locked), not sent away
            self.assertEqual((res['ok'], res.get('locked'), res['step']),
                             (False, True, 'places'))
        self.assertFalse(req.pb_plan_set)

    def test_06_reset_goes_back_to_the_usual_places(self):
        req = self._new()
        self._studio().places_save(req.id, [self.ch['jobstreet'].id])
        self.assertTrue(req.pb_plan_set)
        res = self._studio().places_reset(req.id)
        self.assertTrue(res['ok'], res)
        self.assertFalse(req.pb_plan_set)
        self.assertFalse(req.pb_plan_channel_ids)
        self.assertEqual(sorted(r['key'] for r in res['places']['rows'] if r['on']),
                         ['careers', 'referral'])

    # ------------------------------------------------------------ Open
    def test_07_open_and_publish(self):
        req = self._new()
        self._studio().places_save(req.id, [self.ch['careers'].id])
        nxt = self._studio().checks(req.id)['next']
        self.assertIn('It goes on your careers page.', nxt)
        platforms = self.env['hr.job.platform'].sudo().search_count([])
        res = self._studio().open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertTrue(req.published)
        self.assertTrue(req.sudo().job_id.website_published, 'on the careers page')
        self.assertTrue(req.sudo().jd_current_id, 'publish wrote the advert in use')
        posts = self._postings(req)
        self.assertEqual(len(posts), platforms, 'one pack per board, as publish makes')
        self.assertEqual(set(posts.mapped('state')), {'ready'} if posts else set())
        careers = [p for p in res['places'] if p['kind'] == 'careers'][0]
        self.assertTrue(careers['done'])
        mails, notes = self._mails(), len(req.sudo().message_ids)
        again = self._studio().open(req.id)
        self.assertTrue(again['ok'] and again.get('already'))
        self.assertEqual(self._postings(req), posts)
        self.assertEqual((self._mails(), len(req.sudo().message_ids)), (mails, notes))

    def test_08_open_with_the_careers_page_off(self):
        req = self._new()
        self._studio().places_save(req.id, [])
        self.assertEqual(self._studio().load(req.id)['places']['planned_n'], 0)
        rows = self._studio().checks(req.id)['rows']
        row = [r for r in rows if r['step'] == 'places'][0]
        self.assertIn('nowhere yet', row['title'])
        res = self._studio().open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertFalse(req.published)
        self.assertFalse(req.sudo().job_id.website_published)
        self.assertFalse(self._postings(req))
        self.assertEqual(res['places'], [])

    def test_09_never_visited_step_eight_means_the_usual_places(self):
        req = self._new()
        self.assertFalse(req.pb_plan_set)
        self.assertTrue(self._studio().open(req.id)['ok'])
        self.assertEqual(req.state, 'open')
        self.assertTrue(req.published)
        self.assertTrue(req.sudo().job_id.website_published)

    def test_10_referrals_planned(self):
        # with a written advert: referrals open after Open — through the
        # panel's own switch when the company has them open by hand
        self.env['ir.config_parameter'].sudo().set_param('pb_hiring.referral_auto', '0')
        req = self._new()
        self._write_advert(req)
        self._studio().places_save(req.id, [self.ch['referral'].id])
        self.assertIn('The role opens to referrals.', self._studio().checks(req.id)['next'])
        res = self._studio().open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertTrue(req.referral_open)
        self.assertFalse(req.published)
        # no advert written (and the careers page off): Open succeeds, referrals wait
        bare = self._new(title='DEMO Seat Bare')
        self._studio().places_save(bare.id, [self.ch['referral'].id])
        self.assertIn('Referrals open once the advert is written.',
                      self._studio().checks(bare.id)['next'])
        res = self._studio().open(bare.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(bare.state, 'open')
        self.assertFalse(bare.referral_open)
        ref = [p for p in res['places'] if p['kind'] == 'referral'][0]
        self.assertFalse(ref['done'])
        self.assertEqual(ref['line'], 'Referrals open once the advert is written')

    def test_10b_referrals_left_out_stay_closed_and_nobody_is_emailed(self):
        Param = self.env['ir.config_parameter'].sudo()
        Param.set_param('pb_hiring.referral_auto', '1')
        Param.set_param('pb_hiring.referral_announce', '1')
        Mail = self.env['mail.mail'].sudo()
        # control: with referrals in the plan the announcement does go out
        on = self._new(title='DEMO Seat Told')
        self._write_advert(on)
        self._studio().places_save(on.id, [self.ch['referral'].id])
        self.assertTrue(self._studio().open(on.id)['ok'])
        self.assertTrue(on.referral_open)
        self.assertTrue(on.sudo().referral_announced_on)
        # referrals switched off, a written advert, the careers page on
        req = self._new(title='DEMO Seat Quiet Ref')
        self._write_advert(req)
        self._studio().places_save(req.id, [self.ch['careers'].id])
        self.assertIn('Referrals stay closed.', self._studio().checks(req.id)['next'])
        before = Mail.search_count([('subject', 'ilike', ANNOUNCE_SUBJECT)])
        res = self._studio().open(req.id)
        self.assertTrue(res['ok'], res)
        self.assertEqual(req.state, 'open')
        self.assertTrue(req.published)
        self.assertEqual(req.sudo().jd_current_id.state, 'final')
        self.assertFalse(req.referral_open, 'referrals closed after Open')
        self.assertFalse(req.sudo().referral_announced_on)
        self.assertEqual(Mail.search_count([('subject', 'ilike', ANNOUNCE_SUBJECT)]), before,
                         'no referral announcement')
        # the other doors are unchanged: the guard is gone once Open is over
        self.assertFalse(self.env.cr.cache.get('pb_openrole_quiet_referrals'))

    def test_11_a_board_gets_a_panel_row_and_nothing_is_sent(self):
        # control: the same Open with no place at all
        bare = self._new(title='DEMO Seat Control')
        self._studio().places_save(bare.id, [])
        control = self._open_delta(bare)[1]
        req = self._new()
        self._studio().places_save(req.id, [self.ch['jobstreet'].id])
        res, made = self._open_delta(req)
        self.assertTrue(res['ok'], res)
        rc = self.env['pb.hiring.role.channel'].sudo().search(
            [('requisition_id', '=', req.id), ('channel_id', '=', self.ch['jobstreet'].id)])
        self.assertEqual(len(rc), 1)
        self.assertEqual(rc.state, 'not_posted')
        self.assertFalse(rc.sent_on or rc.posting_id)
        self.assertFalse(rc.board_reference, 'no listing through a board connection')
        self.assertFalse(self._postings(req), 'no advert pack (the careers page is off)')
        self.assertFalse(self.env['mail.mail'].sudo().search_count(
            [('email_to', 'ilike', 'or5.jobstreet@example.com')]))
        self.assertEqual(made, control, 'the board adds no email to the opening')
        board = [p for p in res['places'] if p['kind'] == 'board'][0]
        self.assertEqual((board['done'], board['door']), (False, 'panel'))

    def test_12_agencies_are_never_stored_from_the_studio(self):
        # adding an agency to a role emails the hiring manager and the agency
        # (`requisition_a3.write`), so the studio stores none (handover §4.2)
        vendor = self.env['pb.vendor'].sudo().create({
            'name': 'DEMO OR5 Agency', 'vendor_type': 'recruitment',
            'company_id': self.co.id, 'contact_email': 'or5.agency@example.com'})
        req = self._new()
        block = self._studio().load(req.id)['places']
        self.assertTrue(self._rows(block)['agency']['ready'])
        self.assertFalse(block['agencies'], 'no chooser')
        self._studio().places_save(req.id, [self.ch['agency'].id], [vendor.id])
        self.assertFalse(req.sudo().agency_vendor_ids)
        bare = self._new(title='DEMO Seat Control')
        self._studio().places_save(bare.id, [])
        control = self._open_delta(bare)[1]
        res, made = self._open_delta(req)
        self.assertTrue(res['ok'], res)
        self.assertFalse(req.sudo().agency_vendor_ids)
        rc = self.env['pb.hiring.role.channel'].sudo().search(
            [('requisition_id', '=', req.id), ('channel_id', '=', self.ch['agency'].id)])
        self.assertEqual(rc.state, 'not_posted')
        self.assertEqual(made, control, 'no invitation, no notice')
        self.assertFalse(self.env['mail.mail'].sudo().search_count(
            [('email_to', 'ilike', 'or5.agency@example.com')]))
        self.assertNotIn('DEMO OR5 Agency', ' '.join(
            str(m.body or '') for m in req.sudo().message_ids))

    def test_13_a_publishing_failure_opens_nothing(self):
        req = self._new()
        Posting = type(self.env['pb.hiring.posting'])

        def boom(self, requisition_id):
            raise UserError('DEMO the careers page is down')
        with patch.object(Posting, 'publish_for', boom):
            res = self._studio().open(req.id)
        self.assertFalse(res['ok'])
        self.assertEqual(res['step'], 'places')
        self.assertIn('DEMO the careers page is down', res['message'])
        self.assertEqual(req.state, 'setup')
        self.assertEqual(req.request_state, 'none', 'the sign-off was rolled back too')
        self.assertFalse(req.published)
        self.assertFalse(self.env.cr.cache.get('pb_openrole_quiet_referrals'))
        self.assertTrue(self._studio().open(req.id)['ok'], 'and it opens later')

    # ------------------------------------------------------------ after the offer
    def test_14_after_the_offer_reads_the_products_own_choosers(self):
        Letter = self.env['pb.letter.template'].sudo()
        req = self._new()
        Offer = self.env['pb.hiring.offer'].sudo()
        S = self._studio()
        # no company letter of its own: the same answer as the offer's chooser
        out = S.after_offer(req.id)
        pick = Offer._pick_template(req)
        self.assertEqual(out['letter'] and out['letter']['name'], pick.name if pick else False)
        Letter.create({'name': 'DEMO OR5 offer letter', 'letter_type': 'offer',
                       'company_id': self.co.id})
        named = Letter.create({'name': 'DEMO OR5 %s offer' % self.country.name,
                               'letter_type': 'offer', 'company_id': self.co.id})
        rule = self.env['pb.hiring.country.rule'].sudo().create({
            'company_id': self.co.id, 'country_id': self.country.id,
            'recruiter_id': self.recruiter.id, 'signer_id': self.lead.id})
        counts = {m: self.env[m].sudo().search_count([]) for m in (
            'pb.hiring.offer', 'pb.hiring.bgv', 'pb.hiring.docreq', 'pb.hiring.prejoin')}
        stamp = req.write_date
        out = S.after_offer(req.id)
        self.assertEqual(Offer._pick_template(req), named, 'the country-named one wins')
        self.assertEqual(out['letter']['name'], named.name)
        signer = req.sudo()._pb_country_signer()
        self.assertEqual(out['signer'] and out['signer']['name'], signer.name if signer else False)
        self.assertTrue(rule)
        checks = self.env['pb.hiring.bgv.template'].lines_for(self.co)
        docs = self.env['pb.hiring.doc.template'].lines_for(self.co)
        self.assertEqual(out['checks']['n'], len(checks))
        self.assertEqual(out['checks']['required_n'], len(checks.filtered('required')))
        self.assertEqual(out['documents']['n'], len(docs))
        self.assertTrue(out['documents']['when_label'])
        self.assertEqual(out['prejoin']['n'], 4, 'no list yet: the starting four')
        self.assertIn('the new joiner', ' '.join(out['prejoin']['names']))
        self.assertIn('ready', out['sign'])
        self.assertEqual({m: self.env[m].sudo().search_count([]) for m in counts}, counts,
                         'it writes nothing')
        self.assertEqual(req.write_date, stamp)
        # before the first save: the company and the country from the screen
        early = S.after_offer(False, {'country_id': self.country.id})
        self.assertEqual(early['letter']['name'], named.name)

    def test_15_links_only_for_the_talent_lead(self):
        req = self._new()
        self.assertNotIn('links', self._studio().after_offer(req.id))
        links = self._studio(self.lead).after_offer(req.id)['links']
        self.assertEqual(links['signer'], {'setup': 'countries', 'country_id': self.country.id})
        self.assertEqual(links['prejoin'], {'setup': 'prejoin'})
        for key in ('letter', 'checks', 'documents'):
            if key in links:
                self.assertIn('xmlid', links[key])

    # ------------------------------------------------------------ check, doors, rail
    def test_16_the_check_row_and_the_four_ways_still_open(self):
        req = self._new()
        rows = self._studio().checks(req.id)['rows']
        row = [r for r in rows if r['step'] == 'places']
        self.assertEqual(len(row), 1)
        self.assertEqual(row[0]['kind'], 'ok')
        self.assertIn('Careers page', row[0]['title'])
        quiet = self._new(title='DEMO Quiet Check', is_confidential=True)
        qrow = [r for r in self._studio().checks(quiet.id)['rows'] if r['step'] == 'places'][0]
        self.assertEqual(qrow['kind'], 'ok')
        self.assertIn('kept quiet', qrow['title'])
        # the four sign-off ways
        ask = self._new(title='DEMO Ask Seat', role_type='new_role', pb_signoff_path='ask')
        self.assertTrue(self._studio().open(ask.id)['ok'])
        self.assertEqual(ask.request_state, 'asked')
        figures = self._new(title='DEMO Figures Seat', role_type='new_role',
                            pb_signoff_path='figures', location='Jakarta',
                            reporting_manager_id=self.manager.id, budget_cost=100.0,
                            pb_target_close_date='2099-01-31',
                            requirements='Grow the territory.')
        self.assertTrue(self._studio().open(figures.id)['ok'])
        self.assertNotEqual(figures.request_state, 'none')
        agreed = self._new(user=self.lead, title='DEMO Agreed Seat', role_type='new_role',
                           pb_signoff_path='agreed', pb_outside_agreed_by_id=self.manager.id,
                           pb_outside_agreed_on='2026-01-05')
        self.assertTrue(self._studio(self.lead).open(agreed.id)['ok'])
        self.assertEqual(agreed.request_state, 'agreed')
        self.assertTrue(self._studio().open(req.id)['ok'])
        self.assertEqual(req.request_state, 'agreed')

    def test_17_the_other_doors_are_unchanged(self):
        F = self._facade(self.recruiter)
        made = F.act('new_role', {'title': 'DEMO Old Door', 'department_id': self.dept.id,
                                  'country_id': self.country.id})
        old = self.env['pb.hiring.requisition'].browse(made['id'])
        self.assertEqual((old.state, old.pb_plan_set, old.pb_plan_channel_ids.ids),
                         ('setup', False, []))
        # the board's Publish opens a role being set up and advertises it, as before
        F.act('publish', {'requisition_id': old.id})
        self.assertEqual(old.state, 'open')
        self.assertTrue(old.published)
        posts = self._postings(old)
        F.act('republish', {'requisition_id': old.id})
        self.assertEqual(self._postings(old), posts, 'republish refreshes, never doubles')
        # copy() does not carry the plan
        req = self._new()
        self._studio().places_save(req.id, [self.ch['jobstreet'].id])
        twin = req.sudo().copy()
        self.assertFalse(twin.pb_plan_set)
        self.assertFalse(twin.pb_plan_channel_ids)

    def test_18_nine_steps_in_order(self):
        order = ['role', 'signoff', 'team', 'stages', 'interviews', 'advert', 'form',
                 'places', 'check']
        self.assertEqual(list(STEPS), order)
        self.assertEqual(self._studio().blank()['steps'], order)
        req = self._new()
        self.assertEqual(self._studio().load(req.id)['steps'], order)
