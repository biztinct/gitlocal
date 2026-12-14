from io import BytesIO

import xlsxwriter
from werkzeug.exceptions import Forbidden

from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request


class ReviewDownload(http.Controller):
    @http.route('/client-setup/to-do.xlsx', type='http', auth='user', methods=['GET'], sitemap=False)
    def download(self):
        try:
            review = request.env['pb.cs.plan'].review_settings()
        except AccessError:
            raise Forbidden() from None
        translate = request.env._
        out = BytesIO()
        statuses = {'new': translate('Not started'), 'planned': translate('Planned'), 'done': translate('Done')}
        with xlsxwriter.Workbook(out, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False}) as book:
            sheet = book.add_worksheet(translate('To-do list'))
            header = book.add_format({'bold': True, 'bg_color': '#E8E6FA'})
            text = book.add_format({'text_wrap': True, 'valign': 'top'})
            sheet.freeze_panes(1, 0)
            sheet.write_row(0, 0, [translate('No.'), translate('Requirement'), translate('From'),
                                   translate('Suggested way'), translate('Status')], header)
            for column, width in enumerate([10, 54, 30, 52, 20]):
                sheet.set_column(column, column, width)
            for index, row in enumerate((r for r in review['rows'] if r['kind'] == 'todo'), 1):
                sheet.write_row(index, 0, [row.get('number') or row['id'], row['text'], row['source'], row['suggestion'], statuses[row['todo']]], text)
        return request.make_response(out.getvalue(), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', 'attachment; filename="to-do.xlsx"'), ('Cache-Control', 'no-store')])
