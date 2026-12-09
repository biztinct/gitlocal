import base64
import io
from urllib.parse import urlsplit

import qrcode
from werkzeug.exceptions import NotFound
from odoo import _, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools.image import image_data_uri

SESSION_LINK = 'pb_huddle_join_link'
SESSION_CHECK = 'pb_huddle_join_check'


class HuddleJoin(http.Controller):
    def _token(self):
        return request.session.get(SESSION_LINK)

    def _model(self):
        return request.env['pb.huddle.join.link']

    def _link(self):
        return self._model()._resolve(self._token())

    def _page(self, step=None, error=None, draft=None):
        link = self._link()
        signed_in = bool(request.session.uid)
        if not link:
            step = 'closed'
        elif not step:
            step = 'profile' if signed_in else 'welcome'
        data = dict(page_title=_('Join Huddle'), draft=draft or {}, step=step, room_name=link.room_id.name if link else '', error=error,
                    profile={}, initials='', photo=False,
                    domains=[('technical', _('Technical')), ('hr', _('HR')), ('sales', _('Sales')),
                             ('marketing', _('Marketing')), ('accounting', _('Accounting')),
                             ('event_management', _('Event management')), ('other', _('Other'))])
        if step == 'profile' and signed_in:
            api = request.env['pb.huddle.api']
            user = request.env.user.sudo()
            profile = api._own_profile_values(user)
            if draft:
                profile.update(draft)
            photo = api._profile_for(user).avatar or user.image_128
            data.update(profile=profile, initials=(profile['first_name'] or '?')[:1],
                        photo=image_data_uri(photo) if photo else False)
        response = request.render('pb_huddle.join_page', data)
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    @http.route('/huddle/join', auth='public', type='http', methods=['GET'], sitemap=False)
    def landing(self, **kw):
        return self._page()

    @http.route('/huddle/join/open', auth='public', type='http', methods=['POST'], sitemap=False)
    def open_room(self, token='', **kw):
        request.session.pop(SESSION_CHECK, None)
        request.session[SESSION_LINK] = token if self._model()._resolve(token) else ''
        return request.redirect('/huddle/join', 303)

    @http.route('/huddle/join/register', auth='public', type='http', methods=['GET'], sitemap=False)
    def register(self, **kw):
        return self._page('profile' if request.session.uid else 'register')

    @http.route('/huddle/join/code', auth='public', type='http', methods=['POST'], sitemap=False)
    def send_code(self, email='', first_name='', last_name='', **kw):
        if request.session.uid:
            return self._page()
        try:
            with request.env.cr.savepoint():
                link = self._model()._locked(self._token())
                check = request.env['pb.huddle.join.check'].sudo()._issue(
                    link, email, first_name, last_name, request.httprequest.remote_addr)
                request.session[SESSION_CHECK] = check.id
            return self._page('verify')
        except UserError as exc:
            return self._page('register', str(exc), dict(first_name=first_name, last_name=last_name, email=email))

    @http.route('/huddle/join/verify', auth='public', type='http', methods=['POST'], sitemap=False)
    def verify(self, code='', **kw):
        if request.session.uid:
            return self._page()
        link = self._link()
        if not link:
            return self._page()
        self._model()._locked(self._token())
        check = request.env['pb.huddle.join.check'].sudo().browse(request.session.get(SESSION_CHECK) or 0).exists()
        if not check or not check._consume(link, code):
            return self._page('verify', _('Check the code or request a new one.'))
        request.session.pop(SESSION_CHECK, None)
        dest = urlsplit(check._signup_url())
        return request.redirect(dest.path + '?' + dest.query, 303)

    @http.route('/huddle/join/finish', auth='user', type='http', methods=['POST'], sitemap=False)
    def finish(self, first_name='', last_name='', **kw):
        form = request.httprequest.form
        skills = form.getlist('skills')
        pending_skill = form.get('skill_draft', '').strip()
        if pending_skill:
            skills.append(pending_skill)
        draft = dict(first_name=first_name, last_name=last_name, skills=skills, domains=form.getlist('domains'))
        try:
            with request.env.cr.savepoint():
                link = self._model()._locked(self._token())
                avatar = None
                photo = request.httprequest.files.get('photo')
                if photo and photo.filename:
                    raw = photo.stream.read(8 * 1024 * 1024 + 1)
                    if len(raw) > 8 * 1024 * 1024:
                        raise UserError(_('Choose a photo smaller than 8 MB.'))
                    avatar = base64.b64encode(raw).decode('ascii')
                request.env['pb.huddle.api']._join_with_profile(link.room_id, draft, avatar)
            request.session.pop(SESSION_LINK, None)
            return request.redirect(f'/huddle?room={link.room_id.id}', 303)
        except UserError as exc:
            return self._page('profile', str(exc), draft)

    @http.route('/huddle/room-qr/<int:room_id>', auth='user', type='http', methods=['GET'], sitemap=False)
    def room_qr(self, room_id, download=None, **kw):
        api = request.env['pb.huddle.api']
        api._member(room_id, admin=True)
        link = self._model().sudo().search([('room_id','=',room_id)], limit=1)
        if not link:
            raise NotFound()
        qr = qrcode.QRCode(box_size=10, border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(link._public_url())
        output = io.BytesIO()
        qr.make_image(fill_color='#241f52', back_color='white').save(output, format='PNG')
        headers = [('Content-Type','image/png'),('Cache-Control','private, no-store'),('Referrer-Policy','no-referrer')]
        if download:
            headers.append(('Content-Disposition','attachment; filename="Huddle-room-QR.png"'))
        return request.make_response(output.getvalue(), headers=headers)
