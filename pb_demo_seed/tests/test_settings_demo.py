# -*- coding: utf-8 -*-
"""SETTINGSFLOW P6 — the Demo data step on the Settings page (T5).

Add and Remove REUSE the panel's own buttons (`action_load` / `action_remove`);
Remove is refused unless the page says it asked first; platform administrators
only. The panel's own behaviour is tested in test_demo_seed — here the buttons
are patched, so nothing is built or removed.
"""
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestSettingsDemo(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Seed = cls.env['pb.demo.seed']
        cls.Seed.search([('profile', '!=', 'adopted'), ('company_id', '=', cls.admin.company_id.id)]).write(
            {'company_id': cls.env['res.company'].create({'name': 'SF P6 demo elsewhere'}).id})
        cls.PbSettings = cls.env['pb.settings'].with_user(cls.admin)

    def _notify(self, title):
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': title, 'message': 'm', 'type': 'success'}}

    def test_t5_remove_is_refused_without_the_confirm(self):
        world = self.Seed.create({'company_id': self.admin.company_id.id, 'state': 'loaded'})
        Model = type(self.Seed)
        with patch.object(Model, 'action_remove', autospec=True, return_value=self._notify('Demo data removed')) as remove:
            for asked in (False, None, 'yes', 1):
                with self.assertRaises(UserError):
                    self.PbSettings.demo_remove(asked)
            remove.assert_not_called()
            answer = self.PbSettings.demo_remove(True)
            remove.assert_called_once()
            self.assertEqual(remove.call_args[0][0], world)
        self.assertEqual(answer['title'], 'Demo data removed')
        self.assertIn('state', answer)

    def test_t5b_add_reuses_the_panels_load(self):
        Model = type(self.Seed)
        with patch.object(Model, 'action_load', autospec=True, return_value=self._notify('Demo data loaded')) as load:
            answer = self.PbSettings.demo_add()
            load.assert_called_once()
        made = load.call_args[0][0]
        self.assertEqual(made.company_id, self.admin.company_id)
        self.assertNotEqual(made.profile, 'adopted')
        self.assertEqual(answer['title'], 'Demo data loaded')
        state = self.PbSettings.demo_state()
        self.assertEqual(state['world']['id'], made.id)
        self.assertFalse(state['world']['loaded'])
        # a loaded world is not loaded twice
        made.state = 'loaded'
        with self.assertRaises(UserError):
            self.PbSettings.demo_add()
        # the adopted panel (records the product made) is never the step's world
        made.unlink()
        self.Seed.programme_seed()
        self.assertIsNone(self.PbSettings.demo_state()['world'])

    def test_t5c_platform_administrators_only(self):
        basic = new_test_user(self.env, login='sf_p6_demo_basic', groups='base.group_user')
        Basic = self.env['pb.settings'].with_user(basic)
        for call in (Basic.demo_state, Basic.demo_add, lambda: Basic.demo_remove(True)):
            with self.assertRaises(AccessError):
                call()
