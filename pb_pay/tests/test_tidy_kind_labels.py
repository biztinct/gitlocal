# -*- coding: utf-8 -*-
"""SETTINGSFLOW tidy (2026-12-09), item 2 — T2.

Every approval request kind a module registers (`_proposal_kind_labels`) is
read in the reader's language: on a request (`_proposal_kind_label`) and in
the Approval Matrix's kind list (`_approval_capabilities`). Table-driven over
EVERY installed proposal model, so a module that adds kinds later without a
translation path fails here, not on a Vietnamese reader's screen.
"""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTidyKindLabels(TransactionCase):

    def _proposal_models(self):
        names = []
        for name in sorted(self.env.registry):
            model = self.env[name]
            if model._abstract or model._transient:
                continue
            if getattr(type(model), '_proposal_kind_labels', None) and hasattr(model, '_approval_capabilities'):
                names.append(name)
        return names

    def test_t2_every_kind_label_reads_in_vietnamese(self):
        self.env['res.lang']._activate_lang('vi_VN')
        names = self._proposal_models()
        self.assertIn('pb.bands.proposal', names)
        english = []
        for name in names:
            Model = self.env[name]
            vi = Model.with_context(lang='vi_VN')
            en = Model.with_context(lang='en_US')
            labels = type(Model)._proposal_kind_labels
            kinds = {row['key']: row['label'] for row in vi._approval_capabilities()['kinds']}
            for key, label in labels.items():
                self.assertEqual(en._proposal_kind_label(key), label, '%s/%s in English' % (name, key))
                said = vi._proposal_kind_label(key)
                self.assertIsInstance(said, str)
                if said == label:
                    english.append('%s/%s: %s' % (name, key, label))
                self.assertEqual(kinds.get(key), said, '%s/%s: the kind list and the request differ' % (name, key))
                self.assertNotIn('odoo', said.lower())
        self.assertFalse(english, 'kind labels a Vietnamese reader sees in English:\n%s' % '\n'.join(english))
