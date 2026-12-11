# -*- coding: utf-8 -*-
"""GROUPINGS P1 — the Group screen's half of groupings.

`get_room()` gains four keys (empty while the feature flag is off or the
reader has no read access) and the screen gains the write doors the "Add a
grouping" studio uses. Every write is gated by `_require_write`, refuses in
plain words while the flag is off, and returns the whole room — the same
contract as every other write on this screen (`create_division` & co).
"""

import logging

from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

from .pb_grouping import groupings_on

_logger = logging.getLogger(__name__)

MAX_PEOPLE = 8
MAX_UNITS = 500
MAX_NAME = 120
#: GROUPINGS P5 — "Another field" guidance (handover §3).
SAMPLE = 6              # value labels shown in the peek
MANY_UNITS = 50         # "This would make <n> units…" above this
SCATTER_MIN = 10        # a text field needs this many people with a value
SCATTER_SHARE = 0.8     # …and this share of distinct values to be "scattered"


class PbGroupRoomGroupings(models.AbstractModel):
    _inherit = 'pb.group.room'

    # ============================================================== the read
    @api.model
    def get_room(self):
        payload = super().get_room()
        payload.update(self._groupings_payload(payload))
        return payload

    @api.model
    def _groupings_empty(self):
        return {'groupings_on': False, 'groupings': [],
                'grouping_fields': [], 'grouping_other_fields': [],
                'grouping_draft': None}

    @api.model
    def _groupings_payload(self, payload):
        if not payload.get('allowed') or not groupings_on(self.env):
            return self._groupings_empty()
        Grouping = self.env['pb.grouping'].sudo()
        self._safe(Grouping._ensure_builtin, default=None)
        live = Grouping.search([('state', '=', 'live')])
        draft = self._my_draft()
        for grouping in (live | draft).filtered(lambda g: g.kind == 'field'):
            self._safe(grouping.sync_units, default=None)
        rows = []
        for grouping in live:
            row = self._safe(lambda g=grouping: self._grouping_row(g, payload),
                             default=None)
            if row:
                rows.append(row)
        # The built-in first, whatever its sequence says.
        rows.sort(key=lambda r: (not r['main'],))
        return {
            'groupings_on': True,
            'groupings': rows,
            'grouping_fields': self._safe(
                lambda: self._grouping_fields(live), default=[]),
            # GROUPINGS P5 — "Another field": names and labels only, never
            # a count (a count is asked for one field at a time, on pick).
            'grouping_other_fields': self._safe(
                lambda: self._grouping_other_fields(live), default=[]),
            'grouping_draft': (self._safe(
                lambda: self._grouping_row(draft, payload), default=None)
                if draft else None),
        }

    @api.model
    def _my_draft(self):
        """The reader's own unfinished grouping, if any (one per reader)."""
        return self.env['pb.grouping'].sudo().search(
            [('state', '=', 'draft'), ('kind', '=', 'field'),
             ('create_uid', '=', self.env.uid)], order='id desc', limit=1)

    @api.model
    def _grouping_row(self, grouping, payload):
        grouping.ensure_one()
        entry = (grouping._catalogue_entry(grouping.field_name)
                 if grouping.kind == 'field' else None)
        row = {
            'id': grouping.id,
            'name': grouping._display_name_for_screen(),
            'kind': grouping.kind,
            'field': grouping.field_name or '',
            'field_label': grouping._field_label(),
            'icon': (entry or {}).get('icon') or (
                'layers' if grouping.kind == 'division' else 'tag'),
            'custom': bool((entry or {}).get('custom')),
            # GROUPINGS P5: split by a field from the "Another field" list
            'other': bool((entry or {}).get('other')),
            'main': grouping.kind == 'division',
            'state': grouping.state,
            'field_missing': grouping._field_missing(),
            'units': [],
            'no_value': 0,
        }
        if grouping.kind == 'division':
            # The SAME figures the Divisions card below draws, so the two
            # cards can never disagree about a number.
            row['units'] = [{'id': d['id'], 'key': 'division:%d' % d['id'],
                             'name': d['name'], 'people': d['people'],
                             'values': []}
                            for d in payload.get('divisions') or []]
            row['no_value'] = payload.get('unassigned') or 0
            return row
        counts = grouping._value_counts()
        for unit in grouping.unit_ids[:MAX_UNITS]:
            if not unit.active:
                continue
            values = [{'key': v.key, 'label': v.label or v.key,
                       'people': counts.get(v.key, {}).get('people', 0)}
                      for v in unit.value_ids]
            row['units'].append({
                'id': unit.id, 'key': 'unit:%d' % unit.id,
                'name': unit.name or '',
                'people': sum(v['people'] for v in values),
                'values': values,
            })
        row['no_value'] = counts.get('', {}).get('people', 0)
        return row

    @api.model
    def _grouping_fields(self, live):
        taken = set(live.filtered(lambda g: g.kind == 'field')
                    .mapped('field_name'))
        Grouping = self.env['pb.grouping']
        out = []
        for entry in Grouping._field_catalogue():
            counts = self._safe(
                lambda f=entry['field']: Grouping._value_counts_for(f),
                default={})
            out.append(dict(entry,
                            values=len([k for k in counts if k]),
                            blank=counts.get('', {}).get('people', 0),
                            taken=entry['field'] in taken))
        return out

    @api.model
    def _grouping_other_fields(self, live):
        taken = set(live.filtered(lambda g: g.kind == 'field')
                    .mapped('field_name'))
        return [dict(entry, taken=entry['field'] in taken)
                for entry in self.env['pb.grouping']._other_fields()]

    # ============================================================= the gates
    @api.model
    def _require_groupings(self):
        if not groupings_on(self.env):
            raise UserError(_(
                "Groupings are not switched on for this database yet."))
        return True

    @api.model
    def _require_read(self):
        if not self._can_read():
            raise AccessError(_(
                "You can look at the group, but this is for an "
                "administrator."))
        return True

    @api.model
    def _grouping(self, grouping_id, kind=None):
        grouping = self.env['pb.grouping'].sudo().browse(
            int(grouping_id or 0)).exists()
        if not grouping or not grouping.active:
            raise UserError(_("That grouping is no longer here."))
        if kind and grouping.kind != kind:
            raise UserError(_(
                "The department grouping is built in. Change its units with "
                "Edit units on its tile."))
        return grouping

    @api.model
    def _clean_grouping_name(self, value):
        name = (value or '').strip()[:MAX_NAME]
        if not name:
            raise UserError(_("Give it a name first."))
        return name

    # ============================================================ the writes
    @api.model
    def start_grouping(self, field_name):
        """Create the reader's draft for a field, or re-aim the one they
        already have. A draft changing field starts again from scratch: it
        has never been used by anything, so nothing is lost."""
        self._require_write()
        self._require_groupings()
        Grouping = self.env['pb.grouping'].sudo()
        # GROUPINGS P5: resolved as the READER (not sudo), so a field outside
        # their "Another field" list is refused whatever the client sends.
        entry = self.env['pb.grouping']._catalogue_entry(field_name or '')
        if not entry:
            raise UserError(_("Pick one of the fields on the list."))
        clash = Grouping.search([('kind', '=', 'field'),
                                 ('field_name', '=', entry['field']),
                                 ('state', '=', 'live')], limit=1)
        if clash:
            raise UserError(_(
                "%(field)s already has a grouping: %(name)s. Use that one, "
                "or put it away first.",
                field=entry['label'], name=clash.name))
        draft = self._my_draft()
        if draft and draft.field_name != entry['field']:
            draft.value_ids.unlink()
            draft.with_context(active_test=False).unit_ids.unlink()
            draft.write({'field_name': entry['field'],
                         'name': entry['label']})
        elif not draft:
            last = Grouping.with_context(active_test=False).search(
                [], order='sequence desc', limit=1)
            draft = Grouping.create({
                'name': entry['label'], 'kind': 'field',
                'field_name': entry['field'], 'state': 'draft',
                'sequence': max((last.sequence or 0) + 1, 10),
            })
        draft.sync_units()
        return self.get_room()

    @api.model
    def grouping_field_peek(self, field_name):
        """GROUPINGS P5 — what one field would make, before it is picked:
        `{field, values, blank, people, sample, many, scattered}`. One grouped
        count under sudo; labels and numbers only, never a person. Refuses a
        field that is neither a tile nor on the reader's "Another field"
        list, whatever the client sends."""
        self._require_write()
        self._require_groupings()
        Grouping = self.env['pb.grouping'].sudo()
        entry = self.env['pb.grouping']._catalogue_entry(field_name or '')
        if not entry:
            raise UserError(_("Pick one of the fields on the list."))
        counts = Grouping._value_counts_for(entry['field'])
        rows = sorted(((key, row) for key, row in counts.items() if key),
                      key=lambda kv: (-kv[1]['people'], kv[1]['label'] or ''))
        blank = counts.get('', {}).get('people', 0)
        placed = sum(row['people'] for _key, row in rows)
        values = len(rows)
        field = self.env['hr.employee']._fields.get(entry['field'])
        scattered = bool(
            field is not None and field.type == 'char'
            and placed >= SCATTER_MIN and values >= placed * SCATTER_SHARE)
        return {
            'field': entry['field'],
            'values': values,
            'blank': blank,
            'people': placed + blank,
            'sample': [row['label'] or key for key, row in rows[:SAMPLE]],
            'many': values > MANY_UNITS,
            'scattered': scattered,
        }

    @api.model
    def rename_grouping(self, grouping_id, name):
        self._require_write()
        self._require_groupings()
        grouping = self._grouping(grouping_id)
        grouping.write({'name': self._clean_grouping_name(name)})
        return self.get_room()

    @api.model
    def _unit(self, unit_id):
        unit = self.env['pb.grouping.unit'].sudo().browse(
            int(unit_id or 0)).exists()
        if not unit or not unit.active or not unit.grouping_id.active:
            raise UserError(_("That unit is no longer here."))
        return unit

    @api.model
    def rename_unit(self, unit_id, name):
        self._require_write()
        self._require_groupings()
        unit = self._unit(unit_id)
        unit.write({'name': self._clean_grouping_name(name),
                    'named_by_hand': True})
        unit._refresh_holder_labels()
        return self.get_room()

    @api.model
    def merge_units(self, grouping_id, unit_ids):
        """Move every value of the other units into the FIRST one, archive
        the emptied units (never delete: P2 may hang responsibilities on a
        unit), and name the kept unit after all of them while it still
        carries its automatic name."""
        self._require_write()
        self._require_groupings()
        grouping = self._grouping(grouping_id, kind='field')
        wanted = []
        for unit_id in (unit_ids or [])[:MAX_UNITS]:
            unit_id = int(unit_id or 0)
            if unit_id and unit_id not in wanted:
                wanted.append(unit_id)
        Unit = self.env['pb.grouping.unit'].sudo()
        units = [Unit.browse(u).exists() for u in wanted]
        units = [u for u in units if u and u.active]
        if len(units) < 2:
            raise UserError(_("Tick two or more units to merge them."))
        if any(u.grouping_id != grouping for u in units):
            raise UserError(_(
                "Only units of the same grouping can be merged."))
        keep, rest = units[0], units[1:]
        # GROUPINGS P2 — the people named on the merged units move to the
        # kept one. Checked BEFORE anything changes: a responsibility held
        # on two of them at overlapping dates would leave the kept unit with
        # two people and nobody able to say which one decides.
        moving = Unit.browse([u.id for u in rest])._holder_rows()
        self._check_merge_holders(units, keep._holder_rows() | moving)
        names = [u.name for u in units]
        for unit in rest:
            unit.value_ids.write({'unit_id': keep.id})
            unit.write({'active': False})
        if not keep.named_by_hand:
            keep.write({'name': ' + '.join(names)[:MAX_NAME]})
        if moving:
            moving.write({'scope_key': keep._scope_key(),
                          'scope_label': keep.name})
        keep._refresh_holder_labels()
        return self.get_room()

    @api.model
    def _check_merge_holders(self, units, rows):
        """Refuse a merge that would put two holders of one responsibility
        (same company, overlapping dates) on the kept unit. A group of people
        counts too: two groups on one unit would hide one of them."""
        names = {unit._scope_key(): unit.name for unit in units}
        seen = {}
        for row in rows.sorted('id'):
            mark = (row.company_id.id, row.role_id.id)
            for other in seen.get(mark, []):
                if other.scope_key != row.scope_key \
                        and other._overlaps(row):
                    raise UserError(_(
                        "%(role)s has a person in both %(one)s and %(two)s. "
                        "Keep one of them in Approvals, People & backups, "
                        "then merge.",
                        role=row.role_id.name or '',
                        one=names.get(other.scope_key, ''),
                        two=names.get(row.scope_key, '')))
            seen.setdefault(mark, []).append(row)
        return True

    @api.model
    def split_unit(self, unit_id):
        """Every value but the first goes back to a unit of its own."""
        self._require_write()
        self._require_groupings()
        unit = self._unit(unit_id)
        values = unit.value_ids.sorted('id')
        if len(values) < 2:
            raise UserError(_("This unit has only one value."))
        Unit = self.env['pb.grouping.unit'].sudo()
        for value in values[1:]:
            fresh = Unit.create({'grouping_id': unit.grouping_id.id,
                                 'name': (value.label or value.key)[:MAX_NAME],
                                 'sequence': unit.sequence})
            value.write({'unit_id': fresh.id})
        if not unit.named_by_hand:
            unit.write({'name': (values[0].label or values[0].key)[:MAX_NAME]})
        # GROUPINGS P2 — the people named on the unit stay on it.
        unit._refresh_holder_labels()
        return self.get_room()

    @api.model
    def publish_grouping(self, grouping_id):
        self._require_write()
        self._require_groupings()
        grouping = self._grouping(grouping_id, kind='field')
        if grouping.state == 'live':
            return self.get_room()
        if grouping._field_missing():
            raise UserError(_(
                "This field was removed. Pick another field."))
        grouping.sync_units()
        if not grouping.unit_ids.filtered('active'):
            raise UserError(_(
                "Nobody has a value in this field yet, so there are no "
                "units. Pick another field."))
        clash = self.env['pb.grouping'].sudo().search(
            [('id', '!=', grouping.id), ('kind', '=', 'field'),
             ('field_name', '=', grouping.field_name),
             ('state', '=', 'live')], limit=1)
        if clash:
            raise UserError(_(
                "%(field)s already has a grouping: %(name)s. Use that one, "
                "or put it away first.",
                field=grouping._field_label() or grouping.field_name,
                name=clash.name))
        grouping.write({'state': 'live'})
        room = self.get_room()
        room['published_id'] = grouping.id
        return room

    @api.model
    def archive_grouping(self, grouping_id):
        """Put a grouping in use away. Never the built-in."""
        self._require_write()
        self._require_groupings()
        grouping = self._grouping(grouping_id, kind='field')
        uses = self.env['pb.grouping']._grouping_in_use(grouping)
        if uses:
            raise UserError(_(
                "%(name)s is still used by: %(uses)s. Change those first.",
                name=grouping._display_name_for_screen(), uses='; '.join(uses)))
        grouping.write({'active': False})
        return self.get_room()

    @api.model
    def discard_grouping_draft(self, grouping_id):
        self._require_write()
        self._require_groupings()
        grouping = self._grouping(grouping_id, kind='field')
        if grouping.state != 'draft':
            raise UserError(_(
                "This grouping is in use. Put it away instead."))
        grouping.unlink()
        return self.get_room()

    # ============================================================== try it
    @api.model
    def try_grouping_person(self, grouping_id, employee_id):
        """Which unit a person lands in — the server's own answer, from the
        same resolver approvals will call."""
        self._require_read()
        self._require_groupings()
        grouping = self._grouping(grouping_id)
        Grouping = self.env['pb.grouping'].sudo()
        employee = self.env['hr.employee'].sudo().search(
            Grouping._employee_domain() + [('id', '=', int(employee_id or 0))],
            limit=1)
        if not employee:
            raise UserError(_("That person is not in your group."))
        key = grouping.scope_key_for(employee)
        return {'employee': employee.name or '',
                'unit': Grouping.unit_label(key) if key else ''}

    @api.model
    def grouping_people(self, term=None):
        """Up to eight people in scope whose name matches, for "Try a
        person". Name and job title only — what every colleague can already
        see on the public employee card."""
        self._require_read()
        self._require_groupings()
        Grouping = self.env['pb.grouping'].sudo()
        domain = Grouping._employee_domain()
        term = (term or '').strip()[:MAX_NAME]
        if term:
            domain = domain + [('name', 'ilike', term)]
        people = self.env['hr.employee'].sudo().search(
            domain, order='name', limit=MAX_PEOPLE)
        return [{'id': p.id, 'name': p.name or '',
                 'sub': p.job_title or p.department_id.name or ''}
                for p in people]
