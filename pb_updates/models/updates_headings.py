from odoo import _, api, models
from odoo.exceptions import AccessError

from odoo.addons.pb_records.models.pb_records_io import IDENTITY_COLS, MAX_ROWS
from .updates_joiners import START, TEAM


class UpdatesSheetHeadings(models.AbstractModel):
    _inherit = 'pb.updates.desk'

    @api.model
    def sheet_headings(self, job, topic_keys=None, config_id=0, month=None,
                       cutover=None, type_ids=None, filters=None):
        """Describe the visible workbook columns without exporting employee values."""
        desk = self._gate()
        if job not in ('new', 'change', 'oneoff', 'leave', 'ytd'):
            return {'ok': False, 'msg': _("Choose what to update first.")}
        if job == 'ytd':
            try:
                desk = self._ytd_gate()
            except AccessError as error:
                return {'ok': False, 'msg': str(error)}
        if not desk._may_export():
            return {'ok': False, 'msg': _(
                "Downloading a sheet needs permission to export employee "
                "records. Ask an administrator, or upload a file of your own.")}
        if job == 'new':
            if not self._may_hire() or not self._can_write(desk):
                return {'ok': False, 'msg': _("Needs permission to add employees")}
            _picked, _scheme, specs, _advances = self._joiner_sheet_layout(desk, config_id)
            heads = [{'label': label, 'need': i == 1 or cid in (TEAM, START),
                      'kind': 'identity' if cid is None else
                      'pay' if cid.startswith('c:') else 'field'}
                     for i, (label, cid, _fill) in enumerate(specs)]
            return {'ok': True, 'heads': heads, 'people': 0, 'total': len(heads)}

        people = desk._matching(filters or {}, ctx={})[:MAX_ROWS]
        if filters and not people:
            return {'ok': True, 'heads': [], 'total': 0, 'people': 0, 'empty_selection': True}
        heads = [{'label': _(label), 'kind': 'identity', 'need': False}
                 for _key, label in IDENTITY_COLS]
        approximate = False
        if job == 'change':
            approximate = len(people) >= 1000 and 'component' in (topic_keys or [])
            layout = self._lasting_sheet_layout(
                desk, topic_keys, filters, headings_only=True, approximate=approximate)
            if not layout['ok']:
                return layout
            cards = layout['cards']
        elif job == 'oneoff':
            month, refusal = self._oneoff_month(month)
            if refusal:
                return {'ok': False, 'msg': refusal}
            layout = self._oneoff_preview_cards(desk, people, month)
            if not layout['ok']:
                return layout
            cards = layout['cards']
        elif job == 'leave':
            cutover, refusal = self._leave_cutover(cutover)
            if refusal:
                return {'ok': False, 'msg': refusal}
            ctx = self._leave_sheet_scope(people.ids, cutover, headings_only=True)
            layout = self._leave_sheet_cards(ctx, type_ids)
            if not layout['ok']:
                return layout
            cards = layout['cards']
        else:
            _date, refusal = self._ytd_cover(cutover)
            if refusal:
                return {'ok': False, 'msg': refusal}
            companies = set(people.company_id.ids) | set(self.env.companies.ids)
            cards = self._ytd_sheet_cards(self._ytd_figures(sorted(companies)).values())
        for card in cards:
            heads.append({'label': card['label'], 'need': False,
                          'topic': card.get('group', ''),
                          'kind': 'pay' if job == 'oneoff' or card['id'].startswith('c:') else 'field'})
        return {'ok': True, 'heads': heads, 'total': len(heads), 'people': len(people),
                'approx': approximate}
