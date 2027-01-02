"""Run directly with Python, without a server or database."""
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest import TestCase, main

spec = spec_from_file_location('apply_policy', Path(__file__).resolve().parents[1] / 'apply_policy.py')
policy = module_from_spec(spec)
spec.loader.exec_module(policy)


class Example:
    name = 'example'
    private_current = False
    sensitivity = 'everyday'


class PermissionCases(TestCase):
    def test_sensitivity_is_explicit_and_limited_by_mode(self):
        for level in ('everyday', 'pay', 'access', 'approvals', 'team', '', None):
            pack = type('Setting', (Example,), {'sensitivity': level})()
            for mode in ('team', 'everyday', 'all', 'other'):
                want = mode == 'everyday' and level == 'everyday' or (
                    mode == 'all' and level in ('everyday', 'pay', 'access', 'approvals'))
                self.assertEqual(policy.permitted(mode, 'EX', pack), want)
        self.assertFalse(policy.permitted('all', 'EX', type('Unknown', (Example,), {})()))

    def test_sensitive_targets_stay_with_the_team(self):
        for key in ('WS-19', 'CO-05'):
            self.assertFalse(policy.permitted('all', key, Example()))
        pack = Example()
        pack.private_current = True
        self.assertFalse(policy.permitted('all', 'EX', pack))
        pack.private_current = False
        for pack.name in ('payai_actions', 'policy_questions', 'site_brand', 'people_scope', 'hiring_people',
                          'self_service_time', 'other_name_account', 'pay_change_alert', 'sheet_details'):
            self.assertFalse(policy.permitted('all', 'EX', pack))

    def test_approval_choices_reserved_for_the_team(self):
        for mode in ('team', 'everyday', 'all'):
            for key in ('AP-50', 'AP-56', 'AP-57', 'AR-03', 'AR-04'):
                self.assertFalse(policy.permitted(mode, key, Example()))
            for name in ('approval_holders', 'approval_cover'):
                pack = Example()
                pack.name = name
                self.assertFalse(policy.permitted(mode, 'EX', pack))
        self.assertTrue(policy.permitted('all', 'AP-11', Example()))

    def test_only_the_reviewed_token_and_exact_ticks(self):
        for token in (None, [], 1, True, 'new', 'ä'):
            self.assertFalse(policy.matches(token, 'old'))
        self.assertTrue(policy.matches('old', 'old'))
        for ticks in (None, [True], '0', ['0'], ['1', '1'], [0, 1], ['0', '1', '2']):
            self.assertFalse(policy.confirmed(ticks, ['0', '1']))
        self.assertTrue(policy.confirmed(['1', '0'], ['0', '1']))
        self.assertTrue(policy.confirmed([], []))

    def test_first_press_grant_change_and_idle_timeout(self):
        now = datetime(2027, 1, 2, 9, 0)
        self.assertTrue(policy.needs_password({}, 'a', now))
        last = dict(at=str(now), grant='a')
        self.assertTrue(policy.needs_password(last, 'b', now))
        self.assertFalse(policy.needs_password(last, 'a', now + timedelta(seconds=899)))
        self.assertTrue(policy.needs_password(last, 'a', now + timedelta(minutes=15)))

    def test_five_attempts_in_a_rolling_window(self):
        now = datetime(2027, 1, 2, 9, 0)
        failures = [str(now - timedelta(minutes=15))]
        for n in range(5):
            failures = policy.recent_failures(failures, now + timedelta(minutes=n))
            self.assertEqual(len(failures), n + 1)
        self.assertEqual(len(policy.recent_failures(failures, now + timedelta(minutes=18))), 2)


if __name__ == '__main__':
    main()
