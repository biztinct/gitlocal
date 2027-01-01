"""Company answers. Keep the service's inputs separate from the client's draft."""
import re

from odoo import _
from odoo.exceptions import UserError
from odoo.addons.pb_settings.models.pb_company_profile import _MAX_TEXT, _MAX_URL, _MAX_LOGO_B64
from odoo.addons.pb_settings.models.native_sections import _HEX

from .packs import _integer, _keys, _step, _text
from .roster_packs import _revision
from .time_packs import CompanyValues, _box_error


def checked_text(value, label, limit, required=True):
    if (not isinstance(value, str) or '\x00' in value or (required and not value.strip())
            or re.search(r'\[[^\]]+\]', value) or len(value) > limit):
        raise UserError(_('Enter %(label)s in full, up to %(limit)s characters.', label=label, limit=limit))
    return value.strip()


class LocalAnswer:
    def short_summary(self, value, text='', *, parts=None):
        rows = value.get('rows') or []
        if len(rows) > 1:
            return _('%(count)s rows', count=len(rows))
        lines = ([' · '.join(filter(None, part)) for part in parts]
                 if parts is not None else (text or '').splitlines())
        compact = ' · '.join(lines)
        if len(compact) <= 90:
            return compact
        # Keep each label with its value. Only shorten an oversized first line.
        while len(lines) > 1 and len(' · '.join(lines)) > 89:
            lines.pop()
        brief = ' · '.join(lines)
        if len(brief) > 89:
            brief = brief[:90].rpartition(' ')[0] or _('One answer')
        return brief.rstrip(' ·') + '…'

    def service(self, company):
        return self.env[self.model].with_context(
            allowed_company_ids=company.ids, active_test=True, tracking_disable=True,
            mail_create_nosubscribe=True, mail_notrack=True)

    def read_parts(self, raw, quote, existing=None):
        return {}

    def supported(self, raw, quote):
        return False

    def review_access(self, company):
        if self.model not in self.env:
            return self.blocked(company)
        if not self.can_open(company):
            return _('Ask an administrator for this company to check this answer.')
        return False

    def can_open(self, company, payload=None):
        return (company == self.env.company and self.model in self.env
                and self.env.user.has_group('base.group_system'))

    def save_access(self, company, payload, undo=False):
        return self.review_access(company)

    def saved_payload(self, company, value, reviewed):
        return reviewed or self.from_answer(value)

    def compare(self, company, payload):
        result = super().compare(company, payload)
        result['revision_key'] = _revision(self.hidden(company, payload))
        return result

    def invalid_review(self, company, value):
        if not self.previous_text(value):
            try:
                self.clean(value)
            except UserError as exc:
                return dict(reason=str(exc), link=self.link())
        return False


class LocalValues(LocalAnswer, CompanyValues):
    # The first draft and later edits use the same one-page form.
    def client_form(self):
        return dict()

    def _remove(self, key, item):
        return False

    def draft(self, value):
        value = super().draft(value)
        for key, item in value.items():
            if self._remove(key, item):
                continue
            if (not isinstance(item, str) and not (key in ('state_id', 'country_id') and type(item) in (bool, int))
                    or isinstance(item, str) and ('\x00' in item or len(item) > 12000)):
                raise _box_error(key, _('Check the answer and try again.'))
        return value

    def _answered(self, key, payload):
        try:
            self._field(key, payload.get(key), payload)
            return True
        except UserError:
            return False

    def clean(self, payload):
        _keys(payload, self.fields)
        result = {}
        for key in self.fields:
            try:
                result[key] = self._field(key, payload.get(key), payload)
            except UserError as exc:
                raise _box_error(key, exc) from None
        return result

    def current(self, company, payload=None):
        if self.model not in self.env:
            return None
        return self._read(self.service(company))

    def lines(self, payload, company):
        lines = []
        specs = self.choices(company, payload.get('country_id')) if self.key == 'CO-02' else self.choices(company)
        for key, spec in specs.items():
            if key in payload:
                value = payload[key]
                if self._remove(key, value):
                    lines.append((spec['label'], _('Remove')))
                    continue
                text = spec.get('choices', {}).get(value) if spec['type'] == 'one' else value
                if key == 'logo_use' and value == 'keep':
                    text = _('Has a logo')
                lines.append((spec['label'], text or _('Not set yet')))
        return lines

    def _save(self, payload):
        if self.current(self.env.company, payload) == payload:
            return self.env.company.ids
        return super()._save(payload)

    def restore(self, company, before, saved, records, hidden):
        # Empty fields in an earlier setting need not be valid new answers.
        self._check_confirmations(before)
        self._write(self.service(company), before)


class OptionalValues(LocalValues):
    """Blank fields keep the saved setting. Only a marked field can clear it."""

    def client_form(self):
        return dict(removable=[key for key in self.fields if key in self.optional])

    def _remove(self, key, item):
        return key in self.optional and isinstance(item, dict) and set(item) == {'remove'} and item['remove'] is True

    def review_payload(self, company, value, reviewed=None):
        # Keep the instruction on the answer. Only the administrator resolves
        # blank fields against today's profile, so drafts never copy old data.
        proposed = self.clean(value)
        before = self.current(company)
        if before is None:
            return proposed
        for key in proposed.keys() & set(self.optional):
            if self._remove(key, proposed[key]):
                proposed[key] = False if key == 'state_id' else ''
            elif not proposed[key]:
                proposed[key] = before[key]
        return proposed

    def _clean_for_save(self, payload):
        return self.review_payload(self.env.company, payload)

    def client_lines(self, payload, company, added=None):
        lines = self.lines(payload, company)
        return [(label, _('Keep as it is') if key in self.optional and not payload[key] else text)
                for key, (label, text) in zip((k for k in self.fields if k in payload), lines)]

    def client_partial_lines(self, payload):
        return self.client_lines(payload, self.env.company) or super().client_partial_lines(payload)

    def preview(self, payload):
        try:
            return _text(self.client_lines(self.from_answer(payload), self.env.company))
        except UserError:
            return super().preview(payload)

    def compare(self, company, payload):
        info = super().compare(company, payload)
        if info['before']:
            info['after_lines'] = [
                (label, _('Remove') if key in self.optional and info['before'][key] and not payload[key] else text)
                for key, (label, text) in zip(self.fields, info['after_lines'])]
        return info


class CompanyDetails(OptionalValues):
    name = 'company_details'
    sensitivity = 'everyday'
    model = 'pb.company.profile'
    action = 'pb_settings.action_pb_company_profile'
    ref = 'company'
    optional = ('vat', 'company_registry', 'street2', 'city', 'zip', 'state_id', 'phone', 'email', 'website')

    def prefill(self, company):
        if company != self.env.company or company != self.env.user.company_id:
            return {}
        if self.key == 'CO-01':
            return dict(name=company.name)
        if self.key == 'CO-02':
            return dict(street=company.street or '', country_id=company.country_id.id or '')
        return {}

    def _country_ready(self, company, country_id):
        if country_id == company.country_id.id:
            return True
        if not company.country_id or not country_id or 'account.chart.template' not in self.env:
            return False
        # The destination must be safe for Confirm and the original country
        # must be safe for Undo. Recheck both directions at write time.
        return (self._country_installed(company, country_id)
                and self._country_installed(company, company.country_id.id))

    def _country_installed(self, company, country_id):
        # Use the actual auto-install dependency check on an in-memory record.
        # Never create a company, load a chart or invoke an installation hook.
        country = self.env['res.country'].sudo().browse(country_id).exists()
        if not country:
            return False
        probe = self.env['res.company'].sudo().new({'country_id': country.id})
        if probe.country_id != country or probe.uninstalled_l10n_module_ids:
            return False
        charts = self.env['account.chart.template'].sudo()
        mapping = charts._get_chart_template_mapping()
        if not mapping:
            return False
        guessed = charts._guess_chart_template(country)
        if mapping.get(guessed, {}).get('country_id') != country.id:
            # A generic fallback or incomplete mapping cannot prove readiness.
            return False
        codes = {guessed}
        if company.sudo().parent_id.chart_template:
            codes.add(company.sudo().parent_id.chart_template)
        for code in codes:
            template = mapping.get(code, {})
            if not template.get('installed') or not template.get('module'):
                return False
            if not self.env['ir.module.module'].sudo().search_count([
                    ('name', '=', template['module']), ('state', '=', 'installed')]):
                return False
        return True

    def save_access(self, company, payload, undo=False):
        return self.review_access(company) or self.blocked(company, payload)

    @property
    def label(self):
        return _('Settings › Your company')

    @property
    def fields(self):
        return {'CO-01': ('name', 'vat', 'company_registry'),
                'CO-02': ('street', 'street2', 'city', 'zip', 'country_id', 'state_id'),
                'CO-03': ('phone', 'email', 'website'), 'CO-04': ('logo_use',)}[self.key]

    def can_open(self, company, payload=None):
        return super().can_open(company) and self.env.user.company_id == company

    def review_access(self, company):
        if self.env.user.company_id != company:
            return _('Ask an administrator whose main company is this one to update its details.')
        return super().review_access(company)

    def client_safe_reason(self, reason):
        return reason == _('Ask your Payobook team to set the country.')

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason:
            return reason
        if self.env.user.company_id != company:
            return _('Ask an administrator whose main company is this one to update its details.')
        shared = self._shared_contact(company)
        if shared:
            return _('This company shares its contact details with %(company)s. Ask your Payobook team to separate them first.',
                     company=shared.name)
        if self.key == 'CO-02' and payload and not self._country_ready(company, payload.get('country_id')):
            return _('Ask your Payobook team to set the country.')
        if self.key == 'CO-04' and len(self._logo(company)) > _MAX_LOGO_B64:
            return _('Change the logo in Settings › Your company.')
        return False

    def _shared_contact(self, company):
        return self.env['res.company'].sudo().with_context(active_test=False).search([
            ('id', '!=', company._origin.id), ('partner_id', '=', company.partner_id.id)], limit=1)

    def _labels(self, company):
        return dict(name=_('Legal company name'), vat=company.country_id.vat_label or _('Tax number'),
                    company_registry=_('Registration number'), street=_('Street address'),
                    street2=_('Second address line'), city=_('City'), zip=_('Postcode'),
                    country_id=_('Country'), state_id=_('State or province'), phone=_('Phone'),
                    email=_('Work email'), website=_('Website'), logo_use=_('Company logo'))

    def choices(self, company, country_id=None):
        labels = self._labels(company)
        result = {}
        for key in self.fields:
            if key in ('country_id', 'state_id'):
                if key == 'country_id':
                    records = self.env['res.country'].search([], order='name')
                else:
                    records = self.env['res.country.state'].search([
                        ('country_id', '=', country_id or company.country_id.id)], order='name')
                result[key] = dict(label=labels[key], type='one', choices={r.id: r.name for r in records})
            elif key == 'logo_use':
                options = {'none': _('No logo')}
                if company.logo:
                    options['keep'] = _('Keep the current logo')
                result[key] = dict(label=labels[key], type='one', choices=options)
            else:
                result[key] = dict(label=labels[key], type='text', max=_MAX_URL if key == 'website' else _MAX_TEXT)
        return result

    def client_form(self):
        form = super().client_form()
        if self.key == 'CO-04' and not self.env.company.logo:
            form['no_logo'] = _('There is no logo yet. An administrator can add one in Settings › Your company.')
            # Client plans can be read with elevated rights. Check the person
            # opening the page and the company the profile would actually edit.
            profile = self.env[self.model].sudo(False)
            if (not profile.env.user.share and profile.env.user.company_id == self.env.company
                    and profile._may_edit()):
                action = self.env.ref(self.action, raise_if_not_found=False)
                if action:
                    path = action.sudo().path or 'action-%s' % action.id
                    form['logo_settings'] = dict(href='/bizapp/' + path, label=_('Open in settings'))
        if self.key != 'CO-02':
            return form
        # Change country in place. A slow draft save must not replace the
        # province the client has just picked or move keyboard focus.
        regions = {}
        for state in self.env['res.country.state'].search([], order='name'):
            regions.setdefault(state.country_id.id, {})[state.id] = state.name
        return dict(form, regions=regions)

    def steps(self, payload):
        if self.key != 'CO-02':
            return super().steps(payload)
        try:
            country = self._field('country_id', payload.get('country_id'), payload)
        except UserError:
            country = None
        return [_step(key, spec['label'], spec['type'], spec.get('choices', {'max': spec.get('max')}))
                for key, spec in self.choices(self.env.company, country).items()]

    def _field(self, key, value, payload):
        company = self.env.company
        label = self._labels(company)[key]
        if self._remove(key, value):
            return {'remove': True}
        if key == 'logo_use':
            if isinstance(value, str) and value in self.choices(company)[key]['choices']:
                return value
            raise UserError(_('Change the logo in Settings › Your company.'))
        if key in ('country_id', 'state_id'):
            if key == 'state_id' and (value is False or value == ''):
                if company.state_id and str(company.state_id.country_id.id) != str(payload.get('country_id')):
                    raise UserError(_('Choose a state or province in the new country, or select Remove.'))
                return False
            message = _('Choose %(label)s from the list.', label=label)
            ident = _integer(value, message)
            record = self.env['res.country' if key == 'country_id' else 'res.country.state'].browse(ident).exists()
            if not record or (key == 'state_id' and str(record.country_id.id) != str(payload.get('country_id'))):
                raise UserError(message)
            return ident
        text = checked_text(value, label, _MAX_URL if key == 'website' else _MAX_TEXT, key in ('name', 'street'))
        if key == 'email' and text and not re.fullmatch(r'[^@\s]+@[^@\s]+', text):
            raise UserError(_('Enter an email address such as office@example.com.'))
        return text

    def edit(self, payload, changes):
        result = super().edit(payload, changes)
        if 'country_id' in changes and str(changes['country_id']) != str(payload.get('country_id')):
            result['state_id'] = False
        return result

    def _logo(self, company):
        raw = company.with_context(bin_size=False).logo or b''
        return raw.decode('ascii') if isinstance(raw, bytes) else raw

    def hidden(self, company, payload):
        # Only the server snapshot can supply a picture for undo.
        return {'previous': self._logo(company)} if self.key == 'CO-04' else {}

    def _read(self, service):
        company = service.env.company
        if company != service.env.user.company_id:
            return None
        if self.key == 'CO-04':
            return dict(logo_use='keep' if company.logo else 'none')
        values = service._values(company)
        return {key: values[key] for key in self.fields}

    def _write(self, service, value):
        reason = self.blocked(service.env.company, value)
        if reason:
            raise UserError(reason)
        if self.key == 'CO-04':
            if value['logo_use'] != 'none':
                raise UserError(_('Change the logo in Settings › Your company.'))
            return service.save({'logo': False})
        current = self._read(service)
        service.save({key: item for key, item in value.items() if current[key] != item})

    def restore(self, company, before, saved, records, hidden):
        reason = self.save_access(company, before, undo=True)
        if reason:
            raise UserError(reason)
        if self.key == 'CO-04':
            self._check_confirmations(before)
            self.service(company).save({'logo': hidden['previous']})
        else:
            super().restore(company, before, saved, records, hidden)

    def confirmation(self, payload, company):
        if self.key == 'CO-03':
            return []
        ticks = [dict(code='documents', message=_('This appears on documents for everyone in this company.'))]
        if self.key == 'CO-02' and payload.get('country_id') != company.country_id.id:
            ticks.append(dict(code='country', message=_('Changing the country can change leave, holidays and other rules.')))
        return ticks


class JoinerNote(OptionalValues):
    name = 'joiner_note'
    sensitivity = 'everyday'
    model = 'pb.joining.board'
    action = 'pb_people_hub.action_pb_people_hub'
    ref = 'joining'
    fields = ('place', 'bring')
    optional = fields

    @property
    def label(self):
        return _('People › Joining › Papers to sign')

    def link(self):
        return dict(super().link(), context=dict(pb_lens='joining'))

    def can_open(self, company, payload=None):
        return super().can_open(company) and self.service(company)._can_manage()

    def review_access(self, company):
        if self.model in self.env and not self.can_open(company):
            return _('Ask someone in HR to check the first-day note.')
        return super().review_access(company)

    def choices(self, company):
        return dict(place=dict(label=_('Where to go'), type='text', max=500),
                    bring=dict(label=_('What to bring'), type='text', max=500))

    def client_form(self):
        return dict(super().client_form(), line_help=_(
            'Each box in Joining holds one line. We replace line breaks with spaces.'))

    def _field(self, key, value, payload):
        if self._remove(key, value):
            return {'remove': True}
        # Both Joining settings are single-line inputs. Preserve the word
        # boundary on paste, including when a draft came from a workbook.
        if isinstance(value, str):
            value = ' '.join(line.strip() for line in value.splitlines() if line.strip())
        return checked_text(value, self.choices(self.env.company)[key]['label'], 500, False)

    def _read(self, service):
        if self.can_open(service.env.company):
            settings = service.settings()
            return {key: settings['pb_joining_day_' + key] for key in self.fields}
        return {key: service.env.company['pb_joining_day_' + key] or '' for key in self.fields}

    def _write(self, service, value):
        current = self._read(service)
        service.settings({'pb_joining_day_' + key: value[key] for key in self.fields if value[key] != current[key]})

    def confirmation(self, payload, company):
        return [dict(code='joiners', message=_('New joiners will read this.'))]


class SiteBrand(LocalValues):
    name = 'site_brand'
    sensitivity = 'team'
    shared = True
    model = 'res.config.settings'
    ref = 'branding'
    fields = ('name', 'colour')

    @property
    def label(self):
        return _('Settings › Branding')

    def choices(self, company):
        return dict(name=dict(label=_('Name on screen'), type='text', max=256),
                    colour=dict(label=_('Colour'), type='text', max=7))

    def _field(self, key, value, payload):
        if key == 'colour':
            if not isinstance(value, str) or not _HEX.fullmatch(value.strip()):
                raise UserError(_('Type a colour like #5A4BB0.'))
            return value.strip()
        return checked_text(value, _('Name on screen'), 256)

    def client_note(self):
        return _('Your Payobook team will set this for you.')

    def _read(self, service):
        # A note is never compared to live site settings, even for a match.
        return None

    def can_open(self, company, payload=None):
        return bool(super().can_open(company) and self.env.ref(
            'biz_debrand.res_config_settings_view_form_biz_debrand', raise_if_not_found=False))

    def save_access(self, company, payload, undo=False):
        return _('Set the name and colour on the Branding screen. It changes the opening screen for every company on this site.')
