# -*- coding: utf-8 -*-
"""SETTINGSFLOW P4, T6 — a new tenant's administrator starts on Settings in
"First time", and the clone carries no Settings flag.

Provisioning writes into ANOTHER database, so the two helpers `_step_configure`
and `_step_admin` call are exercised here on this test database standing in
for the new tenant (the UPDATES P3c precedent): both take the tenant's
environment as an argument.
"""
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSettingsFirstTime(TransactionCase):

    def setUp(self):
        super().setUp()
        self.svc = self.env['pb.tenants']
        self.said = []

    def say(self, line, level='info'):
        self.said.append((level, line))

    def test_t6_the_admin_starts_on_settings_when_it_exists(self):
        settings = self.env.ref('pb_settings.action_pb_settings_hub', raise_if_not_found=False)
        if not settings:
            self.skipTest('Settings is not on this database')
        self.assertEqual(self.svc._admin_first_screen(self.env), settings)

    def test_t6b_else_the_dashboard(self):
        dashboard = self.env.ref('pb_dashboard.action_pb_dashboard', raise_if_not_found=False)
        real = type(self.env).ref

        def ref(env, xmlid, raise_if_not_found=True):
            if xmlid == 'pb_settings.action_pb_settings_hub':
                return None
            return real(env, xmlid, raise_if_not_found=raise_if_not_found)

        with patch.object(type(self.env), 'ref', ref):
            self.assertEqual(self.svc._admin_first_screen(self.env), dashboard or None)

    def test_t6c_the_clone_loses_every_settings_flag(self):
        Param = self.env['ir.config_parameter'].sudo()
        # whatever this database already carries (the post-migrate marks a copy live)
        Param.search(['|', ('key', '=like', 'pb_settings.live%'), ('key', '=like', 'pb_settings.confirmed.%')]).unlink()
        for key in ('pb_settings.live', 'pb_settings.live.people', 'pb_settings.confirmed.access'):
            Param.set_param(key, '2|2026-12-07')
        Param.set_param('pb_settings.email_quiet', '1')
        cleared = self.svc._settings_first_time(self.env, self.say)
        self.assertEqual(cleared, 3)
        for key in ('pb_settings.live', 'pb_settings.live.people', 'pb_settings.confirmed.access'):
            self.assertFalse(Param.get_param(key), key)
        # not a live / confirmed flag: kept
        self.assertEqual(Param.get_param('pb_settings.email_quiet'), '1')
        self.assertEqual(self.svc._settings_first_time(self.env, self.say), 0)
