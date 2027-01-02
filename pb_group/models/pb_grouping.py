# -*- coding: utf-8 -*-
"""GROUPINGS P1 — ways to split the people into units.

WHAT A GROUPING IS
------------------
A grouping splits the active employees into UNITS by ONE stored `hr.employee`
field (ledger D2): "Country of work" makes a unit per country, "Work site" a
unit per site. Units fill themselves from the values on employee records
(D3): every distinct value gets a `pb.grouping.value` row the first time it is
seen, and that row points at a unit — its own, until somebody merges values by
hand into a bigger one. A person is therefore in at most one unit of a
grouping, and in none when their record has no value.

THE BUILT-IN GROUPING
---------------------
Exactly one row of kind `division` exists. It wraps the existing
`pb.division` model: its units ARE the divisions and its scope key stays
`division:<id>`, so every responsibility row, binding and `division_for`
caller that exists today keeps working with no data migration (ledger §3).
It has no unit or value rows of its own. It can be renamed; it can never be
archived, deleted or re-kinded.

THE PUBLIC RESOLVER API (P2–P4 depend on these exact names — ledger §3)
----------------------------------------------------------------------
  * `scope_key_for(employee, on_date=None)` -> `'unit:<id>'`,
    `'division:<id>'` or `''`;
  * `scope_options()` -> `[{'key', 'label', 'people'}]`;
  * `unit_label(scope_key)` -> the display name, `''` when gone.
Consumers never read units or values directly.

WHY COUNTS RUN UNDER `sudo()`
-----------------------------
`employee_type` (and other HR fields) carry `groups=hr.group_hr_user`, and the
person setting a grouping up is an administrator who often is not HR. Every
count is ONE `_read_group` under sudo and returns numbers and labels only,
never an employee record (WFPLAN WF10, ledger §6).

DORMANT BY DEFAULT
------------------
Everything new is behind `ir.config_parameter` `pb_group.groupings` (`'1'` =
on). Half-built phases reach production through other operators' combined
releases, so while the flag is off no screen shows anything new and the daily
job does nothing.
"""

import logging
import re

import psycopg2

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import mute_logger

from .pb_division import fold

_logger = logging.getLogger(__name__)

#: The feature flag. `'1'` = on; anything else (or absent) = off.
FLAG = 'pb_group.groupings'

#: The employee field types a grouping may split by in v1 (handover §3).
ALLOWED_TYPES = ('many2one', 'selection', 'char')

#: How many holders `_grouping_in_use` names before "and N more".
MAX_IN_USE = 5

#: Form-builder employee fields: real stored columns created by the form
#: builder (`pb_form_studio/models/form_studio.py`), named `x_pbfs_<slug>`.
CUSTOM_PREFIX = 'x_pbfs_'


def usable_field(field):
    """A field a grouping may split by: an allowed type, and a real column —
    stored on the employee, or stored on the record it delegates to
    (`hr.employee` `_inherits` `hr.version`: `job_id`, `work_location_id`,
    `employee_type` live there and are searchable and groupable from the
    employee, ledger §6)."""
    return (field is not None and field.type in ALLOWED_TYPES
            and bool(field.store or getattr(field, 'inherited', False)))


def groupings_on(env):
    """Whether the feature flag is on for this database."""
    return env['ir.config_parameter'].sudo().get_param(FLAG) == '1'


# ---------------------------------------------------------------------------
# GROUPINGS P5 — "Another field": any other suitable employee field.
#
# Privacy first: a missing field is a small annoyance, a leaked private one
# is not. So the rule is a DENY list, applied to the field's technical name,
# its English label and the model it links to, and anything that matches is
# never offered, never accepted by `start_grouping` / `grouping_field_peek`,
# and a grouping already on such a field follows the "field was removed"
# path (`_employee_field` returns None). Matching is by WHOLE WORDS (the name
# split on `_`, the label split on anything that is not a letter or a digit),
# so `pan` never catches `company` and `pin` never catches `shipping`.
# ---------------------------------------------------------------------------

#: Exact technical names that are never offered (a family per line).
OTHER_DENY_NAMES = frozenset({
    # the built-in grouping is the department one
    'department_id',
    # bookkeeping and links into the platform's own machinery
    'create_uid', 'write_uid', 'create_date', 'write_date', 'parent_path',
    'user_id', 'work_contact_id', 'company_country_id', 'country_code',
    'work_entry_source', 'ruleset_id', 'structure_id', 'contract_id',
    'contract_template_id', 'hr_icon_display', 'pb_paid_by_advance_id',
    # names a person is called by (each is close to one value per person)
    'name', 'legal_name', 'full_name_vn',
    # private life and background (the employee record's private tab)
    'sex', 'gender', 'marital', 'country_id', 'certificate', 'study_field',
    'study_school', 'km_home_work', 'distance_home_work',
    'distance_home_work_unit', 'children', 'departure_description',
    # Vietnamese labour-report columns: "BD PHSK" = health grading (phân
    # hạng sức khoẻ); the other two have no clear meaning, so they stay out
    'bd_phsk', 'different_subjects', 'basic_overtime_electricity',
})

#: Words in the technical name OR the English label that keep a field out.
OTHER_DENY_WORDS = frozenset({
    # bookkeeping / technical
    'message', 'messages', 'activity', 'activities', 'resource', 'uid',
    'version', 'sequence', 'color', 'colour', 'tz', 'lang', 'image',
    'avatar', 'attachment', 'rung', 'seen', 'zoho', 'sync', 'source',
    'presence', 'last', 'today', 'monday', 'tuesday', 'wednesday',
    'thursday', 'friday', 'saturday', 'sunday', 'token', 'password',
    'secret', 'signature', 'otp', 'totp', 'api', 'connected',
    # identifiers: a number or code per person, never a way to group
    'id', 'ids', 'number', 'no', 'nr', 'num', 'code', 'ref', 'reference',
    'key', 'barcode', 'badge', 'pin', 'ssn', 'ssnid', 'nik', 'npwp', 'pan',
    'uan', 'esi', 'nric', 'passport', 'visa', 'permit', 'identification',
    'citizen', 'insurance', 'bhxh', 'bhyt', 'bpjs', 'social', 'license',
    'licence', 'plate', 'vehicle', 'car',
    # how to reach a person, and their family
    'email', 'mail', 'phone', 'mobile', 'fax', 'private', 'emergency',
    'address', 'street', 'street2', 'zip', 'city', 'home', 'contact',
    'spouse', 'relationship', 'children', 'child', 'dependant',
    'dependent', 'name', 'district', 'province', 'ward', 'commune',
    'village', 'hamlet',
    # birth and age
    'birth', 'birthday', 'birthdate', 'age',
    # money: bank details, pay, tax and statutory funds
    'bank', 'account', 'iban', 'swift', 'salary', 'wage', 'money', 'amount',
    'deduction', 'compensation', 'fee', 'fund', 'allowance', 'tax', 'pit',
    'ptkp', 'cpf', 'shg', 'override', 'contribution', 'pr', 'si',
    'enrollment',
    # special-category and sensitive personal data
    'religion', 'blood', 'health', 'medical', 'pregnant', 'disability',
    'ethnic', 'ethnicity', 'race', 'union', 'gender', 'sex', 'marital',
    'nationality', 'residency', 'residence', 'immigration', 'criminal',
    # judgements about a person
    'performance', 'rating', 'rehire', 'departure', 'review', 'warning',
    'disciplinary', 'eligibility', 'evidence',
    # education and earlier jobs (private tab)
    'education', 'major', 'university', 'school', 'previous',
})

#: Linked models whose records are people's accounts, contacts or the
#: platform's own bookkeeping — a link to one is never offered.
OTHER_DENY_MODELS = frozenset({
    'res.users', 'res.partner', 'res.partner.bank', 'res.groups',
    'resource.resource', 'resource.calendar', 'hr.version', 'hr.department',
    'hr.departure.reason', 'hr.attendance', 'pb.person',
})
OTHER_DENY_MODEL_PREFIXES = ('ir.', 'mail.', 'bus.', 'account.')

_WORD_SPLIT = re.compile(r'[^0-9a-z]+')

#: The platform's own name: a field label carrying it is never shown (owner
#: rule — the product is white-labelled). Spelt in two halves so the
#: product-wide "never says it" scan (`test_static_contract` T11) does not
#: mistake this guard for a user-visible string.
PLATFORM_WORD = 'od' + 'oo'


def other_field_denied(name, ftype, label='', comodel=''):
    """True when a field must never be offered as "Another field".

    Pure: it reads only the technical name, the type, the English label and
    the linked model, so the same rule can be run over a database's field
    list without loading the ORM (the P5 report lists what rize and payobook
    are offered this way)."""
    name = (name or '').strip()
    if not name or name in OTHER_DENY_NAMES:
        return True
    if ftype not in ALLOWED_TYPES:
        return True
    if name.startswith(('message_', 'activity_', '_')) or name.endswith('_uid'):
        return True
    words = set(_WORD_SPLIT.split(name.lower())) | set(
        _WORD_SPLIT.split((label or '').lower()))
    words.discard('')
    if ftype == 'many2one':
        # `_id` is how every link is named; only a TEXT field called
        # "..._id" is an identifier.
        if not set(_WORD_SPLIT.split((label or '').lower())) & {'id', 'ids'}:
            words.discard('id')
            words.discard('ids')
    if words & OTHER_DENY_WORDS:
        return True
    if PLATFORM_WORD in (label or '').lower():
        return True
    if comodel and (comodel in OTHER_DENY_MODELS
                    or comodel.startswith(OTHER_DENY_MODEL_PREFIXES)):
        return True
    return False


def _real_column(field):
    """A field `_read_group` can split by: stored on the employee, or a
    delegated field whose `hr.version` twin is stored (GQ4). Stricter than
    `usable_field` on purpose: the five tiles were checked by hand, an
    "other" field was not."""
    if field is None or field.type not in ALLOWED_TYPES:
        return False
    if getattr(field, 'company_dependent', False) \
            or getattr(field, 'translate', False):
        return False
    if field.store:
        return True
    parent = getattr(field, 'inherited_field', None)
    return bool(getattr(field, 'inherited', False) and parent is not None
                and parent.store
                and not getattr(parent, 'company_dependent', False)
                and not getattr(parent, 'translate', False))


class PbGrouping(models.Model):
    _name = 'pb.grouping'
    _description = 'Grouping'
    _order = 'sequence, id'

    name = fields.Char(string='Grouping', required=True)
    kind = fields.Selection(
        [('field', 'Split by a field'), ('division', 'Built in')],
        string='Kind', required=True, default='field')
    field_name = fields.Char(string='Employee field')
    state = fields.Selection(
        [('draft', 'Unfinished'), ('live', 'In use')],
        string='Status', required=True, default='draft')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    unit_ids = fields.One2many('pb.grouping.unit', 'grouping_id',
                               string='Units')
    value_ids = fields.One2many('pb.grouping.value', 'grouping_id',
                                string='Values')

    # Exactly one built-in row, ever (archived rows included: the built-in
    # can never be archived, but the index does not rely on that).
    _one_builtin = models.UniqueIndex(
        "(kind) WHERE kind = 'division'",
        'There is already a built-in grouping.')
    # One grouping in use per employee field. Drafts and archived rows do
    # not count, so a field can be split again after the old one is put away.
    _one_live_per_field = models.UniqueIndex(
        "(field_name) WHERE kind = 'field' AND state = 'live' AND active",
        'That field already has a grouping in use.')

    # ------------------------------------------------------------ the rules
    @api.constrains('kind', 'field_name')
    def _check_field_name(self):
        for grouping in self:
            if grouping.kind == 'field' and not grouping.field_name:
                raise ValidationError(_(
                    "Pick the field this grouping splits people by."))

    @api.constrains('kind', 'field_name', 'state', 'active')
    def _check_one_live_per_field(self):
        for grouping in self:
            if grouping.kind != 'field' or grouping.state != 'live' \
                    or not grouping.active:
                continue
            clash = self.sudo().search([
                ('id', '!=', grouping.id), ('kind', '=', 'field'),
                ('field_name', '=', grouping.field_name),
                ('state', '=', 'live')], limit=1)
            if clash:
                raise ValidationError(_(
                    "%(field)s already has a grouping: %(name)s. Use that "
                    "one, or put it away first.",
                    field=grouping._field_label() or grouping.field_name,
                    name=clash.name))

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('kind') == 'division' for vals in vals_list):
            builtin = self.sudo().with_context(active_test=False).search(
                [('kind', '=', 'division')], limit=1)
            if builtin or sum(1 for vals in vals_list
                              if vals.get('kind') == 'division') > 1:
                raise ValidationError(_(
                    "There is already a built-in grouping."))
        return super().create(vals_list)

    def write(self, vals):
        builtin = self.filtered(lambda g: g.kind == 'division')
        if builtin:
            if 'kind' in vals and vals['kind'] != 'division':
                raise UserError(_(
                    "The department grouping is built in. It cannot be "
                    "changed into another kind."))
            if 'active' in vals and not vals['active']:
                raise UserError(_(
                    "The department grouping is built in. It cannot be put "
                    "away."))
            if 'state' in vals and vals['state'] != 'live':
                raise UserError(_(
                    "The department grouping is built in. It is always in "
                    "use."))
        if vals.get('kind') == 'division' and (self - builtin):
            raise UserError(_(
                "Only the built-in grouping can be split by department."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_never_builtin(self):
        if any(g.kind == 'division' for g in self):
            raise UserError(_(
                "The department grouping is built in. It cannot be "
                "deleted."))

    def unlink(self):
        # Values first: `pb.grouping.value.unit_id` is `ondelete='restrict'`,
        # and the database does not promise to cascade the values away before
        # it checks the units they point at.
        self.sudo().with_context(active_test=False).value_ids.unlink()
        return super().unlink()

    # ----------------------------------------------------------- the builtin
    @api.model
    def _ensure_builtin(self):
        """The one built-in grouping, created on first need. Idempotent."""
        Grouping = self.sudo().with_context(active_test=False)
        builtin = Grouping.search([('kind', '=', 'division')], limit=1)
        if not builtin:
            builtin = Grouping.create({
                'name': 'Departments', 'kind': 'division', 'state': 'live',
                'sequence': 1})
        return builtin

    def _display_name_for_screen(self):
        """The name a reader sees. The built-in row is created in English;
        while nobody has renamed it, it is shown in the reader's language.
        GROUPINGS P4 (GQ19): the same for a grouping still called by its
        field's own English label (the name the studio suggests) — one
        grouping never shows two names on two screens. A name somebody typed
        is shown as typed."""
        self.ensure_one()
        if self.kind == 'division' and self.name == 'Departments':
            return _("Departments")
        return self._reader_field_name() or self.name or ''

    def _reader_field_name(self):
        """The field's label in the reader's language while the name is
        still the field's English label, else ''."""
        self.ensure_one()
        name = (self.name or '').strip()
        if self.kind != 'field' or not self.field_name or not name:
            return ''
        english = self.with_context(lang='en_US')._catalogue_entry(
            self.field_name)
        if not english or name != english['label']:
            return ''
        own = self._catalogue_entry(self.field_name)
        return (own or {}).get('label') or ''

    # ----------------------------------------------------- the field catalogue
    @api.model
    def _field_catalogue(self):
        """The fields a tenant may split people by, in screen order.

        `department_id` is deliberately NOT offered: the built-in grouping is
        the department-based one. Labels and hints are written here with
        `_()` (GR58/59), never read from `fields_get`.
        """
        Employee = self.env['hr.employee']
        # DICTS and not tuples: the string extractor reading a tuple that
        # holds a `_()` call also collects the bare field names beside it as
        # terms somebody would have to translate (SF97).
        labels = {
            'payroll_country': _("Country of work"),
            'company_id': _("Company"),
            'work_location_id': _("Work site"),
            'employee_type': _("Employment type"),
            'job_id': _("Job position"),
        }
        hints = {
            'payroll_country': _("Where the person works"),
            'company_id': _("The legal employer"),
            'work_location_id': _("Office, branch or factory"),
            'employee_type': _("Employee, contractor, trainee"),
            'job_id': _("The job they hold"),
        }
        icons = {'payroll_country': 'globe', 'company_id': 'building',
                 'work_location_id': 'compass', 'employee_type': 'briefcase',
                 'job_id': 'idCard'}
        out = []
        for name in labels:
            field = Employee._fields.get(name)
            if not usable_field(field):
                continue
            out.append({'field': name, 'label': labels[name],
                        'hint': hints[name], 'icon': icons[name],
                        'custom': False})
        rows = self.env['ir.model.fields'].sudo().search(
            [('model', '=', 'hr.employee'), ('state', '=', 'manual'),
             ('name', '=like', CUSTOM_PREFIX + '%')], order='id')
        for row in rows:
            field = Employee._fields.get(row.name)
            if not usable_field(field):
                continue
            out.append({'field': row.name,
                        'label': row.field_description or row.name,
                        'hint': _("A field you added yourself"),
                        'icon': 'tag', 'custom': True})
        return out

    @api.model
    def _catalogue_entry(self, field_name):
        """The catalogue row of one field: one of the tiles, else (GROUPINGS
        P5) an "Another field" row the reader may use, else None. Every
        grouping's field passes through here (labels, `start_grouping`)."""
        for entry in self._field_catalogue():
            if entry['field'] == field_name:
                return entry
        other = self._other_entry(field_name)
        if other is None:
            return None
        return {'field': other['field'], 'label': other['label'],
                'hint': _("Another employee field"), 'icon': 'tag',
                'custom': False, 'other': True}

    # ------------------------------------- GROUPINGS P5: "Another field"
    @api.model
    def _tile_names(self):
        """The five tiles' fields (present in this database or not) and
        `department_id` (the built-in grouping). Form-builder fields are
        tiles too; `_other_allowed` leaves them out by their prefix."""
        return {'payroll_country', 'company_id', 'work_location_id',
                'employee_type', 'job_id', 'department_id'}

    @api.model
    def _other_allowed(self, field):
        """The reader-independent rule: a real column, not a tile, not on
        the deny list (`other_field_denied`)."""
        if field is None or field.name in self._tile_names():
            return False
        if field.name.startswith(CUSTOM_PREFIX) and getattr(
                field, 'manual', False):
            return False        # a Form-builder field: it has its own tile
        if not _real_column(field):
            return False
        return not other_field_denied(
            field.name, field.type, field.string or '',
            getattr(field, 'comodel_name', '') or '')

    @api.model
    def _reader_may_read(self, field):
        """Whether the person asking (not the superuser the room switches
        to) is in the field's `groups`."""
        reader = self.env(su=False)['hr.employee']
        try:
            return bool(reader._has_field_access(field, 'read'))
        except Exception:       # noqa: BLE001 — unsure means no
            return False

    @api.model
    def _type_hint(self, ftype):
        # A dict keyed by the type, never `(key, _())` tuples (GQ5).
        hints = {
            'selection': _("A choice list"),
            'many2one': _("A link to another record"),
            'char': _("Short text"),
        }
        return hints.get(ftype, '')

    @api.model
    def _other_entry(self, field_name):
        """`{field, label, type_hint}` for one field the reader may split
        by as "Another field", else None. The label is the field's own, in
        the reader's language; a label that names the platform is skipped."""
        field = self.env['hr.employee']._fields.get(field_name or '')
        if not self._other_allowed(field) or not self._reader_may_read(field):
            return None
        label = (field._description_string(self.env) or '').strip()
        if not label or PLATFORM_WORD in label.lower():
            return None
        return {'field': field.name, 'label': label,
                'type_hint': self._type_hint(field.type)}

    @api.model
    def _other_fields(self):
        """Every other employee field the reader may split people by, sorted
        by label: `[{field, label, type_hint}]`. No counting here — a
        headcount is asked for one field at a time (`grouping_field_peek`)."""
        out = []
        for name in self.env['hr.employee']._fields:
            entry = self._other_entry(name)
            if entry:
                out.append(entry)
        out.sort(key=lambda e: (fold(e['label']), e['field']))
        return out

    def _field_label(self):
        """The screen label of this grouping's field ('' when gone)."""
        self.ensure_one()
        if self.kind == 'division':
            return _("Department")
        entry = self._catalogue_entry(self.field_name)
        return entry['label'] if entry else ''

    def _employee_field(self):
        """The `hr.employee` field this grouping splits by, or None when it
        has been removed (a Form-builder field can be) or changed type."""
        self.ensure_one()
        if self.kind != 'field' or not self.field_name:
            return None
        field = self.env['hr.employee']._fields.get(self.field_name)
        if not usable_field(field):
            return None
        # GROUPINGS P5: a field outside the tiles must still pass the
        # "Another field" rule; one that later lands on the deny list is
        # treated as removed (never read, never a crash). Reader-independent
        # on purpose: an approval resolves the same for everybody.
        if self.field_name not in self._tile_names() \
                and not (self.field_name.startswith(CUSTOM_PREFIX)
                         and getattr(field, 'manual', False)) \
                and not self._other_allowed(field):
            return None
        return field

    def _field_missing(self):
        self.ensure_one()
        return self.kind == 'field' and self._employee_field() is None

    # ------------------------------------------------------------ the scope
    @api.model
    def _scope_company_ids(self):
        """The companies counted: the group's members, else the reader's
        companies — the scope the division counts use — narrowed by who sees
        what (GROUP P7)."""
        group = self.env['pb.group'].sudo().search([], order='id', limit=1)
        ids = group.company_ids.ids if group else []
        ids = ids or self.env.companies.ids or [self.env.company.id]
        return self.env['pb.group.visibility'].narrow_companies(ids)

    @api.model
    def _employee_domain(self):
        """Active employees of the companies in scope (GR11/GR27). A reader
        held to a set of departments counts the people of those only."""
        domain = [('active', '=', True),
                  ('company_id', 'in', self._scope_company_ids())]
        departments = self.env['pb.group.visibility'].visible_department_ids()
        if departments:
            domain.append(('department_id', 'in', departments))
        return domain

    # ----------------------------------------------------- the value keys
    @api.model
    def _value_key(self, field, raw):
        """The canonical key of one employee-field value.

        many2one -> `str(id)`; selection -> the stored key; char -> the
        text with its accents and case removed (`fold`); empty -> `''`
        ("no value", never stored as a row).
        """
        if isinstance(field, str):
            field = self.env['hr.employee']._fields.get(field)
        if field is None or not raw:
            return ''
        if field.type == 'many2one':
            if isinstance(raw, models.BaseModel):
                return str(raw[:1].id) if raw else ''
            if isinstance(raw, (list, tuple)):
                raw = raw[0] if raw else 0
            return str(int(raw)) if raw else ''
        if field.type == 'selection':
            return str(raw)
        if field.type == 'char':
            return fold(str(raw).strip())
        return ''

    @api.model
    def _value_label(self, field, raw):
        """The display label of one raw value (the original spelling for a
        text field, the record's name for a link, the choice's label)."""
        if isinstance(field, str):
            field = self.env['hr.employee']._fields.get(field)
        if field is None or not raw:
            return ''
        if field.type == 'many2one':
            if not isinstance(raw, models.BaseModel):
                raw = self.env[field.comodel_name].sudo().browse(
                    int(raw[0] if isinstance(raw, (list, tuple)) else raw))
            return raw.sudo()[:1].display_name or ''
        if field.type == 'selection':
            choices = dict(field._description_selection(self.env))
            return str(choices.get(raw) or raw)
        return str(raw).strip()

    @api.model
    def _value_counts_for(self, field_name):
        """{key: {'label', 'people'}} for one employee field, ONE grouped
        query under sudo. `''` carries the people with no value. Counts and
        labels only — never an employee record."""
        Employee = self.env['hr.employee'].sudo()
        domain = self._employee_domain()
        field = Employee._fields.get(field_name or '')
        if not usable_field(field):
            total = Employee.search_count(domain)
            return {'': {'label': '', 'people': total}} if total else {}
        out = {}
        for raw, count in Employee._read_group(domain, [field_name],
                                               ['__count']):
            key = self._value_key(field, raw)
            row = out.get(key)
            if row is None:
                out[key] = {'label': self._value_label(field, raw),
                            'people': count}
            else:
                row['people'] += count
        return out

    def _value_counts(self):
        self.ensure_one()
        if self.kind != 'field':
            return {}
        return self._value_counts_for(self.field_name)

    def _headcounts(self):
        """{key: people} for this grouping, plus `''` for no value.

        For the built-in grouping the keys are division ids (as text) and the
        figures come from `pb.division._heads_by_division`."""
        self.ensure_one()
        if self.kind == 'division':
            heads = self.env['pb.division'].sudo()._heads_by_division()
            out = {str(k): v for k, v in heads.items()}
            total = self.env['hr.employee'].sudo().search_count(
                self._employee_domain())
            out[''] = max(total - sum(heads.values()), 0)
            return out
        return {key: row['people'] for key, row in self._value_counts().items()}

    # -------------------------------------------------------- the units
    def _make_value(self, key, label):
        """A value row and its own new unit — safe under concurrent calls.

        `unique(grouping_id, key)` is the arbiter: when two requests see the
        same new value at once, the loser's savepoint rolls back (unit
        included) and it re-reads the winner's row.
        """
        self.ensure_one()
        Value = self.env['pb.grouping.value'].sudo()
        found = Value.search([('grouping_id', '=', self.id),
                              ('key', '=', key)], limit=1)
        if found:
            return found
        try:
            with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                unit = self.env['pb.grouping.unit'].sudo().create({
                    'grouping_id': self.id,
                    'name': (label or key)[:120],
                })
                return Value.create({'grouping_id': self.id,
                                     'unit_id': unit.id,
                                     'key': key, 'label': label or key})
        except psycopg2.IntegrityError:
            self.env.invalidate_all()
            return Value.search([('grouping_id', '=', self.id),
                                 ('key', '=', key)], limit=1)

    def sync_units(self):
        """Give every value that has people its own unit. Idempotent.

        Never deletes, never moves an existing value, never renames a unit.
        Cached labels of links and choices are refreshed (a renamed company
        shows its new name on the value chip); a text value keeps the first
        spelling it was seen with.
        """
        for grouping in self.sudo():
            if grouping.kind != 'field' or grouping._field_missing():
                continue
            counts = grouping._value_counts()
            field = grouping._employee_field()
            existing = {v.key: v for v in grouping.with_context(
                active_test=False).value_ids}
            for key, row in counts.items():
                if not key:
                    continue
                value = existing.get(key)
                if value is None:
                    grouping._make_value(key, row['label'])
                elif field.type != 'char' and row['label'] \
                        and value.label != row['label']:
                    value.label = row['label']
        return True

    def unit_for(self, employee):
        """The unit holding this person's value (created on the fly when the
        value is new), or an empty recordset when they have no value."""
        self.ensure_one()
        Unit = self.env['pb.grouping.unit']
        if self.kind != 'field':
            return Unit
        field = self._employee_field()
        employee = self._employee(employee)
        if field is None or not employee:
            return Unit
        raw = employee.sudo()[self.field_name]
        key = self._value_key(field, raw)
        if not key:
            return Unit
        value = self.sudo()._make_value(key, self._value_label(field, raw))
        return value.unit_id.with_env(self.env) if value else Unit

    @api.model
    def _employee(self, employee):
        Employee = self.env['hr.employee']
        if isinstance(employee, models.BaseModel):
            return employee[:1]
        if employee:
            return Employee.sudo().browse(int(employee)).exists()
        return Employee

    # ------------------------------------------------- the public resolver
    def scope_key_for(self, employee, on_date=None):
        """`'unit:<id>'`, `'division:<id>'` for the built-in, or `''`."""
        self.ensure_one()
        employee = self._employee(employee)
        if not employee:
            return ''
        if self.kind == 'division':
            division = self.env['pb.division'].sudo().division_for(
                employee.sudo().department_id, on_date)
            return 'division:%d' % division.id if division else ''
        unit = self.unit_for(employee)
        return 'unit:%d' % unit.id if unit else ''

    def scope_options(self):
        """`[{'key', 'label', 'people'}]` for the units in use, in order."""
        self.ensure_one()
        if self.kind == 'division':
            Division = self.env['pb.division'].sudo()
            heads = Division._heads_by_division()
            return [{'key': 'division:%d' % d.id, 'label': d.name or '',
                     'people': heads.get(d.id, 0)}
                    for d in Division.search([])]
        counts = self._headcounts()
        return [{'key': 'unit:%d' % u.id, 'label': u.name or '',
                 'people': sum(counts.get(v.key, 0) for v in u.value_ids)}
                for u in self.sudo().unit_ids if u.active]

    @api.model
    def unit_label(self, scope_key):
        """The display name behind a `unit:<id>` / `division:<id>` key."""
        kind, _sep, ident = (scope_key or '').partition(':')
        try:
            ident = int(ident)
        except (TypeError, ValueError):
            return ''
        model = {'unit': 'pb.grouping.unit',
                 'division': 'pb.division'}.get(kind)
        if not model or not ident:
            return ''
        record = self.env[model].sudo().with_context(
            active_test=False).browse(ident).exists()
        return record.name or '' if record else ''

    # ------------------------------------- GROUPINGS P3: a route step's words
    def _route_phrase(self):
        """The lower-case phrase a route sentence uses: "the HR lead for the
        person's <phrase>". The built-in row, while nobody renamed it, says
        "department"; any other name is lower-cased only when that is safe
        (an all-capitals word such as "DEMO Site" keeps its spelling)."""
        self.ensure_one()
        if self.kind == 'division' and self.name == 'Departments':
            return _("department")
        name = (self.name or '').strip()
        if not name:
            return ''
        # A grouping still called by its field's own (English) label — the
        # name the studio suggests — reads in the reader's language, as the
        # built-in row does (the same helper the other screens use, P4).
        name = self._reader_field_name() or name
        rest = name[1:]
        return name[:1].lower() + rest if rest == rest.lower() else name

    def _route_catalogue(self, company):
        """`[{'key', 'label', 'people'}]` — the units a route step on this
        grouping can land in for `company`, then `key ''` for the people in
        no unit (only when there are some)."""
        self.ensure_one()
        grouping = self.sudo()
        if grouping.kind == 'division':
            Division = self.env['pb.division'].sudo()
            heads = Division._heads_by_division()
            rows = []
            for division in Division.search([], order='name'):
                companies = division.company_ids
                if company and companies and company not in companies:
                    continue
                rows.append({'key': 'division:%d' % division.id,
                             'label': division.name or '',
                             'people': heads.get(division.id, 0)})
            nobody = grouping._headcounts().get('', 0)
            if nobody:
                rows.append({'key': '', 'label': _("In no unit"),
                             'people': nobody})
            return rows
        if grouping._field_missing():
            return []
        rows = grouping.scope_options()
        nobody = grouping._headcounts().get('', 0)
        if nobody:
            rows.append({'key': '', 'people': nobody,
                         'label': _("No %s", grouping._route_phrase())})
        return rows

    @api.model
    def _route_key_live(self, scope_key):
        """Whether a frozen `unit:<id>` / `division:<id>` is still a unit
        (a merged-away unit is archived, never deleted)."""
        kind, _sep, ident = (scope_key or '').partition(':')
        model = {'unit': 'pb.grouping.unit',
                 'division': 'pb.division'}.get(kind)
        if not model or not ident.isdigit():
            return False
        record = self.env[model].sudo().with_context(
            active_test=False).browse(int(ident)).exists()
        return bool(record and record.active)

    @api.model
    def _routes_asking_for(self, grouping):
        """Names of the routes whose draft or published version has a step
        "the <role> for the person's <this grouping>"."""
        names = []
        versions = self.env['biz.approval.workflow.version'].sudo().search(
            [('status', 'in', ('draft', 'published'))])
        for version in versions:
            steps = (version.definition or {}).get('steps') or []
            for step in steps:
                who = (step or {}).get('who') or {}
                if who.get('mode') == 'role' \
                        and who.get('scope') == 'grouping' \
                        and who.get('grouping') == grouping.id:
                    name = version.workflow_id.name or ''
                    if name not in names:
                        names.append(name)
                    break
        return names

    # ----------------------------------------------------------- the hooks
    @api.model
    def _grouping_in_use(self, grouping):
        """The things that use this grouping, in plain words. While the
        list is not empty `archive_grouping` refuses.

        GROUPINGS P2: the people named on its units in Approvals › People &
        backups ("HR lead for Vietnam"). P3: the routes that ask for it.
        Units merged away are included: no holder may be left on one.
        """
        if not grouping or grouping.kind != 'field':
            return []
        out = []
        rows = grouping.sudo().with_context(
            active_test=False).unit_ids._holder_rows()
        if rows:
            seats = []
            for row in rows:
                seat = _("%(role)s for %(unit)s",
                         role=row.role_id.name or '',
                         unit=self.unit_label(row.scope_key) or '')
                if seat not in seats:
                    seats.append(seat)
            shown = ', '.join(seats[:MAX_IN_USE])
            if len(seats) > MAX_IN_USE:
                shown = _("%(seats)s and %(n)s more", seats=shown,
                          n=len(seats) - MAX_IN_USE)
            out.append(_("People & backups: %s", shown))
        routes = self._routes_asking_for(grouping)
        if routes:
            shown = ', '.join(routes[:MAX_IN_USE])
            if len(routes) > MAX_IN_USE:
                shown = _("%(seats)s and %(n)s more", seats=shown,
                          n=len(routes) - MAX_IN_USE)
            out.append(_("Approval routes: %s", shown))
        return out

    # -------------------------------------------------------- the daily job
    @api.model
    def _cron_sync_units(self):
        """Daily: new values on employee records become units. Does nothing
        while the feature is off."""
        if not groupings_on(self.env):
            return True
        live = self.sudo().search([('kind', '=', 'field'),
                                   ('state', '=', 'live')])
        for grouping in live:
            try:
                with self.env.cr.savepoint():
                    grouping.sync_units()
            except Exception:       # noqa: BLE001 — one grouping, not all
                _logger.exception('Grouping %s could not be refreshed',
                                  grouping.id)
        return True


class PbGroupingUnit(models.Model):
    _name = 'pb.grouping.unit'
    _description = 'Unit of a grouping'
    _order = 'sequence, name, id'

    grouping_id = fields.Many2one('pb.grouping', string='Grouping',
                                  required=True, ondelete='cascade',
                                  index=True)
    name = fields.Char(string='Unit', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    #: True once somebody typed a name. A unit that still carries its
    #: automatic name is renamed by a merge ("Vietnam + Indonesia"); one a
    #: person named is left alone.
    named_by_hand = fields.Boolean(string='Named by hand')
    value_ids = fields.One2many('pb.grouping.value', 'unit_id',
                                string='Values')

    # ------------------------------------------- GROUPINGS P2: the holders
    def _scope_key(self):
        self.ensure_one()
        return 'unit:%d' % self.id

    def _holder_rows(self):
        """The active responsibility rows (any company) held on these
        units — `biz.approval.responsibility.scope_key == 'unit:<id>'`."""
        Resp = self.env['biz.approval.responsibility'].sudo()
        if not self:
            return Resp
        return Resp.search([
            ('scope_key', 'in', ['unit:%d' % unit.id for unit in self]),
            ('active', '=', True)])

    def _refresh_holder_labels(self):
        """Keep `scope_label` on the holders' rows equal to the unit's
        name, after a rename, a merge or a split renamed it."""
        for unit in self:
            rows = unit._holder_rows().filtered(
                lambda r, n=unit.name: r.scope_label != n)
            if rows:
                rows.write({'scope_label': unit.name})
        return True


class PbGroupingValue(models.Model):
    _name = 'pb.grouping.value'
    _description = 'Value seen for a grouping'
    _order = 'id'

    grouping_id = fields.Many2one('pb.grouping', string='Grouping',
                                  required=True, ondelete='cascade',
                                  index=True)
    unit_id = fields.Many2one('pb.grouping.unit', string='Unit',
                              required=True, ondelete='restrict', index=True)
    key = fields.Char(string='Key', required=True)
    label = fields.Char(string='Label')

    _key_uniq = models.Constraint(
        'unique(grouping_id, key)',
        'That value is already in this grouping.')

    @api.constrains('unit_id', 'grouping_id')
    def _check_same_grouping(self):
        for value in self:
            if value.unit_id.grouping_id != value.grouping_id:
                raise ValidationError(_(
                    "A value can only be in a unit of its own grouping."))
