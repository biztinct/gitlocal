# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Remote work on the employee home: the tile's place, a "Needs you" row for a
request that was refused or sent back, and a source for "My requests"
(pb_me_portal's hooks; this module never edits pb_me_portal). Every read is
sudo keyed on the employee, and a failure here never breaks `/my`."""

import logging

from odoo import api, models
from odoo.tools.translate import LazyTranslate

from .me_remote import STATUS_LABELS, STATUS_TONES

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

REMOTE_TILE = '/my/work/remote'

try:
    from odoo.addons.pb_me_portal.models import pb_me_home
    # Time, right after Business trips (+7); +8 is the hidden Leave door.
    pb_me_home.TILES.setdefault(REMOTE_TILE, {
        'group': 'time',
        'icon': 'map-pin',
        'tone': 'teal',
        'seq': pb_me_home.GROUPS.index('time') * 100 + 9,
        'title': _lt('Remote work'),
        'text': _lt('Ask to work from another place'),
    })
except Exception:                           # noqa: BLE001 — a tile is not fatal
    _logger.warning('pb_remote_work: the remote work tile could not be placed', exc_info=True)


class PbMeHome(models.AbstractModel):
    _inherit = 'pb.me.home'

    @api.model
    def _pbme_needs_extra(self, emp, put):
        super()._pbme_needs_extra(emp, put)
        try:
            with self.env.cr.savepoint(flush=False):
                self._rw_needs(emp, put)
        except Exception:   # noqa: BLE001 — never break the home
            _logger.warning('pb_remote_work: "Needs you" could not be read', exc_info=True)

    @api.model
    def _rw_needs(self, emp, put):
        _ = self.env._
        Me = self.env['pb.me.remote']
        waiting = Me.waiting_on_me(emp)
        returned, refused = waiting['returned'], waiting['refused']
        if returned:
            first = returned[:1]
            n = len(returned)
            put('remote_returned', n, REMOTE_TILE,
                label=_('1 remote work request sent back — change and send again') if n == 1
                else _('%s remote work requests sent back — change and send again', n),
                sub='%s · %s' % (Me.where_label(first), Me.dates_label(first.date_from, first.date_to)),
                icon='map-pin', tone='amber',
                sentence=_('Your remote work request was sent back to you. Change it and send it again.'))
        if refused:
            first = refused[:1]
            n = len(refused)
            put('remote_refused', n, REMOTE_TILE,
                label=_('1 remote work request refused') if n == 1
                else _('%s remote work requests refused', n),
                sub='%s · %s' % (Me.where_label(first), Me.dates_label(first.date_from, first.date_to)),
                icon='map-pin', tone='rose',
                sentence=_('Your remote work request was refused.'))

    @api.model
    def _my_requests_sources(self):
        sources = super()._my_requests_sources()
        _ = self.env._
        Me = self.env['pb.me.remote']
        # labels are lazy terms of their own; no literal inside the call
        states = {key: (self.env._(STATUS_LABELS[key]), STATUS_TONES[key])
                  for key in ('draft', 'submitted', 'approved', 'refused', 'cancelled')}

        def title(rec):
            return _('Remote work · %(where)s · %(when)s', where=Me.where_label(rec),
                     when=Me.dates_label(rec.date_from, rec.date_to))

        sources.append({
            'key': 'remote_work', 'model': 'pb.remote.work', 'label': _('Remote work'),
            'icon': 'map-pin', 'employee_field': 'employee_id',
            'date_field': 'date_from', 'state_field': 'state',
            'states': states,
            'url': lambda rec: REMOTE_TILE,
            'title': title,
        })
        return sources
