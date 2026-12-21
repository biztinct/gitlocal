# -*- coding: utf-8 -*-
"""Rize careers list — /jobs with faceted filters.

The stock list (website_hr_recruitment) filters by office address only and,
on a first visit, silently narrows the list to the visitor's own country by
GeoIP — a candidate in Singapore looking at a Vietnam role never sees it. Rize
roles are placed by their hiring request's market, mostly carry no office or
job type, and should always open on every role. So this page owns its list:

- search      the stock fuzzy job search (same as before)
- team        hr.department, or "none"
- where       market country code: hiring request country, else office, else company
- type        hr.contract.type
- posted      7 / 30 (days)
- sort        "new" (newest first) / "az"; default keeps the stock order

Each facet counts with the OTHER facets applied (standard faceted search), and
a facet with fewer than two choices is not offered at all — a filter with one
option is noise. pb_hiring's attribution touch still runs first.
"""
from datetime import date
from types import SimpleNamespace
from urllib.parse import quote, urlencode

from odoo import fields, http
from odoo.http import request
from odoo.tools import html2plaintext
from odoo.tools.misc import format_date

from odoo.addons.pb_hiring.controllers.application import HiringApplications

PER_PAGE = 20
FACETS = ('team', 'where', 'type', 'posted')


def _posted_label(d, today):
    if not d:
        return ''
    days = (today - d).days
    if days <= 0:
        return request.env._('Posted today')
    if days == 1:
        return request.env._('Posted yesterday')
    if days < 14:
        return request.env._('Posted %d days ago', days)
    if days < 60:
        return request.env._('Posted %d weeks ago', days // 7)
    return request.env._('Posted %s', format_date(request.env, d, date_format='d MMM yyyy'))


class RizeCareers(HiringApplications):

    # ------------------------------------------------------------ helpers
    def _prepare_look(self, page):
        original = request.env['pb.hiring']._careers_defaults()
        page['default_heading'] = page['heading'] == original['heading']['en']
        page['default_line'] = page['line'] == original['line']['en']
        return page

    def _render_sample(self, pc, rows):
        # The list template reads the same attributes as for published jobs.
        env = request.env
        jobs = [SimpleNamespace(id=i, name=row['title'], department_id=SimpleNamespace(name=row['team']),
                                contract_type_id=SimpleNamespace(name=row['type']), no_of_recruitment=1,
                                website_published=True) for i, row in enumerate(rows)]
        cards = {i: dict(where=r['place'], posted_label=r['date'], is_new=r['is_new'], summary='')
                 for i, r in enumerate(rows)}
        facets = []
        for field, key, title in [('team', 'team', env._('Team')), ('place', 'where', env._('Location')),
                                  ('type', 'type', env._('Job type')), ('date', 'posted', env._('Posted'))]:
            if field in pc['filters']:
                labels = [env._('Past 7 days'), env._('Past 30 days')] if field == 'date' else [r[field] for r in rows]
                facets.append(dict(key=key, title=title, options=[
                    dict(label=label, value=str(i), count=1) for i, label in enumerate(labels)]))
        return str(env['ir.ui.view']._render_template('website_hr_recruitment.index', {
            'pc': pc, 'legacy': {}, 'jobs': jobs, 'pager': {}, 'search': '', 'search_count': len(jobs),
            'rz_search_hint': env._('Role, team or skill'),
            'rz_cards': cards, 'rz_facets': facets, 'rz_picked': dict.fromkeys(FACETS, ''),
            'rz_chips': [], 'rz_sort': '', 'rz_url': lambda *args, **kw: '', 'rz_total': len(jobs),
            'rz_where_opts': next((f['options'] for f in facets if f['key'] == 'where'), []),
            'rz_stats': dict(roles=len(jobs), teams=2, markets=2), 'rz_any_roles': True,
        }))

    @staticmethod
    def _rz_latest_requests(jobs):
        reqs = request.env['pb.hiring.requisition'].sudo().search(
            [('job_id', 'in', jobs.ids)], order='id desc')
        out = {}
        for req in reqs:
            out.setdefault(req.job_id.id, req)
        return out

    @staticmethod
    def _rz_card(job, req, today, places=None):
        country = (req.country_id if req else False) \
            or job.address_id.country_id or job.company_id.country_id
        summary = (req.jd_current_id.summary if req and req.jd_current_id else '') or ''
        if not summary and job.description:
            summary = html2plaintext(job.description or '')
        summary = ' '.join(summary.split())
        if len(summary) > 190:
            summary = summary[:187].rsplit(' ', 1)[0] + '…'
        posted = job.published_date or (job.create_date and job.create_date.date())
        city = job.address_id.city if job.address_id and job.address_id.country_id == country else ''
        return {
            'country': country, 'city': req.location if req and req.pb_reach != 'one' else job.address_id.city,
            'where': (places[job.id] if places is not None else req._pb_where_words(with_location=True)) if req and req.pb_reach != 'one' else ', '.join(p for p in (city, country.name if country else '') if p) or request.env._('Remote'),
            'summary': summary,
            'posted': posted,
            'posted_label': _posted_label(posted, today),
            'date_label': format_date(request.env, posted, date_format='d MMM yyyy') if posted else '',
            'is_new': bool(posted) and (today - posted).days <= 7,
        }

    @staticmethod
    def _rz_keys(job, card, today):
        days = (today - card['posted']).days if card['posted'] else 10 ** 6
        return {
            'team': str(job.department_id.id) if job.department_id else 'none',
            'where': card['country'].code if card['country'] else 'none',
            'type': str(job.contract_type_id.id) if job.contract_type_id else 'none',
            'posted': {'7', '30'} if days <= 7 else ({'30'} if days <= 30 else set()),
        }

    @staticmethod
    def _rz_match(keys, picked, skip=None):
        for facet, value in picked.items():
            if facet == skip or not value:
                continue
            have = keys[facet]
            if value not in (have if isinstance(have, set) else {have}):
                return False
        return True

    # ------------------------------------------------------------ the page
    @http.route()
    def jobs(self, search=None, page=1, **kwargs):
        self._pb_hiring_touch(kwargs)
        pc = self._careers()
        self._prepare_pool(pc)
        filters = pc['filters'] if pc else ('search', 'place', 'team', 'type', 'date')
        enabled = {f for f in FACETS if {'where': 'place', 'posted': 'date'}.get(f, f) in filters}
        if 'search' not in filters:
            search = None
        private = {'careers_preview': '1'} if pc and pc['preview'] else {}
        env = request.env(context=dict(request.env.context, show_address=True, no_tag_br=True))
        website = request.website
        today = fields.Date.context_today(request.env.user) if request.env.user else date.today()

        _total, details, fuzzy = website._search_with_fuzzy(
            'jobs', search, limit=None if pc else 1000,
            order='is_published desc, sequence, no_of_recruitment desc',
            options={'displayDescription': True, 'allowFuzzy': not kwargs.get('noFuzzy')})
        found = details[0].get('results', env['hr.job']).sudo()
        # The headline numbers and "are there any roles at all" ignore the search
        # words: a search that matches nothing must say "no match", not "no roles".
        if search:
            _t, every, _f = website._search_with_fuzzy(
                'jobs', None, limit=None if pc else 1000, order='is_published desc, sequence',
                options={'displayDescription': False, 'allowFuzzy': False})
            every = every[0].get('results', env['hr.job']).sudo()
        else:
            every = found

        legacy = self._legacy_filters(kwargs) if pc else {}
        found = self._legacy_jobs(found, legacy)
        private.update(legacy)
        pool = found | every
        if pc:
            visible_jobs, reqs = pool._pb_public_roles(website)
            found, every = found & visible_jobs, every & visible_jobs
        else:
            reqs = self._rz_latest_requests(pool)
        # Fetch the place names for all eligible roles in a single group.
        places = env['pb.hiring.requisition'].sudo().browse([r.id for r in reqs.values()])._pb_public_places()
        cards = {j.id: self._rz_card(j, reqs.get(j.id), today, places) for j in found}
        if pc and not pc.get('legacy'):
            for job in found:
                cards[job.id]['is_new'] = bool(pc['mark_new'] and job.published_date
                                              and 0 <= (today - job.published_date).days < 7)
        keys = {j.id: self._rz_keys(j, cards[j.id], today) for j in found}

        picked = {f: (kwargs.get(f) or '').strip() if f in enabled else '' for f in FACETS}
        if picked['posted'] not in ('7', '30'):
            picked['posted'] = ''

        # -- facets: counts with every OTHER facet applied
        def options(facet, label_of):
            counts, labels = {}, {}
            for j in found:
                if not self._rz_match(keys[j.id], picked, skip=facet):
                    continue
                k = keys[j.id][facet]
                counts[k] = counts.get(k, 0) + 1
                labels[k] = label_of(j)
            opts = [{'value': k, 'label': labels[k], 'count': c}
                    for k, c in counts.items() if k != 'none']
            opts.sort(key=lambda o: (-o['count'], o['label']))
            if 'none' in counts and opts:
                opts.append({'value': 'none', 'label': {
                    'team': request.env._('Other teams'), 'where': request.env._('Anywhere'), 'type': request.env._('Not set')}[facet],
                    'count': counts['none']})
            return opts

        facets = []
        for facet, title, label_of in (
            ('team', request.env._('Team'), lambda j: j.department_id.name),
            ('where', request.env._('Location'), lambda j: cards[j.id]['country'].name if cards[j.id]['country'] else ''),
            ('type', request.env._('Job type'), lambda j: j.contract_type_id.name),
        ):
            if facet not in enabled:
                continue
            opts = options(facet, label_of)
            if len(opts) >= 2 or picked[facet]:
                facets.append({'key': facet, 'title': title, 'options': opts})

        base = [j for j in found if self._rz_match(keys[j.id], picked, skip='posted')]
        week = sum(1 for j in base if '7' in keys[j.id]['posted'])
        month = sum(1 for j in base if '30' in keys[j.id]['posted'])
        if 'posted' in enabled and (picked['posted'] or (len(base) > 1 and 0 < month < len(base))):
            facets.append({'key': 'posted', 'title': request.env._('Posted'), 'options': [
                {'value': '7', 'label': request.env._('Past 7 days'), 'count': week},
                {'value': '30', 'label': request.env._('Past 30 days'), 'count': month},
            ]})

        shown = [j for j in found if self._rz_match(keys[j.id], picked)]
        sort = kwargs.get('sort') if kwargs.get('sort') in ('new', 'az') else ''
        if sort == 'new':
            shown.sort(key=lambda j: cards[j.id]['posted'] or date.min, reverse=True)
        elif sort == 'az':
            shown.sort(key=lambda j: (j.name or '').lower())
        elif pc and pc['sort'] != 'usual':
            if pc['sort'] == 'newest':
                shown.sort(key=lambda j: j.published_date or date.min, reverse=True)
            elif pc['sort'] == 'place':
                shown.sort(key=lambda j: cards[j.id]['where'].casefold())
            else:
                shown.sort(key=lambda j: (j.department_id.name or '').casefold())

        if pc and pc['layout'] == 'teams':
            shown.sort(key=lambda j: ((j.department_id.name or '').casefold(), j.department_id.id or 0))

        # -- active chips, each with the URL that removes it
        def url(key=None, value='', **changes):
            args = {'search': search or '', **picked, **private, 'sort': sort}
            if key:
                changes[key] = value
            args.update(changes)
            q = urlencode([(k, v) for k, v in args.items() if v])
            return '/jobs' + ('?' + q if q else '')

        chips = []
        for f in facets:
            if picked[f['key']]:
                label = next((o['label'] for o in f['options'] if o['value'] == picked[f['key']]), request.env._('This filter'))
                chips.append({'label': label, 'url': url(f['key'], '')})
        if search:
            chips.insert(0, {'label': '“%s”' % search, 'url': url(search='')})

        step = (pc['per_page'] or max(1, len(shown))) if pc else PER_PAGE
        pager = website.pager(
            url='/jobs', url_args={k: v for k, v in {'search': search, **picked, **private, 'sort': sort}.items() if v},
            total=len(shown), page=int(page or 1), step=step)
        visible = env['hr.job'].sudo().browse([j.id for j in shown[pager['offset']:pager['offset'] + step]])

        public = every.filtered('is_published')
        teams = {j.department_id.id for j in public if j.department_id}
        markets = {(cards[j.id] if j.id in cards else self._rz_card(j, reqs.get(j.id), today, places))['country'].id
                   for j in public}
        markets.discard(False)
        where_opts = next((f['options'] for f in facets if f['key'] == 'where'), [])

        empty = env['hr.job']
        response = request.render('website_hr_recruitment.index', {
            'pc': pc, 'legacy': legacy,
            # stock keys, kept so any other inherit of the stock template still renders
            'jobs': visible, 'pager': pager, 'search': fuzzy or search, 'search_count': len(shown),
            'country_id': False, 'department_id': empty.department_id, 'office_id': False,
            'contract_type_id': empty.contract_type_id, 'industry_id': False,
            'is_remote': False, 'is_other_department': False, 'is_untyped': False,
            'is_industry_untyped': False,
            'count_per_office': {}, 'count_per_department': {}, 'count_per_employment_type': {},
            'count_per_industry': {}, 'count_per_country': {},
            # the Rize page
            'rz_search_hint': env._('Role, team or skill'),
            'rz_cards': cards, 'rz_facets': facets, 'rz_picked': picked, 'rz_chips': chips,
            'rz_sort': sort, 'rz_url': url, 'rz_total': len(shown), 'rz_where_opts': where_opts,
            'rz_stats': {'roles': len(public), 'teams': len(teams), 'markets': len(markets)},
            'rz_any_roles': bool(every),
        })

        return self._careers_response(response, pc)

    # ------------------------------------------------------------ one role
    @http.route()
    def job(self, job, **kwargs):
        response = super().job(job, **kwargs)
        qctx = getattr(response, 'qcontext', None)
        if qctx is None:
            return response
        today = fields.Date.context_today(request.env.user) if request.env.user else date.today()
        job_s = job.sudo()
        reqs = self._rz_latest_requests(job_s)
        qctx['rz_card'] = self._rz_card(job_s, reqs.get(job_s.id), today)
        qctx['rz_team_name'] = job_s.department_id.name or request.env._('Careers at Rize')
        # Up to three other open roles: same team first, then newest.
        others = request.env['hr.job'].sudo().search(
            [('id', '!=', job_s.id), ('is_published', '=', True),
             ('company_id', '=', request.website.company_id.id)],
            order='published_date desc, id desc', limit=30)
        others, more_reqs = others._pb_public_roles(request.website)
        same = others.filtered(lambda j: j.department_id and j.department_id == job_s.department_id)
        more = (same | others)[:3] if same else others[:3]
        qctx['rz_more'] = [(j, self._rz_card(j, more_reqs.get(j.id), today)) for j in more]
        # Share links point at the host the visitor is on (jobs.rize.farm once live).
        link = request.httprequest.url_root.rstrip('/') + request.httprequest.path
        enc = quote(link, safe='')
        title = quote('%s at %s' % (job_s.name, job_s.company_id.name), safe='')
        qctx['rz_share'] = {
            'url': link,
            'linkedin': 'https://www.linkedin.com/sharing/share-offsite/?url=%s' % enc,
            'whatsapp': 'https://wa.me/?text=%s%%20%s' % (title, enc),
            'mail': 'mailto:?subject=%s&body=%s' % (title, enc),
        }
        return response
