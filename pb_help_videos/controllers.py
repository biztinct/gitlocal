from odoo import http
from odoo.http import request
from odoo.addons.pb_me_portal.controllers.portal import PbMePortal

from .videos import MIMES, catalogue, is_employee, media_file, media_root, office_allowed


class HelpVideos(PbMePortal):

    @http.route('/my/help-videos', type='http', auth='user', website=True, methods=['GET'], sitemap=False)
    def help_videos(self, **kw):
        library = request.env['pb.help.videos']._employee_help()
        if not library:
            return request.not_found()
        values = self._prepare_portal_layout_values()
        values.update(no_breadcrumbs=True, groups=library['groups'])
        return request.render('pb_help_videos.library', values)

    @http.route('/my/help-videos/media/<string:key>/<string:filename>',
                type='http', auth='user', methods=['GET'], sitemap=False)
    def help_video_media(self, key, filename, exact=None, **kw):
        row = catalogue().get(key)
        if not row or row['role'] != 'employee' or not is_employee(request.env):
            return request.not_found()
        return self._stream(key, filename, exact)

    @http.route('/help-videos/media/<string:key>/<string:filename>',
                type='http', auth='user', methods=['GET'], sitemap=False)
    def office_video_media(self, key, filename, **kw):
        if not office_allowed(request.env, catalogue().get(key)):
            return request.not_found()
        return self._stream(key, filename, True)

    def _stream(self, key, filename, exact):
        # Some servers decode an escaped separator before matching the route.
        environ = request.httprequest.environ
        if any('%2f' in environ.get(name, '').partition('?')[0].lower()
               for name in ('REQUEST_URI', 'RAW_URI')):
            return request.not_found()
        parts = filename.split('.')
        if len(parts) not in (2, 3):
            return request.not_found()
        screen, language, ext = parts[0], parts[-2], parts[-1]
        file = media_file(media_root(request.env), key, screen, ext, language, exact=bool(exact))
        if not file:
            return request.not_found()
        try:
            # Path streaming handles Range, If-Range and HEAD without reading
            # the whole recording. These files live outside the addon tree.
            response = http.Stream(type='path', path=str(file), mimetype=MIMES[ext],
                                   public=False, conditional=True).get_response()
        except OSError:
            return request.not_found()
        response.headers['Cache-Control'] = 'private, no-cache'
        response.headers['Accept-Ranges'] = 'bytes'
        return response
