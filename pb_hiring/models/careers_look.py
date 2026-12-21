"""Company careers pages. Only the facade writes, and only publications reach visitors."""
import base64
import binascii
import hashlib
import io
import json
import re
from time import time as unix_time
from urllib.parse import parse_qsl, urlsplit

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


SECTIONS = ('notice', 'banner', 'stats', 'about', 'benefits', 'gallery', 'quotes',
            'video', 'steps', 'roles', 'places', 'faq', 'pool', 'footer')
FIXED = ('roles', 'footer')
STYLABLE = tuple(s for s in SECTIONS if s not in ('notice', 'banner', 'footer'))
SOCIAL = dict(linkedin='LinkedIn', facebook='Facebook', instagram='Instagram',
              youtube='YouTube', tiktok='TikTok')
GAPS = ('tight', 'comfortable', 'airy')
HEADS = ('normal', 'large')
ALIGN = ('left', 'centre')
OPTIONS = dict(font=FONTS, layout=('rows', 'cards', 'teams'), corners=tuple(CORNERS),
               buttons=('corners', 'pill'), head=HEADS, gap=GAPS, banner_align=ALIGN,
               banner_look=('colour', 'photo', 'side'), banner_height=('short', 'medium', 'tall'),
               sort=('usual', 'newest', 'team', 'place'), per_page=(10, 20, 0), about_side=('left', 'right', 'none'))
STYLE_OPTIONS = dict(bg=('page', 'white', 'tint', 'main', 'dark', 'own'), align=ALIGN,
                     gap=('page', *GAPS), head=('page', *HEADS))
STYLE = dict(bg='page', colour='#ffffff', align='left', gap='page', head='page')
GALLERY = ('mosaic', 'row')
TEXT_LIMITS = dict(heading=120, line=250, about=1200, banner_button=40, roles_title=80,
                   empty=300, about_title=80)
ITEM_LIMITS = dict(stats=4, benefits=6, gallery=6, quotes=3, steps=5, places=6, faq=8)
ITEM_FIELDS = dict(stats=dict(number=12, label=40), quotes=dict(quote=240, who=80),
                   faq=dict(q=160, a=600), **{k: dict(title=60, text=140)
                                              for k in ('benefits', 'steps', 'places')})
BLOCK_FIELDS = {k: dict(title=80) for k in ('stats', 'benefits', 'quotes', 'steps', 'places', 'faq', 'gallery', 'video')}
BLOCK_FIELDS.update(notice=dict(text=160), pool=dict(title=80, text=300, button=40))
PHOTO_ALT_LIMIT = 120
TOTAL_BYTES = 6 * 1024 * 1024
OLD_KEYS = frozenset('main button background font corners layout facts filters logo banner photo heading line about links'.split())


def defaults():
    blocks = {key: {field: {} for field in fields_} for key, fields_ in BLOCK_FIELDS.items()}
    for key in ITEM_FIELDS:
        blocks.setdefault(key, {})['items'] = []
    blocks['gallery'].update(look='mosaic', photos=[])
    blocks['video']['url'] = ''
    blocks['pool'].update(title=dict(en='No role for you yet?', vi='Chưa có vị trí phù hợp?',
                                     id='Belum ada posisi yang cocok?'),
                          button=dict(en='Send my CV', vi='Gửi CV của tôi', id='Kirim CV saya'))
    return dict(main=PALETTES[0][0], button=PALETTES[0][1], background=PALETTES[0][2],
                font='Inter', corners='soft', layout='rows', facts=list(FACTS), filters=list(FILTERS),
                logo='', banner='', photo='', heading={}, line={}, about={}, links=[],
                buttons='corners', head='normal', gap='comfortable', bands=False, menu=False,
                banner_look='side', banner_align='left', banner_height='medium', banner_button={},
                roles_title={}, sort='usual', mark_new=False, per_page=20, empty={},
                about_title={}, about_side='right', social=dict.fromkeys(SOCIAL, ''),
                order=['banner', 'roles', 'about', 'footer'], blocks=blocks,
                styles={'pool': dict(STYLE, bg='main', align='centre')})


def upgrade(content, starting=None):
    """Adapt trusted snapshots without mutating the stored draft or history."""
    if content and set(content) == OLD_KEYS:
        return {**(starting or defaults()), **content}
    if content and 'blocks' in content:
        # Older snapshots can lack optional titles or store plain photo URLs.
        blocks = dict(content['blocks'])
        for key, fields_ in BLOCK_FIELDS.items():
            if 'title' in fields_ and 'title' not in blocks[key]:
                blocks[key] = dict(blocks[key], title={})
        gallery = blocks['gallery']
        if any(isinstance(p, str) for p in gallery['photos']):
            photos = [dict(image=p, alt={}) if isinstance(p, str) else p for p in gallery['photos']]
            blocks['gallery'] = dict(gallery, photos=photos)
        return dict(content, blocks=blocks, heading=content.get('heading', {}),
                    about_title=content.get('about_title', {}), roles_title=content.get('roles_title', {}))
    return content


def editor_choices():
    return dict(sections=SECTIONS, fixed=FIXED, first='notice', last='footer',
                stylable=STYLABLE, style_defaults=STYLE,
                options=dict(OPTIONS, facts=FACTS, filters=FILTERS, gallery=GALLERY, social=SOCIAL,
                             styles=STYLE_OPTIONS, languages=LANGS),
                limits=dict(items=ITEM_LIMITS, texts=TEXT_LIMITS, blocks=BLOCK_FIELDS, fields=ITEM_FIELDS,
                            links=3, label=60, alt=PHOTO_ALT_LIMIT, url=500, image_bytes=LIMIT, total_bytes=TOTAL_BYTES,
                            sizes=dict(IMAGES, gallery=(1280, 1280))))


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


def _texts(values, limit, required=False, previous=None, hidden=False):
    if not isinstance(values, dict) or set(values) - set(LANGS):
        raise ValueError
    for value in values.values():
        if (not isinstance(value, str) or len(value) > limit or
                re.search(r'[<>\x00-\x08\x0b-\x1f]', value)):
            raise ValueError
    words = {lang: values.get(lang, '').strip() for lang in LANGS}
    # A P5 heading, line or biography could have a translation alone.
    # Keep that exact text on restore and require English for edits.
    if not hidden and (required or any(words.values())) and not words['en'] and words != previous:
        raise ValidationError(_("Add the English words too."))
    return words


def _link(row):
    if not isinstance(row, dict) or set(row) != {'url', 'label'}:
        raise ValueError
    url = row['url']
    if not isinstance(url, str) or len(url) > 500 or re.search(r'[\s\x00-\x1f<>"\\]', url):
        raise ValueError
    label = _texts(row['label'], 60)
    if not url and not any(label.values()):
        return None
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or not re.fullmatch(r'[a-zA-Z0-9.-]+', parsed.hostname) or parsed.port == 0):
        raise ValueError
    if not label['en']:
        raise ValueError
    return dict(url=url, label=label)


def _exact(obj, keys):
    if not isinstance(obj, dict) or obj.keys() != set(keys):
        raise ValueError


def _options(obj, choices):
    for key, options in choices.items():
        if type(obj[key]) is not type(options[0]) or obj[key] not in options:
            raise ValueError
    return {key: obj[key] for key in choices}


def _hex(value):
    if not isinstance(value, str) or not re.fullmatch('#[0-9a-fA-F]{6}', value):
        raise ValueError
    return value.lower()


def _list(items, limit):
    if not isinstance(items, list) or len(items) > limit:
        raise ValueError
    return items


def _secure_url(url):
    if not isinstance(url, str) or len(url) > 500 or re.search(r'[\s\x00-\x1f<>"\\]', url):
        raise ValueError
    parts = urlsplit(url)
    if parts.scheme != 'https' or not re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]+', parts.netloc.lower()):
        raise ValueError
    return parts


def video_id(url):
    """Return only a known player and a bounded identifier. Discard tracking parameters."""
    parts = _secure_url(url)
    host = parts.hostname
    if host in ('vimeo.com', 'www.vimeo.com', 'player.vimeo.com'):
        match = re.fullmatch(r'/(?:video/)?([1-9][0-9]{0,11})/?', parts.path)
        if match:
            return 'vimeo', match[1]
    if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be', 'www.youtu.be'):
        if host.endswith('youtu.be'):
            code = parts.path[1:].removesuffix('/')
        elif parts.path == '/watch':
            codes = [v for k, v in parse_qsl(parts.query) if k == 'v']
            code = codes[0] if len(codes) == 1 else ''
        else:
            match = re.fullmatch(r'/(?:embed|shorts|live)/([^/]+)/?', parts.path)
            code = match[1] if match else ''
        if re.fullmatch(r'[a-zA-Z0-9_-]{11}', code):
            return 'youtube', code
    raise ValueError


def _picture(value, size, old):
    try:
        return value if value == old and isinstance(value, str) else _image(value, size)
    except (ValueError, TypeError) as exc:
        raise ValidationError(_("This picture could not be read. Use a PNG, JPG or WebP file up to 5 MB.")) from exc


def _blocks(values, previous, publish):
    raw = values['blocks']
    shape = defaults()['blocks']
    _exact(raw, shape)
    result = {}
    for key, block in raw.items():
        _exact(block, shape[key])
        hidden = key not in values['order']
        shown = publish and not hidden
        out = result[key] = {}
        for name, limit in BLOCK_FIELDS.get(key, {}).items():
            required = shown and (key, name) in (('notice', 'text'), ('pool', 'button'))
            out[name] = _texts(block[name], limit, required=required, hidden=hidden)
        if key in ITEM_FIELDS:
            out['items'] = []
            for item in _list(block['items'], ITEM_LIMITS[key]):
                _exact(item, ITEM_FIELDS[key])
                row = {}
                for name, limit in ITEM_FIELDS[key].items():
                    if name == 'number':
                        row[name] = _texts({'en': item[name]}, limit)['en']
                    else:
                        row[name] = _texts(item[name], limit, hidden=hidden)
                filled = [v if k == 'number' else any(v.values()) for k, v in row.items()]
                if not any(filled):
                    continue
                if shown and not all(filled):
                    raise ValidationError(_("Finish the row or remove it before putting the page live."))
                out['items'].append(row)
            if shown and not out['items']:
                raise ValidationError(_("Add an item to each section you show, or hide it."))
        elif key == 'gallery':
            out.update(_options(block, {'look': GALLERY}))
            old = {p['image'] for p in previous['blocks'][key]['photos']} if previous else set()
            photos = _list(block['photos'], ITEM_LIMITS[key])
            out['photos'] = []
            for photo in photos:
                _exact(photo, {'image', 'alt'})
                image = photo['image']
                # Reordering or changing a description does not require re-encoding.
                if not isinstance(image, str) or image not in old:
                    image = _picture(image, (1280, 1280), None)
                if not image:
                    raise ValueError
                out['photos'].append(dict(image=image, alt=_texts(photo['alt'], PHOTO_ALT_LIMIT, hidden=hidden)))
            if shown and not photos:
                raise ValidationError(_("Add a photo or hide the photo section."))
        elif key == 'video':
            out['url'] = ''
            if block['url'] != '':
                service, code = video_id(block['url'])
                out['url'] = ('https://youtu.be/' if service == 'youtube' else 'https://vimeo.com/') + code
            elif shown:
                raise ValidationError(_("Add a YouTube or Vimeo link or hide the video."))
    return result


def checked(values, previous=None, publish=False):
    """Reject partial payloads, including hidden content. Only reuse trusted snapshots."""
    try:
        _exact(values, defaults())
        previous = upgrade(previous)
        result = _options(values, OPTIONS)
        for key in ('main', 'button', 'background'):
            result[key] = _hex(values[key])
        for key in ('menu', 'bands', 'mark_new'):
            if type(values[key]) is not bool:
                raise ValueError
            result[key] = values[key]
        for key, allowed in (('facts', FACTS), ('filters', FILTERS), ('order', SECTIONS)):
            items = _list(values[key], len(allowed))
            if any(i not in allowed for i in items) or len(set(items)) != len(items):
                raise ValueError
            result[key] = items
        order = result['order']
        if ('roles' not in order or order[-1] != 'footer' or 'notice' in order[1:]):
            raise ValueError
        for key, limit in TEXT_LIMITS.items():
            section = 'about' if key.startswith('about') else 'roles' if key in ('roles_title', 'empty') else 'banner'
            # Only grandfather visible P5 words. Showing a hidden translation
            # must still require English, even if its text hasn't changed.
            prior = previous.get(key) if previous and key in OLD_KEYS and section in previous['order'] else None
            result[key] = _texts(values[key], limit, previous=prior, hidden=section not in order)
        result['links'] = [link for row in _list(values['links'], 3) if (link := _link(row))]
        _exact(values['social'], SOCIAL)
        result['social'] = {}
        for key, url in values['social'].items():
            if url != '' and not ('.' + _secure_url(url).hostname).endswith('.' + key + '.com'):
                raise ValueError
            result['social'][key] = url
        styles = values['styles']
        if not isinstance(styles, dict) or styles.keys() - set(STYLABLE):
            raise ValueError
        result['styles'] = {}
        for key, style in styles.items():
            _exact(style, STYLE)
            result['styles'][key] = dict(_options(style, STYLE_OPTIONS), colour=_hex(style['colour']))
        result['blocks'] = _blocks(values, previous, publish)
        for key, size in IMAGES.items():
            result[key] = _picture(values[key], size, previous and previous[key])
        pictures = [result[k] for k in IMAGES] + [p['image'] for p in result['blocks']['gallery']['photos']]
        # Canonical WebP data URLs. Count raw bytes without decoding each image again.
        payloads = (p.partition(',')[2] for p in pictures if p)
        if sum(len(p) // 4 * 3 - p.count('=') for p in payloads) >= TOTAL_BYTES:
            raise ValidationError(_("Use smaller pictures. Together they must be under 6 MB."))
    except (TypeError, ValueError, KeyError) as exc:
        raise ValidationError(_("Check the page choices. Use plain text, secure links starting with https:// and PNG, JPG or WebP images up to 5 MB.")) from exc
    if publish:
        palettes = [colour_tokens(result)] + [section_tokens(result, k) for k in order if k in STYLABLE]
        if any(contrast(tokens[a], tokens[b]) < 4.5 for tokens in palettes for a, b in CONTRAST_PAIRS):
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


def section_tokens(values, key):
    style = values['styles'].get(key, STYLE)
    kind = style['bg']
    if kind == 'page' and values['bands'] and values['order'].index(key) % 2:
        kind = 'tint'
    tokens = colour_tokens(values)
    if kind == 'page':
        return tokens
    tint = '#' + ''.join('%02x' % round(.09 * int(values['main'][i:i + 2], 16) + .91 * 255)
                         for i in (1, 3, 5))
    bg = dict(white='#ffffff', tint=tint, main=values['main'], dark=tokens['dark'],
              own=style['colour'])[kind]
    text = ink(bg)
    main = values['main'] if contrast(values['main'], bg) >= 4.5 else text
    button = values['button'] if contrast(values['button'], bg) >= 3 else text
    tokens.update(bg=bg, ink=text, main=main, button=button)
    tokens.update({'on-main': ink(main), 'on-button': ink(button)})
    return tokens


def _css(tokens):
    return ';'.join('--pc-%s:%s' % item for item in tokens.items())


def present(values, lang):
    """No user text, file data or links enter a style declaration."""
    if not values:
        return False
    values = upgrade(values)
    language = (lang or 'en')[:2]

    def local(text):
        return text.get(language) or text.get('en') or ''

    result = dict(values)
    for key in TEXT_LIMITS:
        result[key] = local(values[key])
    result['links'] = [dict(label=local(link['label']), url=link['url']) for link in values['links']]
    result['networks'] = [(label, values['social'][k]) for k, label in SOCIAL.items() if values['social'][k]]
    result['blocks'] = {}
    for key, block in values['blocks'].items():
        out = result['blocks'][key] = dict(block)
        for name in BLOCK_FIELDS.get(key, {}):
            out[name] = local(block[name])
        if key in ITEM_FIELDS:
            out['items'] = [{k: v if k == 'number' else local(v) for k, v in item.items()}
                            for item in block['items']]
        if key == 'gallery':
            out['photos'] = [dict(image=p['image'], alt=local(p['alt'])) for p in block['photos']]
        if key == 'video':
            out['player'], out['code'] = video_id(block['url']) if block['url'] else ('', '')
    result['show_about'] = 'about' in values['order'] and bool(
        result['about_title'] or result['about'] or (values['photo'] and values['about_side'] != 'none'))
    tokens = dict(colour_tokens(values), radius=CORNERS[values['corners']], font='PBC' + values['font'])
    tokens['button-radius'] = '999px' if values['buttons'] == 'pill' else tokens['radius']
    result['style'] = _css(tokens)
    result['section_css'] = {}
    result['section_class'] = {}
    for key in values['order']:
        if key in STYLABLE:
            style = values['styles'].get(key, STYLE)
            result['section_css'][key] = _css(section_tokens(values, key))
            head = values['head'] if style['head'] == 'page' else style['head']
            gap = values['gap'] if style['gap'] == 'page' else style['gap']
            result['section_class'][key] = 'pc-section pc-%s pc-align-%s pc-head-%s pc-gap-%s' % (
                key, style['align'], head, gap)
    return result


class PoolLimit(models.TransientModel):
    """A short-lived, cross-worker limit. No raw addresses or public model access."""
    _name = 'pb.hiring.pool.limit'
    _description = 'Careers page submission limit'

    _transient_max_hours = 25  # keep a full rolling day between vacuum runs
    fingerprint = fields.Char(required=True)
    hits = fields.Json()
    _address = models.Constraint('unique(fingerprint)', 'We could not take your CV just now. Please try again later.')

    @api.model
    def _next_hits(self, kind, hits, now):
        seconds, maximum = {'company': (86400, 200), 'ip': (3600, 5), 'email': (86400, 3)}[kind]
        recent = [stamp for stamp in hits if stamp > now - seconds]
        waiting = kind != 'company' and recent and now - recent[-1] < 30
        if waiting or len(recent) >= maximum:
            if kind == 'company':
                raise ValidationError(_("We cannot take more CVs today. Please try again tomorrow."))
            raise ValidationError(_("We could not take your CV just now. Please try again later."))
        return recent + [now]

    @api.model
    def _claim(self, company_id, address, email, receipt=None):
        # Count tagged aliases together without changing the applicant's email.
        local, _separator, domain = email.lower().rpartition('@')
        mailbox = local.partition('+')[0] + '@' + domain
        keys = [('company', ''), ('ip', address), ('email', mailbox)]
        if receipt:
            # Two concurrent requests may both have read the pre-submit session.
            # The second must see the first receipt before it uses any quota.
            keys.insert(0, ('receipt', receipt))
        # Lock in a consistent order across workers. If any quota is full,
        # undo the receipt and all quotas. The caller also rolls them back if
        # creating the applicant or storing the file fails.
        with self.env.cr.savepoint(flush=False):
            now = unix_time()
            for kind, value in keys:
                key = hashlib.sha256(f'{company_id}:{kind}:{value}'.encode()).hexdigest()
                self.env.cr.execute("""
                    INSERT INTO pb_hiring_pool_limit (fingerprint, create_date, write_date)
                    VALUES (%s, NOW() AT TIME ZONE 'UTC', NOW() AT TIME ZONE 'UTC')
                    ON CONFLICT (fingerprint) DO UPDATE SET write_date = EXCLUDED.write_date
                    RETURNING id, hits
                """, [key])
                row_id, hits = self.env.cr.fetchone()
                if kind == 'receipt':
                    if hits and now - hits[-1] < 30:
                        return False
                    updated = [now]
                else:
                    updated = self._next_hits(kind, hits or [], now)
                self.env.cr.execute("UPDATE pb_hiring_pool_limit SET hits = %s::jsonb WHERE id = %s",
                                    [json.dumps(updated), row_id])
        return True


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

    def _careers_menu_available(self):
        """Sites with their own header can opt out of the extra menu."""
        return True

    def _careers_rows(self, company, draft=False, latest=False):
        # Private snapshots, always restricted to the current company or website.
        return self.env['pb.hiring.careers.version'].sudo().search(
            [('company_id', '=', company.id), ('draft', '=', draft)], limit=1 if draft or latest else 12)

    def _careers_staff(self, company):
        member = self.env.user
        return (member._is_internal() and company.id in member.company_ids.ids
                and any(member.has_group(group) for group in ALL_GROUPS))

    def _careers_can_design(self, company):
        return self._careers_staff(company) and self._can_write()

    def _careers_page(self, company, lang, preview=False):
        preview = preview and self._careers_staff(company)
        row = self._careers_rows(company, draft=preview, latest=True)
        if not row or row.original:
            return False
        # Only a real draft disables sending and carries the flag to other pages.
        content = upgrade(row.content, self._careers_defaults())
        return dict(present(content, lang), preview=preview)

    @api.model
    def careers_editor(self):
        self._require_write()
        company = self.env.company
        draft = self._careers_rows(company, True)
        versions = self._careers_rows(company)
        current = versions[:1]
        starting = self._careers_defaults()
        saved = upgrade(draft.content, starting)
        live = upgrade(current.content, starting)
        return {
            **editor_choices(), 'menu_available': self._careers_menu_available(),
            'sort_labels': {'usual': _('Usual order'), 'newest': _('Newest first'),
                            'team': _('By team'), 'place': _('By place')},
            # Relative to the signed-in origin, including private clone ports.
            'preview_url': '/jobs?careers_preview=1',
            'unpublished': bool(draft and (not current or saved != (starting if current.original else live))),
            'company': company.name, 'company_id': company.id,
            'revision': [draft.id or 0, current.id or 0],
            'values': saved or live or starting,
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
            snapshot = upgrade(target.content, self._careers_defaults())
            content = checked(snapshot, snapshot, publish=True) if snapshot else {}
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
