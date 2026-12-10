from datetime import timedelta
import hashlib
import hmac
import secrets

from odoo import Command, _, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize
from odoo.tools.sql import escape_psql

from .direction import DirectionAPI


class RoomLink(models.Model):
    _name = 'pb.huddle.join.link'
    _description = 'Room invitation link'

    room_id = fields.Many2one('pb.huddle.room', required=True, ondelete='cascade', index=True)
    token = fields.Char(required=True, index=True, copy=False)
    _one_room = models.Constraint('UNIQUE(room_id)', 'Each room has one invitation link.')
    _one_token = models.Constraint('UNIQUE(token)', 'Each invitation must be unique.')

    def _resolve(self, token):
        if not isinstance(token, str) or len(token) != 43:
            return self.sudo().browse()
        return self.sudo().search([('token', '=', token), ('room_id.active', '=', True)], limit=1)

    def _public_url(self):
        return self.get_base_url().rstrip('/') + '/huddle/join#' + self.token

    def _locked(self, token):
        link = self._resolve(token)
        if not link:
            raise UserError(_('This room link is closed. Ask a room admin for a new QR.'))
        self.env['pb.huddle.api']._lock_room(link.room_id)
        return link


class JoinCheck(models.TransientModel):
    _name = 'pb.huddle.join.check'
    _description = 'Recent Huddle registration request'
    _transient_max_hours = 2

    link_id = fields.Many2one('pb.huddle.join.link', required=True, ondelete='cascade', index=True)
    email = fields.Char(required=True, index=True)
    first_name = fields.Char(required=True)
    last_name = fields.Char()
    origin_key = fields.Char(required=True, index=True)

    def _register_member(self, link, email, password, profile, avatar, address):
        email = email_normalize(email or '')
        if not email or len(email) > 254:
            raise UserError(_('Enter a valid email address.'))
        if not password or len(password) > 4096:
            raise UserError(_('Enter a password for your account.'))
        api = self.env['pb.huddle.api']
        first = api._text(profile['first_name'], 100)
        last = api._text(profile['last_name'], 100) if profile['last_name'] else ''
        now = fields.Datetime.now()
        window = [('create_date', '>', now - timedelta(hours=1))]
        key = self.env['ir.config_parameter'].sudo().get_param('database.secret')
        origin = hmac.new(key.encode(), (address or '').encode(), hashlib.sha256).hexdigest()
        if (self.search_count([*window, ('email', '=', email)]) >= 5
                or self.search_count([*window, ('origin_key', '=', origin)]) >= 40
                or self.search_count([*window, ('link_id', '=', link.id)]) >= 160):
            raise UserError(_('Too many requests. Please try again in an hour.'))
        self.create(dict(link_id=link.id, email=email, first_name=first, last_name=last, origin_key=origin))
        users = self.env['res.users'].sudo().with_context(active_test=False)
        existing = users.search(['|', ('login', '=ilike', escape_psql(email)), ('email_normalized', '=ilike', escape_psql(email))], limit=1)
        if existing:
            return False
        room = link.room_id
        user = users.with_context(no_reset_password=True, mail_create_nosubscribe=True).create({
            'name': ' '.join(filter(None, [first, last])), 'login': email, 'email': email, 'password': password,
            'company_id': room.company_id.id, 'company_ids': [Command.set(room.company_id.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_portal').id])],
        })
        api.with_user(user)._join_with_profile(room, profile, avatar)
        return user



class JoinAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*DirectionAPI._PUBLIC, 'room_qr')

    def _join_with_profile(self, room, profile, avatar):
        user = self.env.user
        joined = user.id not in room.active_user_ids.ids
        if joined:
            member = self._new_member(room, user)
        self._op_profile_save(room.id, **profile, avatar=avatar)
        if joined:
            self._system(member, _('%s joined', member.user_id.name), sys_kind='member')

    def _op_room_qr(self, room_id, action='show'):
        actor = self._member(room_id, lock=True, admin=True)
        model = self.env['pb.huddle.join.link'].sudo()
        link = model.search([('room_id', '=', actor.room_id.id)], limit=1)
        if action == 'off':
            link.unlink()
            return {'enabled': False}
        if action == 'enable' and not link:
            link = model.create(dict(room_id=actor.room_id.id, token=secrets.token_urlsafe(32)))
        elif action not in ('show','enable'):
            raise UserError(_('Choose a room link action.'))
        return {'enabled': bool(link), 'url': link._public_url() if link else False}
