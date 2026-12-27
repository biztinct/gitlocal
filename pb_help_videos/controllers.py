from odoo import http
from odoo.http import request
from odoo.addons.pb_me_portal.controllers.portal import PbMePortal

from .videos import MIMES, is_employee, media_file, media_root


class HelpVideos(PbMePortal):

    @http.route('/my/help-videos', type='http', auth='user', website=True, methods=['GET'], sitemap=False)
    def help_videos(self, **kw):
        videos = request.env['pb.help.videos']._videos()
        if not videos:
            return request.not_found()
        _ = request.env._
        names = {
            'Get an answer': _('Get an answer'), 'Leave': _('Leave'), 'Pay': _('Pay'),
            'Start here': _('Start here'), 'Time': _('Time'),
        }
        groups = {}
        for video in videos:
            group = video['group']
            groups.setdefault(names.get(group, group), []).append(video)
        values = self._prepare_portal_layout_values()
        values.update(no_breadcrumbs=True, groups=groups)
        return request.render('pb_help_videos.library', values)

    @http.route('/my/help-videos/media/<string:key>/<string:lang>.<string:ext>',
                type='http', auth='user', methods=['GET'], sitemap=False)
    def help_video_media(self, key, lang, ext, exact=None, **kw):
        # Some servers decode an escaped separator before matching the route.
        environ = request.httprequest.environ
        if any('%2f' in environ.get(name, '').partition('?')[0].lower()
               for name in ('REQUEST_URI', 'RAW_URI')):
            return request.not_found()
        if not is_employee(request.env):
            return request.not_found()
        file = media_file(media_root(request.env), key, lang, ext)
        # The player's track already has a language label. If the files
        # changed since the page was rendered, never mislabel the fallback.
        if not file or (exact and file.stem != lang):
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
