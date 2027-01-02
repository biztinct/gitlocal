from collections import Counter
from io import BytesIO
import re
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree
from markupsafe import Markup
from werkzeug.exceptions import BadRequest, Forbidden

from odoo import fields, http
from odoo.exceptions import AccessError, UserError
from odoo.http import request, content_disposition
from odoo.tools import format_date, format_datetime

from .answers import ClientAnswers, render_client_page


def word_document(company, title, document):
    """Plain WordprocessingML. Client text is always a text node, never markup."""
    out = BytesIO()
    namespace = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    word = '{%s}' % namespace
    root = etree.Element(word + 'document', nsmap={'w': namespace})
    body = etree.SubElement(root, word + 'body')

    def paragraph(text, size=22, bold=False):
        p = etree.SubElement(body, word + 'p')
        r = etree.SubElement(p, word + 'r')
        props = etree.SubElement(r, word + 'rPr')
        if bold:
            etree.SubElement(props, word + 'b')
        etree.SubElement(props, word + 'sz', {word + 'val': str(size)})
        for index, line in enumerate(text.splitlines()):
            if index:
                etree.SubElement(r, word + 'br')
            etree.SubElement(r, word + 't').text = re.sub(r'[\x00-\x08\x0b-\x1f\ufffe\uffff]', '', line)

    paragraph(company, 36, True)
    paragraph(title + ' · ' + document['updated'], 26)
    for index, section in enumerate(document['sections'], 1):
        if not section['rows']:
            continue
        paragraph('%s. %s' % (index, section['area'].name), 26, True)
        for row in section['rows']:
            paragraph('%s   %s' % (row['number'], row['statement']), bold=True)
            paragraph(document['kinds'][row['kind']] + ' · ' + row['origin'], 19)
            if row.get('proof'):
                for ref in row['proof']:
                    paragraph(ref['name'] + ' — “%s”' % ref['quote'], 19)
            else:
                paragraph('“%s”' % row['quote'], 19)
            paragraph(row['note'], 19)
            for author, comment in row['comments']:
                paragraph(author + ' — ' + comment, 19)
    with ZipFile(out, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', (
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document.main+xml"/></Types>'))
        archive.writestr('_rels/.rels', (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>'))
        archive.writestr('word/document.xml', etree.tostring(root, xml_declaration=True, encoding='UTF-8'))
    return out.getvalue()


class Requirements(http.Controller):
    _integer = ClientAnswers._integer
    _response = ClientAnswers._response
    _start = ClientAnswers._start

    @http.route('/client-setup/requirements', type='http', auth='user', methods=['GET'], sitemap=False)
    def requirements(self, view='collect', kind='files', item=0):
        service = self._start()
        try:
            plan, person = service._document_actor()
        except AccessError:
            raise Forbidden() from None
        lang = request.env.lang
        translate = request.env._
        languages = plan.env['res.lang'].search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
        data = dict(plan=plan, person=person, live=plan._is_live(), lang=lang, languages=languages,
                    document=view == 'document', title=translate('Requirements'),
                    journey=plan._journey('document' if person and view == 'document' else 'files', person),
                    can_answer=True,
                    date_label=lambda d: format_date(plan.env, d, date_format='d MMM'))
        data.update(plan._read_status(person))
        if data['has_read']:
            data['read_time'] = format_datetime(plan.env, data['last_read'].create_date, dt_format='d MMM, HH:mm')
        if data['document']:
            data.update(service._document(plan, person))
            data['line_count'] = lambda n: (translate('1 requirement') if n == 1 else
                                            translate('%(count)s requirements', count=n))
        else:
            types = plan._source_kinds()
            if kind not in types:
                raise BadRequest()
            sources = plan.env['pb.cs.source'].search(plan._library(person) + [('kind', 'in', list(types))])
            quantities = Counter(sources.mapped('kind'))
            data['topic_files'] = plan._topic_files(person)
            quantities['files'] += len(data['topic_files'])
            visible = sources.filtered(lambda s: s.kind == kind)
            item = self._integer(item)
            page = visible.filtered(lambda s: s.id == item) if item else visible[:1]
            if item and not page:
                raise Forbidden()
            rail = []
            chats = 0
            for key, label in types.items():
                count = quantities[key]
                if key == 'files':
                    hint = translate('1 file') if count == 1 else translate('%(count)s files', count=count)
                    icon = 'paperclip'
                elif key.startswith('chat-'):
                    chats += count
                    hint = translate('1 message') if count == 1 else translate('%(count)s messages', count=count)
                    icon = 'envelope-o' if key == 'chat-%s' % plan.env.ref('pb_client_setup.chat_email').id else 'comment-o'
                else:
                    hint = translate('1 page') if count == 1 else translate('%(count)s pages', count=count)
                    icon = 'phone' if key == 'call' else 'pencil-square-o'
                rail.append(dict(key=key, label=label, hint=hint, icon=icon))
            pages = quantities['note'] + quantities['call']
            summary = translate('%(files)s, %(chats)s, %(pages)s.', files=rail[0]['hint'],
                chats=translate('1 chat message or email') if chats == 1 else translate('%(count)s chat messages and emails', count=chats),
                pages=translate('1 page of notes') if pages == 1 else translate('%(count)s pages of notes', count=pages))
            data.update(rail=rail, kind=kind, current=types[kind], entries=visible, page=page, safe_page=Markup(page.body or "") if page and kind in ("call", "note") else "",
                sender=person.name if person else request.env.user.name,
                today=fields.Date.context_today(plan), chat=kind.startswith('chat-'),
                empty=translate('Nothing from %(kind)s yet. Paste the first one below.', kind=types[kind]),
                paste=translate('Paste the %(kind)s chat here. Several messages at once is fine.', kind=types[kind]),
                summary=summary)
        return render_client_page('pb_client_setup.requirements', data)

    @http.route('/client-setup/collect', type='http', auth='user', methods=['POST'], sitemap=False,
                max_content_length=11 * 1024 * 1024)
    def collect(self, kind, name='', day='', body='', item=0, revision=0, file=None):
        service = self._start()
        upload = (file.filename, file.read(10 * 1024 * 1024 + 1)) if file else None
        try:
            with request.env.cr.savepoint():
                source = service._collect(kind, name, day, body, self._integer(item), self._integer(revision), upload)
                return self._response({'ok': True, 'id': source.id, 'revision': source.revision,
                                       'name': source.name, 'day': format_date(source.env, source.day, date_format='d MMM'),
                                       'url': '/client-setup/source?item=%s' % source.id})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/source', type='http', auth='user', methods=['GET'], sitemap=False)
    def source(self, item=0, answer_file=0):
        try:
            if answer_file:
                file = self._start()._topic_file(self._integer(answer_file))
                picture = False
            else:
                source = self._start()._source_file(self._integer(item))
                file, picture = source.attachment_id, source.picture
        except AccessError:
            raise Forbidden() from None
        inline = picture and file.mimetype in ('image/jpeg', 'image/png', 'image/webp')
        return request.make_response(file.raw, headers=[('Content-Type', file.mimetype),
            ('Content-Disposition', 'inline' if inline else content_disposition(file.name)),
            ('Content-Security-Policy', "default-src 'none'; sandbox"), ('X-Content-Type-Options', 'nosniff'),
            ('Cache-Control', 'no-store')])

    @http.route('/client-setup/document', type='http', auth='user', methods=['POST'], sitemap=False)
    def change(self, action, token, number='', statement='', area=0, source='', kind='manual',
               replace='', answer_revision=''):
        try:
            with request.env.cr.savepoint():
                self._start()._change_document(action, token, number, statement, self._integer(area), source, kind,
                                               replace=replace == '1', answer_revision=self._integer(answer_revision))
            return self._response({'ok': True})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/requirements.docx', type='http', auth='user', methods=['GET'], sitemap=False)
    def download(self):
        service = self._start()
        title = request.env._('Requirements document')
        try:
            plan, person = service._document_actor()
            data = word_document(plan.company_id.name, title, service._document(plan, person))
        except AccessError:
            raise Forbidden() from None
        return request.make_response(data, headers=[('Cache-Control', 'no-store'),
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
            ('Content-Disposition', content_disposition(title + '.docx'))])

    @http.route('/client-setup/read', type='http', auth='user', methods=['POST'], sitemap=False)
    def read_sources(self, question=0, revision=0):
        try:
            values = self._start()._payai_transaction(
                lambda service: service._read_collection(self._integer(question), self._integer(revision)))
            return self._response(values, 409 if values.get('error') else 200)
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/proposal', type='http', auth='user', methods=['POST'], sitemap=False)
    def decide(self, item, revision, action, statement='', replace='', answer_revision=''):
        try:
            with request.env.cr.savepoint():
                self._start()._decide_proposal(self._integer(item), self._integer(revision), action, statement,
                                               replace=replace == '1', answer_revision=self._integer(answer_revision))
            return self._response({'ok': True})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)
