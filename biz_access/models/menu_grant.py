"""A menu is a shortcut to a real role, never a second source of access."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .role_assignments import INTERNAL


class MenuGrant(models.AbstractModel):
    _inherit = 'pb.access'

    def _menu_choices(self, audience):
        eligible = {r['id'] for r in audience['direct'] + audience['included']}
        roles = self.env['pb.role.profile'].visible().filtered(
            lambda role: role.id in eligible and role.active and role.group_ids)
        return [{'id': role.id, 'name': role.name, 'description': role.description or '',
                 'revision': role.revision} for role in roles]

    @api.model
    def screen_detail(self, item_id, user_id=None):
        detail = super().screen_detail(item_id, user_id)
        if detail['can_manage']:
            detail['levels'] = self._menu_choices(detail['audience'])
        return detail

    @api.model
    def give_menu_access(self, item_id, profile_id, revision, user_id, reason, until=False):
        return self._menu_assignment(item_id, profile_id, revision, user_id, reason, until)

    def _menu_assignment(self, item_id, profile_id, revision, user_id, reason, until, *, approved=False):
        self._require_manage()
        item = self._screen(item_id)
        role = self._safe_profile(profile_id)
        user = self._internal_user(user_id)
        if not user.sudo().active or self.env.company not in user.sudo().company_ids:
            raise UserError(_('Choose an active staff login in this company.'))
        if not isinstance(reason, str) or not reason.strip():
            raise UserError(_('Enter a reason for this role.'))
        if until:
            try:
                end = fields.Date.to_date(until)
            except (TypeError, ValueError):
                raise UserError(_('Choose a valid last day.'))
            if not end or end < fields.Date.today():
                raise UserError(_('The last day cannot be in the past.'))
        self.env.cr.execute('SELECT id FROM pb_role_profile WHERE id=%s FOR UPDATE', [role.id])
        role.invalidate_recordset()
        audience = self._screen_audience(item, self.env['pb.role.profile'].visible())
        if not any(r['id'] == role.id and r['revision'] == revision
                   for r in self._menu_choices(audience)):
            raise UserError(_('Access has changed. Open the menu again and choose a role.'))
        if self._assignments(role, user):
            raise UserError(_('This person already has that role.'))
        note = '%s: %s' % (item.name, reason.strip())
        if until:
            note += _(' (last day: %s)', until)
        if not approved and self._roles_route_live():
            return self._ask_instead('grant',
                {'profile_ids': [(6, 0, role.ids)], 'target_user_id': user.id,
                 'date_end': until or False, 'reason': note},
                {'item_id': item.id, 'profile_id': role.id, 'revision': revision, 'user_id': user.id,
                 'reason': reason, 'until': until})
        result = self.grant(role.id, user.id, note)
        if until:
            self._assignments(role, user).with_context(_pb_access_internal=INTERNAL).write({'last_day': end})
        return result


class MenuAssignment(models.Model):
    _inherit = 'pb.role.assignment'

    last_day = fields.Date(index=True, copy=False)

    def _expire_menu_roles(self):
        due = self.sudo().search([('active', '=', True), ('source', '=', 'role'),
                                  ('last_day', '<', fields.Date.today())])
        for row in due:
            self.env.cr.execute('SELECT id FROM pb_role_assignment WHERE id=%s FOR UPDATE', [row.id])
            row.invalidate_recordset()
            if not row.active or not row.last_day or row.last_day >= fields.Date.today():
                continue
            reason = _('Scheduled end of access on %s', row.last_day)
            row.with_context(_pb_access_internal=INTERNAL).write({'active': False, 'reason': reason})
            row.user_id._pb_reconcile_access()
            self.env['pb.access.delegation'].sudo().create({
                'delegator_user_id': self.env.uid, 'delegate_user_id': row.user_id.id,
                'profile_ids': [(6, 0, row.profile_id.ids)], 'kind': 'permanent', 'state': 'revoked',
                'origin': 'board_removal', 'reason': reason, 'date_start': fields.Date.today(),
                'ended_on': fields.Datetime.now()})
