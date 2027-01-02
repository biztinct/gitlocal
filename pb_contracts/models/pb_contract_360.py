# -*- coding: utf-8 -*-
"""CD-1 — the contract drawer's server side: one payload, one save path.

Four RPC methods on the `pb.contracts` facade:

  * ``get_contract_360``    — everything the drawer paints, in ONE round trip.
  * ``save_contract_360``   — the ONLY write path, returning the fresh payload.
  * ``preview_contract_360``— the same judgement with nothing written.
  * ``lookup_contract_m2o`` — a whitelisted picker feed.

House server contract (RECORDS_PHASE_R2_DESK.md:129): every method is
``@api.model``, returns plain dicts, and NEVER raises to the client for a user
mistake — a mistake is ``{'ok': False, 'msg': …}`` or a refusal entry carrying a
plain sentence. ``UserError`` is reserved for "you have no access at all".

Owner ruling (2026-08-29, `pb_records/__manifest__.py`): contract fields are
written IN PLACE on the existing contract. No new contract version, ever. A
component whose rule carries ``requires_new_contract`` is still written in
place; the payload merely flags it so the drawer can warn.

Validation lives in ONE private helper (`_cd_judge`) shared by save and
preview — two copies of a predicate are two answers the day one is edited.
"""

import logging
from datetime import date, datetime

from odoo import _, api, fields, models
from odoo.tools.translate import LazyTranslate
from odoo.exceptions import UserError

from .contract_approval import (
    CONTRACT_WRITE, MONEY_TERMS,
)

from .pb_contracts import NEXT, STATE_LABEL, _initials, next_label

_logger = logging.getLogger(__name__)

# --- access (§1.7) --------------------------------------------------------
_HR_GROUP = 'hr.group_hr_user'
_OFFICER_GROUP = 'pb_hr_payroll_base.group_payroll_base_officer'
_CONTRACT_MGR_GROUP = 'hr_contract.group_hr_contract_manager'
# wage visibility mirrors the employee drawer exactly
# (`pb_employee_vault/models/pb_people_360.py:38`)
_PAYROLL_MGR_GROUP = 'om_hr_payroll.group_hr_payroll_manager'

# Module-level words are lazy (`_lt`) and read through `self.env._()` at
# call time, so a Vietnamese reader gets them in Vietnamese (LEARN REFRESH
# step 6).
_lt = LazyTranslate(__name__)

_HISTORY_CAP = 120
_MASKED = '••••••'

# An open `comodel` argument is a data-exfiltration hole: the picker may only
# name the comodels the terms payload itself produces.
_M2O_WHITELIST = {
    'hr.payroll.structure', 'hr.contract.type', 'resource.calendar',
    'hr.department', 'hr.job', 'res.users', 'pb.pay.band', 'account.journal',
}

_TERM_GROUPS = [
    ('money', "The money"),
    ('dates', "Dates"),
    ('place', "Where they sit"),
    ('rules', "Payroll rules"),
]


def term_group_label(env, key):
    """A Terms heading in the reader's language (one literal per heading)."""
    return {
        'money': env._("The money"),
        'dates': env._("Dates"),
        'place': env._("Where they sit"),
        'rules': env._("Payroll rules"),
    }.get(key, key)

# The terms table, in payload order. `optional` means the field arrives with a
# module that may not be installed (safety rail 8) — it is skipped, not guessed.
_TERMS = [
    ('money', 'wage', _lt("Monthly wage"), 'money',
     _lt("Gross, before deductions."), False),
    ('money', 'struct_id', _lt("Salary structure"), 'm2o', False, False),
    ('money', 'type_id', _lt("Employee category"), 'm2o', False, False),
    ('money', 'schedule_pay', _lt("Paid"), 'select', False, False),
    # GROUP P6a. The band and the position come from `pb.pay.position`,
    # which `pb_pay` rebuilds whenever a wage OR a band moves; the old stored
    # `grade_id`/`compa_ratio` pair only ever recomputed on the wage, so it
    # drifted the moment a grade's midpoint changed and nothing said so.
    ('money', 'pb_band_id', _lt("Pay band"), 'm2o', False, True),
    ('money', 'pb_position_pct', _lt("Where the pay sits in the band"), 'readonly',
     _lt("0 is the bottom of the band and 100 the top."), True),
    ('money', 'journal_id', _lt("Salary journal"), 'm2o', False, True),

    ('dates', 'date_start', _lt("Contract starts"), 'date', False, False),
    ('dates', 'date_end', _lt("Contract ends"), 'date',
     _lt("Leave empty for an open-ended contract."), False),
    ('dates', 'trial_date_end', _lt("Probation ends"), 'date', False, False),
    ('dates', 'resource_calendar_id', _lt("Working schedule"), 'm2o', False, False),

    ('place', 'department_id', _lt("Department"), 'm2o', False, False),
    ('place', 'job_id', _lt("Job position"), 'm2o', False, False),
    ('place', 'location', _lt("Location"), 'text', False, False),
    ('place', 'costcenter', _lt("Cost centre"), 'text', False, False),
    ('place', 'hr_responsible_id', _lt("HR responsible"), 'm2o', False, False),

    ('rules', 'hirestatus', _lt("Employment status"), 'select', False, False),
    ('rules', 'tupart', _lt("Union participation"), 'toggle', False, False),
    ('rules', 'shuipart', _lt("Social insurance participation"), 'toggle', False,
     False),
    ('rules', 'dependents', _lt("Dependants"), 'integer', False, False),
    ('rules', 'tax_identification_number', _lt("Tax number"), 'text', False, False),
]

# The required-term, change-source and feed sentences are written out as
# `_()` literals where they are used (`_cd_required_sentence`,
# `_cd_change_sentence`) so each one is a msgid (LEARN REFRESH step 6).

# --- CD-2 §2.1 — where a component's value actually comes from -------------
#
# CD-1 found that a live contract already carries EVERY advantage template
# (`hr.contract.create`, `om_hr_payroll/models/hr_contract.py:118`) and that on
# abm every stored amount is genuinely 0.0, because abm's numbers arrive per pay
# run. A grid of twenty-one zeroes reads as a broken screen and is not one — so
# each row states where its value is really filled from.
#
# The five buckets, their sentence and their tone chip. ONE author of the words.
_FILLS = {
    'records': ("Held on this contract", 'indigo'),
    'api':     ("From the connected system", 'cyan'),
    'excel':   ("From a pay data file", 'green'),
    'rule':    ("Worked out by a formula", 'slate'),
    # RUNSRC D3 — A SIXTH BUCKET, AND THE HONEST ANSWER.
    #
    # A component can now be answered by the pay run's own period: the month
    # being paid, the days in it, the standard working days the run is paid
    # against. Squeezing that into one of the five above was the alternative
    # and every one of them is a lie a reader would act on — "Held on this
    # contract" sends somebody to edit a contract that has nothing to edit,
    # "From a pay data file" sends them to add a column they must not add, and
    # "Worked out by a formula" sends them looking for a formula there isn't
    # one of. Leaving it in `none` — which is what it did until this phase —
    # said "Not fed by anything" about a component that is fed perfectly well,
    # and that is the same class of lie RS6 and RS13 were about.
    #
    # The words match the mapping board's lane header exactly. Two spellings of
    # one idea across two screens is how this went wrong before.
    'payrun':  ("From this pay run", 'amber'),
    'none':    ("Not fed by anything", 'muted'),
}

# `hr.formula.rule` source KINDS → the bucket a reader understands. The ladder
# itself is NEVER re-derived here: `rule.declared_sources()` already filters by
# the scheme's enabled lanes and orders by its configured priority (SOURCECTL
# SC-3), and `rule._config_kind_rank()` is the single accessor for that order.
_KIND_BUCKET = {
    'feed': 'api',
    'rule': 'rule',
    'excel': 'excel',
    'employee_field': 'records',
    'contract_field': 'records',
    'bank_account': 'records',
    'contract_component': 'records',
    # RUNSRC D3. `declared_sources()` calls the kind `pay_run` — see RS17 on
    # why the declaration and the display deliberately use different words.
    'pay_run': 'payrun',
}

# The tail of the explainer sentence, per dominant bucket (§2.2).
_EXPLAIN_TAIL = {
    'api': "reads the connected system",
    'excel': "reads a pay data file",
    'rule': "works the value out with a formula",
    'payrun': "reads its own period",
}


# RUNSRC D4 — THE WORDS ABOVE ARE DATA; THESE ARE THE SENTENCES.
#
# `_FILLS` and `_EXPLAIN_TAIL` are module-level dicts, so their strings were
# never wrapped and therefore never translated: a Vietnamese reader has been
# seeing "Held on this contract" in English on every row of this drawer since
# CD-2 shipped. `_(variable)` would not have helped — it extracts nothing and
# ships English for ever (S19). One literal per case, written out, translated
# at call time, is the pattern `pb_blueprint.lane_label` already uses.
#
# The dicts stay: the BUCKET KEY and the TONE are data the rest of this file
# indexes by, and the tests read the English wording off these functions.
def fills_label(bucket):
    return {
        'records': _("Held on this contract"),
        'api': _("From the connected system"),
        'excel': _("From a pay data file"),
        'rule': _("Worked out by a formula"),
        'payrun': _("From this pay run"),
        'none': _("Not fed by anything"),
    }.get(bucket) or (_FILLS.get(bucket) or ('', ''))[0]


def explain_tail(bucket):
    return {
        'api': _("reads the connected system"),
        'excel': _("reads a pay data file"),
        'rule': _("works the value out with a formula"),
        'payrun': _("reads its own period"),
    }.get(bucket, '')


def _dlabel(value):
    """'01 Jun 2026' from a date, or an empty string."""
    if not value:
        return ''
    if isinstance(value, datetime):
        value = value.date()
    try:
        return value.strftime('%d %b %Y')
    except Exception:       # noqa: BLE001 — a display helper never breaks a read
        return str(value)


class PbContracts(models.AbstractModel):
    _inherit = 'pb.contracts'

    # =================================================================
    # Gates
    # =================================================================
    @api.model
    def _cd_may_read(self):
        user = self.env.user
        return (user.has_group(_HR_GROUP)
                or user.has_group(_OFFICER_GROUP)
                or user._is_admin())

    @api.model
    def _cd_require_read(self):
        # The ONE place a raise is right: not a mistake, an absence of access.
        if not self._cd_may_read():
            raise UserError(_(
                "You do not have access to contracts. Ask an administrator "
                "for the HR or Payroll Officer role."))

    @api.model
    def _cd_may_write(self):
        """Asked ONCE and turned into a lock hint, so a field this person could
        never save is read-only on screen instead of raising an access dialog
        after they have typed into it (the `_may_write` precedent,
        `pb_records/models/pb_records_desk.py:91`)."""
        if not self._cd_may_read():
            return False
        if not self.env.user.has_group(_CONTRACT_MGR_GROUP):
            return False
        try:
            self.env['hr.contract'].check_access('write')
            return True
        except Exception:   # noqa: BLE001 — an ACL question, not a crash
            return False

    @api.model
    def _cd_unmask_wage(self):
        user = self.env.user
        return user.has_group(_PAYROLL_MGR_GROUP) or user._is_admin()

    # =================================================================
    # Small shared helpers
    # =================================================================
    @api.model
    def _cd_num(self, value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return ''
        if abs(number - round(number)) < 1e-6:
            return '{:,.0f}'.format(number)
        return '{:,.2f}'.format(number)

    @api.model
    def _cd_money(self, value, symbol):
        """Money is formatted server-side, once (safety rail 6)."""
        return '%s%s' % (symbol or '', self._cd_num(value))

    @api.model
    def _cd_contract(self, contract_id):
        """The contract, read with the CALLING user's rights so record rules
        apply (safety rail 3). `None` when it is gone or not theirs."""
        try:
            contract = self.env['hr.contract'].browse(int(contract_id or 0))
        except (TypeError, ValueError):
            return None
        if not contract.exists():
            return None
        try:
            contract.check_access('read')
            contract.mapped('name')
        except Exception:   # noqa: BLE001 — invisible reads as absent
            return None
        return contract

    @api.model
    def _cd_gone(self):
        return {'ok': False, 'error': _("That contract is no longer here.")}

    @api.model
    def _cd_rule_by_code(self, codes, company=None):
        """The string-code join onto `hr.formula.rule` — the same one
        `_get_or_create_advantage_template` uses. The rules module may be
        absent, and then every component is simply an amount (rail 7/8).

        CD-2: one code can exist in more than one scheme on a tenant that runs
        several. The one that answers for THIS contract is the live scheme of
        the contract's own company; id order only breaks a remaining tie, so
        the answer is stable between two reads of the same drawer.
        """
        out = {}
        codes = [c for c in (codes or []) if c]
        Rule = self.env.get('hr.formula.rule')
        if Rule is None or not codes:
            return out

        def preference(rule):
            config = rule.config_id
            same_company = bool(company and config
                                and config.company_id.id == company.id)
            live = bool(config and config.state == 'active')
            return (0 if same_company else 1, 0 if live else 1, rule.id)

        try:
            found = Rule.sudo().search([('code', 'in', codes)], order='id')
            for rule in sorted(found, key=preference):
                out.setdefault(rule.code, rule)
        except Exception:   # noqa: BLE001
            _logger.debug("Contract drawer: component rules unavailable",
                          exc_info=True)
        return out

    # ------------------------------------------------- CD-2: what fills a row
    @api.model
    def _cd_fills(self, rules_by_code):
        """`{code: (bucket, label, tone)}` — where each component is REALLY
        filled from, for the scheme that owns it.

        The ladder is not re-derived here and must never be: `declared_sources()`
        already filters by the scheme's ENABLED lanes and orders by its
        CONFIGURED priority (SOURCECTL SC-3), and `_config_kind_rank()` is the
        one accessor for that order. This method only folds in the two things
        that live outside the rule — the mapped record destination and a live
        connector wire — at the rank the resolver reads them, then names the
        winner in a sentence.

        BOUNDED QUERY BUDGET (§2.1.6): one statement for the record
        destinations, one for the live wires, and prefetched field reads after
        that. Twenty-one rows cost the same as two.
        """
        fills = {}
        if not rules_by_code:
            return fills
        rules = None
        try:
            Rule = self.env.get('hr.formula.rule')
            if Rule is None:
                return fills
            rules = Rule.sudo().browse([r.id for r in rules_by_code.values()])
        except Exception:       # noqa: BLE001 — no scheme is a valid world
            return fills

        dests = self._cd_record_dests(rules)
        wired = self._cd_live_wires(rules)

        for code, rule in rules_by_code.items():
            try:
                bucket = self._cd_winning_bucket(rule, dests, wired)
                fills[code] = (bucket, fills_label(bucket),
                               _FILLS[bucket][1])
            except Exception:   # noqa: BLE001 — one odd rule may not blank the
                                # whole grid (rail 10)
                _logger.debug("Contract drawer: source unknown for %s", code,
                              exc_info=True)
        return fills

    @api.model
    def _cd_winning_bucket(self, rule, dests, wired):
        """The FIRST source the scheme would read, as one of the six buckets."""
        rank = rule._config_kind_rank()
        # (position in the scheme's own order, kind) — sorted stably, so a
        # declared source beats a folded-in one at the same position.
        entries = [(rank.index(spec['kind']), spec['kind'])
                   for spec in rule.declared_sources()
                   if spec.get('kind') in rank]

        # J10 — the mapped record destination is not in `declared_sources()`
        # (it belongs to the CONFIG, not the rule) and is spliced in at the
        # records lane, exactly where the resolver's tail reads it. The three
        # record kinds sit in one contiguous block and all mean the same thing
        # to a reader, so the earliest of them that the scheme still enables is
        # the position; the destination_type is not worth a join for that.
        if rule.id in dests:
            record_ranks = [rank.index(k) for k in
                            ('employee_field', 'contract_field',
                             'bank_account') if k in rank]
            if record_ranks:
                entries.append((min(record_ranks), 'employee_field'))

        # A live wire drawn on the Mapping board means the connected system
        # feeds this component even though `declared_sources()` deliberately
        # excludes wires. It is folded in AT THE FEED RANK rather than as a
        # blanket override, so a scheme that has switched the connected system
        # off, or demoted it below its records, is still told the truth.
        if rule.id in wired and 'feed' in rank:
            entries.append((rank.index('feed'), 'feed'))

        if not entries:
            return 'none'
        entries.sort(key=lambda e: e[0])
        return _KIND_BUCKET.get(entries[0][1], 'none')

    @api.model
    def _cd_record_dests(self, rules):
        """Rule ids that a mapping lands on an employee/contract/bank record.

        ONE statement for the whole set. `hr.payslip.import.mapping` is the
        employee-field board's model — NOT `hr.integration.field.mapping`,
        which is the vendor feed's; conflating the two is exactly what turns
        "Held on this contract" into "From the connected system".
        """
        if self.env.get('hr.payslip.import.mapping') is None or not rules:
            return set()
        try:
            self.env.cr.execute(
                "SELECT DISTINCT component_id FROM hr_payslip_import_mapping "
                "WHERE component_id IN %s", (tuple(rules.ids),))
            return {row[0] for row in self.env.cr.fetchall() if row[0]}
        except Exception:       # noqa: BLE001
            _logger.debug("Contract drawer: record destinations unavailable",
                          exc_info=True)
            return set()

    @api.model
    def _cd_live_wires(self, rules):
        """Rule ids an ACTIVE mapping row on the Mapping board points at.

        ONE search for the whole set. `suggested` and `ignored` rows are not
        read by a pay run, so they are not a source (F114).
        """
        Mapping = self.env.get('hr.integration.field.mapping')
        if Mapping is None or not rules:
            return set()
        try:
            domain = [('target_rule_id', 'in', rules.ids)]
            if 'active_state' in Mapping._fields:
                domain.append(('active_state', '=', 'active'))
            return set(Mapping.sudo().search(domain).mapped('target_rule_id').ids)
        except Exception:       # noqa: BLE001
            _logger.debug("Contract drawer: live wires unavailable",
                          exc_info=True)
            return set()

    @api.model
    def _cd_explainer(self, rows, raw_total):
        """The calm line above a grid of zeroes (§2.2), composed ONCE here so
        there is a single author of the sentence.

        It appears only when the contract itself holds nothing, and only when
        the contract is NOT where these values are meant to live — a zero on a
        component the contract genuinely owns is a fact to fix, not something
        to explain away. That is why a `records`-dominated grid gets no
        sentence at all.

        CD-2 measured: the handover asked for "EVERY row is non-records", and
        on abm contract 1051 exactly one row of twenty-one is records-held. The
        literal rule would have hidden the sentence on the very tenant it was
        written for, so the test is DOMINANCE and a records minority only
        softens "Every" to "Most of the". Reported as a spec deviation.
        """
        if not rows or raw_total:
            return False
        buckets = [row.get('fills_from') for row in rows]
        fed = [b for b in buckets if b and b != 'none']
        if not fed:
            return _("Nothing is stored on the contract itself, and nothing "
                     "is feeding these components yet.")
        dominant = max(set(fed), key=fed.count)
        tail = explain_tail(dominant)
        if not tail:
            # `records` is dominant: the contract IS the intended home, so a
            # grid of zeroes is a gap, and a soothing sentence would hide it.
            return False
        if any(b == 'records' for b in buckets):
            return _("Nothing is stored on the contract itself. Most of the "
                     "components below are filled when a pay run %s.") % tail
        return _("Nothing is stored on the contract itself. Every component "
                 "below is filled when a pay run %s.") % tail

    # =================================================================
    # 2.1 — the bundled read
    # =================================================================
    @api.model
    def get_contract_360(self, contract_id):
        self._cd_require_read()
        contract = self._cd_contract(contract_id)
        if contract is None:
            return self._cd_gone()
        try:
            return self._cd_payload(contract)
        except Exception:   # noqa: BLE001 — a drawer that cannot open is not
                            # allowed to become a traceback dialog
            _logger.exception("Contract drawer: payload failed for %s",
                              contract_id)
            return {'ok': False,
                    'error': _("Payobook could not open this contract just "
                               "now. Try again in a moment.")}

    @api.model
    def _cd_symbol(self, contract):
        """The sign this contract's money is written with.

        SCHEMECTX: the scheme that pays the person decides it — an Indian
        scheme inside a Vietnamese company pays in rupees. The scheme models
        are optional here (no dependency), so they are probed; without them,
        or for a person nobody pays yet, it is the company's money as before.

        SC3: the SYMBOL only, never the stored position — every Payobook
        screen writes the sign in front, and `_cd_money` is what does it.
        Two schemes pay some people (regular + advance); the regular one is
        first out of `schemes_for_employee`, and its money is the contract's.

        The whole probe sits inside `_safe`, including reading the currency:
        an optional model that half-answers must cost this contract its sign,
        never its drawer.
        """
        def scheme_symbol():
            Config = self.env.get('hr.formula.config')
            if Config is None or not hasattr(Config, 'schemes_for_employee'):
                return ''
            schemes = Config.sudo().schemes_for_employee(contract.employee_id)
            if not schemes:
                return ''
            return schemes[:1].scheme_currency().get('symbol') or ''

        return (self._safe(scheme_symbol, default='')
                or (contract.company_id or self.env.company)
                .currency_id.symbol or '')

    @api.model
    def _cd_payload(self, contract):
        can_write = self._cd_may_write()
        unmask = self._cd_unmask_wage()
        symbol = self._cd_symbol(contract)
        return {
            'ok': True,
            'error': False,
            'currency': symbol,
            'can_write': can_write,
            'unmask_wage': unmask,
            'header': self._cd_header(contract, symbol, unmask),
            'terms': self._cd_terms(contract, symbol, can_write, unmask),
            'readiness': self._cd_readiness(contract),
            'components': self._safe(
                lambda: self._cd_components(contract, symbol, can_write,
                                            unmask),
                default={'rows': [], 'count': 0, 'total': 0.0,
                         'other_rows': [], 'other_count': 0,
                         'scope': {'state': 'off', 'schemes': []},
                         'explainer': False, 'addable': []}),
            'history': self._safe(
                lambda: self._cd_history(contract, symbol, unmask),
                default={'rows': [], 'total': 0, 'shown': 0}),
        }

    # ------------------------------------------------------------- header
    @api.model
    def _cd_header(self, contract, symbol, unmask):
        # Names shown in the header are labels, not data (see `_cd_field_entry`)
        employee = contract.employee_id.sudo()
        department = contract.department_id.sudo()
        today = date.today()

        # the three-step rail, reused from `get_contract_detail` (§1.1)
        rail_state = {'draft': 'draft', 'open': 'running', 'close': 'expired',
                      'cancel': 'expired'}.get(contract.state, 'draft')
        order = ['draft', 'running', 'expired']
        current = order.index(rail_state)
        rail_lbl = {'draft': _("Draft"), 'running': _("Running"),
                    'expired': _("Expired")}
        pipeline = [{'key': step, 'label': rail_lbl[step],
                     'done': index < current, 'current': index == current}
                    for index, step in enumerate(order)]

        ends_label, ends_tone = self._cd_ends(contract, today)
        return {
            'contract_id': contract.id,
            'reference': contract.name or '—',
            'employee': employee.name if employee else '—',
            'employee_id': employee.id if employee else False,
            'initials': _initials(employee.name if employee else ''),
            'avatar': (('/web/image/hr.employee/%s/avatar_128' % employee.id)
                       if employee else False),
            'job': (employee.job_id.name if (employee and employee.job_id)
                    else (contract.job_id.sudo().name if contract.job_id
                          else '')),
            'dept': department.name if department else '',
            'state': contract.state,
            'state_label': (self.env._(STATE_LABEL[contract.state])
                            if contract.state in STATE_LABEL else contract.state),
            'wage': (contract.wage or 0.0) if unmask else False,
            'wage_masked': not unmask,
            'ends_label': ends_label,
            'ends_tone': ends_tone,
            'pipeline': pipeline,
            'next_actions': [{'method': m, 'label': next_label(self.env, l), 'icon': i, 'kind': k}
                             for (m, l, i, k) in NEXT.get(contract.state, [])],
        }

    @api.model
    def _cd_ends(self, contract, today):
        if contract.state in ('close', 'cancel'):
            if contract.date_end:
                return _("Ended %s") % _dlabel(contract.date_end), 'muted'
            return _("Not running"), 'muted'
        if not contract.date_end:
            return _("Open-ended"), 'ok'
        days = (contract.date_end - today).days
        if days < 0:
            return _("Ended %s days ago") % abs(days), 'err'
        if days == 0:
            return _("Ends today"), 'err'
        if days <= 60:
            return _("Ends in %s days") % days, 'warn'
        return _("Ends in %s days") % days, 'ok'

    # -------------------------------------------------------------- terms
    @api.model
    def _cd_terms(self, contract, symbol, can_write, unmask):
        Contract = self.env['hr.contract']
        buckets = {key: [] for key, _label in _TERM_GROUPS}
        for group, name, label, kind, hint, optional in _TERMS:
            field = Contract._fields.get(name)
            if field is None:
                # the module that carries it is not installed (rail 8)
                continue
            if name == 'pb_position_pct' and not getattr(
                    contract, 'pb_band_id', False):
                continue
            entry = self._cd_field_entry(
                contract, field, name, self.env._(label), kind,
                self.env._(hint) if hint else hint, symbol, can_write, unmask)
            if entry:
                if name == 'pb_position_pct':
                    entry = self._cd_band_position(contract, entry)
                buckets[group].append(entry)
        return [{'key': key, 'label': term_group_label(self.env, key),
                 'fields': buckets[key]}
                for key, _label in _TERM_GROUPS]

    @api.model
    def _cd_band_position(self, contract, entry):
        """"62% of the way through the band" rather than "62.00".

        A number on its own is a figure somebody has to be taught to read.
        The sentence is written once, in `pb_pay`, so this drawer and the Pay
        screen can never end up saying it two different ways.
        """
        state = getattr(contract, 'pb_band_state', False)
        pct = entry.get('value') or 0.0
        if state == 'below':
            entry['display'] = _("Below the band")
            entry['tone'] = 'warn'
        elif state == 'above':
            entry['display'] = _("Above the band")
            entry['tone'] = 'warn'
        elif state == 'in':
            entry['display'] = _("%s%% of the way through the band"
                                 ) % int(round(pct))
        return entry

    @api.model
    def _cd_field_entry(self, contract, field, name, label, kind, hint,
                        symbol, can_write, unmask):
        raw = contract[name]
        # Odoo already sets `readonly` on a computed field that has no inverse,
        # so one test carries both halves of the rule.
        writable = bool(can_write and not field.readonly and kind != 'readonly')
        entry = {
            'name': name,
            'label': label,
            'kind': kind,
            'value': False,
            'display': '',
            'required': bool(field.required),
            'writable': writable,
            'hint': hint or False,
            'tone': None,
        }

        if kind == 'money':
            masked = (name == 'wage' and not unmask)
            entry['value'] = False if masked else (raw or 0.0)
            entry['display'] = _MASKED if masked else self._cd_money(raw or 0.0,
                                                                    symbol)
            if masked:
                entry['writable'] = False
        elif kind == 'readonly':
            entry['value'] = raw if isinstance(raw, (int, float)) else False
            entry['display'] = self._cd_num(raw) if isinstance(
                raw, (int, float)) else (str(raw) if raw else '')
        elif kind == 'integer':
            entry['value'] = int(raw or 0)
            entry['display'] = str(int(raw or 0))
        elif kind == 'number':
            entry['value'] = float(raw or 0.0)
            entry['display'] = self._cd_num(raw or 0.0)
        elif kind == 'date':
            entry['value'] = str(raw) if raw else False
            entry['display'] = _dlabel(raw) or '—'
            if name == 'date_end' and raw and raw < date.today() \
                    and contract.state == 'open':
                entry['tone'] = 'warn'
        elif kind in ('select', 'toggle'):
            pairs = field._description_selection(self.env)
            entry['options'] = [{'value': key, 'label': text}
                                for key, text in pairs]
            entry['value'] = raw or False
            entry['display'] = dict(pairs).get(raw, '') if raw else '—'
        elif kind == 'm2o':
            entry['comodel'] = field.comodel_name
            entry['value'] = raw.id if raw else False
            # The NAME of a department or a schedule is a label, not data: read
            # it with `sudo()` so a reader who may see the contract but not the
            # catalogue behind it still gets a readable drawer instead of an
            # access error (rail 7 — one sub-read may not sink the payload).
            entry['value_label'] = (raw.sudo().display_name or '') if raw else ''
            entry['display'] = entry['value_label'] or '—'
        else:                                   # text
            entry['value'] = raw or ''
            entry['display'] = raw or '—'
        return entry

    # ---------------------------------------------------------- readiness
    @api.model
    def _cd_readiness(self, contract):
        Contract = self.env['hr.contract']
        chips = [
            {'key': 'structure', 'label': _("Salary structure"),
             'ok': bool(getattr(contract, 'struct_id', False)
                        or contract.structure_type_id)},
            {'key': 'schedule', 'label': _("Working schedule"),
             'ok': bool(contract.resource_calendar_id)},
        ]
        if 'tax_identification_number' in Contract._fields:
            chips.append({'key': 'tax', 'label': _("Tax number"),
                          'ok': bool(contract.tax_identification_number)})
        chips.append({'key': 'category', 'label': _("Employee category"),
                      'ok': bool(getattr(contract, 'type_id', False))})
        return chips

    # --------------------------------------------------------- components
    #
    # SCHEMECTX P2 — WHOSE COMPONENTS ARE THESE, ANYWAY.
    #
    # Until this phase the tab was "every line stored on this contract", and
    # every contract stored one line per row of a catalogue shared by the whole
    # database. Add an India scheme beside a Vietnamese one and every
    # Vietnamese person grew Indian components. The list now follows the PERSON:
    # the scheme(s) that pay them say which codes are theirs, and the answer is
    # worked out in ONE place (`hr.formula.config.component_scope_for_employee`)
    # so the pay package card and the clean-up script cannot disagree with it.
    #
    # NOTHING IS EVER LOST. A line that is outside the scheme but HOLDS a value
    # moves to "Other values on this contract" — visible, editable, clearable.
    # Only an empty out-of-scheme line is dropped from the payload, and it is
    # still in the database.
    @api.model
    def _cd_scope(self, contract):
        """`{'state', 'schemes', 'codes'}` — the person's component scope.

        `state` is one of:

        * ``'scoped'``    — at least one scheme pays this person;
        * ``'unassigned'``— the scheme map is installed and covers nobody here;
        * ``'off'``       — no scheme map on this database, so there is no
          question to answer and the tab behaves exactly as it did before.

        An optional-model probe, like `_cd_rule_by_code` above (rail 7/8).
        """
        blank = {'state': 'off', 'schemes': [], 'codes': set()}
        Config = self.env.get('hr.formula.config')
        if Config is None or not hasattr(Config, 'component_scope_for_employee'):
            return blank
        employee = contract.employee_id
        if not employee:
            return blank
        answer = Config.sudo().component_scope_for_employee(employee)
        if not answer or not answer.get('known'):
            return blank
        schemes = answer.get('schemes') or []
        if not schemes:
            return {'state': 'unassigned', 'schemes': [], 'codes': set()}
        return {'state': 'scoped', 'schemes': schemes,
                'codes': {c for c in (answer.get('codes') or set()) if c}}

    # =================================================================
    # FILLIN P2 — words for a value, and "Filled in by Payobook"
    # =================================================================
    #: value kinds that are counted, not paid: shown as a plain number with
    #: no money sign (A1). `money` and an unknown kind stay money.
    _CD_PLAIN_KINDS = ('integer', 'quantity', 'decimal', 'rate', 'identifier')

    @api.model
    def _cd_value_view(self, rule, amount, symbol):
        """`(display, edit_kind, options)` for one numeric value.

        The words come from the rule's own `value_labels` (FILLIN D4) and
        nowhere else; a value with no word shows its number. The engine, the
        pay data file and the save keep the number — this is display only.
        """
        control = ''
        options = []
        if rule is not None and hasattr(rule, 'value_label_control'):
            try:
                control = rule.value_label_control() or ''
                options = rule.value_label_options() or []
            except Exception:   # noqa: BLE001 — a typo in the words never
                control, options = '', []   # costs the drawer its row
        kind = (getattr(rule, 'value_kind', '') or 'money') if rule else 'money'
        number = amount or 0.0
        if control:
            if not options:
                # a Yes / No kind with no words of its own
                options = [{'value': 1.0, 'label': _("Yes")},
                           {'value': 0.0, 'label': _("No")}]
            word = ''
            for option in options:
                if abs(option['value'] - number) < 1e-9:
                    word = option['label']
                    break
            if control == 'toggle':
                # Yes first, as the contract's own YES / NO fields read
                options = sorted(options, key=lambda o: -o['value'])
            return (word or self._cd_num(number), control,
                    [{'value': o['value'], 'label': o['label']}
                     for o in options])
        if kind in self._CD_PLAIN_KINDS:
            return (self._cd_num(number),
                    'integer' if kind in ('integer', 'quantity') else 'number',
                    [])
        return self._cd_money(number, symbol), 'money', []

    @api.model
    def _cd_value_hint(self, rule, options):
        """The rule's line explaining its words, only when it has words."""
        if not options or rule is None:
            return False
        return getattr(rule, 'value_labels_hint', False) or False

    @api.model
    def _cd_fill_tag(self, line):
        """The "Filled in by Payobook" tag for a stored line, or `{}`."""
        if 'pb_fill' not in line._fields or line.pb_fill != 'auto':
            return {'fill': False, 'fill_checked': False, 'fill_tag': False}
        if not line.pb_checked_at:
            return {'fill': True, 'fill_checked': False,
                    'fill_tag': _("Filled in by Payobook · not checked")}
        who = line.sudo().pb_checked_by.name or _("somebody")
        return {'fill': True, 'fill_checked': True,
                'fill_tag': _("Filled in by Payobook · checked by %(who)s on "
                              "%(when)s") % {
                    'who': who, 'when': _dlabel(line.pb_checked_at)}}

    @api.model
    def _cd_may_check(self):
        """"All correct" needs exactly the right `pb_fillin_check` enforces
        (`_pb_fillin_may_check`, FILLIN P1 §6). Asked once per payload so the
        button is never offered to somebody the server would refuse."""
        Contract = self.env['hr.contract']
        if not hasattr(Contract, '_pb_fillin_may_check'):
            return False
        try:
            return bool(Contract._pb_fillin_may_check())
        except Exception:   # noqa: BLE001 — an ACL question, not a crash
            return False

    @api.model
    def cd_fillin_check(self, contract_id):
        """"All correct" on the contract panel: confirm every answer Payobook
        filled in on this contract and nobody has checked. Writes nothing
        else; refuses (a sentence, never a traceback) without the right."""
        self._cd_require_read()
        contract = self._cd_contract(contract_id)
        if contract is None:
            return {'ok': False, 'n': 0,
                    'msg': _("That contract is no longer here.")}
        if not hasattr(contract, 'pb_fillin_check') or not self._cd_may_check():
            return {'ok': False, 'n': 0,
                    'msg': _("You cannot confirm the answers on a contract. "
                             "Ask an administrator for the right to change "
                             "contracts.")}
        try:
            n = contract.pb_fillin_check()
        except Exception as error:   # noqa: BLE001 — AccessError included
            _logger.warning("Contract drawer: check refused on %s: %s",
                            contract.id, error)
            return {'ok': False, 'n': 0, 'msg': self._cd_reason(error)}
        return {'ok': True, 'n': n,
                'msg': (_("1 answer confirmed.") if n == 1 else
                        _("%s answers confirmed.") % n) if n else
                _("Nothing was left to check."),
                'detail': self._cd_payload(contract)}

    @api.model
    def _cd_comp_row(self, line, template, symbol, can_write, rules, fills,
                     typed):
        """One row of the components table, from a STORED line."""
        code = line.advantage_template_code or ''
        value_type = (line.value_type or 'amount') if typed else 'amount'
        lower = line.advantage_lower_bound or 0.0
        upper = line.advantage_upper_bound or 0.0
        bounded = not (lower == 0 and upper == 0)
        rule = rules.get(code)
        fill = fills.get(code) or ('none', fills_label('none'), _FILLS['none'][1])
        edit_kind, options = ('text', [])
        if value_type == 'text':
            text_value = (line.text_value or '') if typed else ''
            display = text_value or '—'
        else:
            text_value = False
            display, edit_kind, options = self._cd_value_view(
                rule, line.amount or 0.0, symbol)
        tag = self._cd_fill_tag(line)
        return {
            'edit_kind': edit_kind,
            'options': options,
            # PDR P2 W3 — one plain line under the choice ("All tax = …").
            'value_hint': self._cd_value_hint(rule, options),
            **tag,
            'id': line.id,
            'virtual': False,
            'code': code,
            'name': template.name or code or '—',
            'value_type': value_type,
            'amount': line.amount or 0.0,
            'text_value': text_value,
            'display': display,
            'lower': lower,
            'upper': upper,
            'bounded': bounded,
            'bounds_hint': (self._cd_bounds_hint(lower, upper, symbol)
                            if (bounded and value_type != 'text') else False),
            'value_kind': (rule.value_kind if rule else 'money') or 'money',
            'requires_new_contract': bool(
                rule.requires_new_contract) if rule else False,
            'template_id': template.id or False,
            'writable': can_write,
            # CD-2 §2.1 — a zero here is not a broken screen; this says why.
            'fills_from': fill[0],
            'fills_label': fill[1],
            'fills_tone': fill[2],
        }

    @api.model
    def _cd_virtual_row(self, code, template, symbol, can_write, rules, fills,
                        typed):
        """A component the scheme owns and this contract has never held.

        Shown, not created: the read writes nothing (rail 8). Typing a value
        into it goes down the drawer's existing ADD path, which is the only
        thing that ever makes a line.
        """
        rule = rules.get(code)
        if template:
            name = template.name or code
            value_type = (template.value_type or 'amount') if typed else 'amount'
            lower = template.lower_bound or 0.0
            upper = template.upper_bound or 0.0
            template_id = template.id
        else:
            name = (rule.name if rule else '') or code
            value_type = 'text' if (rule and getattr(
                rule, 'is_text_component', False)) else 'amount'
            lower = upper = 0.0
            template_id = False
        bounded = not (lower == 0 and upper == 0)
        fill = fills.get(code) or ('none', fills_label('none'), _FILLS['none'][1])
        if value_type == 'text':
            display, edit_kind, options = '—', 'text', []
        else:
            display, edit_kind, options = self._cd_value_view(rule, 0.0,
                                                              symbol)
        return {
            'id': False,
            'virtual': True,
            'edit_kind': edit_kind,
            'options': options,
            'value_hint': self._cd_value_hint(rule, options),
            'fill': False, 'fill_checked': False, 'fill_tag': False,
            'code': code,
            'name': name or '—',
            'value_type': value_type,
            'amount': 0.0,
            'text_value': '' if value_type == 'text' else False,
            'display': display,
            'lower': lower,
            'upper': upper,
            'bounded': bounded,
            'bounds_hint': (self._cd_bounds_hint(lower, upper, symbol)
                            if (bounded and value_type != 'text') else False),
            'value_kind': (rule.value_kind if rule else 'money') or 'money',
            'requires_new_contract': bool(
                rule.requires_new_contract) if rule else False,
            'template_id': template_id,
            'writable': can_write,
            'fills_from': fill[0],
            'fills_label': fill[1],
            'fills_tone': fill[2],
        }

    @api.model
    def _cd_has_value(self, row):
        """Does this row hold something a person typed or a run wrote?"""
        if row.get('value_type') == 'text':
            return bool((row.get('text_value') or '').strip())
        return abs(row.get('amount') or 0.0) > 1e-9

    @api.model
    def _cd_components(self, contract, symbol, can_write, unmask):
        Advantage = self.env['hr.contract.advantage']
        Template = self.env['hr.contract.advantage.template']
        typed = 'value_type' in Advantage._fields
        scope = self._safe(lambda: self._cd_scope(contract),
                           default={'state': 'off', 'schemes': [],
                                    'codes': set()})
        state = scope.get('state') or 'off'
        codes = scope.get('codes') or set()

        # Read with the caller's own rights (rail 3). `_order` is NOT declared
        # on this model, so the payload sorts explicitly by code (§1.4) — the
        # id order is template-creation order and looks random on screen.
        lines = Advantage.search([('contract_id', '=', contract.id)])
        lines = lines.sorted(
            key=lambda l: ((l.advantage_template_code or '').upper(), l.id))

        stored_codes = {(l.advantage_template_code or '') for l in lines}
        missing = sorted(c for c in codes if c and c not in stored_codes)
        rules = self._cd_rule_by_code(
            [l.advantage_template_code for l in lines] + missing,
            company=contract.company_id or self.env.company)
        # CD-2 §2.1 — computed ONCE for the whole set, never per row.
        fills = self._safe(lambda: self._cd_fills(rules), default={})

        rows = []
        other_rows = []
        total = 0.0
        for line in lines:
            row = self._cd_comp_row(line, line.advantage_template_id, symbol,
                                    can_write, rules, fills, typed)
            if row['value_type'] != 'text':
                total += row['amount']
            if state == 'off':
                rows.append(row)
            elif state == 'scoped' and row['code'] in codes:
                rows.append(row)
            elif self._cd_has_value(row):
                # NEVER hidden, never dropped (owner ruling 10b): a line that
                # holds something appears, wherever it came from.
                (rows if state == 'unassigned' else other_rows).append(row)

        # The scheme's own components that this contract has never held.
        if state == 'scoped' and missing:
            by_code = {}
            for template in Template.sudo().search(
                    [('code', 'in', missing)], order='id asc'):
                by_code.setdefault(template.code, template)
            for code in missing:
                rows.append(self._cd_virtual_row(
                    code, by_code.get(code), symbol, can_write, rules, fills,
                    typed))
            rows.sort(key=lambda r: ((r.get('code') or '').upper(),
                                     r.get('id') or 0))

        addable = []
        if state == 'off':
            used = set(lines.mapped('advantage_template_id').ids)
            for template in Template.sudo().search([], order='code, id'):
                if template.id in used:
                    continue
                addable.append(self._cd_addable(template, Template))
        # When the scheme decides the list there is nothing left to add by
        # hand: every one of its components is already on screen, a virtual
        # row if it has never been filled. A picker offering nothing is a dead
        # control, so the payload simply says so with an empty list.

        # `total` is what the CONTRACT holds, so every stored line was already
        # added above — the ones in "Other values" included. It is not the sum
        # of the visible list, and it never was.
        # FILLIN P2 A3 — the answers Payobook filled in that nobody checked.
        unchecked = sum(1 for r in rows + other_rows
                        if r.get('fill') and not r.get('fill_checked'))
        return {'rows': rows, 'count': len(rows),
                'fillin': {'n': unchecked,
                           'can_check': bool(unchecked and can_write
                                             and self._cd_may_check())},
                'other_rows': other_rows,
                'other_count': len(other_rows),
                'scope': {'state': state, 'schemes': scope.get('schemes') or []},
                'total': total if unmask else False,
                # The explainer reads the RAW total, not the masked one: a
                # reader who may not see money still deserves to be told the
                # contract holds nothing (`False == 0` would have said it for
                # the wrong reason).
                'explainer': self._cd_explainer(rows, total),
                'addable': addable}

    @api.model
    def _cd_addable(self, template, Template):
        return {
            'template_id': template.id,
            'code': template.code or '',
            'name': template.name or template.code or '',
            'value_type': (template.value_type or 'amount') if
            'value_type' in Template._fields else 'amount',
            'lower': template.lower_bound or 0.0,
            'upper': template.upper_bound or 0.0,
            'default': template.default_value or 0.0,
        }

    @api.model
    def _cd_bounds_hint(self, lower, upper, symbol):
        return _("Between %(low)s and %(high)s.") % {
            'low': self._cd_money(lower, symbol),
            'high': self._cd_money(upper, symbol)}

    # ------------------------------------------------------------ history
    @api.model
    def _cd_history(self, contract, symbol, unmask):
        rows = []
        rows += self._safe(
            lambda: self._cd_history_components(contract, symbol), default=[])
        rows += self._safe(
            lambda: self._cd_history_fields(contract, unmask, symbol),
            default=[])
        rows += self._safe(
            lambda: self._cd_history_retro(contract, symbol), default=[])
        rows.sort(key=lambda r: r.get('_sort') or '', reverse=True)
        total = len(rows)
        rows = rows[:_HISTORY_CAP]
        for row in rows:
            row.pop('_sort', None)
        return {'rows': rows, 'total': total, 'shown': len(rows)}

    @api.model
    def _cd_history_components(self, contract, symbol):
        Change = self.env.get('hr.contract.advantage.change')
        if Change is None:
            return []
        out = []
        changes = Change.sudo().search(
            [('contract_id', '=', contract.id)], limit=_HISTORY_CAP * 2)
        # FILLIN P2 — a Yes / No reads as Yes / No in the history too, never
        # as "Rp0 → Rp1". One rule lookup for the whole stream.
        rules = self._safe(lambda: self._cd_rule_by_code(
            list({c.advantage_template_id.code or c.advantage_template_code
                  for c in changes} - {False, ''}),
            company=contract.company_id or self.env.company), default={})
        for change in changes:
            template = change.advantage_template_id
            is_text = (template.value_type == 'text') if (
                template and 'value_type' in template._fields) else bool(
                change.old_text_value or change.new_text_value)
            if is_text:
                old = change.old_text_value or False
                new = change.new_text_value or False
            else:
                rule = rules.get(template.code or change.advantage_template_code)
                old = self._cd_value_view(rule, change.old_amount or 0.0,
                                          symbol)[0]
                new = self._cd_value_view(rule, change.new_amount or 0.0,
                                          symbol)[0]
            source = change.change_source or ''
            when = change.changed_at or change.create_date
            out.append({
                '_sort': fields.Datetime.to_string(when) if when else '',
                'kind': 'component',
                'when': fields.Datetime.to_string(when) if when else '',
                # CD-2, found on screen: this used to label the row with the
                # EFFECTIVE date while the stream sorts by the change stamp, so
                # abm contract 1103 showed six rows dated "01 Nov 2026" under a
                # month band reading "Aug 2026". One row, one date: the date the
                # change was made, which is the one the timeline is ordered by.
                'when_label': _dlabel((when.date() if when else False)
                                      or change.effective_date),
                'title': template.name or change.advantage_template_code or '—',
                'from': old,
                'to': new,
                'source': self._cd_change_sentence(change),
                'actor': change.changed_by.name or False,
                # a "checked" row changes nothing, so it shows no from → to
                'nodelta': source == 'checked',
                'tone': {'auto_default': 'amber',
                         'checked': 'green'}.get(source, 'indigo'),
            })
        return out

    @api.model
    def _cd_required_sentence(self, name):
        """`_REQUIRED_SENTENCE`, translated: one literal per case."""
        return {
            'resource_calendar_id': _("A contract must always have a working "
                                      "schedule — pick one before saving."),
            'type_id': _("A contract must always have an employee category — "
                         "pick one before saving."),
            'date_start': _("A contract must always have a start date — pick "
                            "one before saving."),
            'wage': _("A contract must always have a monthly wage — type one "
                      "before saving."),
        }.get(name)

    @api.model
    def _cd_change_sentence(self, change):
        source = change.change_source or 'import'
        if source == 'import':
            batch = change.import_batch_id
            # `api_data_store` is the value a batch carries when the rows came
            # from the connected system rather than a dropped file
            # (`payroll_import_batch.py:920`).
            if batch and getattr(batch, 'source_type', '') == 'api_data_store':
                return _("From the connected system")
        # One literal per case so each is a msgid (LEARN REFRESH step 6):
        # the module-level dict above is data and never reaches a translator.
        if source == 'checked':
            return _("Checked by %s, no change") % (
                change.sudo().changed_by.name or _("somebody"))
        return {
            'manual': _("Typed in Payobook"),
            'import_default': _("Filled from the component's default"),
            'auto_default': _("Filled in by Payobook from the scheme's usual "
                              "answer"),
        }.get(source) or _("From a pay data file")

    @api.model
    def _cd_history_fields(self, contract, unmask, symbol=''):
        Entry = self.env.get('biz.audit.entry')
        if Entry is None:
            return []
        # The audit trail stores `str(value)`, so a wage change reads
        # "12500000.0 → 72000000.0" on a live tenant. Money is formatted once,
        # server-side (rail 6), and the row is titled with the drawer's own
        # word for the field rather than the model's.
        money_fields = {'wage'}
        labels = {name: self.env._(label)
                  for _g, name, label, _k, _h, _o in _TERMS}
        out = []
        for entry in Entry.sudo().search(
                [('model_name', '=', 'hr.contract'),
                 ('res_id', '=', contract.id)], limit=_HISTORY_CAP * 2):
            masked = (entry.field_name == 'wage' and not unmask)
            is_money = entry.field_name in money_fields
            out.append({
                '_sort': fields.Datetime.to_string(entry.stamp)
                if entry.stamp else '',
                'kind': 'field',
                'when': fields.Datetime.to_string(entry.stamp)
                if entry.stamp else '',
                'when_label': _dlabel(entry.stamp),
                'title': (labels.get(entry.field_name)
                          or entry.field_label or entry.field_name or '—'),
                'from': False if masked else self._cd_history_value(
                    entry.old_value, is_money, symbol),
                'to': False if masked else self._cd_history_value(
                    entry.new_value, is_money, symbol),
                'source': _("Changed on the contract"),
                'actor': entry.user_id.name or False,
                'tone': 'teal',
            })
        return out

    @api.model
    def _cd_history_value(self, stored, is_money, symbol):
        if not stored:
            return False
        if not is_money:
            return stored
        try:
            return self._cd_money(float(stored), symbol)
        except (TypeError, ValueError):
            return stored

    @api.model
    def _cd_history_retro(self, contract, symbol):
        Retro = self.env.get('hr.payroll.retro.adjustment')
        if Retro is None:
            return []
        out = []
        for retro in Retro.sudo().search(
                [('contract_id', '=', contract.id)], limit=_HISTORY_CAP * 2):
            when = retro.create_date
            out.append({
                '_sort': fields.Datetime.to_string(when) if when else '',
                'kind': 'retro',
                'when': fields.Datetime.to_string(when) if when else '',
                'when_label': _dlabel(retro.change_effective_date
                                      or retro.period_from
                                      or (when.date() if when else False)),
                'title': (retro.component_id.name or retro.component_code
                          or _("Back pay")),
                'from': self._cd_money(retro.old_amount or 0.0, symbol),
                'to': self._cd_money(retro.new_amount or 0.0, symbol),
                'source': _("Back pay worked out for an earlier period"),
                'actor': False,
                'tone': 'amber',
            })
        return out

    # =================================================================
    # 2.2 / 2.3 — one judgement, two callers
    # =================================================================
    @api.model
    def _cd_writable_map(self, contract, symbol, can_write, unmask):
        """`{field name: payload entry}` for the terms this person may send."""
        out = {}
        for group in self._cd_terms(contract, symbol, can_write, unmask):
            for entry in group['fields']:
                out[entry['name']] = entry
        return out

    @api.model
    def _cd_judge(self, contract, terms, components, symbol, can_write, unmask):
        """Everything `save_` and `preview_` both have to decide.

        Returns `(term_vals, plan, refusals)` and writes NOTHING. `plan` is
        `{'edits': [...], 'adds': [...], 'removes': [...]}`, already resolved
        into records so the caller only has to write them.
        """
        refusals = []
        term_vals = {}
        offered = self._cd_writable_map(contract, symbol, can_write, unmask)

        for name, value in (terms or {}).items():
            entry = offered.get(name)
            # Silently dropping a key is wrong — it reads as saved (§2.2.2).
            if entry is None:
                refusals.append({
                    'scope': 'term', 'key': name,
                    'why': _("That is not something this screen can change, "
                             "so it was left alone.")})
                continue
            if not entry['writable']:
                refusals.append({
                    'scope': 'term', 'key': name,
                    'why': _("%s cannot be changed here — it is read-only on "
                             "this contract.") % entry['label']})
                continue
            coerced, why = self._cd_coerce_term(contract, entry, value)
            if why:
                refusals.append({'scope': 'term', 'key': name, 'why': why})
                continue
            term_vals[name] = coerced

        plan = self._cd_judge_components(contract, components or {}, symbol,
                                         can_write, refusals)
        return term_vals, plan, refusals

    @api.model
    def _cd_coerce_term(self, contract, entry, value):
        """`(coerced, why)` — `why` is a plain sentence and means refused.

        The sentences are DELIBERATELY identical to the Records Desk's
        (`pb_records/models/pb_records_desk.py:791 _coerce`), so a person meets
        one voice whichever screen they are on. That method needs a desk card
        and an import probe, neither of which exists here, so the shapes are
        re-stated rather than called.
        """
        name = entry['name']
        kind = entry['kind']
        # `False` IS an explicit clear (the drawer's "empty this") and `0` is
        # NOT — `isinstance(False, int)` is True, so the two are separated by
        # identity, never by truthiness.
        empty = (value is None or value is False
                 or (isinstance(value, str) and not value.strip()))

        if empty:
            if entry['required']:
                return None, self._cd_required_sentence(name) or _(
                    "%s cannot be left empty — fill it in before saving."
                ) % entry['label']
            if kind in ('money', 'number'):
                return 0.0, None
            if kind == 'integer':
                return 0, None
            if kind == 'text':
                return False, None
            return False, None

        if kind in ('money', 'number'):
            try:
                return float(str(value).replace(',', '').strip()), None
            except (TypeError, ValueError):
                return None, _("'%(value)s' is not a number — type an amount "
                               "like 1500000.") % {'value': value}

        if kind == 'integer':
            try:
                return int(float(str(value).replace(',', '').strip())), None
            except (TypeError, ValueError):
                return None, _("'%(value)s' is not a whole number — type a "
                               "number like 2.") % {'value': value}

        if kind == 'date':
            try:
                return fields.Date.to_date(value), None
            except Exception:   # noqa: BLE001
                return None, _("'%(value)s' is not a date — type it as "
                               "2026-06-01.") % {'value': value}

        if kind in ('select', 'toggle'):
            pairs = entry.get('options') or []
            keys = {p['value'] for p in pairs}
            text = str(value).strip()
            if text in keys:
                return text, None
            lowered = {}
            for pair in pairs:
                lowered.setdefault(pair['label'].strip().lower(), pair['value'])
                lowered.setdefault(pair['value'].strip().lower(), pair['value'])
            if text.lower() in lowered:
                return lowered[text.lower()], None
            shown = ", ".join(p['label'] for p in pairs[:12])
            return None, _("'%(value)s' is not one of the choices — use "
                           "%(list)s") % {'value': value, 'list': shown}

        if kind == 'm2o':
            comodel = self.env.get(entry.get('comodel'))
            if comodel is None:
                return None, _("%s cannot be changed here.") % entry['label']
            if isinstance(value, dict):
                value = value.get('id')
            try:
                rec_id = int(value)
            except (TypeError, ValueError):
                return None, _("Pick %s from the list.") % entry['label'].lower()
            target = comodel.sudo().browse(rec_id).exists()
            if not target:
                return None, _("That choice no longer exists.")
            return target.id, None

        return str(value).strip(), None

    @api.model
    def _cd_judge_components(self, contract, components, symbol, can_write,
                             refusals):
        plan = {'edits': [], 'adds': [], 'removes': []}
        if not components:
            return plan
        Advantage = self.env['hr.contract.advantage']
        Template = self.env['hr.contract.advantage.template']
        typed = 'value_type' in Advantage._fields

        if not can_write:
            # the caller already refused the whole call; nothing to plan
            return plan

        lines = Advantage.sudo().search([('contract_id', '=', contract.id)])
        by_id = {line.id: line for line in lines}
        used_templates = set(lines.mapped('advantage_template_id').ids)

        # ---- edits
        for raw_id, payload in (components.get('edits') or {}).items():
            try:
                line = by_id[int(raw_id)]
            except (TypeError, ValueError, KeyError):
                refusals.append({
                    'scope': 'component', 'key': raw_id,
                    'why': _("That component is no longer on this contract.")})
                continue
            label = line.advantage_template_id.name \
                or line.advantage_template_code or _("This component")
            value_type = (line.value_type or 'amount') if typed else 'amount'
            payload = payload or {}

            if value_type == 'text':
                if 'amount' in payload:
                    refusals.append({
                        'scope': 'component', 'key': line.id,
                        'why': _("%s holds text, not an amount — type the "
                                 "words instead.") % label})
                    continue
                if not typed:
                    continue
                text = '' if payload.get('text_value') is None \
                    else str(payload.get('text_value')).strip()
                if text == (line.text_value or ''):
                    continue
                plan['edits'].append({
                    'line': line, 'vals': {'text_value': text or False},
                    'old_text': line.text_value or '', 'new_text': text,
                    'old_amount': 0.0, 'new_amount': 0.0, 'is_text': True})
                continue

            if 'text_value' in payload:
                refusals.append({
                    'scope': 'component', 'key': line.id,
                    'why': _("%s holds an amount, not text — type a number "
                             "instead.") % label})
                continue
            try:
                amount = float(str(payload.get('amount')).replace(',', '').strip())
            except (TypeError, ValueError):
                refusals.append({
                    'scope': 'component', 'key': line.id,
                    'why': _("'%(value)s' is not a number — type an amount "
                             "like 1500000.") % {'value': payload.get('amount')}})
                continue
            why = self._cd_bounds_refusal(
                label, amount, line.advantage_lower_bound or 0.0,
                line.advantage_upper_bound or 0.0, symbol)
            if why:
                refusals.append({'scope': 'component', 'key': line.id,
                                 'why': why})
                continue
            if abs(amount - (line.amount or 0.0)) < 1e-9:
                continue
            plan['edits'].append({
                'line': line, 'vals': {'amount': amount},
                'old_amount': line.amount or 0.0, 'new_amount': amount,
                'old_text': '', 'new_text': '', 'is_text': False})

        # ---- adds
        for item in (components.get('adds') or []):
            item = item or {}
            try:
                template = Template.sudo().browse(
                    int(item.get('template_id'))).exists()
            except (TypeError, ValueError):
                template = None
            # SCHEMECTX P2 — a virtual row for a scheme component the catalogue
            # has never been given a row for arrives with its CODE instead of a
            # template id. It is looked up here and, if it really is new,
            # created by the SAVE (`_cd_template_for_code`) — never by the
            # preview, which judges the same plan and must write nothing.
            pending_code = ''
            if not template:
                pending_code = str(item.get('code') or '').strip()
                if pending_code:
                    template = Template.sudo().search(
                        [('code', '=', pending_code)], limit=1)
            if not template and not pending_code:
                refusals.append({
                    'scope': 'component', 'key': item.get('template_id'),
                    'why': _("That component no longer exists.")})
                continue
            if not template:
                plan['adds'].append(self._cd_pending_add(
                    contract, pending_code, item))
                continue
            label = template.name or template.code or _("This component")
            if template.id in used_templates:
                refusals.append({
                    'scope': 'component', 'key': template.id,
                    'why': _("This contract already has %s.") % label})
                continue
            value_type = (template.value_type or 'amount') if \
                'value_type' in Template._fields else 'amount'
            vals = {'contract_id': contract.id,
                    'advantage_template_id': template.id}
            if value_type == 'text':
                text = item.get('text_value')
                vals['text_value'] = (str(text).strip() or False) if text \
                    else False
                plan['adds'].append({'template': template, 'vals': vals,
                                     'is_text': True,
                                     'new_text': vals['text_value'] or '',
                                     'new_amount': 0.0})
            else:
                if item.get('amount') in (None, ''):
                    amount = template.default_value or 0.0
                else:
                    try:
                        amount = float(str(item['amount']).replace(',', '').strip())
                    except (TypeError, ValueError):
                        refusals.append({
                            'scope': 'component', 'key': template.id,
                            'why': _("'%(value)s' is not a number — type an "
                                     "amount like 1500000.")
                            % {'value': item['amount']}})
                        continue
                why = self._cd_bounds_refusal(
                    label, amount, template.lower_bound or 0.0,
                    template.upper_bound or 0.0, symbol)
                if why:
                    refusals.append({'scope': 'component', 'key': template.id,
                                     'why': why})
                    continue
                vals['amount'] = amount
                plan['adds'].append({'template': template, 'vals': vals,
                                     'is_text': False, 'new_text': '',
                                     'new_amount': amount})
            used_templates.add(template.id)

        # ---- removes
        for raw_id in (components.get('removes') or []):
            try:
                line = by_id[int(raw_id)]
            except (TypeError, ValueError, KeyError):
                refusals.append({
                    'scope': 'component', 'key': raw_id,
                    'why': _("That component is no longer on this contract.")})
                continue
            label = line.advantage_template_id.name \
                or line.advantage_template_code or _("This component")
            if self._cd_is_filled_by_mapping(line.advantage_template_code):
                refusals.append({
                    'scope': 'component', 'key': line.id,
                    'why': _("%s is filled automatically from a mapping, so "
                             "it cannot be removed here.") % label})
                continue
            plan['removes'].append(line)

        return plan

    @api.model
    def _cd_pending_add(self, contract, code, item):
        """A staged add whose catalogue row does not exist yet.

        Judged now, created on save. The value type comes from the scheme's own
        rule, exactly as `_get_or_create_advantage_template` reads it, so a
        component the scheme calls text never lands as a Float 0.0.
        """
        rule = (self._cd_rule_by_code(
            [code], company=contract.company_id or self.env.company) or {}
        ).get(code)
        is_text = bool(rule and getattr(rule, 'is_text_component', False))
        vals = {'contract_id': contract.id}
        if is_text:
            text = item.get('text_value')
            vals['text_value'] = (str(text).strip() or False) if text else False
            return {'template': None, 'code': code, 'vals': vals,
                    'is_text': True, 'new_text': vals['text_value'] or '',
                    'new_amount': 0.0}
        try:
            amount = float(str(item.get('amount') or 0).replace(',', '').strip())
        except (TypeError, ValueError):
            amount = 0.0
        vals['amount'] = amount
        return {'template': None, 'code': code, 'vals': vals,
                'is_text': False, 'new_text': '', 'new_amount': amount}

    @api.model
    def _cd_template_for_code(self, code, is_text):
        """Get-or-create the catalogue row for one code.

        The same shape `_get_or_create_advantage_template` writes in the import
        batch (`pb_hr_payroll_formula`), restated rather than imported: the
        drawer must not take a hard dependency on the formula engine for four
        field values (binding non-goal §2).
        """
        Template = self.env['hr.contract.advantage.template'].sudo()
        code = (code or '').strip()
        found = Template.search([('code', '=', code)], limit=1)
        if found:
            return found
        vals = {'name': code, 'code': code, 'lower_bound': 0.0,
                'upper_bound': 0.0, 'default_value': 0.0}
        if 'value_type' in Template._fields:
            vals['value_type'] = 'text' if is_text else 'amount'
        return Template.create(vals)

    @api.model
    def _cd_bounds_refusal(self, label, amount, lower, upper, symbol):
        """The model's own window rule, checked FIRST so the person reads this
        sentence instead of a raised constraint (§2.2.6). Mirrors
        `om_hr_payroll/models/hr_contract.py:35` exactly: a zero amount and a
        both-zero window are both unbounded."""
        if not amount or amount == 0.0:
            return None
        if upper == 0 and lower == 0:
            return None
        if amount > upper or amount < lower:
            return _("%(name)s must be between %(low)s and %(high)s.") % {
                'name': label, 'low': self._cd_money(lower, symbol),
                'high': self._cd_money(upper, symbol)}
        return None

    @api.model
    def _cd_is_filled_by_mapping(self, code):
        """Is this component the landing place of a scheme's column?

        Two ways it can be: the scheme's rule is marked a contract component,
        or a mapping row points at that rule. Either way the value comes back
        on the next pay data file, so removing the line here is a lie.
        """
        if not code:
            return False
        Rule = self.env.get('hr.formula.rule')
        if Rule is None:
            return False
        try:
            rules = Rule.sudo().search([('code', '=', code)])
            if any(r.is_contract_component for r in rules):
                return True
            Mapping = self.env.get('hr.payslip.import.mapping')
            if Mapping is not None and rules:
                return bool(Mapping.sudo().search_count(
                    [('component_id', 'in', rules.ids)]))
        except Exception:   # noqa: BLE001
            _logger.debug("Contract drawer: mapping check failed for %s", code,
                          exc_info=True)
        return False

    # =================================================================
    # 2.2 — the one write path
    # =================================================================
    @api.model
    def save_contract_360(self, contract_id, terms=None, components=None,
                          note=None):
        self._cd_require_read()
        contract = self._cd_contract(contract_id)
        if contract is None:
            return {'ok': False, 'saved': 0, 'refusals': [],
                    'msg': _("That contract is no longer here."),
                    'detail': self._cd_gone()}

        can_write = self._cd_may_write()
        unmask = self._cd_unmask_wage()
        symbol = self._cd_symbol(contract)
        if not can_write:
            return {'ok': False, 'saved': 0, 'refusals': [],
                    'msg': _("You can look at contracts but not change them. "
                             "Ask an HR manager to make this change."),
                    'detail': self._cd_payload(contract)}

        term_vals, plan, refusals = self._cd_judge(
            contract, terms, components, symbol, can_write, unmask)

        # A CONTRACT'S TERMS ARE MONEY, SO THE SAVE ASKS (P7).
        # Nothing is written here where a route is published: the plan and
        # what the contract says right now are written down, and the drawer's
        # own save runs again — this exact method, this exact allow-list —
        # when the route says yes. A second write path would be a second set
        # of rails to keep in step.
        held = self._cd_propose(contract, terms, components, note,
                                term_vals, plan, refusals)
        if held is not None:
            return held

        saved = 0
        # ---- the terms, written IN PLACE on this contract (owner ruling §1.8)
        if term_vals:
            try:
                with self.env.cr.savepoint():
                    contract.write(term_vals)
                saved += len(term_vals)
            except Exception as error:   # noqa: BLE001
                _logger.exception("Contract drawer: write refused on %s",
                                  contract.id)
                reason = self._cd_reason(error)
                for name in term_vals:
                    refusals.append({'scope': 'term', 'key': name,
                                     'why': reason})

        # ---- the components. The satellite tables are written with `sudo()`
        # and ONLY here, after the contract write right is proved (rail 3, W97:
        # `hr.contract.advantage` has no `company_id`, so it inherits its
        # owner's record rule and one unreadable row takes the table with it).
        for edit in plan['edits']:
            try:
                with self.env.cr.savepoint():
                    edit['line'].sudo().write(edit['vals'])
                    self._cd_log_component(
                        contract, edit['line'].advantage_template_id,
                        edit, note)
                saved += 1
            except Exception as error:   # noqa: BLE001
                _logger.exception("Contract drawer: component write refused")
                refusals.append({'scope': 'component',
                                 'key': edit['line'].id,
                                 'why': self._cd_reason(error)})

        for add in plan['adds']:
            try:
                with self.env.cr.savepoint():
                    if not add.get('template'):
                        # A scheme component the catalogue has never carried.
                        # Created HERE, in the write path, and never by the
                        # read or the preview (rail 8).
                        add['template'] = self._cd_template_for_code(
                            add.get('code'), add.get('is_text'))
                        add['vals']['advantage_template_id'] = \
                            add['template'].id
                    line = self.env['hr.contract.advantage'].sudo().create(
                        add['vals'])
                    self._cd_log_component(
                        contract, add['template'],
                        {'is_text': add['is_text'], 'old_amount': 0.0,
                         'new_amount': add['new_amount'], 'old_text': '',
                         'new_text': add['new_text']}, note)
                saved += 1
            except Exception as error:   # noqa: BLE001
                _logger.exception("Contract drawer: component add refused")
                refusals.append({'scope': 'component',
                                 'key': (add['template'].id
                                         if add.get('template')
                                         else add.get('code')),
                                 'why': self._cd_reason(error)})

        for line in plan['removes']:
            line_id = line.id
            try:
                with self.env.cr.savepoint():
                    line.sudo().unlink()
                saved += 1
            except Exception as error:   # noqa: BLE001
                _logger.exception("Contract drawer: component remove refused")
                refusals.append({'scope': 'component', 'key': line_id,
                                 'why': self._cd_reason(error)})

        return {'ok': True, 'saved': saved, 'refusals': refusals,
                'msg': self._cd_msg(saved, len(refusals)),
                'detail': self._cd_payload(contract)}

    @api.model
    def _cd_propose(self, contract, terms, components, note, term_vals, plan,
                    refusals=None):
        """Write the change down and ask. None means "carry on and write".

        Under a published "No approval needed" route the engine carries it
        out INSIDE this call — the apply re-enters this very method with the
        approved-write flag on — so the answer comes back from here too. It
        must never be `None` in that case: falling through to the write body
        below would write every money term and every component a SECOND time,
        add a duplicate line for each added component, and file a second
        "changed by hand" row against each one (ledger AM144).
        """
        if self.env.context.get(CONTRACT_WRITE) \
                or 'pb.contract.proposal' not in self.env:
            return None
        # ONLY WHAT MOVES MONEY. The row is "Salary and contract changes",
        # and a route in front of fixing a reference or a note would be a gate
        # nobody asked for — the narrowing AM53 already made for a live pay
        # scheme. Every component IS money; among the terms, only the ones
        # that decide what somebody is paid or for how long.
        money = [k for k in (term_vals or {}) if k in MONEY_TERMS]
        components_touched = any(plan.get(k) for k in
                                 ('edits', 'adds', 'removes'))
        if not money and not components_touched:
            return None
        components_changed = (len(plan.get('edits') or [])
                              + len(plan.get('adds') or [])
                              + len(plan.get('removes') or []))
        shown = [{'label': (edit['line'].advantage_template_id.name
                            if edit.get('line') else ''),
                  'old': edit.get('old_amount'),
                  'new': edit.get('new_amount')}
                 for edit in (plan.get('edits') or [])[:20]]
        # The proposal carries ONLY the money half. A note typed in the same
        # press is written straight through below, because holding it would
        # have been the gate nobody asked for — and because a change that
        # waits a day should not take a spelling fix with it.
        held_terms = {k: v for k, v in (terms or {}).items()
                      if k in MONEY_TERMS}
        answer = self.env['pb.contract.proposal'].propose(
            'terms',
            _("Contract change · %s", contract.employee_id.name or ''),
            payload={'contract_id': contract.id, 'terms': held_terms,
                     'components': components or [], 'note': note or '',
                     'shown': shown},
            snapshot={key: contract[key] for key in sorted(held_terms)
                      if key in contract._fields},
            facts={'wage': {'value': float(term_vals.get('wage')
                                           or contract.wage or 0.0),
                            'unit': (contract.company_id
                                     or self.env.company).currency_id.name
                            or ''},
                   'touches_pay': {'value': bool(money), 'unit': ''},
                   'components': {'value': components_changed, 'unit': ''}},
            target=contract,
            subject_uids=contract.employee_id.user_id.ids,
            note=note,
            amount=float(term_vals.get('wage') or contract.wage or 0.0),
        ).answer()
        # The terms that are NOT money were never in the proposal — holding a
        # spelling fix behind a pay decision would be the gate nobody asked
        # for — so they are written here and now, on BOTH branches, and the
        # answer says how many so nobody reads "nothing was saved" over a
        # change that was.
        plain = {k: v for k, v in (term_vals or {}).items()
                 if k not in MONEY_TERMS}
        written = 0
        refusals = list(refusals or [])
        if plain:
            try:
                with self.env.cr.savepoint():
                    contract.write(plain)
                written = len(plain)
            except Exception as error:       # noqa: BLE001
                _logger.exception("Contract drawer: plain-term write refused "
                                  "on %s", contract.id)
                reason = self._cd_reason(error)
                refusals += [{'scope': 'term', 'key': name, 'why': reason}
                             for name in plain]

        if answer.get('applied'):
            # "No approval needed" is published: the money and the components
            # are already written, once, by the apply. Report what it did and
            # STOP — this is the whole of the save.
            result = answer.get('result') or {}
            refusals += list(result.get('refusals') or [])
            saved = int(result.get('saved') or 0) + written
            # The apply wrote through its own copy of the record, so this
            # one's cache still holds the old values and the drawer would
            # re-open on them.
            contract.invalidate_recordset()
            return {'ok': True, 'saved': saved, 'refusals': refusals,
                    'msg': self._cd_msg(saved, len(refusals)),
                    'detail': self._cd_payload(contract)}

        return {'ok': True, 'saved': written, 'refusals': refusals,
                'pending': True,
                'reference': answer.get('reference'),
                'request_id': answer.get('request_id'),
                'msg': answer.get('message') or '',
                'detail': self._cd_payload(contract)}

    @api.model
    def _cd_reason(self, error):
        """A raised constraint turned into a sentence. Nothing partially
        written may be reported as saved (§2.2.8)."""
        text = str(getattr(error, 'name', None) or error or '').strip()
        if not text or len(text) > 240:
            return _("Payobook could not save this change. Nothing was "
                     "changed for it.")
        return text

    @api.model
    def _cd_msg(self, saved, refused):
        if saved and refused:
            return _("%(saved)s saved, %(refused)s left alone.") % {
                'saved': _("1 change") if saved == 1 else _("%s changes")
                % saved,
                'refused': _("1") if refused == 1 else str(refused)}
        if saved:
            return _("1 change saved.") if saved == 1 else _(
                "%s changes saved.") % saved
        if refused:
            return _("Nothing was saved — %s could not be used.") % (
                _("one change") if refused == 1 else _("%s changes") % refused)
        return _("Nothing to save.")

    @api.model
    def _cd_log_component(self, contract, template, entry, note=None):
        """The component audit row, filed exactly the way the Records Desk
        files it (`pb_records/models/pb_records_desk.py:1246-1256`)."""
        Change = self.env.get('hr.contract.advantage.change')
        if Change is None or not template:
            return
        Change.sudo().create({
            'contract_id': contract.id,
            'advantage_template_id': template.id,
            'old_amount': 0.0 if entry.get('is_text') else (
                entry.get('old_amount') or 0.0),
            'new_amount': 0.0 if entry.get('is_text') else (
                entry.get('new_amount') or 0.0),
            'old_text_value': (entry.get('old_text') or False)
            if entry.get('is_text') else False,
            'new_text_value': (entry.get('new_text') or False)
            if entry.get('is_text') else False,
            'effective_date': fields.Date.context_today(self),
            'change_source': 'manual',
            'changed_by': self.env.user.id,
            'changed_at': fields.Datetime.now(),
            'notes': note or _("Changed on the contract screen"),
        })

    # =================================================================
    # 2.3 — the same judgement, nothing written
    # =================================================================
    @api.model
    def preview_contract_360(self, contract_id, terms=None, components=None):
        self._cd_require_read()
        contract = self._cd_contract(contract_id)
        if contract is None:
            return {'ok': False, 'refusals': [], 'accept': 0,
                    'msg': _("That contract is no longer here.")}
        can_write = self._cd_may_write()
        unmask = self._cd_unmask_wage()
        symbol = self._cd_symbol(contract)
        if not can_write:
            return {'ok': True, 'refusals': [], 'accept': 0,
                    'msg': _("You can look at contracts but not change them. "
                             "Ask an HR manager to make this change.")}
        term_vals, plan, refusals = self._cd_judge(
            contract, terms, components, symbol, can_write, unmask)
        accept = (len(term_vals) + len(plan['edits']) + len(plan['adds'])
                  + len(plan['removes']))
        return {'ok': True, 'refusals': refusals, 'accept': accept}

    # =================================================================
    # 2.4 — the picker feed
    # =================================================================
    @api.model
    def lookup_contract_m2o(self, comodel, term='', limit=12):
        self._cd_require_read()
        if comodel not in _M2O_WHITELIST:
            # An open comodel argument is a data-exfiltration hole (§2.4).
            return []
        Model = self.env.get(comodel)
        if Model is None:
            return []
        key = 'name' if 'name' in Model._fields else (
            'display_name' if 'display_name' in Model._fields else None)
        if key is None:
            return []
        domain = []
        if 'company_id' in Model._fields and self.env.companies:
            domain += ['|', ('company_id', '=', False),
                       ('company_id', 'in', self.env.companies.ids)]
        if term:
            domain.append((key, 'ilike', term))
        try:
            records = Model.sudo().search(domain, limit=int(limit or 12))
        except Exception:   # noqa: BLE001
            return []
        return [{'id': record.id, 'label': record.display_name or ''}
                for record in records]
