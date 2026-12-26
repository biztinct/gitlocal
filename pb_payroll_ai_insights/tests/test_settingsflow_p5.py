# -*- coding: utf-8 -*-
"""SETTINGSFLOW P5 (T5) — PayAI's product facts know the Settings page a new
company lands on (P4): First time, This is right, Check and go live and the
switch — and no longer name Salary structures, a card the owner retired."""
import re

from odoo.tests import TransactionCase, tagged

from ..models.payroll_ai_engine import ONBOARDING_SYSTEM_PROMPT


@tagged('post_install', '-at_install')
class TestSettingsflowP5Prompt(TransactionCase):

    def test_t5_the_prompt_knows_first_time(self):
        for words in ('First time', 'Needed first', 'Ready with defaults', 'This is right',
                      'Check and go live', 'Go live', 'Later on'):
            self.assertIn(words, ONBOARDING_SYSTEM_PROMPT, words)

    def test_t5b_no_retired_settings_card_is_named(self):
        self.assertNotIn('Salary structures', ONBOARDING_SYSTEM_PROMPT)
        self.assertIsNone(re.search(r'Settings › (Salary|Statutory|Insurance)', ONBOARDING_SYSTEM_PROMPT))
        self.assertNotIn('Odoo', ONBOARDING_SYSTEM_PROMPT)

    def test_t5c_the_prompt_still_formats(self):
        # The new sentence must not break the %-template (a stray % would).
        self.assertIn('First time', ONBOARDING_SYSTEM_PROMPT % {'brand': 'Payobook'})
