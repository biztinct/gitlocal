# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""The signed-in employee's holidays and leave calendar.

EVERY PRIVATE HELPER HERE CARRIES `_lv_`, AND THAT IS NOT A STYLE CHOICE
(R186). All `CustomerPortal` subclasses merge into ONE class, so a helper
called `_notice` in this file and `_notice` in `pb_rnr` are the same attribute
and whichever module loads last silently wins. It has bitten this programme
three times, and every one of them was invisible at runtime.
"""

import logging

from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

_logger = logging.getLogger(__name__)


class PbHolidaysPortal(CustomerPortal):

    # --------------------------------------------------------------- helpers
    def _lv_facade(self):
        return request.env['pb.holidays']

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'pb_holidays_count' in counters:
            try:
                data = self._lv_facade().my_year()
                mine = (data.get('companies') or [{}])[0]
                values['pb_holidays_count'] = mine.get('count') or 0
            except Exception:                               # noqa: BLE001
                _logger.warning('pb_timeoff: the holidays counter failed',
                                exc_info=True)
                values['pb_holidays_count'] = 0
        return values

    def _prepare_portal_layout_values(self):
        """The EAGER key the home card's subtitle is drawn from (R62).

        `portal.portal_my_home` fetches its counters lazily, AFTER the page has
        rendered, so anything a card's own markup reads at render time has to
        be computed here. QWeb raises on a name it has never heard of, so a
        missing key would turn one card into a 500 for the whole of `/my` —
        which is why this one is set on every path through the method,
        including the failure.
        """
        values = super()._prepare_portal_layout_values()
        values['pb_holidays_next'] = request.env._('See the public holidays on your work calendar.')
        try:
            nxt = self._lv_facade().next_one()
            if nxt:
                _ = request.env._
                away = nxt['days_away']
                if away <= 0:
                    when = _("today")
                elif away == 1:
                    when = _("tomorrow")
                else:
                    when = _("in %s days", away)
                values['pb_holidays_next'] = _(
                    "Next: %(what)s, %(when)s", what=nxt['name'], when=when)
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: the holidays card failed',
                            exc_info=True)
        return values

    # ============================================================ the page
    @http.route(['/my/holidays'], type='http', auth='user', website=True)
    def portal_my_holidays(self, year=None, **kw):
        # Use the page language for both the template and the dates.
        page_lang = getattr(request, 'lang', None)
        if page_lang and page_lang.code != request.env.lang:
            request.update_context(lang=page_lang.code)
        data = self._lv_facade().my_year(year or False)
        nxt = data['next'] or data['next_ahead']
        headline = ''
        if nxt:
            headline = request.env._("Next holiday: %(name)s on %(date)s",
                                     name=nxt['name'], date=nxt['label'])
        return request.render('pb_timeoff.portal_my_holidays', {
            'page_name': 'holidays',
            'hol': data,
            'headline': headline,
            'time_off_title': request.env._('Time off'),
            'empty_calendar': request.env._('No holidays on this calendar for %s yet.', data['year']),
        }, headers={'Cache-Control': 'private, no-store'})


class PbLeaveCalendarPortal(CustomerPortal):
    """`/my/leave-calendar` — who is away in my country (PORTAL3 P2).

    THE ROUTE IS THE GATE. The employee is always the SESSION's own
    (`_ess_employee`, from pb_me_portal); no employee id is ever read from the
    request. Read only: no form, no POST. The helper carries `_lv_` (all
    portal controllers merge into one class, R186)."""

    def _lv_lcm_facade(self):
        return request.env['pb.leave.calendar.mine']

    @http.route(['/my/leave-calendar'], type='http', auth='user', website=True,
                methods=['GET'])
    def portal_my_leave_calendar(self, month=None, day=None, q=None, **kw):
        emp = self._ess_employee()
        if not emp:
            return request.redirect('/my')
        data = None
        try:
            data = self._lv_lcm_facade().page(emp, month, day, q)
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: the leave calendar failed', exc_info=True)
            data = {'failed': True, 'month_label': '', 'country_name': '',
                    'no_country': False, 'q': ''}
        if data is None:
            return request.redirect('/my')
        return request.render('pb_timeoff.portal_my_leave_calendar', {
            'page_name': 'leave_calendar',
            'lc': data,
        })
