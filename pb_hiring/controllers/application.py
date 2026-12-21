"""Tenant-scoped application forms: the page is drawn from the ROLE's own form
(RECRUIT P2), in the language of the page, and the server re-checks every
answer the page sends — files included — before a candidate exists.

The page keeps a root `<main class="pb-apply">` because the Rize site frame
(`rize_website.rz_application`) replaces exactly that node with its shell.
"""
import base64
from datetime import date, timedelta
import functools
import hashlib
import json
import re
import secrets
import time
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from markupsafe import Markup

from odoo import fields, http
from odoo.http import request
from odoo.tools import email_normalize
from odoo.tools.misc import format_date
from odoo.modules.module import get_module_path
from odoo.exceptions import UserError, ValidationError
from ..models.careers_look import checked, present
from odoo.addons.website_hr_recruitment.controllers.main import WebsiteHrRecruitment
from ..models.form_seed_i18n import FORM_I18N
from ..models.forms_p2 import (CONSENT_EN, COUNTRY_LANG, FILE_KINDS, FORM_LANGS, HARD_MAX_MB,
                               LANG_WORDS, _check_file, _phone, _raw, lang_word)
from ..models.channels_p7 import utm_record


def _new_badge(posted, today, pc):
    return bool(posted and 0 <= (today - posted).days <= 7
                and (not pc or (pc['mark_new'] and 'date' in pc['facts'])))


def clean_url(value):
    try:
        parts = urlsplit(value or '')
        if parts.scheme not in ('https', 'http'):
            return ''
        # Do not retain arbitrary URL tokens or fragments in candidate records.
        query = urlencode([(k, v[:200]) for k, v in parse_qsl(parts.query) if k.startswith('utm_')])
        return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ''))[:2000]
    except ValueError:
        return ''


@functools.lru_cache(maxsize=1)
def _icon_paths():
    """The Lucide paths of the ONE icon registry (pb_import_kit's `IC`), read
    once, so the public page draws the same icons as the product."""
    path = get_module_path('pb_import_kit')
    out = {}
    if not path:
        return out
    try:
        with open(path + '/static/src/js/import_icons.js', encoding='utf-8') as f:
            for m in re.finditer(r"^\s+(\w+):\s*'(.*)',\s*$", f.read(), re.M):
                out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out


def ic(name, size=16):
    paths = _icon_paths()
    return Markup(
        '<svg width="%s" height="%s" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
    ) % (size, size, Markup(paths.get(name) or paths.get('check') or ''))


def chrome(env):
    """Every sentence of the page that is not the talent lead's own words, in
    the page's language (`.po`: vi_VN and id_ID)."""
    _t = env._
    return {
        'back': _t('All open roles'),
        'lede': _t('A meaningful next step starts with a conversation.'),
        'progress': _t('{n} of {m} answered'),
        'required': _t('Required'),
        'optional': _t('Optional'),
        'drop': _t('Drop your file here, or choose one'),
        'drop_change': _t('Choose a different file'),
        'or': _t('or'),
        'upload_file': _t('Upload a file'),
        'paste_link': _t('Paste a link'),
        'choose_country': _t('Choose your country'),
        'choose_one': _t('Choose one'),
        'yes': _t('Yes'),
        'no': _t('No'),
        'send': _t('Send my application'),
        'sending': _t('Sending…'),
        'reassure': _t('Only the hiring team for this role sees your application.'),
        'preview_banner': _t('Preview — nothing is sent from this page.'),
        'english_mark': _t('(English)'),
        'words': _t('{n} words'),
        'phone_hint': _t('Include the country code, like +{code}.'),
        'err_email': _t('Enter an email address like name@example.com.'),
        'err_url': _t('Paste a full link that starts with https://'),
        'err_big': _t('This file is larger than {mb} MB. Choose a smaller file.'),
        'err_kind': _t('This kind of file cannot be sent here.'),
        'err_words': _t('Write between {min} and {max} words. You have {n}.'),
        'summary_one': _t('One answer needs a look before you send.'),
        'summary_many': _t('{n} answers need a look before you send.'),
        'files_again': _t('Files are not kept when a send fails — please choose them again.'),
        'done_eyebrow': _t('Application received'),
        'next_title': _t('What happens next'),
        'next_1': _t('A person on the hiring team reads every application, usually within two weeks.'),
        'next_2': _t('If your experience fits the role, they contact you to arrange a first conversation.'),
        'other_roles': _t('See other open roles'),
        'lang_label': _t('Language'),
        'form_title': _t('Your application'),
    }


class HiringApplications(WebsiteHrRecruitment):
    def _pb_hiring_public_job(self, job):
        # The rule lives on hr.job so the careers page can ask it too.
        job = job.sudo().exists()
        return job if job.pb_hiring_accepts_applications(request.website) else None

    def _pb_hiring_touch(self, kwargs):
        touch = {key: str(kwargs.get('utm_' + key) or '')[:200] for key in ('source', 'medium', 'campaign', 'term', 'content')}
        touch.update({'referrer': clean_url(request.httprequest.referrer),
                      'landing_url': clean_url(request.httprequest.url),
                      'at': fields.Datetime.to_string(fields.Datetime.now())})
        stored = request.session.get('pb_hiring_attribution') or {}
        if not stored:
            stored['first'] = touch
        if any(touch[k] for k in ('source', 'medium', 'campaign')) or not stored.get('latest'):
            stored['latest'] = touch
        request.session['pb_hiring_attribution'] = stored
        return stored

    def _prepare_look(self, page):
        return page

    @http.route('/hiring/careers/sample', type='jsonrpc', auth='user', website=True, sitemap=False)
    def careers_sample(self, company_id, values, language):
        """Render the very same list and styles, with two examples and no writes."""
        request.env['pb.hiring']._require_write()
        if request.env.company.id != company_id or request.website.company_id.id != company_id:
            raise ValidationError(request.env._("Open the website for this company to see the preview."))
        lang = {'vi': 'vi_VN', 'id': 'id_ID'}.get(language, 'en_US')
        request.update_context(lang=lang)
        env = request.env
        draft = env['pb.hiring']._careers_rows(env.company, draft=True)
        previous = draft.content or env['pb.hiring']._careers_rows(env.company, latest=True).content
        pc = self._prepare_look(present(checked(values, previous), lang))
        pc.update(preview=True, sample=True)
        rows = [
            dict(title=env._("Shop assistant"), team=env._("Sales"), type=env._("Full time"),
                 place=env._("City centre"), date=env._("Today"), url='#'),
            dict(title=env._("Designer"), team=env._("Design"), type=env._("Part time"),
                 place=env._("Anywhere"), date=env._("Yesterday"), url='#'),
        ]
        for row in rows:
            row['is_new'] = pc['mark_new'] and 'date' in pc['facts']
        self._sort_rows(pc, rows)
        self._sample_blocks(pc)
        self._prepare_pool(pc)
        return self._render_sample(pc, rows)

    @staticmethod
    def _sort_rows(pc, rows):
        # 'usual' preserves the website search result, including relevance.
        if pc['sort'] == 'newest':
            rows.sort(key=lambda r: r.get('posted') or date.min, reverse=True)
        elif pc['sort'] in ('team', 'place'):
            rows.sort(key=lambda r: r[pc['sort']].casefold())
        if pc['layout'] == 'teams':
            rows.sort(key=lambda r: r['team'].casefold())

    @staticmethod
    def _sample_blocks(pc):
        # Populate only empty, enabled sections in the inert sample, after validation.
        _t = request.env._
        examples = {
            'notice': dict(text=_t('We are hiring.')),
            'stats': dict(items=[dict(number='12', label=_t('Teams')), dict(number='3', label=_t('Offices'))]),
            'benefits': dict(title=_t('Why join us'), items=[
                dict(title=_t('Time to learn'), text=_t('Choose a course each year.'))]),
            'gallery': dict(title=_t('Life here'), photos=[
                dict(image='/website_hr_recruitment/static/src/img/job_image_%s.jpg' % i, alt='')
                for i in range(1, 6)]),
            'quotes': dict(title=_t('What our people say'), items=[
                dict(quote=_t('I learn something new every day.'), who=_t('A team member'))]),
            'video': dict(title=_t('A day with our team')),
            'steps': dict(title=_t('How we hire'), items=[
                dict(title=_t('Apply'), text=_t('Send us your CV.'))]),
            'places': dict(title=_t('Where we work'), items=[
                dict(title=_t('Head office'), text=_t('City centre'))]),
            'faq': dict(title=_t('Questions and answers'), items=[
                dict(q=_t('Can I apply for two roles?'), a=_t('Yes. Send an application for each role.'))]),
        }
        # Empty optional sections still need a clickable target in the sample.
        if 'about' in pc['order'] and not pc['show_about']:
            pc.update(show_about=True, about=_t('Meet our team.'))
        if not pc['links'] and not pc['networks']:
            pc['links'] = [dict(label=_t('Our website'), url='#')]
        for key in pc['order']:
            for field, sample in examples.get(key, {}).items():
                if not pc['blocks'][key][field]:
                    pc['blocks'][key][field] = sample

    def _render_sample(self, pc, rows):
        env = request.env
        return str(env['ir.ui.view']._render_template('pb_hiring.careers_list', {
            'pc': pc, 'rows': rows, 'pager': {}, 'legacy': {},
            'choices': {k: [row[k] for row in rows] for k in ('place', 'team', 'type')},
            'picked': dict.fromkeys(pc['filters'], ''),
            'labels': {'team': env._('Team'), 'place': env._('Place'), 'type': env._('Job type')},
        }))

    def _careers(self):
        website = request.website
        preview = request.httprequest.args.get('careers_preview') == '1'
        page = request.env['pb.hiring']._careers_page(website.company_id, request.env.lang, preview)
        return self._prepare_look(page) if page else False

    def _careers_response(self, response, page):
        # Both the original and branded lists use the recruitment index.
        if (getattr(response, 'template', None) in ('website_hr_recruitment.index', 'pb_hiring.careers_list')
                and request.env['pb.hiring']._careers_can_design(request.website.company_id)):
            response.qcontext['careers_edit_url'] = '/bizapp/action-%s?careers_company=%s' % (
                request.env.ref('pb_hiring.action_pb_hiring_careers').id, request.website.company_id.id)
            response.headers['Cache-Control'] = 'private, no-store'
        if page and (page['preview'] or 'pool_token' in page):
            response.headers['Cache-Control'] = 'private, no-store'
        if page and page['preview']:
            response.headers['X-Robots-Tag'] = 'noindex, nofollow'
        return response

    @staticmethod
    def _legacy_filters(kwargs):
        legacy = {}
        for key in ('country_id', 'office_id', 'department_id', 'contract_type_id'):
            raw = str(kwargs.get(key, ''))
            if raw.isascii() and raw.isdigit() and len(raw) <= 10:
                legacy[key] = int(raw)
        return legacy

    @staticmethod
    def _legacy_jobs(jobs, legacy):
        for key, value in legacy.items():
            field = {'country_id': 'address_id.country_id', 'office_id': 'address_id'}.get(key, key)
            jobs = jobs.filtered_domain([(field, '=', value)])
        return jobs

    @http.route()
    def jobs(self, **kwargs):
        self._pb_hiring_touch(kwargs)
        pc = self._careers()
        if not pc:
            return self._careers_response(super().jobs(**kwargs), pc)
        self._prepare_pool(pc)
        site = request.website
        picked = {k: str(kwargs.get(k) or '').strip()[:150] for k in pc['filters']}
        search = picked.get('search')
        # Start with the website's own search and only read public details of
        # published roles that accept applications on this website.
        _count, details, _fuzzy = site._search_with_fuzzy(
            'jobs', search, limit=None, order='is_published desc, sequence, no_of_recruitment desc',
            options={'displayDescription': True, 'allowFuzzy': not kwargs.get('noFuzzy')})
        jobs, by_job = details[0].get('results', request.env['hr.job'])._pb_public_roles(site)
        # Old links use numeric keys. Keep them through search and paging.
        legacy = self._legacy_filters(kwargs)
        jobs = self._legacy_jobs(jobs, legacy)
        # Public place names only. Never pass requests to the template.
        places = request.env['pb.hiring.requisition'].sudo().browse([r.id for r in by_job.values()])._pb_public_places()
        rows = []
        today = fields.Date.context_today(site)
        for job in jobs:
            place = places.get(job.id) or job.address_id.city
            posted = job.published_date or (job.create_date and job.create_date.date())
            rows.append(dict(title=job.name, team=job.department_id.name or '',
                             type=job.contract_type_id.name or '', place=place or '',
                             is_new=_new_badge(posted, today, pc),
                             posted=job.published_date, date=format_date(request.env, job.published_date, date_format='d MMM yyyy')
                             if job.published_date else '', url=job.website_url))
        choices = {k: sorted({r[k] for r in rows if r[k]}) for k in ('place', 'team', 'type')}
        if picked.get('date') in ('7', '30'):
            since = today - timedelta(days=int(picked['date']))
            rows = [r for r in rows if r['posted'] and r['posted'] >= since]
        for key in choices:
            if picked.get(key):
                rows = [r for r in rows if r[key] == picked[key]]
        self._sort_rows(pc, rows)
        if kwargs.get('noFuzzy'):
            legacy['noFuzzy'] = '1'
        args = {**picked, **legacy}
        if pc['preview']:
            args['careers_preview'] = '1'
        step = pc['per_page'] or max(1, len(rows))
        pager = site.pager(url='/jobs', url_args=args, total=len(rows), page=kwargs.get('page', 1), step=step)
        start = pager['offset']
        response = request.render('pb_hiring.careers_list', {
            'pc': pc, 'rows': rows[start:start + step], 'pager': pager,
            'choices': choices, 'picked': picked, 'legacy': legacy,
            'labels': {'team': request.env._('Team'), 'place': request.env._('Place'),
                       'type': request.env._('Job type')},
        })
        return self._careers_response(response, pc)

    @http.route()
    def job(self, job, **kwargs):
        self._pb_hiring_touch(kwargs)
        response = super().job(job, **kwargs)
        if getattr(response, 'qcontext', None) is not None:
            pc = self._careers() if job.company_id == request.website.company_id else False
            response.qcontext['pc'] = pc
            return self._careers_response(response, pc)
        return response

    # ------------------------------------------------------------ the form
    def _pb_role_and_form(self, job):
        req = request.env['pb.hiring.requisition'].sudo().search(
            [('job_id', '=', job.id)], order='id desc', limit=1)
        form = req.pb_form_id if req else False
        if req and not form:
            form = req._pb_ensure_form()
        if not form:
            form = request.env['pb.hiring.form'].sudo()._default_template(job.company_id)
        return req, form

    def _pb_role_country(self, job, req):
        if req and req.pb_reach != 'one':
            return False
        return (req.country_id if req else False) or job.address_id.country_id or job.company_id.country_id

    # ------------------------------------------------------------ languages
    def _pb_frontend_langs(self):
        try:
            return {lg.code: lg for lg in request.website.language_ids}
        except Exception:               # noqa: BLE001 — no website, one language
            return {}

    def _pb_bare_path(self):
        path = request.httprequest.path
        codes = {lg.url_code for lg in request.env['res.lang'].sudo().search([('active', '=', True)])}
        parts = path.split('/')
        if len(parts) > 2 and parts[1] in codes:
            parts.pop(1)
        return '/'.join(parts) or '/'

    def _pb_lang_url(self, code, path=None):
        path = path or self._pb_bare_path()
        default = request.website.default_lang_id.code if request.website else 'en_US'
        if code == default:
            return path
        lang = request.env['res.lang'].sudo().search([('code', '=', code)], limit=1)
        return '/%s%s' % (lang.url_code or code, path)

    def _pb_pills(self, form):
        site = self._pb_frontend_langs()
        cur = request.env.lang
        out = []
        for code in form._pb_langs():
            if code in site:
                qs = request.httprequest.query_string.decode()
                url = self._pb_lang_url(code) + ('?' + qs if qs else '')
                out.append({'code': code, 'label': LANG_WORDS.get(code, code),
                            'url': url, 'on': code == cur})
        return out if len(out) > 1 else []

    # ------------------------------------------------------------ the GET
    @http.route()
    def jobs_apply(self, job, **kwargs):
        job = self._pb_hiring_public_job(job)
        if not job:
            return request.not_found()
        req, form = self._pb_role_and_form(job)
        # First visit, no language chosen yet: the role's market picks it.
        if not request.httprequest.cookies.get('frontend_lang') and request.website:
            default = request.website.default_lang_id.code
            country = self._pb_role_country(job, req)
            want = COUNTRY_LANG.get(country.code if country else '')
            if want and request.env.lang == default and want != default \
                    and want in self._pb_frontend_langs() and form and want in form._pb_langs():
                qs = request.httprequest.query_string.decode()
                return request.redirect(self._pb_lang_url(want) + ('?' + qs if qs else ''), code=302, local=True)
        self._pb_hiring_touch(kwargs)
        request.session['pb_application_opened'] = time.time()
        return self._pb_hiring_render(job, req, form)

    def _pb_fields(self, form, values, errors, preview, tx, currency, role_country):
        env = request.env
        _t = env._
        lang = env.lang
        missing = set()
        if preview and lang != 'en_US':
            for fname in ('label', 'help', 'placeholder', 'options'):
                for rid, raw in _raw(form.field_ids, fname).items():
                    if (raw.get('en_US') or '').strip() and lang not in raw:
                        missing.add((rid, fname))
        rows = []
        for fld in form.with_context(lang=lang).field_ids.sorted('sequence'):
            w = fld.widget
            need = bool(fld.required or fld.locked)
            label = fld.label or fld.key
            row = {
                'id': fld.id, 'key': fld.key, 'kind': fld.kind, 'widget': w,
                'label': label, 'help': fld.help or '', 'placeholder': fld.placeholder or '',
                'required': need, 'error': (errors or {}).get(fld.key) or '',
                'english': (fld.id, 'label') in missing,
                'value': (values or {}).get(fld.key, ''),
                'options': [(str(i), o) for i, o in enumerate(
                    [o for o in (fld.options or '').split('\n') if o.strip()])],
                'min_words': fld.min_words or 0, 'max_words': fld.max_words or 0,
            }
            if w in ('text', 'email', 'tel', 'url', 'textarea', 'number', 'date', 'money'):
                row['err_required'] = _t('Add your answer to “%s”.', label)
            elif w == 'country':
                row['err_required'] = _t('Choose the country you live in.')
            elif w in ('choice', 'yes_no'):
                row['err_required'] = _t('Choose an answer for “%s”.', label)
            elif w == 'multi':
                row['err_required'] = _t('Choose at least one answer for “%s”.', label)
                row['value'] = (values or {}).get(fld.key + '[]') or []
            elif w == 'consent':
                row['err_required'] = _t('Tick the box to agree before you send.')
                row['sentence'] = form.with_context(lang=lang)._pb_consent_sentence(form.company_id)
                row['english'] = preview and lang != 'en_US' and lang not in (
                    _raw(form, 'consent_text').get(form.id) or {})
            elif w in ('file', 'portfolio'):
                kinds, suffixes = fld._pb_accept()
                mb = min(fld.max_mb or 5, 15)
                row.update({
                    'accept': ','.join('.' + s for s in suffixes),
                    'suffixes': ','.join(suffixes), 'max_mb': mb,
                    'hint': _t('%(kinds)s · up to %(mb)s MB',
                               kinds=', '.join(FILE_KINDS[k][1] for k in kinds), mb=mb),
                    'mode': fld.portfolio_mode if w == 'portfolio' else 'file',
                    'link': (values or {}).get(fld.key + '_link', ''),
                })
                row['err_required'] = (_t('Choose a file for “%s”.', label) if row['mode'] == 'file'
                                       else _t('Paste a link for “%s”.', label) if row['mode'] == 'link'
                                       else _t('Upload a file or paste a link for “%s”.', label))
            if w == 'money':
                row['currency'] = currency
                row['suffix'] = _t('%s per month', currency) if currency else ''
            if w == 'textarea' and (row['min_words'] or row['max_words']):
                lo, hi = row['min_words'], row['max_words']
                row['words_hint'] = (_t('Between %(min)s and %(max)s words', min=lo, max=hi) if lo and hi
                                     else _t('At least %s words', lo) if lo else _t('At most %s words', hi))
            if w == 'country' and not row['value'] and role_country:
                row['value'] = str(role_country.id)
            rows.append(row)
        return rows

    def _pb_hiring_render(self, job, req=None, form=None, values=None, errors=None, done=False,
                          preview=False, applicant=None, top_error=None):
        if form is None:
            req, form = self._pb_role_and_form(job)
        env = request.env
        lang = env.lang
        company = form.company_id if form else job.company_id
        pc = self._careers() if company == request.website.company_id else False
        preview = preview or bool(pc and pc['preview'])
        role_country = self._pb_role_country(job, req) if job.id else (
            req.country_id if req and req.pb_reach == 'one' else False)
        currency = (req._pb_application_currency() if req and (req.country_id or req.pb_reach != 'one')
                    else (role_country and role_country.currency_id) or company.currency_id).name or ''
        tx = chrome(env)
        countries = env['res.country'].sudo().with_context(lang=lang).search([])
        countries = sorted(countries, key=lambda c: (c.name or '').lower())
        fields_ = self._pb_fields(form, values, errors, preview, tx, currency, role_country) if form else []
        n_errors = len([f for f in fields_ if f['error']])
        has_files = any(f['widget'] in ('file', 'portfolio') for f in fields_)
        action = '/hiring/apply/%s' % job.id if job.id and not preview else '#'
        if lang != (request.website.default_lang_id.code if request.website else 'en_US') and job.id and not preview:
            action = self._pb_lang_url(lang, action)
        summary = ''
        if n_errors:
            summary = tx['summary_one'] if n_errors == 1 else tx['summary_many'].replace('{n}', str(n_errors))
        done_title = done_line = next_3 = ''
        if done:
            # The whole name: the first word is the FAMILY name in Vietnamese
            # ("Cảm ơn bạn, Phạm." read as rude on the live page).
            who = ((applicant.partner_name if applicant else '') or '').strip()
            done_title = env._('Thank you, %s.', who) if who else env._('Thank you.')
            done_line = env._('Your application for %(role)s is with the %(brand)s hiring team.',
                              role=job.name or '', brand=company._hiring_brand())
            next_3 = (env._('Either way, you will hear from us. A confirmation is on its way to %s.',
                            applicant.email_from) if applicant and applicant.email_from
                      else env._('Either way, you will hear from us.'))
        response = request.render('pb_hiring.application_journey', {
            'pc': pc,
            'job': job, 'req': req, 'form': form, 'brand': company._hiring_brand(),
            'intro': tx['lede'],
            'values': values or {}, 'error': top_error, 'errors': errors or {},
            'summary': summary, 'files_again': tx['files_again'] if (n_errors and has_files) else '',
            'fields_': fields_, 'n_questions': len([f for f in fields_ if f['widget'] != 'consent']),
            'done': done, 'done_title': done_title, 'done_line': done_line, 'next_3': next_3,
            'preview': preview, 'pills': self._pb_pills(form) if form and not done else [],
            'tx': tx, 'ic': ic, 'countries': countries, 'currency': currency,
            'action': action, 'lang': lang, 'lang_word': lang_word(lang),
            'draft_key': 'pb_apply_%s_%s' % (job.id or 'preview', form.id if form else 0),
        })

        return self._careers_response(response, pc)

    # ------------------------------------------------------------ the POST
    @http.route('/hiring/apply/<int:job_id>', type='http', auth='public', website=True, methods=['POST'])
    def pb_hiring_apply_submit(self, job_id, **post):
        job = self._pb_hiring_public_job(request.env['hr.job'].browse(job_id))
        if not job:
            return request.not_found()
        req, form = self._pb_role_and_form(job)
        if not form:
            return request.not_found()
        httpreq = request.httprequest
        values = httpreq.form.to_dict(flat=True)
        for key in list(httpreq.form.keys()):
            if len(httpreq.form.getlist(key)) > 1:
                values[key + '[]'] = httpreq.form.getlist(key)
        for fld in form.field_ids:
            if fld.widget == 'multi':
                values[fld.key + '[]'] = httpreq.form.getlist(fld.key)
        lang = request.env.lang if request.env.lang in FORM_LANGS else 'en_US'
        try:
            self._check_submission(post, request.session.get('pb_application_opened'))
        except UserError as err:
            return self._pb_hiring_render(job, req, form, values, top_error=str(err))
        currency = (req._pb_application_currency() if req else job.company_id.currency_id).name or ''
        page_form = form.with_context(lang=lang)
        clean, answers, uploads, errors = page_form._pb_check(httpreq.form, httpreq.files,
                                                              {'currency': currency})
        if errors:
            return self._pb_hiring_render(job, req, form, values, errors=errors)
        attribution = request.session.get('pb_hiring_attribution') or {}
        extra = {'pb_first_touch': attribution.get('first', {}),
                 'pb_application_touch': attribution.get('latest', {})}
        for key in ('source', 'medium', 'campaign'):
            name = attribution.get('latest', {}).get(key)
            if name:
                # RECRUIT P7: case-insensitive, the seeded row first — never a
                # second `linkedin` beside `LinkedIn`.
                rec = utm_record(request.env, 'utm.' + key, name)
                if rec:
                    extra[key + '_id'] = rec.id
        if not extra.get('source_id'):
            extra['source_id'] = utm_record(request.env, 'utm.source', 'Careers page').id
        if extra.get('source_id'):
            channel = request.env['pb.hiring.channel'].sudo()._for_source(
                job.company_id, request.env['utm.source'].sudo().browse(extra['source_id']))
            if channel:
                extra['pb_channel_id'] = channel.id
        with request.env.cr.savepoint():
            applicant = form._pb_make_applicant(job, req, clean, answers, uploads, lang, extra)
        request.session['pb_application_last'] = time.time()
        return self._pb_hiring_render(job, req, form, done=True, applicant=applicant)

    def _pool_fields(self):
        # Read just this site's default consent and CV policy. A preview must
        # never seed templates or write anything in the visitor's company.
        company = request.website.company_id
        forms = request.env['pb.hiring.form'].sudo()
        form = forms.search([('company_id', '=', company.id), ('is_template', '=', True),
                             ('is_default', '=', True)], limit=1)
        if not form or not form.consent_text:
            sentence = FORM_I18N.get(CONSENT_EN, {}).get(request.env.lang, CONSENT_EN)
            consent = forms.new({'company_id': company.id, 'consent_text': sentence})
        else:
            consent = form
        cv = form.field_ids.filtered(lambda f: f.kind == 'cv')[:1]
        if not cv:
            cv = forms.env['pb.hiring.form.field'].new({'kind': 'cv', 'file_kinds': 'pdf,doc', 'max_mb': 5})
        return consent, cv

    def _prepare_pool(self, pc):
        if not pc or 'pool' not in pc['order']:
            return
        form, cv = self._pool_fields()
        kinds, suffixes = cv._pb_accept()
        pc['consent'] = form._pb_consent_sentence(form.company_id)
        pc['accept'] = ','.join('.' + s for s in suffixes)
        pc['hint'] = request.env._('%(kinds)s · up to %(mb)s MB',
                                   kinds=', '.join(FILE_KINDS[k][1] for k in kinds),
                                   mb=min(cv.max_mb or 5, HARD_MAX_MB))
        pc['pool_action'] = '#'
        if not pc['preview']:
            site = request.website
            scope = [site.id, site.company_id.id]
            opened = request.session.get('pb_pool_opened') or {}
            if request.httprequest.method == 'GET':
                opened = dict(scope=scope, time=time.time(), token=(
                    opened.get('token') if opened.get('scope') == scope else secrets.token_urlsafe(24)))
                request.session['pb_pool_opened'] = opened
            pc['pool_token'] = opened.get('token', '') if opened.get('scope') == scope else ''
            pc['pool_action'] = self._pb_lang_url(request.env.lang, '/hiring/pool') + '#pool'

    def _check_submission(self, post, opened, pool=False, retry=False):
        if post.get('company_website') or not opened:
            if pool:
                raise UserError(request.env._('Please open the careers page again and send your CV once more.'))
            raise UserError(request.env._('Please open the application form and try again.'))
        if not retry and time.time() - request.session.get('pb_application_last', 0) < 30:
            if pool:
                raise UserError(request.env._('We could not take your CV just now. Please try again later.'))
            raise UserError(request.env._('Your application is being processed. Please wait a moment before trying again.'))

    @http.route('/hiring/pool', type='http', auth='public', website=True, methods=['POST'], csrf=True)
    def pb_hiring_pool_submit(self, **post):
        site = request.website
        env = request.env
        pc = self._careers()
        if (not pc or pc['preview'] or 'pool' not in pc['order'] or post.get('careers_preview')
                or request.httprequest.args.get('careers_preview')):
            return request.not_found()
        opened = request.session.get('pb_pool_opened') or {}
        data = request.httprequest.form
        scope = [site.id, site.company_id.id]
        token = data.get('pool_token')
        last = request.session.get('pb_pool_retry') or {}
        retry = last.get('scope') == scope and 0 <= time.time() - last['time'] < 30
        valid = token and ((opened.get('scope') == scope and token == opened.get('token') and opened.get('time'))
                           or (retry and token == last['token']))
        clean = {}
        try:
            self._check_submission(data, valid, pool=True, retry=retry)
            form, cv = self._pool_fields()
            company = form.company_id
            clean = {k: data.get(k, '').strip() for k in ('name', 'email', 'phone', 'message')}
            if (not clean['name'] or any(len(clean[k]) > limit or '\x00' in clean[k]
                    for k, limit in [('name', 150), ('email', 254), ('phone', 50), ('message', 2000)])):
                raise UserError(env._('Check your name and contact details.'))
            email = email_normalize(clean['email'])
            if not email:
                raise UserError(env._('Enter an email address like name@example.com.'))
            if clean['phone'] and _phone(clean['phone'], False) is False:
                raise UserError(env._('This does not look like a phone number.'))
            if data.get('consent') != '1' or not form._pb_consent_sentence(company):
                raise UserError(env._('Tick the box to agree before you send.'))
            files = request.httprequest.files.getlist('cv')
            if len(files) != 1 or not files[0].filename:
                raise UserError(env._('Choose one CV file.'))
            problem, blob, mime = _check_file(env, cv, files[0])
            if problem:
                raise UserError(problem)
            # Match the submitted fields and actual file, not just the email.
            # The random form token scopes this digest to one browser session.
            nonce = last['token'] if retry else token
            signature = hashlib.sha256(json.dumps([nonce, clean, files[0].filename]).encode())
            signature.update(blob)
            receipt = signature.hexdigest()
            thanks = self._pb_lang_url(env.lang, '/hiring/pool/thanks')
            if retry:
                if receipt == last['receipt']:
                    return request.redirect(thanks, code=303, local=True)
                raise UserError(env._('We could not take your CV just now. Please try again later.'))
            with env.cr.savepoint():
                # Only reserve this validated submission for the current website.
                limits = env['pb.hiring.pool.limit'].sudo()
                if limits._claim(company.id, request.httprequest.remote_addr, email, receipt):
                    self._save_pool_cv(company, form, clean, files[0].filename[:200], blob, mime)
        except UserError as error:
            response = self.jobs()
            response.qcontext['pc'].update(pool_error=str(error), entered=clean)
            if not valid:
                response.status_code = 400
            response.headers['Cache-Control'] = 'private, no-store'
            return response
        now = time.time()
        request.session['pb_application_last'] = now
        request.session.pop('pb_pool_opened', None)
        # The receipt holds no applicant data and cannot cross website boundaries.
        request.session['pb_pool_received'] = scope
        request.session['pb_pool_retry'] = dict(scope=scope, token=token, receipt=receipt, time=now)
        return request.redirect(thanks, code=303, local=True)

    @http.route('/hiring/pool/thanks', type='http', auth='public', website=True, methods=['GET'], sitemap=False)
    def pb_hiring_pool_thanks(self, **kw):
        site = request.website
        company = site.company_id
        if request.session.get('pb_pool_received') != [site.id, company.id]:
            return request.redirect('/jobs', local=True)
        env = request.env
        pc = self._careers()
        if not pc or pc['preview'] or 'pool' not in pc['order']:
            return request.redirect('/jobs', local=True)
        response = request.render('pb_hiring.application_journey', {
            'pc': pc, 'job': SimpleNamespace(name=pc['blocks']['pool']['title']),
            'brand': company._hiring_brand(), 'intro': '', 'done': True, 'preview': False,
            'pills': [], 'lang': env.lang, 'draft_key': '', 'tx': chrome(env), 'ic': ic,
            'done_title': env._('Thank you.'),
            'done_line': env._('The hiring team has your CV. They can contact you when a role fits.'),
            'next_3': '',
        })
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    def _save_pool_cv(self, company, form, clean, filename, blob, mime):
        env = request.env
        attribution = request.session.get('pb_hiring_attribution') or {}
        # Only the validated public fields and website company can enter the
        # role-free applicant and its private attachment. No receipt email.
        applicants = env['hr.applicant'].sudo().with_context(
            {}, lang=env.lang, tracking_disable=True, mail_create_nosubscribe=True,
            mail_notify_force_send=False).with_company(company)
        source = utm_record(env, 'utm.source', 'Careers page')
        channel = env['pb.hiring.channel']._for_source(company, source)
        # Link the website company's active pool on creation so the standard
        # talent link is set without running a recruiter's screening decision.
        pool = applicants.env['hr.talent.pool']._pb_company_pool(company)
        applicant = applicants.create({
            'company_id': company.id, 'job_id': False, 'department_id': False, 'user_id': False,
            'talent_pool_ids': [(4, pool.id)],
            'partner_name': clean['name'], 'email_from': clean['email'], 'partner_phone': clean['phone'],
            'pb_motivation': clean['message'], 'source_id': source.id, 'pb_channel_id': channel.id,
            'pb_first_touch': attribution.get('first', {}), 'pb_application_touch': attribution.get('latest', {}),
            'pb_lang': env.lang if env.lang in FORM_LANGS else 'en_US',
            'pb_consent_on': fields.Datetime.now(), 'pb_consent_text': form._pb_consent_sentence(company),
            'pb_form_answers': dict(clean, cv={'files': [filename]}),
        })
        applicant.env['ir.attachment'].create({
            'name': filename, 'datas': base64.b64encode(blob), 'mimetype': mime, 'public': False,
            'res_model': 'hr.applicant', 'res_id': applicant.id, 'pb_form_key': 'cv'})
        duplicate = applicant._pb_find_duplicate()
        if duplicate:
            applicant.write({'pb_possible_duplicate_id': duplicate.id})

    # ------------------------------------------------------------ preview
    @http.route('/hiring/preview/<int:form_id>', type='http', auth='user', website=True,
                methods=['GET'], multilang=False, sitemap=False)
    def pb_hiring_preview(self, form_id, lang=None, **kw):
        """The builder's live preview: the real page, in the language being
        edited, with sending switched off. For the hiring team only."""
        if not request.env['pb.hiring']._can_recruit():
            return request.not_found()
        form = request.env['pb.hiring.form'].sudo().with_context(active_test=False).browse(form_id).exists()
        if not form or form.company_id.id not in request.env.user.company_ids.ids:
            return request.not_found()
        installed = request.env['pb.hiring.form']._pb_installed_langs()
        if lang in FORM_LANGS and lang in installed:
            request.update_context(lang=lang)
        req = form.requisition_id
        job = req.job_id if req and req.job_id else request.env['hr.job'].sudo().new(
            {'name': req.title if req else form.with_context(lang=request.env.lang).name,
             'company_id': form.company_id.id})
        return self._pb_hiring_render(job, req, form, preview=True)
