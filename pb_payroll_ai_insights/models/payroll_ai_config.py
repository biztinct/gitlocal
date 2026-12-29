# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, UserError
import base64
import logging

_logger = logging.getLogger(__name__)


class PayrollAIConfig(models.Model):
    """Configuration model for PayAI provider settings."""

    _name = 'payroll.ai.config'
    _description = 'PayAI Configuration'
    _rec_name = 'provider_type'

    provider_type = fields.Selection([
        ('openai', 'OpenAI'),
        ('anthropic', 'Anthropic Claude'),
        ('ollama', 'Ollama (local)'),
        ('tesseract', 'Tesseract OCR'),
    ], string='AI Provider', default='openai', required=True)

    # what this config is FOR — insights chat vs document OCR (the engine is
    # generic: 'doc_ocr', not 'bank_ocr'). A purposed lookup lets one company
    # keep an OpenAI insights key AND a Tesseract offline OCR config side by side.
    purpose = fields.Selection([
        ('insights', 'AI Insights'),
        ('doc_ocr', 'Document OCR'),
    ], string='Purpose', default='insights', required=True)

    # PAYAIPRIVACY — the key is a secret. Only a PayAI Administrator reads or
    # writes it; a PayAI Manager, who may read the connection, never gets the
    # key (before this the read right on the model handed it over, and so did
    # `get_provider_config_dict`). The server's own look-ups read the row as
    # the superuser, where a field group does not apply.
    api_key = fields.Char(
        string='API Key',
        help='API key for the selected AI provider',
        groups='pb_payroll_ai_insights.group_payai_admin',
    )

    onboarding_model = fields.Char(string='Client onboarding model',
                                   help='Leave blank to use the general model for client set-up.')

    # PAYAI DESK P2 — the Desk's own settings. They live on the connection so one
    # key serves both; the two models are used by the Desk only.
    desk_enabled = fields.Boolean(string='Use PayAI Desk', default=True,
                                  help='Staff can point at a record and ask why.')
    desk_model = fields.Char(string='Everyday model', default='gpt-6-luna',
                             help='Answers most PayAI Desk questions.')
    desk_hard_model = fields.Char(string='Model for hard questions',
                                  help='Asked only when the everyday model is not sure. '
                                       'Leave blank to never use one.')
    desk_monthly_limit = fields.Integer(string='Questions per person per month', default=100,
                                        help='0 means no limit.')

    model_name = fields.Char(
        string='Model Name',
        default='gpt-6-luna',
        help='Model identifier (e.g., gpt-6-luna, gpt-6-sol)',
    )

    base_url = fields.Char(
        string='Base URL (Optional)',
        help='Custom API base URL. Leave empty for default.',
    )

    timeout = fields.Integer(
        string='Timeout (seconds)',
        default=120,
        help='Maximum time to wait for AI response',
    )

    max_tokens = fields.Integer(
        string='Max Tokens',
        default=2000,
        help='Maximum tokens in AI response',
    )

    temperature = fields.Float(
        string='Temperature',
        default=0.7,
        help='Creativity level (0=deterministic, 1=creative)',
    )

    is_active = fields.Boolean(
        string='Active',
        default=True,
    )

    ai_icon = fields.Image(
        string='AI Chat Avatar',
        help='Custom icon/avatar for the PayAI chat panel. '
             'Recommended size: 128×128 pixels. If not set, a default icon is used.',
        max_width=256, max_height=256,
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )

    def write(self, vals):
        # PAYAIPRIVACY — a connection stays in its company. The record rule is
        # asked BEFORE a write, so without this an administrator of one
        # company could save a connection of their own and then move it into
        # another company, whose questions would go to the address on it.
        if 'company_id' in vals and not self.env.su and any(
                rec.company_id.id != vals['company_id'] for rec in self):
            raise AccessError(_('An AI connection cannot be moved to another company.'))
        return super().write(vals)

    # --- Helper Methods ---

    @api.model
    def rpc_get_ai_icon_url(self):
        """Return the AI chat icon as a data URL for the frontend."""
        config = self.get_active_config()
        if config and config.ai_icon:
            icon_b64 = config.ai_icon
            if isinstance(icon_b64, bytes):
                icon_b64 = icon_b64.decode('utf-8')
            return 'data:image/png;base64,' + icon_b64
        return False

    @api.model
    def get_active_config(self):
        """The active configuration the CHAT should use, this company first.

        PAYAI P0 — an insights row before any other, and never a document-OCR
        engine (Tesseract cannot chat). The old lookup took the first active
        row of any purpose, so a company whose only active row was its OCR
        engine handed that to the assistant and the Coach composer.
        """
        Cfg = self.sudo()
        company = self.env.company.id
        for domain in (
            [('is_active', '=', True), ('purpose', '=', 'insights'),
             ('company_id', '=', company)],
            [('is_active', '=', True), ('purpose', '=', 'insights')],
            [('is_active', '=', True), ('provider_type', '!=', 'tesseract'),
             ('company_id', '=', company)],
            [('is_active', '=', True), ('provider_type', '!=', 'tesseract')],
        ):
            config = Cfg.search(domain, limit=1)
            if config:
                return config
        # Nothing that can chat: say so (empty), rather than hand the chat
        # the OCR engine and let it fail somewhere less obvious.
        return Cfg.browse()

    @api.model
    def _desk_row(self):
        """PAYAI DESK P2 — the one row that decides everything for the Desk.

        This company's own insights row, even when it is switched off or has no
        key: its word is final. Only a company with NO such row uses the
        connection PayAI chat would use for this person (`get_active_config`),
        with that row's Desk settings. A document-reading row never counts.
        """
        # sudo: settings are read for staff who hold no right on this model.
        own = self.sudo().search(
            [('purpose', '=', 'insights'), ('company_id', '=', self.env.company.id)],
            order='is_active desc, write_date desc, id desc', limit=1)
        return own or self.get_active_config().filtered(lambda r: r.purpose == 'insights')

    @api.model
    def _desk_connection(self):
        """The connection the Desk may call: `_desk_row`, when it is switched on
        and has a key. Otherwise an empty set, and the Desk works without AI."""
        return self._desk_row().filtered(lambda r: r.is_active and r._settings_ready())

    @api.model
    def _desk_settings(self):
        """What the Desk may do: `enabled`, `limit` and the two model names, all
        from `_desk_row`. Never the key. Not callable from the browser. No row:
        the checks work, and there is no AI (`_desk_connection` is empty)."""
        row = self._desk_row()
        if not row:
            return {'enabled': True, 'limit': 100, 'model': '', 'hard_model': ''}
        everyday, hard = row.desk_model or '', row.desk_hard_model or ''
        if row.provider_type != 'openai':
            # The default name of the field is an OpenAI one.
            everyday, hard = ('' if name.startswith('gpt-') else name for name in (everyday, hard))
        return {'enabled': row.desk_enabled, 'limit': max(row.desk_monthly_limit, 0),
                'model': everyday or row.model_name or 'gpt-6-luna', 'hard_model': hard}

    @api.model
    def _desk_values(self, desk):
        """Check the four Desk settings the screen sends."""
        def name(value):
            if (not isinstance(value, str) or len(value) > 200 or not value.isprintable()
                    or any(c.isspace() for c in value.strip())):
                raise UserError(_('Check the PayAI Desk model names.'))
            return value.strip() or False
        if not isinstance(desk, dict) or type(desk.get('enabled')) is not bool:
            raise UserError(_('Check the PayAI Desk settings.'))
        limit = desk.get('limit')
        if type(limit) is not int or not 0 <= limit <= 100000:
            raise UserError(_('Enter a number of questions from 0 to 100,000.'))
        return {'desk_enabled': desk['enabled'], 'desk_model': name(desk.get('model')),
                'desk_hard_model': name(desk.get('hard_model')), 'desk_monthly_limit': limit}

    @api.model
    def get_config_for_purpose(self, purpose):
        """Resolve the active config for a purpose ('insights' | 'doc_ocr').

        Named distinctly from the instance ``get_provider()`` to avoid shadowing
        it (deviation from the handover's ``get_provider(purpose)`` label — kept
        so the existing insights call path stays byte-untouched). Returns a
        config record with that purpose, else any active config, else empty.
        """
        Cfg = self.sudo()
        company = self.env.company
        domain = [('is_active', '=', True), ('purpose', '=', purpose)]
        cfg = Cfg.search(domain + [('company_id', '=', company.id)], limit=1)
        if not cfg:
            cfg = Cfg.search(domain, limit=1)
        if not cfg:  # fall back to ANY active config
            cfg = Cfg.search([('is_active', '=', True),
                              ('company_id', '=', company.id)], limit=1) \
                or Cfg.search([('is_active', '=', True)], limit=1)
        return cfg

    @api.model
    def _settings_providers(self, purpose):
        # Provider fallback is database-wide. Only administrators can change
        # these shared connections, and the settings panel never reads a key
        # into the browser.
        if not (self.env.user.has_group('base.group_system')
                or self.env.user.has_group('pb_payroll_ai_insights.group_payai_admin')):
            raise AccessError(_('Only an administrator can manage AI providers.'))
        if purpose not in ('insights', 'doc_ocr'):
            raise UserError(_('Choose AI Insights or Document OCR.'))
        return self.sudo().search([('purpose', '=', purpose)], order='id')

    def _settings_ready(self):
        self.ensure_one()
        return self.provider_type in ('ollama', 'tesseract') or bool(
            (self.sudo().api_key or '').strip())

    def _settings_own(self, purpose, provider_id):
        """The connection `provider_id`, if it belongs to a company the caller
        is working in. PAYAIPRIVACY — the listing is database-wide (it explains
        which connection is answering), but switching a connection on or off,
        or spending its account on a test, is for its own company only."""
        return self._settings_providers(purpose).filtered(
            lambda r: r.id == provider_id and r.company_id in self.env.companies)

    def _connection_summary(self):
        self.ensure_one()
        names = {'openai': 'OpenAI', 'anthropic': 'Anthropic', 'ollama': 'Ollama',
                 'tesseract': 'Tesseract'}
        return {
            'id': self.id, 'name': names[self.provider_type],
            'company': self.company_id.display_name, 'model': self.model_name or '',
            'enabled': self.is_active, 'ready': self._settings_ready(),
        }

    @api.model
    def settings_connections(self, purpose):
        return [row._connection_summary() for row in self._settings_providers(purpose)
                if row.is_active or row._settings_ready()]

    @api.model
    def settings_provider_panel(self, purpose):
        """Only return safe fields. Include unused starter records for initial setup."""
        providers = self._settings_providers(purpose)
        admin = self.env.user.has_group('pb_payroll_ai_insights.group_payai_admin')
        company = self.env.company
        rows = []
        available = ['openai', 'anthropic'] if admin else []
        for row in providers:
            own = row.company_id == company
            if own and row.provider_type in available:
                available.remove(row.provider_type)
            editable = admin and own and row.provider_type != 'tesseract'
            if not (editable or row.is_active or row._settings_ready()):
                continue
            item = row._connection_summary()
            # PAYAIPRIVACY — the list shows every company's connection (it
            # explains which one is answering); the buttons are drawn only
            # for the companies the reader is working in, the same test the
            # server makes (`_settings_own`).
            item['manageable'] = row.company_id in self.env.companies
            if editable:
                if purpose == 'insights':
                    item['onboarding_model'] = row.onboarding_model or ''
                    foreign = row.provider_type != 'openai'
                    item['desk'] = {
                        'enabled': row.desk_enabled, 'limit': row.desk_monthly_limit,
                        **{key: '' if foreign and (value or '').startswith('gpt-')
                           else value or ''
                           for key, value in (('model', row.desk_model),
                                              ('hard_model', row.desk_hard_model))}}
                item.update(provider=row.provider_type, timeout=row.timeout,
                            max_tokens=row.max_tokens, temperature=row.temperature,
                            custom=bool(row.base_url), revision=row.write_date.isoformat())
            rows.append(item)
        return {'rows': rows, 'available': available, 'company': company.display_name}

    @api.model
    def settings_save_provider(self, purpose, provider_id, revision, provider, model,
                               timeout, max_tokens, temperature, key='', onboarding_model=None,
                               desk=None):
        """Edit with the caller's rights. Never move a key to another endpoint."""
        providers = self._settings_providers(purpose)
        if not self.env.user.has_group('pb_payroll_ai_insights.group_payai_admin'):
            raise AccessError(_('Only a PayAI administrator can edit provider settings.'))
        if (type(provider_id) is not int or provider not in ('openai', 'anthropic', 'ollama')
                or not isinstance(model, str) or not model.strip() or len(model) > 200
                or not model.isprintable()):
            raise UserError(_('Check the provider and model name.'))
        if (type(timeout) is not int or not 1 <= timeout <= 3600
                or type(max_tokens) is not int or not 1 <= max_tokens <= 1000000
                or type(temperature) not in (int, float) or not 0 <= temperature <= 1):
            raise UserError(_('Check the time limit, token limit and temperature.'))
        if (not isinstance(key, str) or len(key) > 4096
                or (key and not all(33 <= ord(c) <= 126 for c in key))):
            raise UserError(_('Paste the key without spaces or line breaks.'))

        company = self.env.company
        matching = providers.filtered(lambda r: r.company_id == company and r.provider_type == provider)
        vals = dict(model_name=model.strip(), timeout=timeout, max_tokens=max_tokens,
                    temperature=temperature)
        # Older clients omit this argument. Only an explicit blank clears an override.
        if onboarding_model is not None:
            if (purpose != 'insights' or not isinstance(onboarding_model, str)
                    or len(onboarding_model) > 200 or not onboarding_model.isprintable()
                    or any(c.isspace() for c in onboarding_model.strip())):
                raise UserError(_('Check the client onboarding model name.'))
            vals['onboarding_model'] = onboarding_model.strip() or False
        # The same for the PayAI Desk group: left out means left alone.
        if desk is not None:
            if purpose != 'insights':
                raise UserError(_('Check the PayAI Desk settings.'))
            vals.update(self._desk_values(desk))
        if key:
            vals['api_key'] = key
        if provider_id:
            row = matching.filtered(lambda r: r.id == provider_id)
            if not row or row.write_date.isoformat() != revision:
                raise UserError(_('The connection changed. Reload Settings before saving.'))
            if key and (row.base_url or provider == 'ollama'):
                raise UserError(_('This connection cannot take a new key here.'))
            # PayAI Desk works without AI, so its settings never wait for a key.
            if not key and not row._settings_ready() and desk is None:
                raise UserError(_('Add the API key first.'))
            self.browse(row.id).write(vals)
            self._share_desk_values(providers, vals)
            return row.id

        if matching or provider == 'ollama' or not (key or desk is not None):
            raise UserError(_('Choose an unused provider and add its API key.'))
        # New connections stay off until the administrator explicitly enables them.
        new = self.create(dict(vals, purpose=purpose, company_id=company.id,
                               provider_type=provider, base_url=False, is_active=False))
        self._share_desk_values(providers, vals)
        return new.id

    @api.model
    def _share_desk_values(self, providers, vals):
        """On/off and the limit are one choice for the company, whichever of its
        connections is in use: keep them the same on all of its own rows."""
        shared = {k: vals[k] for k in ('desk_enabled', 'desk_monthly_limit') if k in vals}
        if shared:
            others = providers.filtered(lambda r: r.company_id == self.env.company and any(
                r[k] != v for k, v in shared.items()))
            self.browse(others.ids).write(shared)

    @api.model
    def settings_change_connection(self, purpose, provider_id, enabled):
        row = self._settings_own(purpose, provider_id)
        if not row or type(enabled) is not bool:
            raise UserError(_('This provider is unavailable. Reopen the settings.'))
        if enabled and not row._settings_ready():
            raise UserError(_('Save a provider key before enabling this connection.'))
        row.write({'is_active': enabled})
        return self.settings_connections(purpose)

    @api.model
    def settings_test_connection(self, purpose, provider_id):
        row = self._settings_own(purpose, provider_id)
        if not row or not row.is_active:
            raise UserError(_('Enable the connection before testing it.'))
        try:
            provider = row.get_provider()
            if row.provider_type == 'tesseract':
                return bool(provider.is_available())
            return bool(provider.test_connection()['success'])
        except Exception:
            # Provider errors may contain account information.
            return False

    @api.private
    def get_provider_config_dict(self):
        """Return config as dict for provider factory.

        PAYAIPRIVACY — server code only (`@api.private`): the dictionary
        carries the key, and as a public method any reader of the row could
        call it from a browser. The key is read as the superuser because the
        callers have already decided, on the server, that this connection
        answers for this company."""
        self.ensure_one()
        # Sanitize API key — strip invisible Unicode chars (U+202F etc.)
        # that can be introduced during copy-paste
        import re
        raw_key = self.sudo().api_key or ''
        clean_key = re.sub(r'[^\x20-\x7E]', '', raw_key).strip()
        return {
            'api_key': clean_key,
            'model_name': self.model_name or (
                'gpt-6-luna' if self.provider_type == 'openai' and self.purpose == 'insights' else 'gpt-4o-mini'),
            'base_url': self.base_url or None,
            'timeout': self.timeout or 120,
            'max_tokens': self.max_tokens or 2000,
            'temperature': self.temperature,
        }

    @api.private
    def get_provider(self):
        """Get an instantiated AI provider. Server code only: the object
        holds the key."""
        self.ensure_one()
        from ..ai_providers.provider_factory import get_provider
        return get_provider(self.provider_type, self.get_provider_config_dict())

    def action_test_connection(self):
        """Test the AI connection and show result."""
        self.ensure_one()

        if not self.api_key:
            raise UserError(_('Please configure an API key first.'))

        try:
            provider = self.get_provider()
            result = provider.test_connection()

            if result['success']:
                message = _(
                    'Connection successful!\n'
                    'Latency: %(latency)s ms\n'
                    'Response: %(message)s',
                    latency=result['latency_ms'],
                    message=result['message'],
                )
                msg_type = 'success'
            else:
                message = _(
                    'Connection failed: %(message)s',
                    message=result['message'],
                )
                msg_type = 'danger'

        except Exception as e:
            message = _('Error: %(error)s', error=str(e))
            msg_type = 'danger'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': message,
                'type': msg_type,
                'sticky': msg_type == 'danger',
            },
        }
