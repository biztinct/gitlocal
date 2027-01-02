import base64
import binascii
import hashlib
import io
import unicodedata

import qrcode
from PIL import Image, ImageOps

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
    avatar = fields.Binary(attachment=False)
    avatar_key = fields.Char()
    _one_profile = models.Constraint('UNIQUE(user_id)', 'Each person has one Huddle profile.')


class ProfileAPI(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*AlertsAPI._PUBLIC, 'profile_get', 'profile_save')

    def _profile_for(self, user):
        return self._rows('profile').search([('user_id', '=', user.id)], limit=1)

    def _ser_member(self, row):
        result = super()._ser_member(row)
        key = self._profile_for(row.user_id).avatar_key
        if key:
            result.update(photo=True, avatar_key=key)
        return result

    def _op_profile_get(self, room_id):
        return self._own_profile_values(self._member(room_id).user_id)

    def _own_profile_values(self, user):
        profile = self._profile_for(user)
        name = ' '.join((user.name or '').split())
        email = user.email or email_normalize(user.login or '') or ''
        if profile and name == ' '.join(filter(None, (profile.first_name, profile.last_name))):
            first, last = profile.first_name, profile.last_name
        else:
            first, _, last = (name if name.casefold() != email.casefold() else '').partition(' ')
        return {'first_name': first, 'last_name': last or '', 'email': email,
                'skills': profile.skills or [], 'domains': profile.domains or [],
                'custom_photo': bool(profile.avatar_key),
                'account_photo': bool(user.with_context(bin_size=True).image_128)}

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

    def _avatar_values(self, encoded):
        if encoded is False:
            return {'avatar': False, 'avatar_key': False}
        limit = 8 * 1024 * 1024
        if not isinstance(encoded, str) or len(encoded) > 4 * ((limit + 2) // 3):
            raise UserError(_('Choose a photo smaller than 8 MB.'))
        try:
            raw = base64.b64decode(encoded, validate=True)
            if len(raw) > limit:
                raise UserError(_('Choose a photo smaller than 8 MB.'))
            with Image.open(io.BytesIO(raw), formats=('JPEG', 'PNG', 'WEBP')) as source:
                if source.width * source.height > 25_000_000:
                    raise UserError(_('Choose a photo with fewer than 25 megapixels.'))
                oriented = ImageOps.exif_transpose(source)
                square = ImageOps.fit(oriented.convert('RGBA'), (256, 256), method=Image.Resampling.LANCZOS)
                square.info.clear()
                output = io.BytesIO()
                square.save(output, format='PNG')
        except KeyError as exc:
            # Some Pillow builds lack the optional WebP decoder.
            raise UserError(_('Try a JPG or PNG photo.')) from exc
        except (OSError, ValueError, SyntaxError, binascii.Error, Image.DecompressionBombError) as exc:
            raise UserError(_('Choose a valid JPG, PNG or WebP image.')) from exc
        data = output.getvalue()
        return {'avatar': base64.b64encode(data), 'avatar_key': hashlib.sha256(data).hexdigest()}

    def _op_profile_save(self, room_id, first_name, last_name, skills, domains, avatar=None):
        user = self._member(room_id, lock=True).user_id
        first = ' '.join(self._text(first_name, 100).split())
        last = ' '.join(self._text(last_name, 100).split()) if last_name else ''
        values = {'first_name': first, 'last_name': last,
                  'skills': self._profile_tags(skills), 'domains': self._profile_tags(domains, domains=True)}
        # The same person may edit from different rooms or devices.
        self.env.cr.execute('UPDATE res_users SET write_date=write_date WHERE id=%s', [user.id])
        profiles = self._rows('profile')
        profile = self._profile_for(user)
        old_key = profile.avatar_key
        if avatar is not None:
            values.update(self._avatar_values(avatar))
        if profile:
            profile.write(values)
        else:
            profile = profiles.create(dict(values, user_id=user.id))
        full_name = ' '.join(filter(None, (first, last)))
        name_changed = user.name != full_name
        if name_changed:
            user.partner_id.name = full_name
        if name_changed or old_key != profile.avatar_key:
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
