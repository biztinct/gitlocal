# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""LEAVESETUP P1 — tests 1–3: the `adapter` who mode.

The record's own model names the person behind a step
(`_approval_slot_uids(slot)`); the engine keeps the active people who may hold
a seat, and nobody stops the step with `slot_missing` until the hourly re-try
finds somebody. Run on the engine's own reference adapter (the "Other
request"), with the slot answers patched in per test.
"""

from unittest.mock import patch

from odoo.tests import tagged

from odoo.addons.biz_approval_workflow.models import definition as D

from .common import ApprovalCase, build

CAPS = {'slots': {'head': 'Department head', 'person': 'A named person'}}


def adapter_step(key='h', slot='head', kind='approve', label='Department head'):
    return {'key': key, 'kind': kind, 'title': label,
            'who': {'mode': 'adapter', 'slot': slot, 'label': label},
            'min_amount': 0, 'condition': None}


@tagged('post_install', '-at_install', 'leavesetup')
class TestAdapterMode(ApprovalCase):

    def setUp(self):
        super().setUp()
        Model = self.registry['biz.approval.generic.request']
        original = Model._approval_capabilities
        self.answers = {}

        def capabilities(model, *args, **kwargs):
            caps = dict(original(model, *args, **kwargs))
            caps['slots'] = dict(CAPS['slots'])
            return caps

        def slot_uids(rec, slot, *args, **kwargs):
            return list(self.answers.get(slot) or [])

        def missing(rec, slot, *args, **kwargs):
            return 'DEMO nobody heads the DEMO team yet.'

        for name, fn in (('_approval_capabilities', capabilities),
                         ('_approval_slot_uids', slot_uids),
                         ('_approval_slot_missing_reason', missing)):
            patcher = patch.object(Model, name, fn)
            patcher.start()
            self.addCleanup(patcher.stop)
        # only this test's stuck requests (rolled back with the test)
        self.env.cr.execute("UPDATE biz_approval_request SET state = "
                            "'cancelled' WHERE state = 'blocked'")
        self.env.invalidate_all()

    def _codes(self, result):
        return [e['code'] for e in result['errors']]

    # ------------------------------------------------------------------ 1
    def test_01_an_adapter_step_validates_and_says_its_label(self):
        ok = D.validate(build([adapter_step()]), CAPS)
        self.assertFalse(ok['errors'], ok['errors'])
        person = D.validate(build([adapter_step(slot='person:12')]), CAPS)
        self.assertFalse(person['errors'])
        for kind in ('review', 'notify'):
            self.assertFalse(D.validate(build([adapter_step(kind=kind)]),
                                        CAPS)['errors'], kind)
        self.assertIn('bad_slot', self._codes(D.validate(
            build([adapter_step(slot='')]), CAPS)))
        self.assertIn('bad_slot', self._codes(D.validate(
            build([adapter_step(slot=None)]), CAPS)))
        self.assertIn('unknown_slot', self._codes(D.validate(
            build([adapter_step(slot='boss:3')]), CAPS)))
        self.assertIn('unknown_slot', self._codes(D.validate(
            build([adapter_step()]), {'slots': {}})))
        for kind in ('joint', 'any'):
            self.assertIn('bad_who', self._codes(D.validate(
                build([adapter_step(kind=kind)]), CAPS)), kind)
        # normalise keeps the slot and the words; the words are the label
        doc = D.normalise(build([adapter_step()]))
        self.assertEqual(doc['steps'][0]['who']['slot'], 'head')
        self.assertEqual(D.route_labels(doc), ['Department head'])
        self.assertIn('Department head', D.sentence(doc))
        # the same answer through the publish check: capabilities reach it
        # through the model, exactly as facts do
        _flow, version = self.workflow(build([adapter_step()]),
                                       publish=False)
        self.assertFalse(self._codes(self.engine.validate_for_publish(
            version.id)))
        _flow, bad = self.workflow(build([adapter_step(slot='boss')]),
                                   name='Bad', publish=False)
        self.assertIn('unknown_slot', self._codes(
            self.engine.validate_for_publish(bad.id)))
        # coverage skips it like a step about the person (no gap, no backup)
        checks = self.engine.validate_for_publish(version.id)
        codes = [w['code'] for w in checks['warnings']]
        self.assertFalse([c for c in codes if c.startswith('coverage_gap')
                          or c.startswith('no_backup')], codes)

    # ------------------------------------------------------------------ 2
    def test_02_the_person_the_record_names_is_seated(self):
        flow, _version = self.workflow(build([adapter_step()]))
        self.bind(flow)
        self.answers['head'] = [self.alice.id]
        request = self.reload(self.submit(self.ask())['id'])
        self.assertEqual(request.state, 'pending')
        step = request.step_ids.filtered(lambda s: s.key == 'h')
        self.assertEqual(step.seat_ids.user_id, self.alice)
        self.assertEqual(step.seat_ids.resolved_via, 'Department head')
        # an inactive person the record names is dropped
        self.dave.active = False
        self.answers['head'] = [self.dave.id, self.bob.id]
        request = self.reload(self.submit(self.ask(name='Second'))['id'])
        step = request.step_ids.filtered(lambda s: s.key == 'h')
        self.assertEqual(step.seat_ids.user_id, self.bob)
        self.decide(request, self.bob, 'h')
        self.assertEqual(self.reload(request.id).state, 'applied')

    # ------------------------------------------------------------------ 3
    def test_03_nobody_stops_the_step_until_the_retry_finds_somebody(self):
        flow, version = self.workflow(build([adapter_step()]))
        self.bind(flow)
        self.answers['head'] = []
        request = self.reload(self.submit(self.ask())['id'])
        self.assertEqual(request.state, 'blocked')
        self.assertEqual(request.block_reason,
                         'DEMO nobody heads the DEMO team yet.')
        # the preview names the code
        preview = self.engine.preview(version.id, {
            'company_id': self.company.id})
        self.assertEqual(preview['steps'][0]['issue']['code'], 'slot_missing')
        # nothing to find: the job leaves it alone
        self.engine._cron_retry_stuck()
        self.assertEqual(self.reload(request.id).state, 'blocked')
        # the record can answer now: the hourly job moves it on
        self.answers['head'] = [self.alice.id]
        self.assertGreaterEqual(self.engine._cron_retry_stuck(), 1)
        request = self.reload(request.id)
        request.invalidate_recordset()
        self.assertEqual(request.state, 'pending')
        self.assertEqual(request.step_ids.filtered(
            lambda s: s.key == 'h').seat_ids.user_id, self.alice)
