# -*- coding: utf-8 -*-
import base64
import functools
import json
import logging
from datetime import date, datetime, time as dtime
from dateutil.relativedelta import relativedelta
from odoo.tools.misc import format_date
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

# ======================================================================
# PAYAI P0 — the door has a lock (2026-10-12).
#
# This model is an AbstractModel, so no `ir.model.access` row ever stands in
# front of it, and `prepare_run` / `compute_batch` / `attach_spreadsheet`
# elevate to sudo for their data work (the officer role may write runs but
# not create them; the demo group may create but not delete). Until now the
# ONLY thing between an authenticated session and "create and compute a pay
# run" was the sidebar hiding the screen. Every public method below now asks
# the same question the screen asks before it shows the door, and *Clean and
# Run* refuses to touch anything but a draft (see `_clean_blockers`).
# ======================================================================
RUN_GROUPS = (
    'pb_hr_payroll_base.group_payroll_base_officer',
    'pb_hr_payroll_base.group_payroll_base_manager',
    'pb_hr_payroll_base.group_payroll_super_admin',
    'om_hr_payroll.group_hr_payroll_user',
    'om_hr_payroll.group_hr_payroll_manager',
)

#: A pay run covers at most this many days. Before P0 any pair of dates was
#: accepted, `date_start > date_end` included.
MAX_RUN_DAYS = 366


def runner_only(fn):
    """Refuse, before anything else, anybody who may not run payroll."""
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        self._require_runner()
        return fn(self, *args, **kwargs)
    return wrapper


class PbPayrunWizard(models.AbstractModel):
    """Backend orchestration for the guided Run Payroll cockpit.

    Real, but guarded:
      * create_and_compute() creates a *draft* hr.payslip.run and computes its
        payslips for real (fully reversible — the draft run can be deleted).
      * submit_for_approval() advances state only (no irreversible payment).
    Everything is wrapped defensively so one bad employee cannot abort the run.
    """
    _name = 'pb.payrun.wizard'
    _description = 'Payobook Run Payroll wizard orchestration'

    # ==================================================================
    # PAYAI P0 — the lock, the period check and the clean-and-run rails
    # ==================================================================
    @api.model
    def _runner_groups_held(self, user=None):
        user = user or self.env.user
        for group in RUN_GROUPS:
            try:
                if user.has_group(group):
                    return True
            except (ValueError, KeyError):
                continue
        return False

    @api.model
    def _may_run_payroll(self, user=None):
        """The screen's own answer: a payroll role, or the right to create a run.

        Portal and public sign-ins are refused outright. An internal user
        passes with any payroll role the sidebar item names, or — because an
        admin can build a role in Access that grants `create` on pay runs
        without naming a group (the demo group is one) — with that right
        itself. Sudo callers (the demo generator, a cron) pass as they do
        everywhere else.
        """
        user = user or self.env.user
        if user._is_admin():
            return True
        if not user._is_internal():
            return False
        if self._runner_groups_held(user):
            return True
        try:
            # `with_user` drops any sudo the caller held: the USER is judged.
            return self.env['hr.payslip.run'].with_user(user).has_access('create')
        except Exception:               # noqa: BLE001
            return False

    @api.model
    def _require_runner(self):
        # A sudo caller (the demo generator, a cron, a server action) is the
        # server itself; the question is asked of people.
        if self.env.su or self._may_run_payroll():
            return True
        _logger.info("Payrun wizard: refused uid %s — no Run payroll right.",
                     self.env.uid)
        raise AccessError(_(
            "Running payroll is for payroll staff. Your sign-in does not have "
            "the Run payroll right; ask your administrator under Settings › "
            "Access and delegations."))

    @api.model
    def _check_period(self, ds, de):
        """A run is one period: both dates, in order, at most a year."""
        try:
            start = fields.Date.to_date(ds)
            end = fields.Date.to_date(de)
        except Exception:               # noqa: BLE001
            start = end = None
        if not start or not end:
            raise UserError(_(
                "Choose the period's first and last day before running payroll."))
        if start > end:
            raise UserError(_(
                "The period's first day (%(s)s) is after its last day (%(e)s).",
                s=start, e=end))
        days = (end - start).days + 1
        if days > MAX_RUN_DAYS:
            raise UserError(_(
                "A pay run covers at most one year. This one spans %(d)s days.",
                d=days))
        return start, end

    @api.model
    def _clean_blockers(self, runs):
        """Why *Clean and Run* may NOT touch these runs — a sentence each, or [].

        Only a DRAFT run with no open approval request, no approved payslip,
        no posted journal entry and no payment is ever cleared. Everything
        else is history, and history goes back through its own workflow
        (send back, reject, delete a draft on the Runs board) — never through
        a wizard that was asked for a re-run. Before P0 `_clean_period`
        cancelled done payslips, reset posted journals and deleted paid runs,
        as sudo, with nothing written down. Demo runs are the one exception:
        the demo world is shared and regenerable, and says so on screen.
        """
        why = []
        for run in runs:
            if getattr(run, 'is_demo', False):
                continue
            name = run.name or _('this pay run')
            if run.state == 'approval_pending':
                why.append(_("“%s” is waiting for approval.") % name)
            elif run.state == 'done':
                why.append(_("“%s” has already been approved.") % name)
            elif run.state != 'draft':
                why.append(_("“%s” is not a draft.") % name)
            req = getattr(run, 'approval_request_id', False)
            if req and getattr(req, 'state', '') in ('pending', 'blocked'):
                why.append(_("“%s” has an approval request open.") % name)
            if getattr(run, 'pb_paid', False):
                why.append(_("“%s” has been paid.") % name)
            slips = run.slip_ids
            protected = slips.filtered(
                lambda s: s.state not in ('draft', 'cancel'))
            if protected:
                why.append(_("“%(run)s” has %(n)s approved payslip(s).",
                             run=name, n=len(protected)))
            if 'move_id' in slips._fields:
                posted = slips.mapped('move_id').filtered(
                    lambda m: m.state == 'posted')
                if posted:
                    why.append(
                        _("“%s” has journal entries already posted.") % name)
        seen, out = set(), []
        for w in why:
            if w not in seen:
                seen.add(w)
                out.append(w)
        return out

    @api.model
    def _protected_answer(self, blockers):
        """The wizard's reply when the period's payroll is not a draft."""
        return {
            'needs_confirmation': False, 'blocked': True, 'kind': 'protected',
            'message': ' '.join(blockers) + ' ' + _(
                "Finished payroll is never cleared from here. Open it on the "
                "Runs board: an approved run can be sent back or rejected "
                "there, and a draft can be deleted."),
        }

    # ==================================================================
    # GROUP P2 — "Pay run for which scheme?"
    #
    # Until now this wizard asked for a period and then took EVERYBODY with a
    # running contract, across every company the user had switched on, and let
    # each payslip work its own scheme out afterwards. On one company with one
    # scheme that is right every time. On a group with fifteen it is a guess
    # made 4,500 times.
    #
    # So step one now asks the question first: which scheme is this run for.
    # The answer decides who is in it (the people that scheme's map covers),
    # names who it leaves out BEFORE anything is created, is written on the run
    # and is stamped on every payslip the run makes.
    #
    # THREE THINGS THIS MUST NOT BREAK, and each is guarded here:
    #   * a database with no formula engine at all — every read below is behind
    #     `'hr.formula.config' in self.env`;
    #   * a company with exactly ONE scheme — the card is pre-selected, nothing
    #     is asked, and the population is the one it always was (ledger rule 8);
    #   * `pb_demo`'s division-driven run, which overrides `prepare_run` and
    #     `compute_batch` and is reconciled rather than replaced.
    # ==================================================================
    @api.model
    def _formula_configs(self):
        """This company's live payroll schemes, or an empty recordset.

        ONE COMPANY, always `self.env.company` — never the switcher. A scheme
        belongs to a legal entity and a pay run happens inside one; offering
        Vietnam's schemes while Singapore's people are in scope is how a
        payslip lands in the wrong company.
        """
        if 'hr.formula.config' not in self.env:
            return None
        Config = self.env['hr.formula.config'].sudo()
        return Config.search(
            ['|', ('company_id', '=', False),
             ('company_id', '=', self.env.company.id),
             ('state', '=', 'active')], order='cycle_type, name', limit=60)

    @api.model
    def _scheme_cards(self):
        """The step-one cards: name, kind of run, people covered, last run."""
        configs = self._formula_configs()
        if configs is None or not configs:
            return []
        Map = self.env.get('pb.scheme.map')
        # A SCHEME'S OWN KIND OF RUN DECIDES ITS COUNT. Asked "who pays this
        # person", the answer is the main monthly run — so a single reading
        # would show every mid-month advance card as covering nobody, over a
        # map that covers all of them. One reading per kind of run the company
        # actually has: two on the demo company.
        cover = {}
        if Map is not None:
            for kind in {c.cycle_type or 'regular' for c in configs}:
                try:
                    answer = Map.sudo().coverage(self.env.company.id, kind, 0)
                    cover[kind] = {
                        int(k): v
                        for k, v in (answer.get('by_config') or {}).items()}
                except Exception:   # noqa: BLE001 — the picker must appear
                    _logger.exception('Could not read scheme coverage')
        cards = []
        for config in configs:
            kind = config.cycle_type or 'regular'
            cards.append({
                'id': config.id,
                'name': config.name or '',
                'code': config.code or '',
                'cycle': kind,
                'cycle_label': self._cycle_label(config.cycle_type),
                'covered': cover.get(kind, {}).get(config.id, 0),
                'last_run': self._last_run_for(config),
                # The demo build tags each scheme with the part of the business
                # it belongs to, and its own run path is driven by that tag. The
                # card carries it so picking a scheme keeps that path pointed at
                # the same place — see `pb_demo`'s reconciliation.
                'division': (config.pb_division or ''
                             if 'pb_division' in config._fields else ''),
                # SCHEMECTX P1 — the money THIS scheme pays in, carried on the
                # card so the Scope panel changes the instant another card is
                # picked. It travels as a dict because the web client's
                # currency map holds active currencies only (SC2), and most
                # countries' money ships switched off.
                'currency': self._scheme_currency(config),
            })
        return cards

    @api.model
    def _scheme_currency(self, config=None):
        """How to write a scheme's money. The company's when there is no scheme."""
        if config is not None and config and hasattr(config, 'scheme_currency'):
            try:
                return config.scheme_currency()
            except Exception:   # noqa: BLE001 — the picker must appear
                _logger.exception('Could not read the scheme currency')
        currency = self.env.company.currency_id
        return {
            'id': currency.id,
            'name': currency.name or '',
            'symbol': currency.symbol or currency.name or '',
            'position': currency.position or 'after',
            'decimals': currency.decimal_places
            if currency.decimal_places is not None else 2,
        }

    @api.model
    def _cycle_label(self, cycle_type):
        return {
            'regular': _("Regular payroll"),
            'mid_cycle': _("Mid-month advance"),
            'end_cycle': _("End of month"),
            'full_final': _("Final settlement"),
        }.get(cycle_type or 'regular', _("Regular payroll"))

    @api.model
    def _last_run_for(self, config):
        slip = self.env['hr.payslip'].sudo().search(
            [('formula_config_id', '=', config.id),
             ('payslip_run_id', '!=', False)],
            order='date_to desc, id desc', limit=1)
        run = slip.payslip_run_id
        if not run:
            return {}
        return {
            'name': run.name or '',
            'date_end': fields.Date.to_string(run.date_end) if run.date_end
                        else '',
            'employees': len(run.slip_ids),
        }

    @api.model
    def _scheme_population(self, config_id, base_ids, on_date=None):
        """`(covered_ids, not_covered)` for one scheme, over a starting list.

        The map decides. Where there is no map module at all — or the map has
        nothing to say — everybody in `base_ids` is covered, which is exactly
        the behaviour that shipped.
        """
        Map = self.env.get('pb.scheme.map')
        if Map is None or not config_id:
            return list(base_ids), []
        config = self.env['hr.formula.config'].sudo().browse(
            int(config_id)).exists()
        cycle = config.cycle_type or 'any'
        try:
            answers = Map.sudo().resolve_many(list(base_ids), cycle, on_date=on_date)
        except Exception:       # noqa: BLE001 — never block a pay run
            _logger.exception('The scheme map could not be read for the run')
            return list(base_ids), []
        covered, missed = [], []
        for employee_id in base_ids:
            answer = answers.get(employee_id) or {}
            if answer.get('config_id') == config.id:
                covered.append(employee_id)
            elif not answer.get('config_id'):
                missed.append((employee_id, answer.get('via') or ''))
        names = self.env['hr.employee'].sudo().browse(
            [e for e, _v in missed[:200]])
        return covered, [{
            'employee_id': employee.id,
            'emp': employee.name or '',
            'why': _("No scheme covers this person yet."),
        } for employee in names]

    # ==================================================================
    # GROUP P5 — people in two places.
    #
    # A pay run for a scheme takes the people that scheme's map covers. It now
    # also takes the employments somebody's DAYS point at: when a person spent
    # ten days of the month in this company, the employment that pays those
    # ten days belongs in this company's run even though nothing about the
    # person's standing arrangement puts them here.
    #
    # Two rails, both load-bearing:
    #   * the registry probe — a database without `pb_workseg` never reaches
    #     any of this and its population is byte-for-byte the one that shipped;
    #   * the employment must belong to THIS company. A pay run happens inside
    #     one legal entity (GR16), and a host employment in a third company is
    #     that company's business.
    # ==================================================================
    @api.model
    def _segment_hosts(self, config_id, date_start, date_end):
        """`{employee_id: chip}` for the host employments this run should add.

        The chip is what the review step shows beside the row: the other
        entity's name and how many days it is for. Never raises — a run must
        not fail because a calendar could not be read.
        """
        if 'pb.work.segment' not in self.env \
                or not (date_start and date_end):
            return {}
        try:
            rows = self.env['pb.work.segment'].sudo().search([
                ('state', '=', 'confirmed'),
                ('host_employee_id', '!=', False),
                ('date_from', '<=', date_end), ('date_to', '>=', date_start),
                ('host_company_id', '=', self.env.company.id),
            ])
        except Exception:       # noqa: BLE001
            _logger.exception('Work segments could not be read for the run')
            return {}
        out = {}
        for row in rows:
            if row.home_company_id == row.host_company_id:
                continue
            # A stretch that names a scheme belongs to THAT scheme's run and
            # to no other. One that names none belongs to whichever run the
            # host company builds, because that is the answer the map gives.
            if config_id and row.config_id and row.config_id.id != int(config_id):
                continue
            hit = out.setdefault(row.host_employee_id.id, {
                'employee_id': row.host_employee_id.id,
                'emp': row.host_employee_id.name or '',
                'other': row.home_company_id.name or '',
                'days': 0.0,
                'month_days': row.month_days or 0.0,
            })
            hit['days'] += row.days or 0.0
        for hit in out.values():
            hit['why'] = _(
                "%(days)s of %(total)s working days worked here — the rest "
                "were worked in %(other)s.",
                days='%g' % hit['days'], total='%g' % (hit['month_days'] or 0),
                other=hit['other'])
        return out

    @api.model
    @runner_only
    def split_chips(self, vals=None):
        """The "Split" chips for a period, for the review step.

        One place answers "who is paid in two places this month" for this
        screen; the Decision Room and the Explorer ask the same question of
        `pb.assignments.split_people` so the two figures cannot disagree.
        """
        vals = vals or {}
        chips = self._segment_hosts(int(vals.get('formula_config_id') or 0),
                                    vals.get('date_start'),
                                    vals.get('date_end'))
        away = {}
        if 'pb.work.segment' in self.env and vals.get('date_start'):
            try:
                rows = self.env['pb.work.segment'].sudo().search([
                    ('state', '=', 'confirmed'),
                    ('date_from', '<=', vals.get('date_end')),
                    ('date_to', '>=', vals.get('date_start')),
                    ('home_company_id', '=', self.env.company.id),
                ])
                for row in rows:
                    if row.home_company_id == row.host_company_id:
                        continue
                    hit = away.setdefault(row.home_employee_id.id, {
                        'employee_id': row.home_employee_id.id,
                        'emp': row.home_employee_id.name or '',
                        'other': row.host_company_id.name or '',
                        'days': 0.0,
                        'month_days': row.month_days or 0.0,
                    })
                    hit['days'] += row.days or 0.0
                for hit in away.values():
                    hit['why'] = _(
                        "%(days)s of %(total)s working days were worked in "
                        "%(other)s.",
                        days='%g' % hit['days'],
                        total='%g' % (hit['month_days'] or 0),
                        other=hit['other'])
            except Exception:       # noqa: BLE001
                _logger.exception('Work segments could not be read')
        rows = list(chips.values()) + list(away.values())
        count = len({r['employee_id'] for r in rows})
        return {
            'rows': rows[:200],
            'count': count,
            'sentence': self._split_sentence(count),
        }

    @api.model
    def _split_sentence(self, count):
        """"1 person", never "1 people".

        A sentence that cannot count to one makes a reader trust the number
        beside it less, and this one sits next to a payroll total.
        """
        if not count:
            return ''
        if count == 1:
            return _("1 person is paid in two places this month.")
        return _("%(count)s people are paid in two places this month.",
                 count=count)

    @api.model
    @runner_only
    def preview_split(self, employee_id, date_start=None):
        """Both payslips for somebody paid in two places, before the run.

        Delegated rather than reimplemented: `pb.assignments` already computes
        a pair of payslips inside a savepoint and rolls them back, and two
        implementations of "what will this person be paid" is exactly the
        drift this programme exists to close.
        """
        if 'pb.assignments' not in self.env:
            return {'ok': False, 'slips': [],
                    'note': _("Splitting a month between entities is not "
                              "switched on for this database.")}
        return self.env['pb.assignments'].preview_saved(employee_id,
                                                        date_start)

    @api.model
    def _require_scheme(self, vals):
        """The scheme this run is for, or an empty recordset — never a guess.

        Refuses in plain words rather than picking one, because picking one is
        exactly the failure this phase exists to end: a run created for the
        wrong scheme looks completely normal until somebody reads a payslip.
        """
        configs = self._formula_configs()
        if configs is None or not configs:
            return None
        wanted = int((vals or {}).get('formula_config_id') or 0)
        if wanted:
            picked = configs.filtered(lambda c: c.id == wanted)
            if not picked:
                raise UserError(_(
                    "That payroll scheme is not one this company runs. Pick "
                    "one from the list and try again."))
            return picked[:1]
        if len(configs) == 1:
            return configs[:1]
        raise UserError(_(
            "This company runs %(count)s payroll schemes, so this run needs to "
            "say which one it is for. Pick a scheme on the first step and the "
            "people it covers appear before anything is created.",
            count=len(configs)))

    @api.model
    def _scheme_from_vals(self, vals):
        """The scheme named in `vals`, or an empty value — never raises.

        `_require_scheme` is the one that refuses, and it belongs on the door
        that asks the question. This is for the callers that only need to know
        "which payroll is this, if it says" — the duplicate check, above all,
        which must not start raising on a door that never asked.
        """
        configs = self._formula_configs()
        if configs is None or not configs:
            return None
        wanted = int((vals or {}).get('formula_config_id') or 0)
        if wanted:
            return configs.filtered(lambda c: c.id == wanted)[:1] or None
        return configs[:1] if len(configs) == 1 else None

    @api.model
    @runner_only
    def scheme_preview(self, vals=None):
        """Who a run for this scheme would cover, and who it would leave out.

        Answered the moment a card is picked, BEFORE anything is created — so
        the count and the names are a fact the reader saw rather than something
        they discover on the review step.
        """
        vals = vals or {}
        config_id = int(vals.get('formula_config_id') or 0)
        base = self._eligible_employees(
            statuses=vals.get('statuses'),
            employee_ids=vals.get('employee_ids'),
            date_start=vals.get('date_start'), date_end=vals.get('date_end'))
        covered, missed = self._scheme_population(config_id, base, on_date=vals.get('date_start'))
        # GROUP P5 — the host employments this run would gain, counted before
        # anything is created, exactly like the rest of this preview.
        hosts = self._segment_hosts(config_id, vals.get('date_start'),
                                    vals.get('date_end'))
        known = set(covered)
        extra = [e for e in hosts if e not in known]
        elsewhere, own_ids = self._scheme_own_elsewhere(
            config_id, base, covered, on_date=vals.get('date_start'))
        # a person with a pay scheme of their own is paid by it: never "not
        # covered by any pay scheme" (the ones this team's usual scheme would
        # have had are named in "paid elsewhere")
        missed = [m for m in missed if m['employee_id'] not in own_ids]
        return {
            'formula_config_id': config_id,
            'covered': len(covered) + len(extra),
            'not_covered': len(missed),
            'people': missed[:100],
            'split': [hosts[e] for e in extra],
            'split_count': len(extra),
            # FILLIN P2 C2 — of the people covered, how many still hold an
            # answer Payobook filled in that nobody has checked. Advice only.
            'unchecked': self._fillin_unchecked(covered),
            # PSCHEME P1 C.2 — people of these teams whose OWN pay scheme pays
            # them elsewhere: the run for the team's usual scheme would have
            # had them, their own scheme's run has them instead. Advice only.
            'elsewhere': len(elsewhere),
            'elsewhere_people': elsewhere[:100],
        }

    @api.model
    def _scheme_elsewhere(self, config_id, base_ids, covered, on_date=None):
        """The "paid elsewhere" list alone (see `_scheme_own_elsewhere`)."""
        return self._scheme_own_elsewhere(config_id, base_ids, covered,
                                          on_date=on_date)[0]

    @api.model
    def _scheme_own_elsewhere(self, config_id, base_ids, covered, on_date=None):
        """`([{employee_id, emp, why}], {own_ids})` — people answered with ANOTHER scheme
        because of a pay scheme of their own, whom the ladder without that rung
        (`pb_scheme_skip_person`) would have put in THIS run. Soft probe: a
        database without the map, or a map without the person rung, answers
        an empty list. Never raises."""
        Map = self.env.get('pb.scheme.map')
        if Map is None or not config_id:
            return [], set()
        config = self.env['hr.formula.config'].sudo().browse(
            int(config_id)).exists()
        if not config:
            return [], set()
        known = set(covered)
        rest = [e for e in base_ids if e not in known]
        if not rest:
            return [], set()
        cycle = config.cycle_type or 'any'
        try:
            Map = Map.sudo()
            # The MAIN question for a main run: a person whose own scheme is the
            # other main kind (regular vs end of month) is answered by it.
            Ask = Map.with_context(pb_scheme_main_question=True) \
                if cycle in ('regular', 'end_cycle') else Map
            real = Ask.resolve_many(rest, cycle, on_date=on_date)
            mine = set(Map._person_schemes(rest, on_date)) \
                if hasattr(Map, '_person_schemes') else set()
            own = [e for e in rest
                   if ((real.get(e) or {}).get('rung') == 'person'
                       and (real.get(e) or {}).get('config_id')
                       and real[e]['config_id'] != config.id)
                   or (e in mine and not (real.get(e) or {}).get('config_id'))]
            if not own:
                return [], set()
            without = Map.with_context(pb_scheme_skip_person=True).resolve_many(
                own, cycle, on_date=on_date)
        except Exception:       # noqa: BLE001 — advice must never block a run
            _logger.exception('The scheme map could not say who is paid elsewhere')
            return [], set()
        moved = [e for e in own
                 if (without.get(e) or {}).get('config_id') == config.id]
        people = self.env['hr.employee'].sudo().browse(moved[:200])
        out = []
        for employee in people:
            answer = real.get(employee.id) or {}
            day = fields.Date.to_date(answer.get('date_from')) \
                if answer.get('date_from') else None
            if answer.get('config_id'):
                why = _("paid by %(scheme)s, from %(date)s",
                        scheme=answer.get('config_name') or '',
                        date=format_date(self.env, day, date_format='d MMM y') if day else '')
            else:
                # their own pay scheme has nothing for this kind of run (an
                # advance they were not given) — the map's own plain sentence
                why = answer.get('via') or ''
            out.append({'employee_id': employee.id, 'emp': employee.name or '',
                        'why': why})
        return out, set(own)

    @api.model
    def _fillin_unchecked(self, employee_ids):
        """How many of these people have a draft or running contract holding
        an answer Payobook filled in by itself (FILLIN P1 marks) that nobody
        has checked. 0 wherever the marks do not exist. A read."""
        Line = self.env.get('hr.contract.advantage')
        ids = [int(e) for e in (employee_ids or []) if e]
        if not ids or Line is None or 'pb_fill' not in Line._fields:
            return 0
        try:
            self.env.cr.execute("""
                SELECT COUNT(DISTINCT c.employee_id)
                  FROM hr_contract c
                  JOIN hr_contract_advantage a ON a.contract_id = c.id
                 WHERE c.employee_id IN %s
                   AND c.state IN ('draft', 'open')
                   AND a.pb_fill = 'auto' AND a.pb_checked_at IS NULL""",
                                (tuple(ids),))
            return int(self.env.cr.fetchone()[0] or 0)
        except Exception:       # noqa: BLE001 — a hint never blocks a run
            _logger.warning('FILLIN: could not count unchecked answers',
                            exc_info=True)
            return 0

    # ---------------- Step 1: defaults ----------------
    @api.model
    @runner_only
    def get_defaults(self):
        today = date.today()
        start = today.replace(day=1)
        end = (start + relativedelta(months=1)) - relativedelta(days=1)
        # The Payobook Payroll officer tier deliberately does not grant the
        # broad Odoo HR/Payroll officer groups.  Salary structures are only
        # reference data in this picker (id + name); the run's own write paths
        # enforce their permissions separately.  Read the picker catalogue as
        # system so a valid Payobook officer can open the wizard without being
        # rejected by hr.payroll.structure's stock ACL.
        structs = self.env['hr.payroll.structure'].sudo().search([], limit=50)
        emp_ids = self._eligible_employees()
        schemes = self._scheme_cards()
        # SCHEMECTX P1 — the Scope panel opens on the money the PRE-SELECTED
        # scheme pays in. With no scheme (no formula engine, or more than one
        # to choose from) it is the company's, which is what it always was.
        preselected = schemes[0]['id'] if len(schemes) == 1 else 0
        currency = next(
            (s['currency'] for s in schemes if s['id'] == preselected),
            self._scheme_currency())
        return {
            'name': _('Payroll %s', self._month_words(start)),
            'date_start': start.isoformat(),
            'date_end': end.isoformat(),
            'company': self.env.company.name,
            'company_id': self.env.company.id,
            'currency': currency,
            'structures': [{'id': s.id, 'name': s.name} for s in structs],
            # GROUP P2 — the schemes this company runs. Empty on a database
            # with no formula engine, in which case the wizard shows no picker
            # and reads exactly as it always did.
            'schemes': schemes,
            'formula_config_id': schemes[0]['id'] if len(schemes) == 1 else 0,
            'eligible': len(emp_ids),
            # VALUEKIND P4 — who to include, decided per run by a person rather
            # than by a rule baked into the generator. Empty when the scheme has
            # no component marked as carrying employment status, in which case
            # the wizard shows no filter and behaves exactly as it always has.
            'statuses': self.employment_status_options(),
            # PRS P3 (R8) — the "Kind of run" choice on the first step, shown
            # only where pb_payruns gives the run that field.
            'run_kinds': 'pb_run_kind' in self.env['hr.payslip.run']._fields,
            # WDGAP PR-D — which kinds this build offers. The screen shows the
            # Extra run choice only where the run's field knows the value, so
            # a wizard newer than pb_payruns can never send one it refuses.
            'run_kind_options': self._run_kind_options(),
        }

    @api.model
    def _run_kind_options(self):
        field = self.env['hr.payslip.run']._fields.get('pb_run_kind')
        if field is None:
            return []
        selection = field.selection
        if callable(selection):
            selection = selection(self.env['hr.payslip.run'])
        return [key for key, _label in (selection or [])]

    def _eligible_employees(self, statuses=None, employee_ids=None,
                            formula_config_id=None, date_start=None,
                            date_end=None):
        """Who this run should produce a payslip for.

        `formula_config_id` — the scheme this run is for. When it is given, the
        list is narrowed to the people that scheme's map covers, which is the
        whole of GROUP P2's question on this screen. When it is not given —
        no formula engine, one scheme, an older caller — nothing narrows and
        the answer is byte-for-byte the one that shipped (ledger rule 8).

        THE COMPANY IS `self.env.company`, NOT THE SWITCHER. A pay run happens
        inside one legal entity. The contract search used to lean on the record
        rule, which scopes to every company the user has switched on, so an
        administrator with three companies enabled produced one run holding
        three companies' people.

        `statuses` — employment statuses to include, as the SOURCE spells them
        ("Active", "Resigned", …). None means "no opinion", which is the
        behaviour that shipped: everyone with a running contract.

        `employee_ids` — an explicit shortlist, for the "just these few people"
        case. It is intersected with the status choice rather than overriding
        it, so a shortlist can never quietly re-admit somebody the status
        filter excluded.

        The status is read from the FEED, never from `hr.employee.active` or the
        contract state: on ABM all 152 employees are active with a running
        contract while the source reports 85 Resigned and 25 Terminated. Filtering
        on the record would be a filter that does nothing.
        """
        company_id = self.env.company.id
        if date_start and date_end:
            # A contract can have ended since the historical month being run,
            # or may start in a later month. The same period intersection used by payslip
            # contract selection must govern the workbook and live preview.
            # In particular, no overlap means nobody; falling back to every
            # employee would silently bring leavers and future hires back in.
            self._check_period(date_start, date_end)
            contracts = self.env['hr.contract'].search([
                ('company_id', '=', company_id),
                '|', ('state', '=', 'open'),
                     '&', ('state', '=', 'close'), ('date_end', '!=', False),
                ('date_start', '<=', date_end),
                '|', ('date_end', '=', False), ('date_end', '>=', date_start),
            ])
            base = contracts.mapped('employee_id').ids
        else:
            base = self._undated_contract_population(company_id)

        if statuses is not None:
            wanted = {str(s or '').strip() for s in statuses}
            signals = self._employee_signals()
            if signals:
                # An employee the source said nothing about keeps the benefit of
                # the doubt only when "not stated" was ticked; otherwise a person
                # missing from the feed would silently drop off the payroll.
                base = [e for e in base
                        if (signals.get(e, {}).get('status') or '') in wanted]

        if employee_ids:
            shortlist = {int(e) for e in employee_ids}
            base = [e for e in base if e in shortlist]

        # GROUP P2 — the scheme, last, so it narrows what the status filter and
        # the shortlist already agreed on rather than re-admitting anybody.
        if formula_config_id:
            base, _missed = self._scheme_population(formula_config_id, base, on_date=date_start)

        # GROUP P5 — host employments retain their separately validated periods.
        if date_start and date_end:
            hosts = self._segment_hosts(formula_config_id, date_start,
                                        date_end)
            if hosts:
                known = set(base)
                base = list(base) + [e for e in hosts if e not in known]
        return base

    def _undated_contract_population(self, company_id):
        """Retain the legacy, period-free population for older callers."""
        try:
            contracts = self.env['hr.contract'].search(
                [('state', '=', 'open'), ('company_id', '=', company_id)])
            emps = contracts.mapped('employee_id')
            base = emps.ids if emps else self.env['hr.employee'].search(
                [('company_id', '=', company_id)]).ids
        except Exception:       # noqa: BLE001 — never let this break the wizard
            base = self.env['hr.employee'].search(
                [('company_id', '=', company_id)]).ids

        return base

    def _employee_signals(self):
        """``{employee_id: {status, hours}}`` across every scheme, merged."""
        Config = self.env.get('hr.formula.config')
        if Config is None or 'employee_signal_map' not in dir(Config):
            return {}
        out = {}
        for config in Config.sudo().search([]):
            try:
                out.update(config.employee_signal_map())
            except Exception:       # noqa: BLE001
                # LOUD. A swallowed AttributeError here presents as "this scheme
                # has no employment signals", which looks exactly like a scheme
                # that genuinely has none — so the wizard silently offers no
                # status filter and every run covers everybody (C18.126).
                _logger.exception(
                    "Could not read employment signals from scheme %s (%s) — the "
                    "pay run wizard will offer no employment-status filter",
                    config.id, config.name)
        return out

    @api.model
    @runner_only
    def employment_status_options(self):
        """The tick boxes the wizard offers, merged across schemes."""
        Config = self.env.get('hr.formula.config')
        if Config is None or 'employment_status_options' not in dir(Config):
            return []
        merged = {}
        for config in Config.sudo().search([]):
            try:
                rows = config.employment_status_options()
            except Exception:       # noqa: BLE001
                _logger.exception(
                    "Could not read employment statuses from scheme %s (%s)",
                    config.id, config.name)
                continue
            for row in rows:
                key = row['value']
                if key in merged:
                    merged[key]['count'] += row['count']
                    merged[key]['worked'] += row['worked']
                else:
                    merged[key] = dict(row)
        return sorted(merged.values(), key=lambda r: -r['count'])

    @api.model
    @runner_only
    def eligible_preview(self, vals=None):
        """How many people this run would cover, and who — before it is created.

        The wizard shows this live as the tick boxes change, so nobody presses
        Run Payroll and then discovers it covered 42 people instead of 152.
        Read-only; creates nothing.
        """
        vals = vals or {}
        statuses = vals.get('statuses')
        search = (vals.get('search') or '').strip()
        emp_ids = self._eligible_employees(
            statuses=statuses, employee_ids=vals.get('employee_ids'),
            formula_config_id=vals.get('formula_config_id'),
            date_start=vals.get('date_start'), date_end=vals.get('date_end'))
        signals = self._employee_signals()

        domain = [('id', 'in', emp_ids)]
        if search:
            domain = ['&', ('id', 'in', emp_ids),
                      '|', ('name', 'ilike', search), ('barcode', 'ilike', search)]
        Employee = self.env['hr.employee'].sudo()
        total = Employee.search_count(domain)
        rows = [{
            'id': e.id,
            'name': e.display_name or '',
            'code': e.barcode or '',
            'department': e.department_id.display_name or '',
            'status': (signals.get(e.id) or {}).get('status') or '',
            'hours': (signals.get(e.id) or {}).get('hours') or 0.0,
        } for e in Employee.search(domain, order='name', limit=40)]
        return {'total': total, 'shown': len(rows), 'employees': rows,
                'statuses': self.employment_status_options()}

    # ---------------- PAYAI P2: the plan, before anything exists ----------------
    @api.model
    @runner_only
    def plan_preview(self, vals=None):
        """What `prepare_run(vals)` WOULD do, without doing any of it.

        PayAI's plan card and its re-check at "Do it" read this. It is the
        same helpers `prepare_run` calls — the period check, the scheme the run
        is for, the scheme-aware duplicate check and the clean-and-run
        blockers — so the card can never promise something the run then
        refuses. Read-only: no run, no payslip, no adoption.

        `{covered, not_covered, total, adopt, existing: [{id, name, state}],
          blockers: [sentence], formula_config_id}`
        """
        vals = vals or {}
        ds, de = vals.get('date_start'), vals.get('date_end')
        self._check_period(ds, de)
        config = self._require_scheme(vals)
        config_id = config.id if config else 0
        kind = self._run_kind_from_vals(vals)
        if kind == 'extra':
            # WDGAP PR-D — the people picked, or the refusal that names why.
            self._extra_run_name(vals)
            emp_ids = self._extra_run_people(vals, config, ds, de)
        else:
            emp_ids = self._eligible_employees(
                statuses=vals.get('statuses'),
                employee_ids=vals.get('employee_ids'),
                formula_config_id=config_id or None,
                date_start=ds, date_end=de)
        covered, not_covered = len(emp_ids), 0
        if config_id and kind != 'extra':
            preview = self.scheme_preview(dict(vals, formula_config_id=config_id))
            covered = preview.get('covered', covered)
            not_covered = preview.get('not_covered', 0)
        existing = self._period_runs(ds, de, config=config, kind=kind)
        blockers = self._clean_blockers(existing) if existing else []
        # A top-up and an Extra run adopt nothing (see `_adopt_loose_slips`).
        adopt = self._loose_slips(ds, de, config=config) \
            if not existing and kind == 'regular' else self.env['hr.payslip']
        return {
            'formula_config_id': config_id,
            'covered': covered,
            'not_covered': not_covered,
            'total': len(emp_ids),
            'adopt': len(adopt),
            'existing': [{'id': r.id, 'name': r.name or '', 'state': r.state}
                         for r in existing.sorted('id')],
            'blockers': blockers,
        }

    # ---------------- Kind of run (PRS P3, owner ruling R8) ----------------
    @api.model
    def _run_kind_from_vals(self, vals):
        """'topup' or 'extra' when the person picked one, else 'regular'.

        Anything that is not exactly 'topup' or 'extra' — no key at all
        (PayAI, the older door, every caller before R8), or a value nobody
        offers — is a Regular run, which is what every run was before the
        choice existed. 'extra' counts only where the run's field knows it
        (WDGAP PR-D), so an older pb_payruns never receives it.
        """
        kind = (vals or {}).get('run_kind')
        if kind == 'topup':
            return 'topup'
        if kind == 'extra' and 'extra' in self._run_kind_options():
            return 'extra'
        return 'regular'

    # ---------------- WDGAP PR-D: the Extra run ----------------
    # An Extra run is for the people somebody picks — a bonus, a correction,
    # one extra payslip. It may be run any number of times in a month, so it
    # never meets another run (`_period_runs`), never clears one
    # (`_clean_period`) and never adopts the month's loose payslips
    # (`_adopt_loose_slips`). What makes that safe is asked here, BEFORE any
    # run exists: a name a person can tell from the month's regular run, at
    # least one person, and nobody the scheme does not pay for the period.
    @api.model
    def _extra_run_name(self, vals):
        name = ((vals or {}).get('name') or '').strip()
        if not name:
            raise UserError(_(
                "Give the extra run a name, so everybody can tell it from the "
                "month’s regular run — for example “Extra run — bonus — "
                "%(month)s”.", month=self._month_words(
                    (vals or {}).get('date_start'))))
        return name

    @api.model
    def _month_words(self, day):
        try:
            day = fields.Date.to_date(day) if day else date.today()
        except Exception:       # noqa: BLE001
            day = date.today()
        return format_date(self.env, day, date_format='MMMM y')

    @api.model
    def _extra_run_people(self, vals, config, ds, de, payable=None):
        """The people an Extra run pays, in the order they were picked.

        Picked one by one, so the employment-status ticks meant for the
        whole-month run are not applied: they would quietly drop somebody
        the person chose on purpose. Everybody picked must be somebody this
        run's scheme pays for the period (a running contract in this company,
        and the scheme map's answer) — the same population every wizard door
        uses; anybody else is refused by name rather than left out.

        `payable` — a door with its own population (the demo's division run)
        passes the ids it would pay instead, and gets the same refusals.
        """
        picked = []
        for value in (vals or {}).get('employee_ids') or []:
            try:
                employee_id = int(value)
            except (TypeError, ValueError):
                continue
            if employee_id and employee_id not in picked:
                picked.append(employee_id)
        if not picked:
            raise UserError(_(
                "An extra run is only for the people you pick. Pick at least "
                "one person, then run it."))
        if payable is None:
            payable = self._eligible_employees(
                employee_ids=picked,
                formula_config_id=config.id if config else None,
                date_start=ds, date_end=de)
        payable = set(payable)
        missing = [e for e in picked if e not in payable]
        if missing:
            names = self.env['hr.employee'].sudo().browse(missing).exists()
            label = ', '.join(names.mapped('name')[:10]) or _("Somebody you picked")
            if config:
                raise UserError(_(
                    "%(names)s cannot be in this extra run: the payroll scheme "
                    "“%(scheme)s” does not pay them for this period. Take them "
                    "off the list, or pick the scheme that pays them.",
                    names=label, scheme=config.name))
            raise UserError(_(
                "%(names)s cannot be in this extra run: they have no contract "
                "running in this company for this period. Take them off the "
                "list and try again.", names=label))
        return [e for e in picked if e in payable]

    @api.model
    def _run_kind_vals(self, kind):
        """{'pb_run_kind': kind} where pb_payruns adds the field, else {}.

        This module does not depend on pb_payruns, so the run's kind is
        written only where it exists — the same rule as the scheme below.
        """
        if 'pb_run_kind' in self.env['hr.payslip.run']._fields:
            return {'pb_run_kind': kind}
        return {}

    @api.model
    def _run_kind_of(self, run):
        return getattr(run, 'pb_run_kind', False) or 'regular'

    @api.model
    def _slip_name(self, run, employee, suggested, run_name):
        """A payslip's name. Unchanged for Regular and Top-up runs; on an
        Extra run it carries the run's own name (WDGAP PR-D), so the extra
        payslip — its PDF file name, the lists that show it — can be told
        from the same month's regular one."""
        if run and self._run_kind_of(run) == 'extra':
            return '%s - %s' % (employee.name, run.name or run_name or '')
        return suggested or ('%s - %s' % (employee.name, run_name))

    # ---------------- WDGAP PR-E (E1): an Extra run and a pay data file ------
    # See `extra_run_file.py` for the whole story. The picks are written on
    # the run by the two doors that create one, after `_extra_run_people`
    # has checked them; `attach_spreadsheet` keeps only their rows.
    @api.model
    def _extra_picks_vals(self, Run, extra_people):
        """{'pb_extra_employee_ids': …} for an Extra run, else {}."""
        if extra_people is None or 'pb_extra_employee_ids' not in Run._fields:
            return {}
        return {'pb_extra_employee_ids': [(6, 0, list(extra_people))]}

    @api.model
    def _extra_picks_of(self, run):
        """The people an Extra run is for, in id order (an empty recordset
        when the run is not an Extra run or names nobody)."""
        Employee = self.env['hr.employee'].sudo()
        if self._run_kind_of(run) != 'extra':
            return Employee.browse()
        picked = run.sudo().pb_extra_employee_ids \
            if 'pb_extra_employee_ids' in run._fields else Employee.browse()
        if not picked:
            # A run made before the picks were stored, or by a door that does
            # not write them: the people it already has payslips for.
            picked = run.sudo().slip_ids.mapped('employee_id')
        return picked.sorted('id')

    @api.model
    def _extra_file_words(self, rows, kept, absent):
        """The calm line about what the file and the run have in common, and
        the plain warning naming anybody picked who is not in the file."""
        if rows == 1:
            head = _("This file has 1 person.")
        else:
            head = _("This file has %s people.", rows)
        if not kept:
            keep = _("Nobody you picked is in it.")
        elif kept == 1:
            keep = _("This extra run keeps the 1 you picked.")
        else:
            keep = _("This extra run keeps the %s you picked.", kept)
        sentence = '%s %s' % (head, keep)
        warning = ''
        if absent:
            names = ', '.join(absent[:10])
            if len(absent) > 10:
                names = _("%(names)s and %(more)s more", names=names,
                          more=len(absent) - 10)
            if len(absent) == 1:
                warning = _(
                    "%s is not in this file. Their payslip is worked out "
                    "without it, from their contract and records — the same "
                    "as a regular run does for anybody the file leaves out.",
                    names)
            else:
                warning = _(
                    "%s are not in this file. Their payslips are worked out "
                    "without it, from their contracts and records — the same "
                    "as a regular run does for anybody the file leaves out.",
                    names)
        return sentence, warning

    # ---------------- WDGAP W2-F (F-1): the mid-month advance, said plainly --
    @api.model
    def _extra_advance_kept_words(self, wheres, picked_count):
        """"The mid-month advance was already taken in <run> for 3 of the
        people picked. This extra run will not take it again." """
        names = []
        for where in wheres:
            if where and where not in names:
                names.append(where)
        runs = ', '.join(names[:3]) or _("another payslip of this month")
        if len(names) > 3:
            runs = _("%(names)s and %(more)s other runs", names=runs, more=len(names) - 3)
        count = len(wheres)
        if picked_count == 1 and count == 1:
            return _("The mid-month advance was already taken in %s for the "
                     "person picked. This extra run will not take it again.", runs)
        return _("The mid-month advance was already taken in %(runs)s for "
                 "%(count)s of the people picked. This extra run will not take "
                 "it again.", runs=runs, count=count)

    @api.model
    def _extra_advance_taken_words(self, run, took):
        """What the result step says about extra payslips that DID take the
        advance. Nothing else has taken it: PR-E's sentence, unchanged
        (handover F-1: "behaviour is unchanged — the Extra run may be the one
        that takes it"). The month's regular payslip not worked out yet: why
        it could not be told."""
        verdicts = run._pb_advance_verdicts_of(took) \
            if hasattr(run, '_pb_advance_verdicts_of') else {}
        kinds = [(verdicts.get(s.employee_id.id) or {}).get('verdict') for s in took]
        n = len(took)
        if 'undecided' in kinds and all(k in ('free', 'undecided') for k in kinds):
            return (_("1 payslip in this extra run takes the mid-month advance. "
                      "The month's regular payslip is not worked out yet, so it "
                      "could not be told whether it takes it too.") if n == 1 else _(
                "%s payslips in this extra run take the mid-month advance. The "
                "month's regular payslips are not all worked out yet, so it "
                "could not be told whether they take it too.", n))
        return (_("1 payslip in this extra run also takes the mid-month "
                  "advance off. Check it has not been taken already.") if n == 1 else _(
            "%s payslips in this extra run also take the mid-month "
            "advance off. Check it has not been taken already.", n))

    @api.model
    def _extra_advance_preflight(self, config, found, date_start, date_end, picked_count):
        """Before computing: for how many of the people picked (and in the
        file) the month's advance was already taken — {} when nobody, or when
        the scheme types no advance."""
        if not found or not date_start or not date_end \
                or not hasattr(config, '_pb_advance_verdicts') \
                or config.cycle_type != 'end_cycle':
            return {}
        verdicts = config._pb_advance_verdicts(
            found, fields.Date.to_date(date_start), fields.Date.to_date(date_end))
        kept = [v for v in verdicts.values() if v['verdict'] == 'taken']
        if not kept:
            return {}
        return {'advance_kept': len(kept),
                'advance_kept_sentence': self._extra_advance_kept_words(
                    [v['where'] for v in kept], picked_count)}

    @api.model
    def _extra_keep_picked(self, batch, picked):
        """Take every row of `batch` that is not about somebody in `picked`
        out of it — after matching, before validating or processing — and
        say what happened. Rows that match nobody are taken out too: an Extra
        run never creates anybody from a file."""
        lines = batch.import_line_ids
        rows = len(lines)
        keep = lines.filtered(
            lambda l: l.employee_id and l.employee_id in picked)
        drop = lines - keep
        if drop:
            drop.unlink()
        found = keep.mapped('employee_id')
        absent = (picked - found).sorted('name')
        sentence, warning = self._extra_file_words(
            rows, len(found), absent.mapped('name'))
        _logger.info(
            "Payrun wizard: extra run %s keeps %s of %s pay data row(s) "
            "(%s picked, %s not in the file).", batch.payslip_run_id.id,
            len(keep), rows, len(picked), len(absent))
        return {
            'rows': rows, 'kept': len(found), 'picked': len(picked),
            'absent': absent.mapped('name'),
            'absent_ids': absent.ids,
            'sentence': sentence, 'warning': warning,
        }

    @api.model
    def _extra_people_in_file(self, config, content, filename, picked,
                              date_start=None, date_end=None):
        """For the pay-data step, BEFORE anything is computed: which of the
        people picked are in this file. Reads the file the way the loader
        reads it and matches each row the way the loader matches it, on
        in-memory records only — nothing is created. None when it cannot
        tell (the step then says nothing rather than something wrong)."""
        Batch = self.env['hr.payroll.import.batch'].sudo()
        Line = self.env['hr.payroll.import.line'].sudo()
        vals = {'import_filename': filename or '',
                'formula_config_id': config.id,
                'source_type': 'excel'}
        for fname, value in Batch.default_get(
                ['file_header_row', 'file_data_start_row', 'file_sheet_name',
                 'company_id', 'match_by_code', 'match_by_email']).items():
            if value is not None:
                vals[fname] = value
        probe = Batch.new(vals)
        data = probe._parse_source_file(
            content, filename or '', connector=probe._get_excel_connector())
        headers = list(data.get('headers') or [])
        rows = data.get('rows') or []
        found = self.env['hr.employee'].sudo().browse()
        for row in rows:
            raw = probe._raw_data_from_row(headers, row)
            code, name, email = probe._identity_from_file_row(raw)
            line = Line.new({
                'raw_data_json': json.dumps(raw, default=str),
                'employee_code': code, 'employee_name': name,
                'employee_email': email})
            employee = probe._find_employee(line)
            if employee:
                found |= employee
        found &= picked
        absent = (picked - found).sorted('name')
        sentence, warning = self._extra_file_words(
            len(rows), len(found), absent.mapped('name'))
        out = {'rows': len(rows), 'kept': len(found), 'picked': len(picked),
               'absent': absent.mapped('name'),
               'sentence': sentence, 'warning': warning}
        # WDGAP W2-F (F-1): only the people the file feeds can take the
        # advance from it; the others are worked out without the file.
        out.update(self._extra_advance_preflight(
            config, found, date_start, date_end, len(picked)))
        return out

    # ---------------- Existing-payroll detection + cleanup ----------------
    @api.model
    def _run_scheme_ids(self, run):
        """Which scheme(s) a run belongs to, as a set of ids.

        The run itself names it (`pb_formula_config_id`, written by this wizard
        since GROUP P2); older runs and runs built by other doors only have it
        on their payslips. An empty set means "this run does not say" — and a
        run that does not say is never assumed to belong to somebody else.
        """
        ids = set()
        if 'pb_formula_config_id' in run._fields and run.pb_formula_config_id:
            ids.add(run.pb_formula_config_id.id)
        if 'formula_config_id' in self.env['hr.payslip']._fields:
            ids |= set(run.slip_ids.mapped('formula_config_id').ids)
        return ids

    def _period_runs(self, ds, de, config=None, kind=None):
        """Runs in the active company set overlapping [ds, de] that have payslips.

        **Scoped to one scheme when the run names one.** A company running two
        schemes — say a Vietnam payroll and an India payroll — has two separate
        payrolls in the same month, and they are not each other's duplicate. The
        unscoped version asked "is there any August?", so starting Vietnam's
        August after India's was answered with "this month's payroll already
        exists", and *Clean and Run* would then have deleted India's run and
        every payslip in it. Reported live on the `rize` tenant 2026-09-22.

        A run that names no scheme at all is still returned: it cannot be shown
        to belong to a different payroll, it may well cover the same people, and
        warning about it is the safe side of the guess.

        PRS P3 (R8, R9) — **a run only ever meets runs of its own kind.**
        With `kind='topup'` only Top-up runs are returned, with
        `kind='regular'` only Regular runs, so the "already exists" question,
        *Clean and Run* (`_clean_period` is handed exactly this) and the plan
        preview can never reach the other kind's payslips. Every wizard door
        passes the kind (no `run_kind` in the request = Regular). `kind=None`
        is the old kind-blind answer, kept for direct callers.

        WDGAP PR-D — **an Extra run meets nothing.** It is for the people
        somebody picked and may be run any number of times in a month, so
        nothing is its duplicate, and there is nothing for *Clean and Run* to
        be offered. Regular and Top-up never see an Extra run either, by the
        same kind filter as before.
        """
        if kind == 'extra':
            return self.env['hr.payslip.run'].browse()
        runs = self.env['hr.payslip.run'].search([
            ('date_start', '<=', de), ('date_end', '>=', ds),
            ('company_id', 'in', self.env.companies.ids)
        ]) if 'company_id' in self.env['hr.payslip.run']._fields else \
            self.env['hr.payslip.run'].search([('date_start', '<=', de), ('date_end', '>=', ds)])
        runs = runs.filtered(lambda r: r.slip_ids)
        # PAYAI P0 — a run carries no company of its own on this build, so it
        # is scoped by the companies its payslips belong to. Without this, a
        # scheme-less run in ANOTHER company read as "this month already
        # exists" — and was what *Clean and Run* would then have deleted.
        if 'company_id' not in self.env['hr.payslip.run']._fields:
            mine = set(self.env.companies.ids)
            runs = runs.filtered(lambda r: (
                lambda cids: not cids or bool(cids & mine)
            )(set(r.slip_ids.mapped('company_id').ids)))
        if kind in ('regular', 'topup'):
            runs = runs.filtered(lambda r: self._run_kind_of(r) == kind)
        if not config:
            return runs
        wanted = config.id
        return runs.filtered(
            lambda r: (lambda s: not s or wanted in s)(self._run_scheme_ids(r)))

    @api.model
    def _exists_message(self, existing, config, kind=None):
        """The "already exists" sentence, naming what *Clean and Run* would clear."""
        names = [r.name for r in existing if r.name][:3]
        what = config.name if config else None
        if kind == 'topup':
            # PRS P3 (R8): only top-ups were found, and only they are cleared.
            lead = (_("This month’s %(scheme)s top-up already exists.",
                      scheme=what) if what
                    else _("This month’s top-up already exists."))
            if names:
                lead += ' ' + _("It is %(runs)s.", runs=', '.join(names))
            return lead + ' ' + _(
                "Would you like to clear it and run this top-up again? The "
                "month’s regular run, and anything belonging to another "
                "payroll scheme, are not touched.")
        lead = (_("This month’s %(scheme)s payroll already exists.",
                  scheme=what) if what
                else _("This month’s payroll already exists."))
        if names:
            lead += ' ' + _("It is %(runs)s.", runs=', '.join(names))
        return lead + ' ' + _(
            "Would you like to clear it and run this payroll again? Nothing "
            "belonging to another payroll scheme is touched.")

    # ---------------- Payslips this period already has, outside any run ----------------
    def _loose_slips(self, ds, de, config=None):
        """Computed payslips for exactly this period that belong to no pay run.

        An import batch produces payslips and groups them in its own run; delete
        that run from the list view and the payslips are left behind — the
        many2one is `set null`, so the work survives but nothing on any screen
        points at it any more. ABM June 2026 had 152 such payslips carrying
        12,160 computed lines while the Run Payroll wizard, which cannot see
        them, built a second, parallel, EMPTY June alongside.

        Deliberately narrow, because these get adopted into a run without
        asking: the dates must be the run's own, the payslip must still be a
        draft, and it must already have computed lines. Anything looser and this
        would sweep up an unrelated payslip somebody was in the middle of.
        """
        Slip = self.env['hr.payslip']
        domain = [
            ('payslip_run_id', '=', False),
            ('date_from', '=', ds), ('date_to', '=', de),
            ('state', '=', 'draft'),
        ]
        if 'company_id' in Slip._fields:
            domain.append(('company_id', 'in', self.env.companies.ids))
        # ...and the same scheme rule the duplicate check uses: an orphan
        # payslip belonging to another scheme's payroll is not this run's to
        # adopt. One with no scheme at all still is — that is the ABM case this
        # method was written for.
        if config and 'formula_config_id' in Slip._fields:
            domain.append(('formula_config_id', 'in', [config.id, False]))
        return Slip.sudo().search(domain).filtered(lambda s: s.line_ids)

    def _adopt_loose_slips(self, run, ds, de):
        """Move this period's orphaned payslips into the run being built.

        Non-destructive by construction — it only claims payslips no run owns —
        and it is what stops the wizard from computing a second payroll on top
        of one that already exists. Nothing is recomputed: the numbers a batch
        produced are the numbers the run shows.
        """
        # PRS P3 (R8): a top-up never claims the period's loose payslips —
        # they are the month's regular pay, not an extra on top of it.
        # WDGAP PR-D: nor does an Extra run, for the same reason.
        if self._run_kind_of(run) in ('topup', 'extra'):
            return self.env['hr.payslip']
        config = (run.pb_formula_config_id
                  if 'pb_formula_config_id' in run._fields else None) or None
        slips = self._loose_slips(ds, de, config=config)
        if slips:
            # Link them through the RUN's own one2many rather than by writing
            # the payslip's many2one. Both move the payslip; only this one tells
            # the run that `slip_ids` changed, and the run's KPI band is a
            # STORED field computed from `slip_ids` that a run created seconds
            # ago has already computed — over an empty list. Write it the other
            # way round and the pay run goes on showing the very 0.00 this
            # exists to repair.
            run.sudo().write({'slip_ids': [(4, sid) for sid in slips.ids]})
            _logger.info(
                "Payrun wizard: adopted %s existing payslip(s) for %s → %s into "
                "run %s instead of computing a parallel set.",
                len(slips), ds, de, run.id)
        return slips

    def _july_period(self, ds):
        year = (ds or '2026-01-01')[:4]
        return {'name': 'Payroll July %s' % year,
                'date_start': '%s-07-01' % year, 'date_end': '%s-07-31' % year}

    def _clean_period(self, runs, kind=None):
        """Remove a period's generated artefacts: payslips, journal moves, formula
        computation logs and the runs themselves (fully reversible demo cleanup).

        PRS P3 (R9): with `kind`, only runs of that kind are ever cleared — a
        second rail behind `_period_runs`, so a Regular run can never clear a
        top-up nor a top-up a Regular run, whatever recordset arrives here.

        WDGAP PR-D: an Extra run clears nothing at all — not another Extra
        run, not the month's regular run, not a top-up.
        """
        if kind == 'extra':
            return 0
        if kind in ('regular', 'topup'):
            runs = runs.filtered(lambda r: self._run_kind_of(r) == kind)
        if not runs:
            return 0
        # PAYAI P0 — re-asked HERE, not only where the dialog was offered: this
        # runs as sudo, and the recordset it is handed is whatever the caller
        # found. Finished payroll is refused with its reasons.
        blockers = self._clean_blockers(runs)
        if blockers:
            raise UserError(' '.join(blockers))
        _logger.info(
            "Payrun wizard: uid %s clears run(s) %s (%s payslip(s)) to run "
            "the period again.", self.env.uid, runs.ids,
            len(runs.mapped('slip_ids')))
        slips = runs.mapped('slip_ids')
        moves = slips.mapped('move_id') if 'move_id' in slips._fields else self.env['account.move']
        for s in slips:
            if s.state not in ('draft', 'cancel'):
                s.state = 'cancel'
        if moves:
            posted = moves.filtered(lambda m: m.state == 'posted')
            if posted:
                posted.button_draft()
            moves.with_context(force_delete=True).unlink()
        fcols = {'formula_computation_log', 'formula_computed_values', 'formula_input_values'}
        common = fcols & set(slips._fields)
        if common and slips:
            slips.write({c: False for c in common})
        n = len(slips)
        slips.unlink()
        # the run state is fully sealed (pb_payruns); this pre-unlink reset is
        # sanctioned cleanup — the unlink right after still runs as the real
        # user, so the caller's own rights gate the whole path
        runs.sudo().write({'state': 'draft'})
        runs.unlink()
        return n

    # ---------------- Step 2: create + compute ----------------
    @api.model
    @runner_only
    def create_and_compute(self, vals):
        Run = self.env['hr.payslip.run']
        Slip = self.env['hr.payslip']
        name = vals.get('name') or 'Payroll run'
        ds = vals.get('date_start')
        de = vals.get('date_end')
        force_clean = vals.get('force_clean')

        # Guard: if payroll already exists for this period, ask before
        # overwriting — for THIS scheme. `_require_scheme` would raise on a
        # multi-scheme company, and this older door does not ask the question;
        # it scopes by the scheme when one was passed and behaves as it always
        # did when one was not.
        config = self._scheme_from_vals(vals)
        self._check_period(ds, de)
        # PRS P3 (R8, R9): the guard and the clean see this kind of run only.
        kind = self._run_kind_from_vals(vals)
        extra_people = None
        if kind == 'extra':
            # WDGAP PR-D — asked before anything is created.
            name = self._extra_run_name(vals)
            extra_people = self._extra_run_people(vals, config, ds, de)
        existing = self._period_runs(ds, de, config=config, kind=kind)
        if existing:
            blockers = self._clean_blockers(existing)      # PAYAI P0
            if blockers:
                return self._protected_answer(blockers)
        if existing and not force_clean:
            locked = any(getattr(r, 'locked', False) for r in existing)
            if locked:
                return {
                    'needs_confirmation': True, 'kind': 'historical',
                    'message': "Historical payroll runs are locked. Would you like to "
                               "clean July’s payroll data and rerun July payroll?",
                    'july': self._july_period(ds),
                }
            return {
                'needs_confirmation': True, 'kind': 'exists',
                'message': self._exists_message(existing, config, kind=kind),
            }
        if force_clean and existing:
            self._clean_period(existing, kind=kind)

        run_vals = {'name': name, 'date_start': ds, 'date_end': de}
        if config and 'pb_formula_config_id' in Run._fields:
            run_vals['pb_formula_config_id'] = config.id
        if 'pb_prepared_uid' in Run._fields:
            run_vals['pb_prepared_uid'] = self.env.uid
        run_vals.update(self._run_kind_vals(kind))
        run_vals.update(self._extra_picks_vals(Run, extra_people))
        run = Run.create(run_vals)

        adopted = self._adopt_loose_slips(run, ds, de)      # see prepare_run
        if extra_people is not None:
            emp_ids = extra_people
        else:
            emp_ids = [e for e in self._eligible_employees(
                           statuses=vals.get('statuses'), employee_ids=vals.get('employee_ids'),
                           formula_config_id=config.id if config else None,
                           date_start=ds, date_end=de)
                       if e not in set(adopted.mapped('employee_id').ids)]
        exceptions = []
        created = Slip
        for emp in self.env['hr.employee'].browse(emp_ids):
            try:
                oc = Slip.onchange_employee_id(ds, de, emp.id, contract_id=False)
                v = oc.get('value', {})
                if not v.get('contract_id'):
                    exceptions.append({
                        'emp': emp.name,
                        'why': self._no_contract_reason(emp, ds, de)})
                    continue
                slip = Slip.create({
                    'employee_id': emp.id,
                    'name': self._slip_name(run, emp, v.get('name'), name),
                    'struct_id': v.get('struct_id'),
                    'contract_id': v.get('contract_id'),
                    'payslip_run_id': run.id,
                    'input_line_ids': [(0, 0, x) for x in (v.get('input_line_ids') or [])],
                    'worked_days_line_ids': [(0, 0, x) for x in (v.get('worked_days_line_ids') or [])],
                    'date_from': ds,
                    'date_to': de,
                    'company_id': emp.company_id.id,
                })
                created += slip
            except Exception as e:
                _logger.warning("Payrun wizard: skip %s: %s", emp.name, e)
                exceptions.append({'emp': emp.name, 'why': 'Generation error'})

        # compute each slip independently so one failure doesn't roll back all
        computed = 0
        for slip in created:
            try:
                # one savepoint per slip, or the first failing INSERT aborts
                # the transaction for every slip after it
                with self.env.cr.savepoint():
                    slip.compute_sheet()
            except (AccessError, UserError) as e:
                _logger.warning("Payrun wizard: compute refused for %s: %s",
                                slip.employee_id.name, e)
                exceptions.append({'emp': slip.employee_id.name, 'why': str(e)})
                continue
            except Exception as e:
                _logger.exception("Payrun wizard: compute fail %s: %s",
                                  slip.employee_id.name, e)
                exceptions.append({'emp': slip.employee_id.name, 'why': 'Compute error'})
                continue
            if not slip.line_ids:
                exceptions.append({
                    'emp': slip.employee_id.name,
                    'why': 'Computed no pay components — neither a salary '
                           'structure nor a payroll scheme applies to this '
                           'employee for this period',
                })
                continue
            computed += 1

        summary = self.get_summary(run.id)
        summary['exceptions'] = exceptions
        summary['computed'] = computed
        summary['adopted'] = len(adopted)
        return summary

    # ---------------- Step 2 (chunked): prepare + compute in batches ----------------
    # The single create_and_compute() above blocks for the whole run (900 slips),
    # leaving the UI on an indeterminate spinner. prepare_run() + compute_batch()
    # let the OWL wizard drive the work in chunks, showing a determinate progress
    # bar and keeping each RPC bounded (and each batch commits on its own).
    @api.model
    # NOTE: there is deliberately NO scheme pre-flight here. `prepare_run`
    # cannot know whether a run will strand: an employee whose contract carries
    # a salary structure computes through the structure engine and needs no
    # scheme at all, and the eligible set is computed by the CLIENT in chunks
    # after this returns. A guard here refused runs that would have worked.
    # The diagnosis belongs where the failure actually happens —
    # `hr.payslip.compute_sheet` names the scheme and the state that blocks it,
    # and every refusal lands in this wizard's own exceptions list.

    @api.model
    @runner_only
    def prepare_run(self, vals):
        """Guard existing payroll, (optionally) clean it, create the draft run and
        return the list of eligible employees for the client to compute in chunks."""
        name = vals.get('name') or 'Payroll run'
        ds = vals.get('date_start')
        de = vals.get('date_end')
        force_clean = vals.get('force_clean')
        self._check_period(ds, de)

        # GROUP P2 — which scheme is this run for?
        #
        # Required only where the question is real: a company with more than
        # one live scheme. With exactly one, the answer is that one and nobody
        # is asked anything; with none, this whole branch is absent and the run
        # is the salary-structure run it always was.
        config = self._require_scheme(vals)

        # Scoped to the scheme this run is for: two schemes in one month are two
        # payrolls, not a duplicate, and *Clean and Run* must never reach into
        # the other one. See `_period_runs`. PRS P3 (R8, R9): and to this kind
        # of run — a top-up never clears the month's regular run, nor a
        # regular run a top-up.
        kind = self._run_kind_from_vals(vals)
        extra_people = None
        if kind == 'extra':
            # WDGAP PR-D — a name, at least one person, nobody the scheme
            # does not pay: refused here, before any run exists (R3).
            name = self._extra_run_name(vals)
            extra_people = self._extra_run_people(vals, config, ds, de)
        existing = self._period_runs(ds, de, config=config, kind=kind)
        if existing:
            # PAYAI P0 — approved, paid or pending payroll is never offered
            # for clearing. The answer names each run and what stands in the
            # way, and the client shows it instead of a *Clean and Run* button.
            blockers = self._clean_blockers(existing)
            if blockers:
                return self._protected_answer(blockers)
        if existing and not force_clean:
            locked = any(getattr(r, 'locked', False) for r in existing)
            if locked:
                return {
                    'needs_confirmation': True, 'kind': 'historical',
                    'message': "Historical payroll runs are locked. Would you like to "
                               "clean July’s payroll data and rerun July payroll?",
                    'july': self._july_period(ds),
                }
            return {
                'needs_confirmation': True, 'kind': 'exists',
                'message': self._exists_message(existing, config, kind=kind),
            }
        # Run the mutations as sudo: on the shared demo the acting user can create
        # and compute payslips but not *unlink* them (record rules), so cleaning a
        # previous run to re-run would raise AccessError. The wizard only ever
        # produces a reversible DRAFT run, and the demo is explicitly shared /
        # overwritable, so elevating these data operations is safe & intended.
        if force_clean and existing:
            self.sudo()._clean_period(existing.sudo(), kind=kind)

        Run = self.env['hr.payslip.run'].sudo()
        run_vals = {'name': name, 'date_start': ds, 'date_end': de}
        # The scheme is written on the RUN, not only on its payslips: a run is
        # the thing a person opens, and "which scheme was this?" should not have
        # to be answered by reading one payslip out of it and hoping the rest
        # agree. The field belongs to `pb_scheme_map`, so it is written only
        # where it exists — this module does not depend on the formula engine.
        if config and 'pb_formula_config_id' in Run._fields:
            run_vals['pb_formula_config_id'] = config.id
        # PAYAI P0 — who prepared it. The field existed and nothing wrote it.
        if 'pb_prepared_uid' in Run._fields:
            run_vals['pb_prepared_uid'] = self.env.uid
        # PRS P3 (R8) — Regular or Top-up, as picked on the first step.
        run_vals.update(self._run_kind_vals(kind))
        # WDGAP PR-E (E1) — an Extra run remembers who it is for, so a pay
        # data file loaded into it keeps only their rows.
        run_vals.update(self._extra_picks_vals(Run, extra_people))
        run = Run.create(run_vals)

        # Claim the period's existing payslips before computing anything, and
        # take their employees off the list — computing them again would put two
        # payslips on one person for one month, which is the pay-run shape of the
        # duplicate this system already refuses everywhere else.
        adopted = self._adopt_loose_slips(run, ds, de)
        if extra_people is not None:
            emp_ids = extra_people          # WDGAP PR-D: exactly the picks
        else:
            emp_ids = [e for e in self._eligible_employees(
                           statuses=vals.get('statuses'),
                           employee_ids=vals.get('employee_ids'),
                           formula_config_id=config.id if config else None,
                           date_start=ds, date_end=de)
                       if e not in set(adopted.mapped('employee_id').ids)]
        payload = {
            'run_id': run.id, 'name': name,
            'date_start': ds, 'date_end': de,
            'division': vals.get('division'),   # passed back to compute_batch
            'formula_config_id': config.id if config else 0,
            'emp_ids': emp_ids, 'total': len(emp_ids),
            'adopted': len(adopted),
        }
        # NETROLE P3 — the scheme wanted this month's spreadsheet and the user,
        # looking at the list of components that would run without it, chose to
        # go on anyway. WHICH components those are does not belong in a log:
        # the summary has to be able to name them, so they ride back here.
        # Additive key; every existing caller (pb_demo's override included) is
        # unaffected by its presence or absence.
        if vals.get('spreadsheet_skipped'):
            payload['skipped_components'] = self._skipped_component_codes(vals)
        return payload

    @api.model
    @runner_only
    def compute_batch(self, payload):
        """Create + compute payslips for one chunk of employees. `payload` carries
        {run_id, name, date_start, date_end, division, emp_ids}. Returns the count
        computed and any exceptions so the client can accumulate progress.
        (pb_demo overrides this to chunk the division-scoped formula compute.)"""
        run_id = payload['run_id']
        name = payload.get('name')
        ds = payload.get('date_start')
        de = payload.get('date_end')
        emp_ids = payload.get('emp_ids') or []
        # GROUP P2 — the scheme the run was created for, stamped on every
        # payslip as it is made. A payslip that knows its scheme never reaches
        # `_find_formula_config` at all, which is how a mixed database stops
        # guessing.
        config_id = int(payload.get('formula_config_id') or 0)
        # sudo: see prepare_run — demo users may lack create/unlink on payslips.
        Slip = self.env['hr.payslip'].sudo()
        exceptions = []
        created = Slip.browse()
        # Whoever is already in this run for this month keeps the payslip they
        # have. Chunks are retried by the client on a dropped connection, and a
        # retry must not be how somebody gets paid twice.
        already = set(Slip.search([
            ('payslip_run_id', '=', run_id), ('employee_id', 'in', emp_ids),
        ]).mapped('employee_id').ids)
        run = self.env['hr.payslip.run'].sudo().browse(run_id)
        for emp in self.env['hr.employee'].sudo().browse(emp_ids):
            if emp.id in already:
                continue
            try:
                oc = Slip.onchange_employee_id(ds, de, emp.id, contract_id=False)
                v = oc.get('value', {})
                if not v.get('contract_id'):
                    exceptions.append({
                        'emp': emp.name,
                        'why': self._no_contract_reason(emp, ds, de)})
                    continue
                slip_vals = {
                    'employee_id': emp.id,
                    'name': self._slip_name(run, emp, v.get('name'), name),
                    'struct_id': v.get('struct_id'),
                    'contract_id': v.get('contract_id'),
                    'payslip_run_id': run_id,
                    'input_line_ids': [(0, 0, x) for x in (v.get('input_line_ids') or [])],
                    'worked_days_line_ids': [(0, 0, x) for x in (v.get('worked_days_line_ids') or [])],
                    'date_from': ds,
                    'date_to': de,
                    'company_id': emp.company_id.id,
                }
                if config_id and 'formula_config_id' in Slip._fields:
                    slip_vals['formula_config_id'] = config_id
                slip = Slip.create(slip_vals)
                created += slip
            except Exception as e:
                _logger.warning("Payrun wizard: skip %s: %s", emp.name, e)
                exceptions.append({'emp': emp.name, 'why': 'Generation error'})

        # A shared salary-rule cache across this chunk avoids the per-rule N+1
        # lookup in _create_payslip_lines_from_formulas (see hr_payslip_formula).
        computed = 0
        rule_cache = {}
        for slip in created:
            try:
                # one savepoint per slip — see create_and_compute
                with self.env.cr.savepoint():
                    slip.with_context(pb_salary_rule_cache=rule_cache).compute_sheet()
            except (AccessError, UserError) as e:
                rule_cache.clear()      # may name a rule the rollback removed
                # A refusal states its own reason; passing it on is the whole
                # difference between a run that reports 146 employees and 0.00
                # and one that says what went wrong for each of them.
                _logger.warning("Payrun wizard: compute refused for %s: %s",
                                slip.employee_id.name, e)
                exceptions.append({'emp': slip.employee_id.name, 'why': str(e)})
                continue
            except Exception as e:
                rule_cache.clear()
                _logger.exception("Payrun wizard: compute fail %s: %s",
                                  slip.employee_id.name, e)
                exceptions.append({'emp': slip.employee_id.name, 'why': 'Compute error'})
                continue
            if not slip.line_ids:
                # It did not raise and it produced nothing. Silence here is what
                # a whole month of zeros looks like from the outside.
                exceptions.append({
                    'emp': slip.employee_id.name,
                    'why': 'Computed no pay components — neither a salary '
                           'structure nor a payroll scheme applies to this '
                           'employee for this period',
                })
                continue
            computed += 1

        return {'computed': computed, 'exceptions': exceptions}

    # ==================================================================
    # NETROLE Phase 3 — the month's spreadsheet
    #
    # A scheme can say, component by component, "this one reads a spreadsheet
    # column" (`hr.formula.rule.source` rows with `kind='excel'`). The Run
    # Payroll wizard never asked for a file, and the batchless compute path has
    # no spreadsheet branch — so every one of those components quietly fell back
    # to the contract or to a default, and no screen said a file had been
    # expected. On ABM that is 26 components of a 2026 payroll.
    #
    # THE BATCH IS THE SPREADSHEET PATH, AND THERE IS ONLY ONE OF IT. Nothing
    # here re-implements reading a pay file: `attach_spreadsheet` builds the
    # very `hr.payroll.import.batch` the Import cockpit builds, points it at the
    # run that already exists, and drives load → match → validate → process.
    # `_get_formula_input_values` is deliberately untouched.
    # ==================================================================
    # ---------------- Freshening the feed before anything is computed --------
    def _no_contract_reason(self, employee, ds, de):
        """Why this person has no contract running in THIS period.

        "No running contract" was true and unhelpful: on the reference tenant
        every one of the six people it named had an open contract — starting in
        July or August, over a June pay run. The reader cannot tell that from
        the message and goes looking for missing contracts that are all there.
        """
        contracts = self.env['hr.contract'].sudo().search(
            [('employee_id', '=', employee.id)], order='date_start desc')
        if not contracts:
            return _("No contract at all — this employee has never had one.")
        running = contracts.filtered(lambda c: c.state == 'open')
        if not running:
            return _("No running contract — %(n)s contract(s) exist but none is "
                     "in the Running state.", n=len(contracts))
        later = running.filtered(lambda c: c.date_start and str(c.date_start) > str(de))
        if later:
            return _("Not employed yet in this period — contract starts "
                     "%(d)s.", d=later[-1].date_start)
        ended = running.filtered(
            lambda c: c.date_end and str(c.date_end) < str(ds))
        if ended:
            return _("Contract ended %(d)s, before this period.",
                     d=max(ended.mapped('date_end')))
        return _("No contract running between %(a)s and %(b)s.", a=ds, b=de)

    def _payrun_sync_plan(self, vals=None):
        """One step per FEED this scheme reads — not per kind of data.

        Per-kind was wrong twice over. `action_pull_data` handles only
        employee / salary / dependent / attendance / leave, so a scheme reading
        a `custom` feed (ABM's Overtime requests — six components) asked for a
        pull that had no branch and silently fetched nothing. And a connector
        can have SEVERAL feeds of one kind — Zoho has two attendance feeds and
        two custom ones — so even where a branch exists, the kind does not say
        which feed the person mapped.

        `action_pull_endpoint` is already endpoint-scoped and says so in its own
        docstring. Building the plan from the endpoints the wires point at is
        what makes the promise true: everything you map is what gets synced,
        and nothing else is.
        """
        vals = vals or {}
        Config = self.env.get('hr.formula.config')
        Mapping = self.env.get('hr.integration.field.mapping')
        if Config is None or Mapping is None:
            return []
        domain = [('state', '!=', 'archived')]
        if 'company_id' in Config._fields and self.env.companies:
            domain += ['|', ('company_id', '=', False),
                       ('company_id', 'in', self.env.companies.ids)]
        rules = Config.sudo().search(domain).mapped('rule_ids')
        if not rules:
            return []
        wires = Mapping.sudo().search([('target_rule_id', 'in', rules.ids)])

        plan, seen = [], set()
        for wire in wires:
            connector = wire.connector_id
            endpoint = wire.endpoint_id if 'endpoint_id' in wire._fields else None
            if not connector or not connector.active or not endpoint:
                continue                     # `_unroutable_wires` reports these
            if endpoint.id in seen:
                continue
            seen.add(endpoint.id)
            # A feed that cannot run is not a step. It is reported instead, so
            # nobody waits on a spinner for a fetch that was never possible.
            blocked = ''
            if not endpoint.active:
                blocked = _("this feed is switched off")
            elif (endpoint.operation or 'catalog_only') == 'catalog_only':
                blocked = _("this feed is catalogued for reference only and has "
                            "no handler that can fetch it")
            elif connector.connector_type == 'zoho' and not endpoint.path:
                blocked = _("this feed has no path set")
            plan.append({
                'connector_id': connector.id,
                'connector': connector.display_name or '',
                'endpoint_id': endpoint.id,
                'data_type': endpoint.data_type or '',
                'blocked': blocked,
                'label': _("%(sys)s — %(feed)s",
                           sys=connector.display_name or '',
                           feed=endpoint.name or self._sync_kind_label(
                               endpoint.data_type)),
            })
        return plan

    @api.model
    def _sync_kind_label(self, data_type):
        """The words a person reads for a kind of feed data."""
        return {
            'employee': _("employee records"),
            'salary': _("salary data"),
            'attendance': _("attendance"),
            'leave': _("leave"),
            'dependent': _("dependants"),
            'custom': _("timesheets and overtime"),
        }.get(data_type, data_type or _("data"))

    def _unroutable_wires(self, vals=None):
        """Components wired to a feed field that names no endpoint.

        Nothing can pull them, so they fall to their default every run — and
        the run reports success. Surfaced as an exception rather than a log
        line nobody reads.
        """
        Mapping = self.env.get('hr.integration.field.mapping')
        Config = self.env.get('hr.formula.config')
        if Mapping is None or Config is None or 'endpoint_id' not in Mapping._fields:
            return []
        domain = [('state', '!=', 'archived')]
        if 'company_id' in Config._fields and self.env.companies:
            domain += ['|', ('company_id', '=', False),
                       ('company_id', 'in', self.env.companies.ids)]
        rules = Config.sudo().search(domain).mapped('rule_ids')
        if not rules:
            return []
        rows = []
        for wire in Mapping.sudo().search([('target_rule_id', 'in', rules.ids),
                                           ('endpoint_id', '=', False)]):
            rule = wire.target_rule_id
            # A component fed by ANOTHER, complete wire is fine — only the ones
            # left with no route at all are worth a person's attention.
            siblings = Mapping.sudo().search_count([
                ('target_rule_id', '=', rule.id), ('endpoint_id', '!=', False)])
            if siblings:
                continue
            rows.append({
                'emp': rule.name or rule.code or '',
                'why': _("Wired to '%(field)s' but no feed is named, so nothing "
                         "can fetch it and it falls back to its default value "
                         "every run. Set the feed on this mapping.",
                         field=wire.source_field or ''),
            })
        return rows

    @api.model
    @runner_only
    def sync_plan(self, vals=None):
        """What the wizard is about to sync, so it can say so while it does.

        The pull was one blocking call behind a spinner reading "Creating run
        and computing payslips…", which is not what it was doing and gave no
        sense of how long it would take. Split into steps, the wizard can name
        each one and count them.
        """
        vals = vals or {}
        # SC-4 — a scheme that switched the connected system off syncs
        # NOTHING before its runs: no steps, and no unroutable-wire advisories
        # about a lane that is not in play.
        if not self._payrun_lanes(vals).get('api', True):
            return {'steps': [], 'unroutable': []}
        # Returned here, and added to the run's exceptions ONCE by the client:
        # `compute_batch` runs per chunk of employees, and a per-run advisory
        # appended there is a per-run advisory reported N times (the workforce
        # close notes did exactly that).
        return {'steps': self._payrun_sync_plan(vals),
                'unroutable': self._unroutable_wires(vals)}

    @api.model
    @runner_only
    def sync_step(self, step, vals=None):
        """Pull ONE feed from ONE connected system, for the period.

        Never raises. A feed that cannot be reached is a thing the person
        running payroll needs to SEE and then decide about — a connector that
        is down must not make payroll impossible, because the file and the
        contract fallbacks may well be enough.
        """
        vals = vals or {}
        step = step or {}
        out = {'label': step.get('label') or '', 'pulled': 0, 'error': ''}
        # SC-4 — server-side refusal, not only a hidden button: a stale client
        # replaying a plan must not pull for a scheme whose api lane is off.
        if not self._payrun_lanes(vals).get('api', True):
            out['error'] = _(
                "This scheme does not read the connected system — its "
                "sources settings switched that off.")
            return out
        if step.get('blocked'):
            out['error'] = _("%(label)s was not synced — %(why)s.",
                             label=out['label'], why=step['blocked'])
            return out
        connector = self.env['hr.integration.connector'].sudo().browse(
            int(step.get('connector_id') or 0)).exists()
        endpoint_id = int(step.get('endpoint_id') or 0)
        if not connector or not endpoint_id:
            return out
        # RD55 — DON'T FETCH WHAT IS ALREADY HERE.
        #
        # The scheduled fetch (RD49) was supposed to take the wait out of a pay
        # run, and on its own it did not: the wizard rebuilt its plan from every
        # mapped feed and pulled all of them regardless, so the owner still
        # watched "Syncing Zoho People…" after the data had been fetched
        # overnight. Fetching early only helps if something declines to fetch
        # again.
        #
        # FRESH means: this feed already holds data for THIS period, pulled
        # since the period ended. Not "pulled recently" — a pull from the middle
        # of the month saw a month that had not finished, and re-reading a
        # complete month is cheap while trusting an incomplete one is not.
        fresh = self._rd55_feed_is_fresh(connector, endpoint_id, vals)
        if fresh:
            out['skipped'] = True
            out['pulled'] = fresh
            out['note'] = _(
                "%(label)s was already fetched — using that.",
                label=out['label'])
            return out
        try:
            connector.action_pull_endpoint(
                endpoint_id,
                period_from=vals.get('date_start'),
                period_to=vals.get('date_end'),
                triggered_by='manual')
            connector.invalidate_recordset()
            out['pulled'] = connector.total_synced_records or 0
        except Exception as exc:        # noqa: BLE001 — see docstring
            _logger.exception("Payrun wizard: could not pull %s before payroll",
                              out['label'])
            out['error'] = _("%(label)s could not be reached: %(why)s",
                             label=out['label'], why=exc)
        return out

    @api.model
    @runner_only
    def update_records_from_feed(self, vals=None):
        """RD56 — bring employee and contract records into step, from the feed.

        The pay run with no spreadsheet wrote nothing to any record, so a
        tenant running payroll from a connected system watched its contracts
        drift further from it every month while the payslips stayed right: 152
        contracts all reading one person's salary while 29 different salaries
        were being paid.

        ONE BUTTON, NO SECOND CHOICE. The spreadsheet path offers "Update
        Payobook" or "This run only" because a FILE can legitimately be a
        one-off — a bonus, a correction. A connected system is the source of
        truth by definition, so there is nothing to decide.

        It writes records and creates NO payslips. The run is computed
        afterwards exactly as before, so pressing this changes what the records
        say and never what the wizard does next.

        Reuses the connector's own refresh, which reuses the one writeback
        there is (`action_process` with `create_payslips=False`) — the mapping
        priority, the bank assembly and the per-row error isolation all come
        with it rather than being written a second time.
        """
        vals = vals or {}
        # SC-4 — the api lane's server-side refusal.
        if not self._payrun_lanes(vals).get('api', True):
            return {'ok': False, 'msg': _(
                "This scheme does not read the connected system — its "
                "sources settings switched that off.")}
        Connector = self.env.get('hr.integration.connector')
        if Connector is None:
            return {'ok': False, 'msg': _("No connected system is set up.")}
        config = self._payrun_config(vals)
        connector = config.connector_id if config else None
        if not connector:
            return {'ok': False, 'msg': _(
                "This payroll scheme is not linked to a connected system, so "
                "there is nothing to bring the records into step with.")}
        date_start = vals.get('date_start')
        date_end = vals.get('date_end')
        try:
            connector.sudo()._rd54_writeback_from_store(date_start, date_end)
        except Exception as exc:        # noqa: BLE001 — never break the step
            _logger.exception("RD56: record update failed before payroll")
            return {'ok': False, 'msg': _(
                "The records could not be updated: %s") % exc}
        connector.invalidate_recordset()
        return {'ok': True,
                'msg': connector.sudo().cron_writeback_last_result or _(
                    "Records are up to date.")}

    @api.model
    def _payrun_lanes(self, vals=None):
        """SC-4 — this run's scheme's source lanes, for the wizard's chrome.

        `{'api', 'excel', 'records', 'records_first'}` — booleans a template
        can read. Everything defaults to True (today's world) when the scheme
        cannot be resolved or predates the setting, so nothing disappears on
        an old database.
        """
        out = {'api': True, 'excel': True, 'records': True,
               'records_first': False, 'integration_configured': False}
        try:
            config = self._payrun_config(vals)
            # Enabling a source lane does not mean an integration exists.
            # Match the connector used by update_records_from_feed, scoped to
            # this run's scheme rather than another scheme in the company.
            if config and 'connector_id' in config._fields:
                out['integration_configured'] = bool(
                    config.connector_id and config.connector_id.active)
            if config and 'source_priority' in config._fields:
                out['api'] = bool(config.source_api_enabled)
                out['excel'] = bool(config.source_excel_enabled)
                out['records'] = bool(config.source_records_enabled)
                order = config._source_lane_order()
                out['records_first'] = bool(order) and order[0] == 'records'
        except Exception:       # noqa: BLE001 — chrome, never the run
            _logger.warning("SC-4: could not read the scheme's source lanes",
                            exc_info=True)
        return out

    @api.model
    def _payrun_config(self, vals=None):
        """The scheme this run is about, or an empty recordset."""
        vals = vals or {}
        Config = self.env.get('hr.formula.config')
        if Config is None:
            return Config
        cfg_id = vals.get('config_id') or vals.get('formula_config_id')
        if cfg_id:
            found = Config.sudo().browse(int(cfg_id)).exists()
            if found:
                return found
        domain = [('state', '=', 'active'), ('connector_id', '!=', False)]
        if 'company_id' in Config._fields and self.env.companies:
            domain += ['|', ('company_id', '=', False),
                       ('company_id', 'in', self.env.companies.ids)]
        return Config.sudo().search(domain, limit=1)

    @api.model
    def _rd55_feed_is_fresh(self, connector, endpoint_id, vals):
        """How many rows this feed already holds for the period, if it is safe
        to reuse them — otherwise 0.

        THE TEST IS THE PERIOD, NOT THE CLOCK. A pull made while the month was
        still running saw an unfinished month, so "pulled two hours ago" is not
        a reason to trust it. The data must have arrived AFTER the period ended.

        Never raises and answers 0 on any doubt: a wasted fetch costs a minute,
        a skipped one costs a pay run computed on last month's numbers.
        """
        try:
            Store = self.env.get('hr.api.data.store')
            if Store is None:
                return 0
            date_end = vals.get('date_end')
            if not date_end:
                return 0
            after = fields.Date.to_date(date_end)
            if not after:
                return 0
            return Store.sudo().search_count([
                ('connector_id', '=', connector.id),
                ('endpoint_id', '=', endpoint_id),
                ('create_date', '>', fields.Datetime.to_datetime(
                    datetime.combine(after, dtime.min))),
                ('state', 'not in', ('archived', 'error')),
            ])
        except Exception:       # noqa: BLE001 — see docstring
            _logger.warning("RD55: could not judge feed freshness; fetching.",
                            exc_info=True)
            return 0

    def _spreadsheet_configs(self):
        """Every scheme in view whose components declare a spreadsheet column.

        Returns `[{'config': record, 'components': [{code, name, key}]}]`,
        schemes that are live first and then the one waiting on the most
        columns. A source row with a blank key names nothing and is not a
        reason to ask anybody for a file, so it is dropped here rather than
        surfacing as a component that can never be fed.

        Read-only, and `sudo` on purpose: this decides whether a STEP appears.
        A payroll officer who has no read access to the scheme's source rows
        must still be asked for the file their scheme is waiting on, and the
        alternative — an officer silently getting the old, file-less behaviour
        — is the exact defect this phase exists to close.
        """
        # No formula engine on this database means no scheme can bind a
        # component to a column, so there is nothing to ask anybody for.
        if 'hr.formula.rule.source' not in self.env:
            return []
        Config = self.env['hr.formula.config'].sudo()
        domain = [('state', '!=', 'archived')]
        if 'company_id' in Config._fields and self.env.companies:
            domain += ['|', ('company_id', '=', False),
                       ('company_id', 'in', self.env.companies.ids)]
        configs = Config.search(domain)
        if not configs:
            return []
        # SC-3/SC-4 — a scheme whose spreadsheet lane is switched off wants no
        # file, whatever its components declare. Filtered HERE because this
        # method decides whether the upload STEP exists at all.
        configs = configs.filtered(
            lambda c: getattr(c, 'source_excel_enabled', True))
        if not configs:
            return []
        sources = self.env['hr.formula.rule.source'].sudo().search([
            ('kind', '=', 'excel'), ('rule_id.config_id', 'in', configs.ids)])
        by_config = {}
        for src in sources:
            key = (src.key or '').strip()
            if not key:
                continue
            rule = src.rule_id
            by_config.setdefault(rule.config_id.id, []).append({
                'code': rule.code or '',
                'name': rule.name or rule.code or '',
                'key': key,
            })
        entries = []
        for cfg in configs:
            components = by_config.get(cfg.id)
            if not components:
                continue
            components.sort(key=lambda c: (c['name'] or '').lower())
            entries.append({'config': cfg, 'components': components})
        entries.sort(key=lambda e: (e['config'].state != 'active',
                                    -len(e['components']), e['config'].id))
        return entries

    def _last_spreadsheet_name(self, config):
        """What the last file loaded for this scheme was called, or ''.

        Purely so the step can say "last time this was `ABM June.xlsx`" — a
        hint, never a filter on what may be uploaded.
        """
        try:
            batch = self.env['hr.payroll.import.batch'].sudo().search([
                ('formula_config_id', '=', config.id),
                ('source_type', '=', 'excel'),
                ('import_filename', '!=', False),
            ], order='id desc', limit=1)
            return batch.import_filename or ''
        except Exception:       # noqa: BLE001 — a hint must never break a step
            return ''

    @api.model
    @runner_only
    def pb_clock_readiness(self, vals=None):
        """WFSETUP P10b — the "Hours from the clocks" panel of the data step.

        `{'active': False}` here: the late-rules module answers it for a
        scheme paid from the clocks (`pb_attendance_policy/models/
        clock_payrun.py`). Never raises on this base: a panel must not take
        the Run Payroll screen down."""
        return {'active': False}

    @api.model
    @runner_only
    def spreadsheet_gate(self, vals=None):
        """Does this payroll want a spreadsheet before it is computed?

        `{'wanted': False}` means the wizard runs exactly as it did before —
        which is every database where no scheme binds a component to a column,
        the demo world included. Never raises: a gate that blew up would take
        the whole Run Payroll screen with it, so any doubt at all is answered
        with "no file wanted" and a loud log line (C7 — the failure is visible
        to whoever reads the log, and the run still happens).
        """
        # SC-4 — the run's source lanes travel WITH the gate, whether or not a
        # file is wanted, so the wizard can show or hide its sync steps and
        # its "Update records" button from ONE server answer.
        lanes = self._payrun_lanes(vals)
        try:
            entries = self._spreadsheet_configs()
        except Exception:       # noqa: BLE001
            _logger.exception(
                "Payrun wizard: could not read the schemes' spreadsheet "
                "columns; the pay-data step is hidden for this run.")
            return {'wanted': False, 'lanes': lanes}
        if not entries:
            return {'wanted': False, 'lanes': lanes}

        # THE RUN'S OWN SCHEME DECIDES WHICH FILE IS WANTED, not whichever
        # scheme happens to sort first. The gate used to answer `entries[0]`
        # unconditionally, and the wizard carried that id all the way into the
        # batch — so a run created for one scheme was fed a file read under
        # ANOTHER scheme's columns. Nothing looked wrong until every row failed
        # for want of a name, because the name column of the file was not the
        # name column of the scheme doing the reading.
        wanted_id = int((vals or {}).get('formula_config_id')
                        or (vals or {}).get('spreadsheet_config_id') or 0)
        chosen = entries[0]
        if wanted_id:
            named = next((e for e in entries
                          if e['config'].id == wanted_id), None)
            if not named:
                # This scheme asks for no spreadsheet. Offering it another
                # scheme's file is exactly the confusion above.
                return {'wanted': False, 'lanes': lanes}
            chosen = named
        cfg = chosen['config']
        return {
            'wanted': True,
            'lanes': lanes,
            'config_id': cfg.id,
            'config_name': cfg.display_name or cfg.name or '',
            'components': chosen['components'],
            'filename_hint': self._last_spreadsheet_name(cfg),
            # More than one scheme can be waiting on a file. Naming them lets
            # the step ask which one rather than picking silently.
            'choices': [{'id': e['config'].id,
                         'name': e['config'].display_name or e['config'].name or '',
                         'count': len(e['components'])} for e in entries],
        }

    def _skipped_component_codes(self, vals=None):
        """The components that will run on fallback values because no file came."""
        gate = self.spreadsheet_gate(vals or {})
        if not gate.get('wanted'):
            return []
        wanted_id = (vals or {}).get('spreadsheet_config_id') or gate.get('config_id')
        for entry in self._spreadsheet_configs():
            if entry['config'].id == wanted_id:
                return [c['code'] for c in entry['components']]
        return [c['code'] for c in gate.get('components') or []]

    def _coverage(self, batch, components, keys):
        """Which of `components` a payload carrying `keys` actually feeds.

        `hr.payroll.import.batch._lookup_in_blob` is the header-matching ladder
        the RUN will use — exact key, normalised key, then the ≥6-character
        substring stage. Asking it, rather than comparing strings here, is what
        makes "this file feeds 24 of 26" a statement about the payroll and not
        about this screen's own idea of a match.
        """
        blob = {k: 1 for k in keys if k}   # presence only: this is a header check
        fed, fed_rows, missing = [], [], []
        for comp in components:
            _value, matched = batch._lookup_in_blob(blob, [comp['key']])
            if matched:
                fed.append(comp['code'])
                fed_rows.append(dict(comp, column=matched))
            else:
                missing.append(dict(comp))
        return fed, fed_rows, missing

    @api.model
    @runner_only
    def preflight_spreadsheet(self, config_id, file_b64, filename,
                              employee_ids=None, date_start=None, date_end=None):
        """Read a file's headings and say what it feeds. Creates nothing.

        `employee_ids` (WDGAP PR-E): the people an Extra run is for. With
        them, the answer also says how many people the file has and which
        of the picks it does not carry (`extra`). With the run's dates as
        well (WDGAP W2-F), it says for how many of them the month's
        mid-month advance was already taken (`extra.advance_kept_sentence`).

        `peek_source_columns` parses through an in-memory `new()` record: no
        batch row, no import line, no employee touched, no pay value written.
        A file that cannot be read is refused HERE, with the parser's own
        words, rather than half-loading a run.
        """
        if 'hr.payroll.import.batch' not in self.env:
            return {'ok': False, 'msg': _(
                "This database cannot read pay data files.")}
        config = self.env['hr.formula.config'].sudo() \
            .browse(int(config_id or 0)).exists()
        if not config:
            return {'ok': False,
                    'msg': _("That payroll scheme no longer exists.")}
        components = next((e['components'] for e in self._spreadsheet_configs()
                           if e['config'].id == config.id), [])
        try:
            content = base64.b64decode(file_b64 or '')
        except Exception:       # noqa: BLE001
            content = b''
        if not content:
            return {'ok': False,
                    'msg': _("This file arrived empty — nothing was read.")}
        Batch = self.env['hr.payroll.import.batch'].sudo()
        try:
            cols = Batch.peek_source_columns(config, content, filename or '')
        except Exception as e:  # noqa: BLE001
            _logger.warning("Payrun wizard: could not read %s: %s", filename, e)
            return {'ok': False, 'msg': _(
                "This file could not be read as a spreadsheet: %s") % e}
        if not cols:
            return {'ok': False, 'msg': _(
                "No column headings were found in this file. Check that the "
                "headings are on the first row.")}

        samples = {c['key']: (c.get('sample') or '') for c in cols if c.get('key')}
        # The peek deliberately returns every SPELLING of a column (the heading,
        # its bare letter, the sheet-qualified twin). All of them stay in the
        # blob because the resolver really does see them, but "N columns read"
        # must count real columns or the number is three times the truth.
        real = len([c for c in cols if c.get('preferred')]) \
            or len([c for c in cols if c.get('header')])
        fed, fed_rows, missing = self._coverage(Batch, components, samples.keys())
        for row in fed_rows:
            row['sample'] = samples.get(row['column'], '')

        # Who each row is about, read the way the loader itself reads it —
        # a file whose people cannot be identified matches nobody, and saying
        # so now is cheaper than a run of unmatched rows.
        employees_col = False
        try:
            probe = Batch.new({'formula_config_id': config.id})
            code, name, email = probe._identity_from_file_row(dict(samples))
            employees_col = bool(code or name or email)
        except Exception:       # noqa: BLE001
            employees_col = False

        # WDGAP PR-E (E1) — an Extra run says, before anything is computed,
        # how many people the file has, how many of the picks it keeps, and
        # names anybody picked who is not in it. Additive and optional: every
        # other caller passes no people and gets exactly the old answer.
        extra = None
        picked_ids = [int(e) for e in (employee_ids or []) if e]
        if picked_ids:
            picked = self.env['hr.employee'].sudo().browse(picked_ids).exists()
            try:
                extra = self._extra_people_in_file(
                    config, content, filename, picked,
                    date_start=date_start, date_end=date_end) if picked else None
            except Exception:   # noqa: BLE001 — a hint never blocks the step
                _logger.info("Payrun wizard: could not tell who is in %s",
                             filename, exc_info=True)
                extra = None

        answer = {
            'ok': True,
            'config_id': config.id,
            'config_name': config.display_name or config.name or '',
            'filename': filename or '',
            'columns': real,
            'total': len(components),
            'fed': fed,
            'fed_rows': fed_rows,
            'missing': missing,
            'employees_col': employees_col,
        }
        if extra is not None:
            answer['extra'] = extra
        return answer

    @api.model
    @runner_only
    def attach_spreadsheet(self, run_id, config_id, file_b64, filename,
                           date_start, date_end, one_time=False):
        """Load this month's pay file INTO the run that already exists.

        `one_time` (RECORDS R1) is the "this run only" choice: the file feeds
        THIS run's payslips and nothing is written to any employee, contract or
        bank record — see `payroll_import_batch.action_process`. It is additive
        and defaults False, so every existing caller keeps today's behaviour.

        `payslip_run_id` is set on the batch BEFORE processing, which is what
        makes the created payslips land in this run instead of a second one
        being built beside it (`payroll_import_batch.py:1487-1498`).

        The whole load runs inside a savepoint. A file that fails halfway
        leaves nothing behind — no batch, no lines, no payslips — and the
        caller gets the server's own refusal rather than "Compute error"
        (the June lesson: a refusal that states its reason is the difference
        between a fixable run and a mystery).
        """
        if 'hr.payroll.import.batch' not in self.env:
            return {'ok': False, 'msg': _(
                "This database cannot read pay data files.")}
        run = self.env['hr.payslip.run'].sudo().browse(int(run_id or 0)).exists()
        if not run:
            return {'ok': False, 'msg': _("This pay run no longer exists.")}
        config = self.env['hr.formula.config'].sudo() \
            .browse(int(config_id or 0)).exists()
        if not config:
            return {'ok': False,
                    'msg': _("That payroll scheme no longer exists.")}
        # ONE RUN, ONE SCHEME. The file is read THROUGH a scheme — its headings
        # are matched to that scheme's components and to nothing else — so a
        # file read under scheme A cannot be loaded into a run built on scheme
        # B. The columns simply mean different things, and the failure is
        # silent and total: not one row matches, every employee is "missing a
        # name", and the run computes zero. Refused here rather than in the
        # client alone, because a stale tab is enough to do it again.
        run_config = getattr(run, 'pb_formula_config_id', False)
        if run_config and run_config.id != config.id:
            return {'ok': False, 'msg': _(
                "This pay run is on “%(run)s”, but the pay data file was read "
                "as “%(file)s”. The two schemes name their columns "
                "differently, so nothing in the file would be understood. "
                "Start the run again and choose the scheme you mean.",
                run=run_config.display_name or run_config.name or '',
                file=config.display_name or config.name or '')}
        # SC-4 — the excel lane's server-side refusal. The step is already
        # hidden; this stops a stale client, a script, or a bookmark.
        if not getattr(config, 'source_excel_enabled', True):
            return {'ok': False, 'msg': _(
                "This scheme does not take pay data files — its sources "
                "settings switched spreadsheets off.")}
        if not file_b64:
            return {'ok': False, 'msg': _("No file was received.")}

        # WDGAP PR-E (E1) — an Extra run keeps only the rows of the people
        # picked. Asked BEFORE the batch exists, so a run that names nobody
        # is refused with nothing created.
        extra = self._run_kind_of(run) == 'extra'
        picked = self._extra_picks_of(run) if extra else None
        if extra and not picked:
            return {'ok': False, 'msg': _(
                "This extra run does not say who it is for, so the pay data "
                "file cannot be loaded into it. Start the extra run again and "
                "pick the people.")}

        Batch = self.env['hr.payroll.import.batch'].sudo()
        once = bool(one_time)
        # Belt and braces: the one-time branch does not depend on these, but a
        # batch that says "save nothing" must not also be carrying a standing
        # instruction to create people.
        once_vals = {'one_time': True,
                     'auto_create_employees': False,
                     'auto_create_contracts': False} if once else {}
        if extra:
            # An Extra run never creates anybody from a file (rows that match
            # nobody are taken out below anyway).
            once_vals.update({'auto_create_employees': False,
                              'auto_create_contracts': False})
        extra_note = None
        try:
            with self.env.cr.savepoint():
                batch = Batch.create({
                    'name': _("%s — pay data") % (run.name or _('Payroll run')),
                    'source_type': 'excel',
                    'formula_config_id': config.id,
                    'payslip_run_id': run.id,
                    'payroll_period': 'custom',
                    'date_from': date_start or run.date_start,
                    'date_to': date_end or run.date_end,
                    'import_file': file_b64,
                    'import_filename': filename or 'pay-data.xlsx',
                    **once_vals,
                })
                batch.action_load_file()
                batch.action_match_employees()
                if extra:
                    # after matching, before anything is validated, written
                    # back or paid: the other rows are no business of this run
                    extra_note = self._extra_keep_picked(batch, picked)
                batch.action_validate()
                batch.action_process()
        except (AccessError, UserError) as e:
            # A refusal states its own reason; passing it on unchanged is the
            # whole point. invalidate: the rollback undid writes the ORM cache
            # may still be holding.
            self.env.invalidate_all()
            return {'ok': False, 'msg': str(e)}
        except Exception:       # noqa: BLE001
            _logger.exception(
                "Payrun wizard: pay data file failed on run %s", run.id)
            self.env.invalidate_all()
            # arbitrary exception internals never reach the client (L-5)
            return {'ok': False, 'msg': _(
                "The pay data file could not be loaded — the run was left "
                "unchanged. Ask an administrator to check the log.")}

        lines = batch.import_line_ids
        # RECORDS R1 — the rows a one-time file refused to pay because the
        # person is not in Payobook yet. They ride in `errors` too, so the
        # wizard's existing "Review exceptions" list shows them without a
        # second code path, and separately so the summary can COUNT them.
        # The test is STRUCTURAL (an error line that matched nobody), not a
        # string compare: `pb_hr_payroll_formula` is not a dependency of this
        # module — the whole method is guarded on the model merely existing —
        # so its sentence constant cannot be imported here.
        unmatched_lines = lines.filtered(
            lambda l: l.state == 'error' and not l.employee_id) if once else lines.browse()
        unmatched = [{
            'emp': (line.employee_name or line.employee_code
                    or _("Row %s") % (line.sequence or '?')),
            'why': line.error_message or '',
        } for line in unmatched_lines][:100]
        errors = [{
            'emp': (line.employee_name or line.employee_code
                    or _("Row %s") % (line.sequence or '?')),
            'why': line.error_message or _("This row could not be processed."),
        } for line in lines.filtered(lambda l: l.state == 'error')][:100]

        fed = []
        first = lines[:1]
        if first:
            try:
                raw = first.get_raw_data() or {}
                components = next(
                    (e['components'] for e in self._spreadsheet_configs()
                     if e['config'].id == config.id), [])
                fed = self._coverage(Batch, components, raw.keys())[0]
            except Exception:   # noqa: BLE001
                fed = []

        answer_extra = {}
        if extra_note is not None:
            # the mid-month advance: which of the extra payslips the file
            # also took it off (see extra_run_file.py)
            made = batch.created_payslip_ids
            took = made.filtered(
                lambda s: run._pb_took_advance(s)) \
                if hasattr(run, '_pb_took_advance') else self.env['hr.payslip']
            extra_note['advance'] = len(took)
            extra_note['advance_sentence'] = \
                self._extra_advance_taken_words(run, took) if took else ''
            # WDGAP W2-F (F-1): the people the advance was kept out for
            kept = made.filtered(lambda s: s.pb_advance_taken_in_id) \
                if 'pb_advance_taken_in_id' in made._fields else made.browse()
            extra_note['advance_kept'] = len(kept)
            extra_note['advance_kept_sentence'] = self._extra_advance_kept_words(
                [run._pb_advance_where(s.pb_advance_taken_in_id) for s in kept],
                len(picked)) if kept else ''
            answer_extra = {'extra': extra_note}

        # WDGAP S6-A BK2: bank details a file brings wait for a second person
        # (pb_bank_ocr holds them during the load). Say so on the result
        # screen, as the load's own log does. Soft: without pb_bank_ocr (or
        # with nothing waiting) the key is absent and the line is not drawn.
        bank_waiting = ''
        Req = self.env.get('pb.bank.change.request')
        if Req is not None and hasattr(Req, '_pb_import_sentence'):
            try:
                bank_waiting = Req._pb_import_sentence(
                    'hr.payroll.import.batch,%s' % batch.id) or ''
            except Exception:   # noqa: BLE001 — a note is never fatal
                _logger.warning("Payrun wizard: bank-waiting note failed "
                                "for batch %s", batch.id, exc_info=True)

        return {
            'ok': True,
            'batch_id': batch.id,
            # only when something waits: an answer with no bank change is
            # exactly what it was (the E1 golden pins the keys)
            **({'bank_waiting': bank_waiting} if bank_waiting else {}),
            'run_id': run.id,
            **answer_extra,
            'rows': len(lines),
            'created': len(batch.created_payslip_ids),
            'matched': len(lines.filtered(lambda l: l.employee_id)),
            'created_employees': len(batch.created_employee_ids),
            'filename': batch.import_filename or '',
            'errors': errors,
            'fed_components': fed,
            'one_time': once,
            'unmatched': unmatched,
            'unmatched_count': len(unmatched),
            # APPROVAL MATRIX P5. `action_process` now ASKS. Where the business
            # published a real route for pay data the file is loaded, checked
            # and waiting — and no payslips exist yet. Saying "0 created"
            # without saying why is the worst answer available, so the wizard
            # is told which of the two happened.
            **self._batch_route(batch),
        }

    def _batch_route(self, batch):
        """Whether this file is waiting, and with whom.

        Soft in both directions: a build whose pay-data files are not wired to
        approvals at all has no `approval_request_id`, and the answer is simply
        "not waiting".
        """
        request = getattr(batch, 'approval_request_id', False)
        if not request or request.state in ('applied', 'cancelled'):
            return {'pending': False, 'with_whom': '', 'request_id': 0}
        return {
            'pending': request.state in ('pending', 'blocked'),
            'with_whom': batch._waiting_for()
            if hasattr(batch, '_waiting_for') else '',
            'request_id': request.id,
            'block_reason': request.block_reason or '',
        }

    @api.model
    @runner_only
    def discard_empty_run(self, run_id):
        """Drop a draft run that was created for a file that never loaded.

        Deliberately narrow: draft, and not one payslip in it. A run that
        adopted this period's existing payslips has work in it and is never
        touched here — the failed upload can be retried against it.
        """
        run = self.env['hr.payslip.run'].sudo().browse(int(run_id or 0)).exists()
        if not run or run.state != 'draft' or run.slip_ids:
            return {'ok': False}
        try:
            run.unlink()
        except Exception:       # noqa: BLE001
            _logger.info("Payrun wizard: empty run %s could not be discarded.",
                         run_id)
            return {'ok': False}
        return {'ok': True}

    # ---------------- Step 3/4: summary + approve ----------------
    @api.model
    def _slip_net(self, slip):
        """What this employee is actually paid.

        The component's code is whatever the person who built the scheme
        called it. ABM's net component is `NETPAY`, so matching on the code
        `NET` found nothing, every payslip read as zero, and the review step
        flagged all 152 as needing attention while the run itself totalled
        ₫727,655,630. The CATEGORY was the answer until a scheme turned up with
        two components in it. The scheme's own answer, through the shared
        helper, is what every screen now reads.
        """
        try:
            line = slip.line_ids.pb_net_line()
            if line:
                return line.total
            # fallback: last line total
            return slip.line_ids and slip.line_ids[-1].total or 0.0
        except Exception:
            return 0.0

    @api.model
    @runner_only
    def get_summary(self, run_id):
        # sudo: the run/slips may have been created as sudo (see compute_batch).
        run = self.env['hr.payslip.run'].sudo().browse(run_id)
        slips = run.slip_ids
        # GROUP P5 — who in this run is paid in two places, worked out once
        # and attached to the rows so the review step can chip them without a
        # second round trip.
        split = {}
        try:
            split = self.split_chips({
                'formula_config_id': (run.pb_formula_config_id.id
                                      if 'pb_formula_config_id' in run._fields
                                      and run.pb_formula_config_id else 0),
                'date_start': run.date_start, 'date_end': run.date_end,
            })
        except Exception:       # noqa: BLE001 — a chip may not break a summary
            _logger.exception('Split chips could not be read for run %s',
                              run.id)
            split = {'rows': [], 'count': 0, 'sentence': ''}
        chips = {row['employee_id']: row for row in (split.get('rows') or [])}

        # LEARN REFRESH step 6 — what is flagged is the run's one shared answer
        # (pb_payslip_review review_flags.py): take-home at zero or below, or a
        # big change on the same person's previous payslip in this scheme. Pay
        # Run › Payslips counts the very same list.
        flags = run.pb_review_flags() if run else {}
        rows, total_net = [], 0.0
        for s in slips:
            net = self._slip_net(s)
            total_net += net
            chip = chips.get(s.employee_id.id)
            fl = flags.get(s.id) or {}
            rows.append({
                'id': s.id, 'emp': s.employee_id.name, 'state': s.state,
                'employee_id': s.employee_id.id,
                'net': net, 'flag': bool(fl.get('flag')),
                'why': fl.get('reason') or '',
                # WDGAP W2-F: a line worth knowing that is not a flag
                'note': fl.get('note') or '',
                'flag_kind': fl.get('kind') or '',
                'split': bool(chip),
                'split_why': (chip or {}).get('why', ''),
                'split_other': (chip or {}).get('other', ''),
            })
        in_run = len([r for r in rows if r['split']])
        return {
            'run_id': run.id, 'name': run.name, 'state': run.state,
            'count': len(slips), 'total_net': total_net,
            'flagged': len([r for r in rows if r['flag']]),
            'rows': rows,
            'split_count': in_run,
            'split_sentence': self._split_sentence(in_run),
        }

    @api.model
    @runner_only
    def submit_for_approval(self, run_id):
        """Send the run in for approval, and say what happened.

        WHO SIGNS IT OFF IS NOT THIS WIZARD'S BUSINESS. It used to be — the
        wizard called the ladder's first tier by name. There is no ladder now:
        the run goes to whatever route the business published for its pay
        scheme, its part of the business and its kind of run, and a route with
        no step at all applies it at once and records that choice. All this
        does is press Send, and report the server's own refusal when there is
        one (no route set up, a seat with nobody in it, a run whose people are
        paid by two different schemes).
        """
        run = self.env['hr.payslip.run'].browse(int(run_id))
        if not run.exists():
            return {'ok': False, 'run_id': run_id, 'state': False,
                    'msg': _('This pay run no longer exists.')}
        if run.state != 'draft':
            return {'ok': False, 'run_id': run.id, 'state': run.state,
                    'msg': _('This pay run has already been sent in for '
                             'approval.')}
        try:
            with self.env.cr.savepoint():
                run.action_approval_submit()
        except (AccessError, UserError) as e:
            # a real, actionable refusal (no route, an empty seat, a run
            # spanning two schemes) — surface the server's own words.
            # invalidate: the savepoint rollback undid writes the ORM cache may
            # still hold, so `state` below must be re-read from the DB.
            self.env.invalidate_all()
            return {'ok': False, 'run_id': run.id, 'state': run.state, 'msg': str(e)}
        except Exception:
            _logger.exception("Payrun wizard: submit failed on run %s", run.id)
            self.env.invalidate_all()
            # arbitrary exception internals never reach the client (L-5)
            return {'ok': False, 'run_id': run.id, 'state': run.state,
                    'msg': _('The submit failed on the server — the run was left '
                             'unchanged. Ask an administrator to check the log.')}
        return {'ok': True, 'run_id': run.id, 'state': run.state}
