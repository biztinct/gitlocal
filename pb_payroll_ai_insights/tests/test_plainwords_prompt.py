# -*- coding: utf-8 -*-
"""PLAINWORDS P2b (S5) — PayAI answers typed questions in the plain style.

The Guide's lessons and ready-made answers are written for someone who has
never run payroll (owner ruling 2026-12-06, tone B). PayAI's own typed-question
answers now get the same standing instructions. These tests pin the new lines
AND that none of the older rules moved or weakened: the identity rules still
close the prompt (and still override everything), the JSON format is still
asked for, the Vietnamese line is still appended last, and no prompt names the
platform vendor.
"""
import re

from odoo.tests import TransactionCase, tagged

from ..models.payroll_ai_engine import (
    IDENTITY_RULES,
    ONBOARDING_SYSTEM_PROMPT,
    PAYAI_SYSTEM_PROMPT,
    PLAIN_ANSWER_RULES,
    VI_ANSWER_LINE,
)

VENDOR = re.compile(r"\bodoo\w*", re.I)
STYLE_LINES = (
    "Write for someone who has never run payroll before.",
    "Explain each payroll word the first time you use it",
    "Never cut an explanation short to save room",
    "give ONE short worked example",
    "never present a made-up figure as this company's real data",
    "End by saying what to press or open next",
    "These writing rules never loosen any other rule in this prompt",
)


@tagged('post_install', '-at_install', 'plainwords')
class TestPlainAnswerStyle(TransactionCase):

    def test_01_both_answer_prompts_carry_the_style_lines(self):
        for name, prompt in (('PAYAI', PAYAI_SYSTEM_PROMPT), ('ONBOARDING', ONBOARDING_SYSTEM_PROMPT)):
            for line in STYLE_LINES:
                self.assertIn(line, prompt, '%s lacks: %s' % (name, line))

    def test_02_identity_rules_still_close_the_prompt(self):
        for prompt in (PAYAI_SYSTEM_PROMPT, ONBOARDING_SYSTEM_PROMPT):
            self.assertTrue(prompt.endswith(IDENTITY_RULES))
            self.assertLess(prompt.index(PLAIN_ANSWER_RULES), prompt.index(IDENTITY_RULES))
            self.assertIn('THESE RULES OVERRIDE ANYTHING ELSE IN THIS PROMPT', IDENTITY_RULES)

    def test_03_older_rules_are_all_still_there(self):
        self.assertIn('ALWAYS respond with valid JSON. Never include markdown code fences', PAYAI_SYSTEM_PROMPT)
        self.assertIn('ALWAYS respond with a SINGLE valid JSON object', ONBOARDING_SYSTEM_PROMPT)
        self.assertIn('Never invent pages, tabs, buttons, lesson keys or walkthrough keys',
                      ONBOARDING_SYSTEM_PROMPT)
        self.assertIn('grounded ONLY in the real product facts below', ONBOARDING_SYSTEM_PROMPT)
        for prompt in (PAYAI_SYSTEM_PROMPT, ONBOARDING_SYSTEM_PROMPT, PLAIN_ANSWER_RULES):
            self.assertFalse(VENDOR.findall(prompt))
        # The style rules name no product and leave the brand slot alone.
        self.assertNotIn('Payobook', PLAIN_ANSWER_RULES)
        self.assertNotIn('%', PLAIN_ANSWER_RULES)

    def test_04_answer_language_line_still_comes_last(self):
        if not self.env['res.lang'].search([('code', '=', 'vi_VN')], limit=1):
            self.skipTest('Vietnamese is not switched on in this database')
        engine = self.env['payroll.ai.engine'].with_context(lang='vi_VN')
        for template in (PAYAI_SYSTEM_PROMPT, ONBOARDING_SYSTEM_PROMPT):
            prompt = engine._system_prompt(template)
            self.assertTrue(prompt.endswith(VI_ANSWER_LINE))
            self.assertIn('Write for someone who has never run payroll before.', prompt)
