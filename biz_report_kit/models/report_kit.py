"""Server adapter and PDF frame values."""
from importlib import import_module
from io import BytesIO

from markupsafe import Markup
from odoo import api, models
from odoo.exceptions import UserError
# Use the underlying PDF library directly. The framework writer stamps its own
# creator and producer during write(), after any earlier metadata changes.
from PyPDF2 import PdfReader, PdfWriter

from ..kit import contract, docx, html, pptx, xlsx
from ..kit.charts.base import plain

RENDERERS = {'html': 'render_html', 'pdf': 'render_pdf',
             'xlsx': 'render_xlsx', 'docx': 'render_docx', 'pptx': 'render_pptx'}


def _metadata(data, title, author):
    reader, writer = PdfReader(BytesIO(data)), PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    creator = author or 'Report kit'
    writer.add_metadata({'/Title': title, '/Author': author,
                         '/Creator': creator, '/Producer': creator})
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


class ReportKit(models.AbstractModel):
    _name = 'biz.report.kit'
    _description = 'Report maker'

    @api.private
    @api.model
    def validate(self, doc):
        try:
            return contract.validate(doc, self.env._)
        except contract.ReportError as exc:
            raise UserError('\n'.join(exc.messages)) from None

    @api.private
    @api.model
    def render_html(self, doc):
        try:
            return html.to_html(doc, self.env._)
        except contract.ReportError as exc:
            raise UserError('\n'.join(exc.messages)) from None

    @api.private
    @api.model
    def render_pdf(self, doc):
        checked = self.validate(doc)
        meta, brand = checked['meta'], checked['brand']
        title = plain(meta['title'], checked)
        page = html.to_html(checked, self.env._, target='pdf')
        action = 'landscape' if meta['kind'] in ('one_page', 'deck') else 'portrait'
        report = self.env.ref('biz_report_kit.action_' + action)
        data = {'brk_body': Markup(page['html']), 'brk_css': Markup(page['css']),
                'brk_title': title, 'brk_logo': contract.logo_url(brand['logo_png_b64'], self.env._),
                'brk_brand': brand['name'], 'brk_meta': meta}
        pdf, _ext = report.with_context(force_report_rendering=True)._render_qweb_pdf(
            report, res_ids=None, data=data)
        return _metadata(pdf, title, brand['name'])

    @api.private
    @api.model
    def render_xlsx(self, doc):
        try:
            return xlsx.to_xlsx(doc, self.env._)
        except contract.ReportError as exc:
            raise UserError(str(exc)) from None

    @api.private
    @api.model
    def render_docx(self, doc):
        try:
            return docx.to_docx(doc, self.env._)
        except contract.ReportError as exc:
            raise UserError(str(exc)) from None

    @api.private
    @api.model
    def render_pptx(self, doc):
        try:
            return pptx.to_pptx(doc, self.env._)
        except contract.ReportError as exc:
            raise UserError(str(exc)) from None

    @api.private
    @api.model
    def formats_available(self):
        available = []
        for fmt in RENDERERS:
            if fmt in ('docx', 'pptx'):
                try:
                    import_module(fmt)
                except ImportError:
                    continue
            available.append(fmt)
        return available

    @api.private
    @api.model
    def render(self, doc, fmt):
        if not isinstance(fmt, str):
            raise UserError(self.env._('Choose a file type that is available.'))
        if fmt not in RENDERERS:
            self.validate(doc)
            _ = self.env._
            raise UserError({
                'xlsx': _('Excel files are not set up on this server yet.'),
                'docx': _('Word files are not set up on this server yet.'),
                'pptx': _('PowerPoint files are not set up on this server yet.'),
            }.get(fmt, _('Choose a file type that is available.')))
        return getattr(self, RENDERERS[fmt])(doc)


class ReportFrame(models.AbstractModel):
    _name = 'report.biz_report_kit.frame'
    _description = 'Printable report'

    @api.model
    def _get_report_values(self, docids, data=None):
        # Only the internal builder can supply trusted markup. Reject direct report URL input.
        if not data or not all(isinstance(data.get(k), Markup) for k in ('brk_body', 'brk_css')):
            raise UserError(self.env._('Open the report and choose Download.'))
        return {'doc_ids': [], 'doc_model': 'biz.report.job', 'docs': self.env['biz.report.job']}
