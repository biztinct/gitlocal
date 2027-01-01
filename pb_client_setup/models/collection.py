"""Private source library for the client and the team on this plan."""
from datetime import date
from io import BytesIO
import re
from zipfile import BadZipFile, ZipFile

from lxml import html
from PIL import Image, UnidentifiedImageError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..credentials import check_credentials


class Channel(models.Model):
    _name = 'pb.cs.channel'
    _description = 'Conversation type'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=40)
    active = fields.Boolean(default=True)


class Source(models.Model):
    _name = 'pb.cs.source'
    _description = 'Information for set-up'
    _order = 'day, id'

    plan_id = fields.Many2one('pb.cs.plan', ondelete='cascade', index=True, required=True)
    author_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    kind = fields.Char(required=True)
    name = fields.Char(required=True)
    day = fields.Date(required=True)
    body = fields.Text()
    attachment_id = fields.Many2one('ir.attachment', ondelete='restrict')
    picture = fields.Boolean()
    revision = fields.Integer(default=1)


class Collection(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _document_actor(self, changing=False):
        # No plan, contact, company or reader identifier comes from the browser.
        if not self.env.user.share and self.env.user.has_group('base.group_system'):
            plan, person = self._review_plan(), self.env['pb.cs.contact']
            if not plan:
                raise AccessError(self.env._('Open the set-up plan first.'))
        else:
            plan, person = self._answer_actor()
        if changing:
            if plan._is_live():
                raise UserError(self.env._('This company is already live. You can read its document.'))
            plan._lock_for_change()
        return plan, person

    def _library(self, person):
        self.ensure_one()
        domain = [('plan_id', '=', self.id)]
        if person and person != self.main_contact_id:
            domain.append(('author_id', '=', person.user_id.id))
        return domain

    def _source_kinds(self):
        return {'files': self.env._('Files'),
                **{'chat-%s' % row.id: row.name for row in self.env['pb.cs.channel'].search([])},
                'call': self.env._('Call notes'), 'note': self.env._('Notepad')}

    def _file_type(self, name, data, picture):
        if not data or len(data) > 10 * 1024 * 1024:
            raise UserError(self.env._('Choose a file with some content, up to 10 MB.'))
        suffix = name.lower().split('.')[-1]
        if not picture:
            if suffix == 'pdf' and data.startswith(b'%PDF-'):
                return 'application/pdf'
            if suffix in ('xls', 'doc') and data.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
                return 'application/msword' if suffix == 'doc' else 'application/vnd.ms-excel'
            if suffix in ('xlsx', 'docx'):
                try:
                    with ZipFile(BytesIO(data)) as archive:
                        if ('xl/workbook.xml' if suffix == 'xlsx' else 'word/document.xml') in archive.namelist():
                            return 'application/vnd.openxmlformats-officedocument.' + (
                                'spreadsheetml.sheet' if suffix == 'xlsx' else 'wordprocessingml.document')
                except BadZipFile:
                    pass
        images = {'jpg': 'JPEG', 'jpeg': 'JPEG', 'png': 'PNG', 'webp': 'WEBP'}
        if suffix in images:
            try:
                with Image.open(BytesIO(data)) as image:
                    if image.format == images[suffix] and image.width * image.height <= 25000000:
                        image.verify()
                        return Image.MIME[images[suffix]]
            except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                pass
        if picture:
            raise UserError(self.env._('Choose a JPG, PNG or WebP picture.'))
        raise UserError(self.env._('Choose a PDF, Excel or Word file, or a JPG, PNG or WebP picture.'))

    def _page_html(self, person, body):
        # Retain the four editor tools. Pictures must refer to the reader's own
        # accessible collection, never to a remote address or another plan.
        tree = html.fragment_fromstring(body or '<p></p>', create_parent='div')
        allowed = {'p', 'div', 'br', 'h1', 'h2', 'h3', 'h4', 'b', 'strong', 'i', 'em', 'ul', 'ol', 'li'}
        images = {}
        for element in list(tree.iterdescendants()):
            if not isinstance(element.tag, str) or element.tag in ('style', 'script', 'svg', 'iframe', 'template'):
                element.drop_tree()
                continue
            src = element.get('src', '')
            element.attrib.clear()
            if element.tag == 'img':
                match = re.fullmatch(r'/client-setup/source\?item=([0-9]{1,9})', src)
                if not match:
                    raise UserError(self.env._('Use Picture to add an image from your device.'))
                images[int(match[1])] = src
                element.set('src', src)
                element.set('alt', self.env._('Picture'))
            elif element.tag not in allowed:
                element.drop_tag()
        if images:
            found = self.env['pb.cs.source'].search(self._library(person) + [
                ('id', 'in', list(images)), ('picture', '=', True)])
            if set(found.ids) != set(images):
                raise AccessError(self.env._('You cannot use this picture.'))
        check_credentials(self.env, tree.text_content())
        return html.tostring(tree, encoding='unicode')[5:-6]

    @api.model
    def _collect(self, kind, name='', day='', body='', item=0, revision=0, upload=None):
        plan, person = self._document_actor(changing=True)
        if kind not in plan._source_kinds() and kind != 'picture':
            raise UserError(self.env._('Choose where this came from.'))
        sources = plan.env['pb.cs.source']
        if len(body) > 500000 or '\x00' in body:
            raise UserError(self.env._('Split this text into smaller parts and try again.'))
        today = fields.Date.context_today(plan)
        values = dict(plan_id=plan.id, kind=kind, author_id=self.env.uid, day=today)
        check_credentials(self.env, name, body if kind.startswith('chat-') else '')
        name = name.strip()
        page = kind in ('call', 'note')
        if page:
            name = name or self.env._('New page')
            values['body'] = plan._page_html(person, body)
        elif kind.startswith('chat-'):
            try:
                values['day'] = date.fromisoformat(day) if day else today
            except ValueError:
                raise UserError(self.env._('Choose a date for this message.')) from None
            if not name or not (body.strip() or upload):
                raise UserError(self.env._('Enter who said it and add a message or screenshot.'))
            values['body'] = body.strip()
        elif not upload:
            raise UserError(self.env._('Choose a file first.'))
        if upload:
            if page:
                raise UserError(self.env._('Use Picture to add an image from your device.'))
            filename, data = upload
            filename = filename.replace('\\', '/').split('/')[-1].strip()
            check_credentials(self.env, filename)
            if not filename or len(filename) > 240 or any(ord(c) < 32 for c in filename):
                raise UserError(self.env._('Give the file a name and try again.'))
            mime = plan._file_type(filename, data, kind != 'files')
            values['picture'] = mime.startswith('image/')
            if not kind.startswith('chat-'):
                name = filename
        if len(name) > 240 or any(ord(c) < 32 for c in name):
            raise UserError(self.env._('Use a short name on one line.'))
        if item:
            source = sources.search(plan._library(person) + [('id', '=', item), ('kind', '=', kind)])
            if not page or not source:
                raise AccessError(self.env._('You cannot change this page.'))
            if source.revision != revision:
                raise UserError(self.env._('This page changed. Copy your words before opening it again.'))
            source.write({'name': name, 'body': values['body'], 'revision': revision + 1})
        else:
            source = sources.create(dict(values, name=name))
        if upload:
            source.attachment_id = plan.env['ir.attachment'].create({
                'name': filename, 'res_model': sources._name, 'res_id': source.id, 'public': False,
                'raw': data, 'mimetype': mime, 'company_id': plan.company_id.id})
        return source

    def _topic_files(self, person, *, scope=None):
        if scope is None:
            scope = self._question_scope(person)
        domain = [('answer_id.plan_id', '=', self.id), ('answer_id.active', '=', True),
                  ('answer_id.state', 'in', ['answered', 'talk', 'open']),
                  ('answer_id.question_id', 'in', scope.ids)]
        if person and person != self.main_contact_id:
            domain.append(('added_by', '=', person.user_id.id))
        # Using a card draft reopens the answer for checking. Keep its files
        # in scope without bringing back unrelated open or historical answers.
        files = self.env['pb.cs.answer.file'].search(domain)
        opened = files.answer_id.filtered(lambda a: a.state == 'open' and not a.question_id._pack())
        accepted = self.env['pb.cs.line'].search([
            ('plan_id', '=', self.id), ('card_draft', '=', True),
            ('accepted_id', 'in', opened.ids)]).accepted_id if opened else opened
        return files.filtered(lambda f: f.answer_id not in opened or f.answer_id in accepted)

    @api.model
    def _topic_file(self, item):
        plan, person = self._document_actor()
        entry = plan._topic_files(person).filtered(lambda f: f.id == item)
        # Historical evidence belongs in administrator review only. It must
        # never enlarge the client library or the reader's source list.
        if not entry and not person and self.env.user.has_group('base.group_system'):
            entry = plan.env['pb.cs.answer.file'].search([
                ('id', '=', item), ('answer_id.plan_id', '=', plan.id), ('answer_id.active', '=', True),
                '|', ('answer_id.question_id.hidden_from_client', '=', True),
                ('answer_id.question_id.retired_into', '!=', False)])
        if not entry or entry.attachment_id.res_model != 'pb.cs.answer' or entry.attachment_id.res_id != entry.answer_id.id:
            raise AccessError(self.env._('You cannot open this file.'))
        return entry.attachment_id

    @api.model
    def _source_file(self, item):
        plan, person = self._document_actor()
        source = plan.env['pb.cs.source'].search(plan._library(person) + [('id', '=', item)])
        if not source or not source.attachment_id or source.attachment_id.res_id != source.id or (
                source.attachment_id.res_model != source._name):
            raise AccessError(self.env._('You cannot open this file.'))
        return source
