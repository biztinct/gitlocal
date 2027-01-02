# -*- coding: utf-8 -*-
"""`/my/policies` — the policy files HR published, for the person to read.

THE ROUTE IS THE GATE (same rule as the tax certificates). The employee is
the SESSION's own (`_ess_employee`); no route takes an employee id. Which
files they may see is decided in ONE place, `pb.policy.answer._documents`
(company, published, department). A file asked for by id is served only when
it is in that list; anything else is a plain "not found", so a file of
another company or department is never confirmed to exist. The bytes are
served here, never through a public link.

This page does not depend on PayAI, nor on the file having readable words.

Helpers carry the `_pbpo_` prefix: every portal controller of every module is
merged into ONE class.
"""
import base64
import logging
import mimetypes

from odoo import http
from odoo.http import content_disposition, request
from odoo.tools.misc import format_date

from .portal import PbMePayaiPortal

_logger = logging.getLogger(__name__)

#: More files than this and the page offers a search box.
SEARCH_FROM = 7
PREVIEW_CHARS = 220
DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def _pbpo_kind(doc, mimetype):
    """'pdf', 'word' or 'text' — what the person is told the file is."""
    name = (doc.filename or '').lower()
    if mimetype == 'application/pdf' or (name.endswith('.pdf') and mimetype in (False, None, '')):
        return 'pdf'
    if name.endswith('.docx') or mimetype == DOCX_MIME:
        return 'word'
    return 'text'


def _pbpo_size(nbytes):
    nbytes = nbytes or 0
    if nbytes < 1024:
        return '%d B' % nbytes
    if nbytes < 1024 * 1024:
        return '%d KB' % round(nbytes / 1024)
    return '%.1f MB' % (nbytes / 1024 / 1024)


class PbMePayaiPoliciesPortal(PbMePayaiPortal):

    def _pbpo_files(self, emp):
        """The files this person may read, as plain dicts for the page."""
        docs = request.env['pb.policy.answer']._documents(emp).sorted(
            lambda d: ((d.name or '').lower(), d.id))
        if not docs:
            return []
        env = request.env
        atts = env['ir.attachment'].sudo().search([
            ('res_model', '=', 'pb.policy.document'), ('res_id', 'in', docs.ids),
            ('res_field', '=', 'file')])
        by_doc = {a.res_id: a for a in atts}
        langs = dict(env['pb.policy.document']._fields['language']
                     ._description_selection(env))
        rows = []
        for doc in docs:
            att = by_doc.get(doc.id)
            if not att:
                continue
            kind = _pbpo_kind(doc, att.mimetype)
            first = doc.section_ids[:1]
            preview = ' '.join((first.body or '').split())[:PREVIEW_CHARS] if first else ''
            rows.append({
                'id': doc.id,
                'title': doc.name or '',
                'language': langs.get(doc.language, '') if doc.language != 'any' else '',
                'updated': format_date(env, (doc.write_date or doc.create_date).date(),
                                       date_format='d MMM y'),
                'kind': kind,
                'size': _pbpo_size(att.file_size),
                'preview': preview,
                'can_read': kind == 'pdf',
                'url': '/my/policies/%s/file' % doc.id,
            })
        return rows

    @http.route(['/my/policies'], type='http', auth='user', website=True,
                methods=['GET'])
    def pbpo_list(self, q='', **kw):
        emp = self._ess_employee()
        if not emp:
            return request.redirect('/my')
        try:
            rows = self._pbpo_files(emp)
        except Exception:               # noqa: BLE001 — a plain sentence, never a 500
            _logger.warning('pb_me_payai: the policies list failed', exc_info=True)
            rows = None
        total = len(rows or [])
        q = (q or '').strip()[:100]
        shown = rows or []
        if q:
            needle = q.lower()
            shown = [r for r in shown if needle in r['title'].lower()]
        return request.render('pb_me_payai.portal_my_policies', {
            'page_name': 'pbpo_list',
            'rows': shown,
            'failed': rows is None,
            'total': total,
            'search': total >= SEARCH_FROM,
            'q': q,
            'can_ask': self._pbpa_ready(emp),
        })

    @http.route(['/my/policies/<int:doc_id>/file'], type='http', auth='user',
                website=True, methods=['GET'])
    def pbpo_file(self, doc_id, download=None, **kw):
        emp = self._ess_employee()
        if not emp:
            return request.redirect('/my')
        doc = request.env['pb.policy.answer']._documents(emp).filtered(
            lambda d: d.id == doc_id)
        if not doc or not doc.file:
            return request.not_found()
        data = base64.b64decode(doc.file)
        is_pdf = data[:5] == b'%PDF-'
        name = (doc.filename or doc.name or 'policy').strip() or 'policy'
        if is_pdf:
            ctype = 'application/pdf'
        else:
            ctype = mimetypes.guess_type(name)[0] or 'application/octet-stream'
            if ctype in ('application/pdf', 'text/html', 'image/svg+xml',
                         'application/xhtml+xml', 'text/xml', 'application/xml'):
                ctype = 'application/octet-stream'
            if ctype.startswith('text/'):
                ctype = 'text/plain; charset=utf-8'
        inline = is_pdf and not download
        return request.make_response(data, headers=[
            ('Content-Type', ctype),
            ('Content-Length', str(len(data))),
            ('Content-Disposition', content_disposition(
                name, 'inline' if inline else 'attachment')),
            ('Cache-Control', 'no-store'),
            ('X-Content-Type-Options', 'nosniff'),
        ])
