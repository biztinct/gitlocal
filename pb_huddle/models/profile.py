import io
import unicodedata

import qrcode

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

from .push import AlertsAPI


DOMAINS = ('technical', 'hr', 'sales', 'marketing', 'accounting', 'event_management', 'other')


class HuddleProfile(models.Model):
    _name = 'pb.huddle.profile'
    _description = 'Personal Huddle profile'

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    first_name = fields.Char(required=True)
    last_name = fields.Char()
    skills = fields.Json(default=list)
    domains = fields.Json(default=list)
    _one_profile = models.Constraint('UNIQUE(user_id)', 'Each person has one Huddle profile.')


class ProfileAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*AlertsAPI._PUBLIC, 'profile_get', 'profile_save')

    def _op_profile_get(self, room_id):
        user = self._member(room_id).user_id
        profile = self._rows('profile').search([('user_id', '=', user.id)], limit=1)
        name = ' '.join((user.name or '').split())
        email = user.email or email_normalize(user.login or '') or ''
        if profile and name == ' '.join(filter(None, (profile.first_name, profile.last_name))):
            first, last = profile.first_name, profile.last_name
        else:
            first, _, last = (name if name.casefold() != email.casefold() else '').partition(' ')
        return {'first_name': first, 'last_name': last or '', 'email': email,
                'skills': profile.skills or [], 'domains': profile.domains or []}

    def _profile_tags(self, values, *, domains=False):
        if not isinstance(values, list) or len(values) > (len(DOMAINS) if domains else 30):
            raise UserError(_('Choose valid profile tags.'))
        result = []
        seen = set()
        for value in values:
            if not isinstance(value, str):
                raise UserError(_('Choose valid profile tags.'))
            text = ' '.join(unicodedata.normalize('NFC', value).split())
            if not text or len(text) > 60 or (domains and text not in DOMAINS):
                raise UserError(_('Choose valid profile tags.'))
            if text.casefold() not in seen:
                seen.add(text.casefold())
                result.append(text)
        return result

    def _op_profile_save(self, room_id, first_name, last_name, skills, domains):
        user = self._member(room_id, lock=True).user_id
        first = ' '.join(self._text(first_name, 100).split())
        last = ' '.join(self._text(last_name, 100).split()) if last_name else ''
        values = {'first_name': first, 'last_name': last,
                  'skills': self._profile_tags(skills), 'domains': self._profile_tags(domains, domains=True)}
        # The same person may edit from different rooms or devices.
        self.env.cr.execute('UPDATE res_users SET write_date=write_date WHERE id=%s', [user.id])
        profiles = self._rows('profile')
        profile = profiles.search([('user_id', '=', user.id)], limit=1)
        if profile:
            profile.write(values)
        else:
            profiles.create(dict(values, user_id=user.id))
        full_name = ' '.join(filter(None, (first, last)))
        if user.name != full_name:
            user.partner_id.name = full_name
            for membership in self._rows('member').search([('user_id', '=', user.id)]):
                self._change(membership)
        return self._op_profile_get(room_id)


class InviteMailServer(models.Model):
    _inherit = 'ir.mail_server'

    def _build_email__(self, *args, **kwargs):
        headers = dict(kwargs.get('headers') or {})
        link = headers.pop('X-Payobook-Huddle-Invite', None)
        if not link:
            return super()._build_email__(*args, **kwargs)
        kwargs['headers'] = headers
        message = super()._build_email__(*args, **kwargs)
        body = message.get_body(preferencelist=('html',))
        image = qrcode.QRCode(box_size=5, border=4)
        image.add_data(link)
        buffer = io.BytesIO()
        image.make_image().save(buffer, format='PNG')
        body.add_related(buffer.getvalue(), maintype='image', subtype='png',
                         cid='<huddle-profile@payobook>', disposition='inline', filename='huddle-profile.png')
        return message
