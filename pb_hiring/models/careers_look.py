"""Company careers pages. Only the facade writes, and only publications reach visitors."""
import base64
import binascii
import io
import re
from urllib.parse import urlsplit

# The image loader disables plugin discovery at startup. Register these
# decoders explicitly before opening a restricted set of file types.
from PIL import Image, ImageOps, JpegImagePlugin, PngImagePlugin, WebPImagePlugin  # noqa: F401

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_datetime

from .hiring_common import ALL_GROUPS


FONTS = ('Inter', 'Lato', 'Roboto', 'Raleway')
CORNERS = {'square': '0px', 'soft': '12px', 'round': '28px'}
FACTS = ('place', 'team', 'type', 'date')
FILTERS = ('search', *FACTS)
IMAGES = {'logo': (600, 240), 'banner': (1920, 900), 'photo': (960, 800)}
LANGS = ('en', 'vi', 'id')
LIMIT = 5 * 1024 * 1024
PALETTES = (
    ('#40338c', '#5a4bb0', '#f7f8fc'), ('#164e63', '#03687d', '#f0f9ff'),
    ('#192d06', '#cc9900', '#f6efdf'), ('#792c49', '#a31e51', '#fff5f7'),
    ('#733412', '#a84811', '#fff7ed'), ('#bae6fd', '#67e8f9', '#152033'),
)


def defaults():
    return dict(main=PALETTES[0][0], button=PALETTES[0][1], background=PALETTES[0][2],
                font='Inter', corners='soft', layout='rows', facts=list(FACTS), filters=list(FILTERS),
                logo='', banner='', photo='', heading={}, line={}, about={}, links=[])


def luminance(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return sum(weight * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
               for c, weight in zip(channels, (.2126, .7152, .0722)))


def contrast(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + .05) / (dark + .05)


def ink(colour):
    return max(('#000000', '#ffffff'), key=lambda c: contrast(c, colour))


def _image(value, size):
    if not isinstance(value, str) or len(value) > 4 * ((LIMIT + 2) // 3) + 32:
        raise ValueError
    if not value:
        return ''
    prefix, _, payload = value.partition(',')
    try:
        raw = base64.b64decode(payload, validate=True)
        if len(raw) > LIMIT:
            raise ValueError
        with Image.open(io.BytesIO(raw), formats=('PNG', 'JPEG', 'WEBP')) as image:
            if (prefix != 'data:image/%s;base64' % image.format.lower()
                    or image.width * image.height > 24000000 or getattr(image, 'is_animated', False)):
                raise ValueError
            image.thumbnail(size, Image.Resampling.LANCZOS)
            clean = ImageOps.exif_transpose(image).convert('RGBA')
            clean.info.clear()
            output = io.BytesIO()
            clean.save(output, 'WEBP', quality=90, method=4)
            return 'data:image/webp;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
    except (OSError, SyntaxError, KeyError, Image.DecompressionBombError, binascii.Error) as exc:
        raise ValueError from exc


def _texts(values, limit):
    if not isinstance(values, dict) or set(values) - set(LANGS):
        raise ValueError
    for value in values.values():
        if (not isinstance(value, str) or len(value) > limit or
                re.search(r'[<>\x00-\x08\x0b-\x1f]', value)):
            raise ValueError
    return {lang: values.get(lang, '').strip() for lang in LANGS}


def _link(row):
    if not isinstance(row, dict) or set(row) != {'url', 'label'}:
        raise ValueError
    url = row['url']
    if not isinstance(url, str) or len(url) > 500 or re.search(r'[\s\x00-\x1f<>"\\]', url):
        raise ValueError
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or not re.fullmatch(r'[a-zA-Z0-9.-]+', parsed.hostname) or parsed.port == 0):
        raise ValueError
    label = _texts(row['label'], 60)
    if not label['en']:
        raise ValueError
    return dict(url=url, label=label)


def checked(values, previous=None, publish=False):
    """Accept only a complete, closed schema. Reuse already re-encoded images unchanged."""
    try:
        if not isinstance(values, dict) or set(values) != set(defaults()):
            raise ValueError
        result = {}
        for key, allowed in (('font', FONTS), ('layout', ('rows', 'cards', 'teams')),
                             ('corners', CORNERS)):
            if not isinstance(values[key], str) or values[key] not in allowed:
                raise ValueError
            result[key] = values[key]
        for key in ('main', 'button', 'background'):
            if not isinstance(values[key], str) or not re.fullmatch('#[0-9a-fA-F]{6}', values[key]):
                raise ValueError
            result[key] = values[key].lower()
        for key, allowed in (('facts', FACTS), ('filters', FILTERS)):
            items = values[key]
            if not isinstance(items, list) or len(items) > len(allowed) or any(i not in allowed for i in items):
                raise ValueError
            if len(set(items)) != len(items):
                raise ValueError
            result[key] = items
        for key, limit in (('heading', 120), ('line', 250), ('about', 1200)):
            result[key] = _texts(values[key], limit)
        if not isinstance(values['links'], list) or len(values['links']) > 3:
            raise ValueError
        result['links'] = [_link(row) for row in values['links']]
        for key, size in IMAGES.items():
            value = values[key]
            try:
                result[key] = value if previous and value == previous[key] else _image(value, size)
            except (ValueError, KeyError, TypeError) as exc:
                raise ValidationError(_("This picture could not be read. Use a PNG, JPG or WebP file up to 5 MB.")) from exc
    except (TypeError, ValueError, KeyError) as exc:
        raise ValidationError(_("Check the page choices. Use plain text, secure links starting with https:// and PNG, JPG or WebP images up to 5 MB.")) from exc
    if publish and contrast(result['main'], result['background']) < 4.5:
        raise ValidationError(_("This text will be hard to read"))
    return result


# The darkest photograph overlay still has to work over a pure white pixel.
# 76% black leaves at most #3d3d3d underneath the white and gold lettering.
CONTRAST_PAIRS = (
    ('ink', 'bg'), ('main', 'bg'), ('on-button', 'button'),
    ('on-main', 'main'), ('on-dark', 'dark'), ('gold', 'dark'),
    ('on-dark', 'photo-limit'), ('gold', 'photo-limit'),
)


def colour_tokens(values):
    return {
        'main': values['main'], 'bg': values['background'], 'button': values['button'],
        'ink': ink(values['background']), 'on-button': ink(values['button']),
        'on-main': ink(values['main']), 'dark': '#152033', 'on-dark': '#ffffff',
        'gold': '#ffdc78', 'photo-limit': '#3d3d3d',
    }


def present(values, lang):
    """No user text, file data or links enter a style declaration."""
    if not values:
        return False
    language = (lang or 'en')[:2]

    def local(text):
        return text.get(language) or text.get('en') or ''

    result = dict(values)
    for key in ('heading', 'line', 'about'):
        result[key] = local(values[key])
    result['links'] = [dict(label=local(link['label']), url=link['url']) for link in values['links']]
    tokens = dict(colour_tokens(values), radius=CORNERS[values['corners']], font='PBC' + values['font'])
    result['style'] = ';'.join('--pc-%s:%s' % item for item in tokens.items())
    return result


class CareersVersion(models.Model):
    # Deliberately no CRUD ACL. The company and author always come from the facade.
    _name = 'pb.hiring.careers.version'
    _description = 'Careers page version'
    _order = 'id desc'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    draft = fields.Boolean(default=False)
    original = fields.Boolean(default=False)
    content = fields.Json()
    author_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    # Only the latest draft has a slot. Published snapshots have NULL.
    slot = fields.Char()
    _one_draft = models.Constraint('unique(company_id, slot)', 'Save the draft again.')


class HiringCareers(models.AbstractModel):
    _inherit = 'pb.hiring'

    @api.model
    def get_setup(self):
        result = super().get_setup()  # Hiring read gate
        if self._can_write():
            result['cards'].append({
                'key': 'careers', 'title': _('Careers page'), 'icon': 'palette',
                'status': _('Choose the colours and layout visitors see.'),
                'action': {'type': 'ir.actions.client', 'tag': 'pb_hiring_careers',
                           'name': _('Careers page')},
            })
        return result

    def _careers_defaults(self):
        return defaults()

    def _careers_rows(self, company, draft=False):
        # Private snapshots, always restricted to the current company or website.
        return self.env['pb.hiring.careers.version'].sudo().search(
            [('company_id', '=', company.id), ('draft', '=', draft)], limit=1 if draft else 12)

    def _careers_page(self, company, lang, preview=False):
        if preview:
            user = self.env.user
            if (not user._is_internal() or company.id not in user.company_ids.ids
                    or not any(user.has_group(group) for group in ALL_GROUPS)):
                preview = False
        row = self._careers_rows(company, draft=preview)[:1]
        if not row or row.original:
            return False
        # Only a real draft disables sending and carries the flag to other pages.
        return dict(present(row.content, lang), preview=preview)

    @api.model
    def careers_editor(self):
        self._require_write()
        company = self.env.company
        draft = self._careers_rows(company, True)
        versions = self._careers_rows(company)
        current = versions[:1]
        return {
            # Relative to the signed-in origin, including private clone ports.
            'preview_url': '/jobs?careers_preview=1',
            'unpublished': bool(draft and (not current or draft.content != (
                self._careers_defaults() if current.original else current.content))),
            'company': company.name, 'company_id': company.id,
            'revision': [draft.id or 0, current.id or 0],
            'values': draft.content or current.content or self._careers_defaults(),
            'fonts': FONTS, 'palettes': PALETTES, 'live': bool(current and not current.original),
            'versions': [dict(id=r.id, who=r.author_id.name, when=format_datetime(self.env, r.create_date),
                              original=r.original) for r in versions],
        }

    @api.model
    def careers_save(self, company_id, revision, action, values=None, version_id=None):
        self._require_write()
        company = self.env.company
        draft = self._careers_rows(company, True)
        versions = self._careers_rows(company)
        current = versions[:1]
        if company.id != company_id or revision != [draft.id or 0, current.id or 0]:
            raise ValidationError(_("This page changed. Open it again before saving."))
        if action == 'restore':
            target = versions[1:].filtered(lambda row: row.id == version_id)
            if not target:
                raise ValidationError(_("Choose a previous version of this page."))
            content = checked(target.content, target.content, publish=True) if target.content else {}
        elif action in ('draft', 'publish'):
            content = checked(values, draft.content or current.content, publish=action == 'publish')
        else:
            raise ValidationError(_("Choose how to save this page."))

        # Only after the gate and company/revision checks. Empty context prevents
        # caller defaults from changing the author, company or snapshot type.
        Store = self.env['pb.hiring.careers.version'].with_context({}).sudo()
        owner = dict(company_id=company.id, author_id=self.env.uid)
        if draft:
            draft.unlink()
        if action != 'draft':
            if not current:
                Store.create(dict(owner, original=True))
            Store.create(dict(owner, original=not content, content=content or {}))
            # Keep the very first snapshot as a permanent way back. An
            # explicit restore is a new history entry, not a new baseline.
            rows = self._careers_rows(company)
            if len(rows) > 11:
                rows[10:-1].unlink()
        Store.create(dict(owner, slot="draft", draft=True, content=content or self._careers_defaults()))
        return self.careers_editor()
