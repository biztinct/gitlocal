# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PAYAI DESK P1 - "Right now" for Workforce > Time: how many entries still need
fixing this week.

The number is the path-to-payroll line's own (`_path_exceptions`, the function
the Exceptions tab and its badge count through too), so the Screen guide can
never say another number. The screen's own gate comes first: a reader who is
not an attendance officer is refused, and the guide then shows no number.

Named in `pb_time_hub/learn_manifest.py` and called by pb_learn's guide; this
module never imports pb_learn.
"""
from datetime import timedelta

from odoo import api, fields, models

WORKFORCE = 'pb_mission.action_pb_workforce'
TIME = 'pb_time_hub.action_pb_time_hub'


class PbTimeHubLearn(models.AbstractModel):
    _inherit = 'pb.time.hub'

    @api.model
    def _learn_exceptions_door(self):
        """Open Exceptions on what was counted: this week, everybody.
        `this_week` tells the screen to leave the week, department and person
        it remembers (time_hub.js `_arrival`)."""
        door = {'kind': 'open', 'focus': 'this_week'}
        if self.env.ref(WORKFORCE, raise_if_not_found=False):
            return dict(door, xmlid=WORKFORCE, lens='time', lens_key='pb_shell_lens',
                        context={'pb_lens': 'exceptions'})
        return dict(door, xmlid=TIME, lens='exceptions', lens_key='pb_lens', context={})

    @api.model
    def learn_right_now(self, args=None):
        self._require_officer()
        first = self._monday(fields.Date.to_string(fields.Date.context_today(self)))
        n, _day = self._path_exceptions(first, first + timedelta(days=6), {})
        if not n:
            return [{'key': 'ok', 'count': 0, 'severity': 'ok', 'action': None,
                     'text': {'en': 'No entries need fixing this week.',
                              'vi': 'Tuần này không có mục nào cần sửa.'}}]
        return [{
            'key': 'to_fix', 'count': n, 'severity': 'warn',
            'text': {'en': ('1 entry needs fixing this week' if n == 1
                            else '%d entries need fixing this week' % n),
                     'vi': 'Tuần này có %d mục cần sửa' % n},
            'action': self._learn_exceptions_door(),
        }]
