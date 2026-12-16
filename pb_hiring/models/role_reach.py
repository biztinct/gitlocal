"""Where a role can be done. Its handling country still owns the workflow."""
import unicodedata

from psycopg2.errors import LockNotAvailable

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .hiring_common import fold

REACH = [('one', 'One country'), ('several', 'Several countries'), ('anywhere', 'Anywhere')]


# Vietnamese has distinct vowels with a breve, circumflex or horn. Tone
# marks only break ties, so the letter order still works without an OS locale.
_VI_LETTERS = {letter: i for i, letter in enumerate('aăâbcdđeêfghijklmnoôơpqrstuưvwxyz')}
_VI_TONES = str.maketrans('', '', '\u0300\u0301\u0303\u0309\u0323')


class RoleReach(models.Model):
    _inherit = 'pb.hiring.requisition'

    pb_reach = fields.Selection(REACH, string='Where can this person work?',
                                default='one', required=True)
    pb_reach_country_ids = fields.Many2many(
        'res.country', 'pb_hiring_reach_country_rel', 'role_id', 'country_id',
        string='Countries where they can work')

    @api.model
    def _pb_country_order(self, name):
        """Sort translated names consistently, including Vietnamese letters and tones."""
        text = (name or '').casefold()
        if (self.env.lang or '').startswith('vi'):
            base = unicodedata.normalize('NFD', text).translate(_VI_TONES)
            letters = unicodedata.normalize('NFC', base)
            return tuple(_VI_LETTERS.get(c, -1) for c in letters), text
        return fold(text), name

    @api.model
    def _pb_rank_countries(self, countries):
        """Send the same alphabetical order to both pickers, independent of suggestions."""
        countries.sort(key=lambda row: self._pb_country_order(row['name']))
        for rank, row in enumerate(countries):
            row['rank'] = rank

    def _pb_public_places(self):
        """Read all countries together, including roles with several countries."""
        self.mapped('country_id').fetch(['name'])
        self.filtered(lambda r: r.pb_reach == 'several').mapped('pb_reach_country_ids').fetch(['name'])
        return {r.job_id.id: r._pb_where_words(with_location=True) for r in self}

    def _pb_where_words(self, with_location=False):
        """Country words, optionally including the writer's own location."""
        self.ensure_one()
        if self.pb_reach == 'anywhere':
            words = _("Anywhere in the world")
        elif self.pb_reach == 'several':
            names = sorted(self.pb_reach_country_ids.mapped('name'), key=self._pb_country_order)
            if len(names) > 4:
                words = _("%(places)s and %(count)s more",
                          places=', '.join(names[:3]), count=len(names) - 3)
            elif len(names) >= 2:
                words = _("%(places)s or %(last)s",
                          places=', '.join(names[:-1]), last=names[-1])
            else:
                words = ', '.join(names)
        else:
            return (with_location and self.location) or self.country_id.name or ''
        return ' · '.join(filter(None, (self.location, words))) if with_location else words

    def _pb_application_currency(self):
        self.ensure_one()
        if self.pb_reach in ('several', 'anywhere'):
            return self.env['pb.hiring.money'].hiring_currency(self.company_id)
        return self.country_id.currency_id or self.company_id.currency_id

    @api.model
    def _pb_reach_values(self, reach, ids):
        """Only flat country IDs cross the form boundary, never ORM commands."""
        if reach not in ('one', 'several', 'anywhere'):
            raise ValidationError(_("Choose where this person can work."))
        if reach != 'several':
            ids = []
        if (not isinstance(ids, (list, tuple)) or len(ids) > 500
                or any(type(i) not in (str, int) or not str(i).isascii()
                       or not str(i).isdigit() or len(str(i)) > 9 for i in ids)):
            raise ValidationError(_("Choose countries from the list."))
        ids = list(dict.fromkeys(map(int, ids)))
        if len(self.env['res.country'].browse(ids).exists()) != len(ids):
            raise ValidationError(_("Choose countries from the list."))
        if reach == 'several' and len(ids) < 2:
            raise ValidationError(_("Choose at least two countries."))
        return {'pb_reach': reach, 'pb_reach_country_ids': [(6, 0, ids)]}

    @api.constrains('pb_reach', 'pb_reach_country_ids')
    def _check_reach(self):
        for role in self:
            if role.pb_reach == 'several' and len(role.pb_reach_country_ids) < 2:
                raise ValidationError(_("Choose at least two countries."))
            if role.pb_reach != 'several' and role.pb_reach_country_ids:
                raise ValidationError(_("Choose Several countries to keep this list."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('pb_reach', 'one') != 'several' and 'pb_reach_country_ids' in vals:
                vals['pb_reach_country_ids'] = [(5, 0, 0)]
        return super().create(vals_list)

    def _pb_busy_words(self):
        return _("Someone else is updating this role. Please try again in a moment.")

    def _pb_lock_reach(self):
        """Coordinate edits and sends without blocking a candidate's foreign key check."""
        if not self:
            return
        cr = self.env.cr
        try:
            with cr.savepoint(flush=False):
                cr.execute("SHOW lock_timeout")
                timeout, = cr.fetchone()
                cr.execute("SET LOCAL lock_timeout = '2s'")
                cr.execute("SELECT id FROM pb_hiring_requisition WHERE id IN %s "
                           "ORDER BY id FOR NO KEY UPDATE", [tuple(self.ids)])
                cr.execute("SELECT set_config('lock_timeout', %s, true)", [timeout])
        except LockNotAvailable:
            raise UserError(self._pb_busy_words()) from None

    def write(self, vals):
        if not {'pb_reach', 'pb_reach_country_ids', 'country_id'}.intersection(vals):
            return super().write(vals)
        self.check_access('write')
        if vals.get('pb_reach') in ('one', 'anywhere'):
            vals = dict(vals, pb_reach_country_ids=[(5, 0, 0)])
        # Serialize with sending. Read the original employer even for offers
        # hidden from this editor. Only draft defaults may be refreshed here.
        wider = self.filtered(lambda r: r.pb_reach != 'one' or vals.get('pb_reach', 'one') != 'one')
        if not wider:
            return super().write(vals)
        wider._pb_lock_reach()
        offers = self.env['pb.hiring.offer'].sudo().search([
            ('requisition_id', 'in', wider.ids),
            ('state', 'in', ('draft', 'submitted', 'manager_ok', 'hr_ok', 'sent', 'accepted',
                              'signed', 'joined'))])
        if not offers:
            return super().write(vals)
        before = {r.id: (r.pb_reach, set(r.pb_reach_country_ids.ids)) for r in wider}
        employers = [(o, o._pb_hire_country()) for o in offers]
        result = super().write(vals)
        for offer, country in employers:
            role = offer.requisition_id
            previous, listed = before[role.id]
            if offer.state == 'draft':
                if country != offer._pb_hire_country():
                    offer.write(offer._pb_country_defaults(offer._pb_hire_country()))
                continue
            # An employer outside an existing list may stay when it expands.
            # A role change must never silently switch a signed-off employer.
            narrowed = (role.pb_reach == 'several'
                        and (previous != 'several' or listed - set(role.pb_reach_country_ids.ids)))
            excludes = ((previous != 'one' and role.pb_reach == 'one' and country != role.country_id)
                        or (narrowed and country not in role.pb_reach_country_ids))
            if country and (country != offer._pb_hire_country()
                            or (excludes and offer.state in ('sent', 'accepted', 'signed', 'joined'))):
                if offer.state in ('submitted', 'manager_ok', 'hr_ok'):
                    raise ValidationError(_("Keep the country of the offer sent for sign-off."))
                raise ValidationError(_("Keep the country of the offer that has already gone out."))
        return result
