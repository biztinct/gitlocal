import json
from pathlib import Path

from werkzeug.exceptions import NotFound

from odoo import _, http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.modules.module import get_manifest
from odoo.tools.mimetypes import guess_mimetype

from ..consts import FILE_BYTES, VOICE_BYTES, VOICE_SECONDS, VOICE_UPLOAD_GRACE

BUILD = get_manifest('pb_huddle')['version']
ASSET_ROOT = '/pb_huddle/static/img/'
ICONS = [('icon-192.png', 192, 'any'), ('icon-512.png', 512, 'any'),
         ('icon-maskable-512.png', 512, 'maskable'), ('apple-touch-180.png', 180, 'any')]
# Documents and recordings are downloaded unless the sniffed content is suitable for display.
FILE_TYPES = frozenset({
    'image/jpeg', 'image/png', 'image/gif', 'image/webp', 'application/pdf', 'text/plain', 'text/csv',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation',
})
AUDIO_TYPES = frozenset({'audio/webm', 'video/webm', 'audio/mp4', 'video/mp4', 'audio/ogg'})
DENIED_SUFFIXES = frozenset({'.svg', '.html', '.htm', '.js', '.mjs', '.sh', '.exe', '.bat', '.cmd', '.py', '.ps1', '.app', '.com'})


class HuddleController(http.Controller):

    @http.route('/huddle', type='http', auth='user', website=False, sitemap=False)
    def page(self, **kw):
        session = request.env['ir.http'].session_info()
        keys = ('uid', 'db', 'user_context', 'partner_id', 'registry_hash', 'bundle_params',
                'websocket_worker_version', 'server_version_info', 'is_internal_user', 'currencies')
        response = request.render('pb_huddle.page', {
            'build': BUILD,
            'session_info': {key: session[key] for key in keys if key in session},
        })
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['X-Huddle-Version'] = BUILD
        response.headers['X-Huddle-User'] = str(request.env.uid)
        return response

    @http.route('/huddle/version', type='http', auth='user', methods=['GET'], website=False, sitemap=False)
    def version(self):
        return request.make_json_response({'version': BUILD, 'uid': request.env.uid},
            headers=[('Cache-Control', 'private, no-store')])

    @http.route('/huddle/reconnect', type='http', auth='public', methods=['GET'], website=False, sitemap=False)
    def reconnect(self):
        # Static and identity-free, even when a signed-in browser installs the worker.
        return request.render('pb_huddle.reconnect', {}, headers=[('Cache-Control', 'no-store')])

    @http.route('/huddle/manifest.webmanifest', type='http', auth='public', website=False, sitemap=False)
    def manifest(self):
        manifest = {'id': '/huddle', 'name': _('Huddle'), 'short_name': _('Huddle'),
                    'start_url': '/huddle', 'scope': '/huddle', 'display': 'standalone',
                    'orientation': 'any', 'theme_color': '#5A4BB0', 'background_color': '#F4F5FB',
                    'icons': [{'src': ASSET_ROOT + name, 'sizes': '%sx%s' % (size, size),
                               'type': 'image/png', 'purpose': purpose} for name, size, purpose in ICONS]}
        return request.make_response(json.dumps(manifest), headers=[
            ('Content-Type', 'application/manifest+json'), ('Cache-Control', 'public, max-age=3600')])

    @http.route('/huddle/service-worker.js', type='http', auth='public', website=False, sitemap=False)
    def worker(self):
        source = Path(__file__).resolve().parents[1] / 'static/src/worker/huddle_sw.js'
        return request.make_response(source.read_bytes().replace(b'__HUDDLE_BUILD__', BUILD.encode()), headers=[('Content-Type', 'text/javascript'),
            ('Service-Worker-Allowed', '/huddle'), ('Cache-Control', 'no-cache')])

    @http.route('/huddle/api', type='jsonrpc', auth='user')
    def api(self, method, args=None):
        return request.env['pb.huddle.api']._dispatch(method, {} if args is None else args)

    @http.route('/huddle/upload', type='http', auth='user', methods=['POST'], website=False)
    def upload(self, room_id, file=None, **kw):
        api = request.env['pb.huddle.api']
        try:
            member = api._member(room_id, lock=True)
            name, raw, mime = self._read_file(file, FILE_BYTES, FILE_TYPES)
            upload = api._rows('upload').create({'room_id': member.room_id.id, 'member_id': member.id})
            attachment = self._attachment(upload, name, raw, mime)
            upload.attachment_id = attachment
            return request.make_json_response({'id': attachment.id, 'name': name})
        except AccessError:
            return request.make_json_response({'error': _('This room is private')}, status=403)
        except UserError as error:
            return request.make_json_response({'error': str(error)}, status=400)

    def _read_file(self, file, limit, allowed):
        if not file or not file.filename:
            raise UserError(_('Choose a file to send.'))
        name = Path(file.filename.replace(chr(92), '/')).name[:240]
        raw = file.read(limit + 1)
        if len(raw) > limit:
            if limit == FILE_BYTES:
                raise UserError(_('That file is over 15 MB.'))
            raise UserError(_('That voice note is too large.'))
        mime = guess_mimetype(raw)
        if raw.startswith(b'\x1aE\xdf\xa3') and b'webm' in raw[:128]:
            mime = 'audio/webm'
        elif (len(raw) >= 16 and raw[4:8] == b'ftyp' and 16 <= int.from_bytes(raw[:4], 'big') <= len(raw)
              and raw[8:12] in {b'isom', b'iso2', b'iso5', b'iso6', b'mp41', b'mp42', b'M4A ', b'M4B '}):
            mime = 'audio/mp4'
        elif raw.startswith(b'OggS\x00') and any(codec in raw[:512] for codec in (b'OpusHead', b'vorbis')):
            mime = 'audio/ogg'
        if not raw or not name or mime not in allowed or Path(name).suffix.lower() in DENIED_SUFFIXES:
            raise UserError(_('That type of file can’t be sent.'))
        return name, raw, mime

    def _attachment(self, row, name, raw, mime):
        return request.env['ir.attachment'].sudo().create({
            'name': name, 'raw': raw, 'mimetype': mime, 'public': False,
            'res_model': row._name, 'res_id': row.id,
        })

    @http.route('/huddle/voice', type='http', auth='user', methods=['POST'], website=False)
    def voice(self, room_id, client_uid, duration, off_record='false', audio=None, **kw):
        api = request.env['pb.huddle.api']
        try:
            with request.env.cr.savepoint():
                member = api._member(room_id, lock=True)
                name, raw, mime = self._read_file(audio, VOICE_BYTES, AUDIO_TYPES)
                try:
                    seconds = float(duration)
                except (ValueError, TypeError):
                    seconds = 0
                if not 1 <= seconds <= VOICE_SECONDS + VOICE_UPLOAD_GRACE:
                    raise UserError(_('Record a voice note of up to three minutes.'))
                pending = api._rows('upload').create({'room_id': member.room_id.id, 'member_id': member.id})
                attachment = self._attachment(pending, name, raw, mime)
                waveform = kw.get('waveform', '')
                if len(waveform) > 32 or any(c not in '0123456789abcdef' for c in waveform):
                    waveform = ''
                private = off_record in ('true', '1', True)
                row = api._post(member, client_uid, off_record=private, kind='voice', duration_s=seconds, waveform=waveform,
                                no_read=kw.get('no_read') == 'true', audio_attachment_id=attachment.id,
                                voice_state='skipped' if private or kw.get('no_read') == 'true' or not member.room_id.ai_on else 'waiting')
                if attachment == row.audio_attachment_id:
                    attachment.write({'res_id': row.id, 'res_model': row._name})
                else:
                    attachment.unlink()
                pending.unlink()
                return request.make_json_response(api._ser_message(row))
        except AccessError:
            return request.make_json_response({'error': _('This room is private')}, status=403)
        except UserError as error:
            return request.make_json_response({'error': str(error)}, status=400)

    @http.route('/huddle/question-voice', type='http', auth='user', methods=['POST'], website=False)
    def question_voice(self, room_id, duration, audio=None, no_read='false', off_record='false', **kw):
        api = request.env['pb.huddle.api']
        try:
            member = api._member(room_id)
            if not member.room_id.ai_on or no_read == 'true' or off_record == 'true':
                return request.make_json_response({'error': _('Ask needs AI reading. An admin can switch it on in Room.')})
            name, raw, mime = self._read_file(audio, VOICE_BYTES, AUDIO_TYPES)
            try:
                seconds = float(duration)
            except (ValueError, TypeError):
                seconds = 0
            if not 1 <= seconds <= VOICE_SECONDS + VOICE_UPLOAD_GRACE:
                raise UserError(request.env._('Record a voice note of up to three minutes.'))
            question = api._question_audio(room_id, raw, mime, False)
            return request.make_json_response({'question': question} if question else
                                               {'error': request.env._('Couldn’t write this up.')})
        except AccessError:
            return request.make_json_response({'error': request.env._('This room is private')}, status=403)
        except UserError as error:
            return request.make_json_response({'error': str(error)}, status=400)

    @http.route('/huddle/avatar/<int:member_id>', type='http', auth='user', website=False)
    def avatar(self, member_id, default=None, v=None):
        api = request.env['pb.huddle.api']
        member = api._rows('member').browse(member_id).exists()
        if not member or not member.active:
            raise NotFound()
        try:
            api._member(member.room_id.id)
        except AccessError:
            raise NotFound() from None
        profile = api._profile_for(member.user_id)
        if profile.avatar_key and default != '1':
            stream = request.env['ir.binary']._get_stream_from(profile, 'avatar', filename='avatar.png', mimetype='image/png')
        else:
            stream = request.env['ir.binary']._get_stream_from(member.user_id, 'image_128')
        response = stream.get_response()
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @http.route('/huddle/file/<int:attachment_id>', type='http', auth='user', website=False)
    def file(self, attachment_id, w=None, **kw):
        api = request.env['pb.huddle.api']
        attachment = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        if not attachment or attachment.res_model != 'pb.huddle.message' or not attachment.res_id:
            raise NotFound()
        row = api._rows('message').browse(attachment.res_id).exists()
        if not row or row.removed:
            raise NotFound()
        try:
            api._member(row.room_id.id)
        except AccessError:
            raise NotFound() from None
        if not row._has_file(attachment):
            raise NotFound()
        inline = attachment.mimetype in {'image/jpeg', 'image/png', 'image/webp', 'image/gif'} | AUDIO_TYPES
        if w and attachment.mimetype.startswith('image/'):
            try:
                width = min(1024, max(32, int(w)))
            except ValueError:
                raise NotFound() from None
            stream = request.env['ir.binary']._get_image_stream_from(attachment, 'raw', width=width)
        else:
            stream = attachment._to_http_stream()
        if attachment.mimetype == 'application/pdf' and kw.get('preview') == '1':
            inline = True
        response = stream.get_response(as_attachment=not inline or kw.get('download') == '1')
        if inline and attachment.mimetype == 'application/pdf':
            response.headers['Content-Security-Policy'] = "default-src 'none'; frame-ancestors 'self'"
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response
