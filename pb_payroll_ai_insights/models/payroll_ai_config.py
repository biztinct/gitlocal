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
        ('openai', 'OpenAI (GPT-4o / GPT-4o-mini)'),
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

    api_key = fields.Char(
        string='API Key',
        help='API key for the selected AI provider',
    )

    model_name = fields.Char(
        string='Model Name',
        default='gpt-4o-mini',
        help='Model identifier (e.g., gpt-4o-mini, gpt-4o)',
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
        return self.provider_type in ('ollama', 'tesseract') or bool((self.api_key or '').strip())

    @api.model
    def settings_connections(self, purpose):
        providers = self._settings_providers(purpose)
        names = {'openai': 'OpenAI', 'anthropic': 'Anthropic', 'ollama': 'Ollama',
                 'tesseract': 'Tesseract'}
        return [{
            'id': row.id, 'name': names.get(row.provider_type, row.provider_type),
            'company': row.company_id.display_name, 'model': row.model_name or '',
            'enabled': row.is_active, 'ready': row._settings_ready(),
        } for row in providers if row.is_active or row._settings_ready()]

    @api.model
    def settings_change_connection(self, purpose, provider_id, enabled):
        row = self._settings_providers(purpose).filtered(lambda r: r.id == provider_id)
        if not row or type(enabled) is not bool:
            raise UserError(_('This provider is unavailable. Reopen the settings.'))
        if enabled and not row._settings_ready():
            raise UserError(_('Save a provider key before enabling this connection.'))
        row.write({'is_active': enabled})
        return self.settings_connections(purpose)

    @api.model
    def settings_test_connection(self, purpose, provider_id):
        row = self._settings_providers(purpose).filtered(lambda r: r.id == provider_id)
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

    def get_provider_config_dict(self):
        """Return config as dict for provider factory."""
        self.ensure_one()
        # Sanitize API key — strip invisible Unicode chars (U+202F etc.)
        # that can be introduced during copy-paste
        import re
        raw_key = self.api_key or ''
        clean_key = re.sub(r'[^\x20-\x7E]', '', raw_key).strip()
        return {
            'api_key': clean_key,
            'model_name': self.model_name or 'gpt-4o-mini',
            'base_url': self.base_url or None,
            'timeout': self.timeout or 120,
            'max_tokens': self.max_tokens or 2000,
            'temperature': self.temperature or 0.7,
        }

    def get_provider(self):
        """Get an instantiated AI provider."""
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
