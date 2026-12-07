# -*- coding: utf-8 -*-
"""SETTINGSFLOW P4 — "First time": which steps are needed first, which of them
are done, and whether a Settings page has gone live.

  * `pb.settings.setup_progress(visible=None, menus=None)` — one call:
    `{"pages": {page: {"needed": [refs], "done": [refs], "live": bool,
    "confirmable": [refs], "skipped": [refs]}}, "can_confirm": bool}` —
    `skipped` = needed steps the reader's page shows but whose rule they may
    not read (First time leaves them out rather than call them "ready").
  * `pb.settings.confirm_step(ref, on=True)` — "This is right" (and its Undo)
    for a needed-first step that has no data rule, or whose rule answers
    'confirm' right now (SF-R17: Insurance & Tax where the company's country
    has no published tax tables on this database).
  * `pb.settings.go_live(page, visible=None)` — "Go live" (main) / "Finish"
    (a menu). Refuses while a needed step is not done; for the main page moves
    every administrator whose first screen is Settings to Home.
  * Both are for administrators only: a platform administrator, or the
    customer's own Tenant administrator (`_is_workspace_admin`).
  * `pb.settings._mark_existing_live()` — the post-migrate of this version: an
    existing database is marked live (main and every installed menu) so it does
    NOT suddenly open in First time; the tenant template is never marked, so
    every new tenant starts in First time (ledger SF-R14).

Pages are `main` and the menus' own keys (the hubs' `config.key`: home,
calendar, pay, people, hiring, workforce, expenses, insights, compliance,
talent, learning). Refs are the guided Settings pages' step refs.

THE DATA RULES run under the reader's OWN rights (ledger SF-R8): `search_count`
or one field of the reader's company, never `sudo()`. A rule the reader may not
read (AccessError) or whose model is not on this database (KeyError) makes the
step NOT COUNTED for that reader — the page cannot show it with any truth.

THE PAGE'S OWN FLAGS (`pb_settings.live*`, `pb_settings.confirmed.*`) are read
with `sudo()` — and only those keys, as booleans. They are the Settings page's
own state ("has this workspace gone live", "did an administrator mark this step
right"), not facts about anybody's data, and a payroll manager who may not read
system parameters must still see the page in the right mode. Writing them stays
an administrator's act (`confirm_step`, `go_live`).
"""
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, MissingError, UserError

_logger = logging.getLogger(__name__)

#: The tenant template's name when `pb_tenants.template_db` is not set.
TEMPLATE_DB_DEFAULT = 'payobook_template'

LIVE_KEY = 'pb_settings.live'
#: A new tenant's own administrator holds this role, not the platform permission.
TENANT_ADMIN_ROLE = 'pb_vendor_access.role_tenant_administrator'
CONFIRMED_PREFIX = 'pb_settings.confirmed.'

#: Needed-first steps per page, IN THIS ORDER (P4 handover §2). Every other
#: step of a page is "ready with defaults"; a page with none counts as set up.
NEEDED = {
    'main': ['company', 'access', 'formula', 'approvals'],
    'people': ['pb_org_structure.action_pb_org_jobs', 'documents/doc_studio'],
    'hiring': ['hiring/hiring_setup', 'hiring/hiring_rules'],
    'pay': ['bank_layouts/bank_layouts', 'statutory/statutory'],
    'workforce': ['workforce_workspace/setup', 'leave_kinds/leave_kinds'],
    'talent': ['pb_goals.action_pb_goal_cycle'],
    'learning': ['learning/country_packs'],
}

#: Every menu that has its own Settings page, and what says it is installed here
#: (the same doors as `settings_homes.js` MENU_DOORS). Workforce's Settings is
#: a lens of the Workforce mission that `pb_workforce_workspace` adds.
MENU_DOORS = {
    'home': 'pb_home_hub.action_pb_home_hub',
    'calendar': 'pb_hiring.action_shared_calendar',
    'pay': 'pb_payhub.action_pb_pay_hub',
    'people': 'pb_people_hub.action_pb_people_hub',
    'hiring': 'pb_hiring.action_pb_hiring_hub',
    'workforce': 'pb_mission.action_pb_workforce',
    'expenses': 'pb_expenses_hub.action_pb_expenses_hub',
    'insights': 'pb_insights_hub.action_pb_insights_hub',
    'compliance': 'pb_compliance_hub.action_pb_compliance_hub',
    'talent': 'pb_talent_hub.action_pb_talent_hub',
    'learning': 'pb_learning_hub.action_pb_learning_hub',
}
MENU_MODULES = {'workforce': 'pb_workforce_workspace'}
PAGES = ('main',) + tuple(MENU_DOORS)

#: ref -> the method that says "done". A needed ref NOT listed here has no
#: cheap true source and relies on "This is right" (`confirm_step`).
_RULES = {
    'company': '_done_company',
    'formula': '_done_formula',
    'approvals': '_done_approvals',
    'pb_org_structure.action_pb_org_jobs': '_done_jobs',
    'documents/doc_studio': '_done_documents',
    'hiring/hiring_setup': '_done_hiring_setup',
    'hiring/hiring_rules': '_done_hiring_countries',
    'bank_layouts/bank_layouts': '_done_bank_layouts',
    'statutory/statutory': '_done_statutory',
    'workforce_workspace/setup': '_done_workforce_setup',
    'leave_kinds/leave_kinds': '_done_leave_kinds',
    'pb_goals.action_pb_goal_cycle': '_done_goal_years',
    'learning/country_packs': '_done_country_packs',
}

#: Odoo's own name for a company nobody has named yet.
STOCK_COMPANY_NAMES = ('My Company', 'YourCompany')

#: A rule the reader cannot evaluate: not allowed to read it, a record went, or
#: the model is not on this database.
_SKIP = (AccessError, MissingError, KeyError, ValueError)

_MAX_REFS = 80


def needed_refs():
    """Every needed-first ref, whatever its page."""
    return {ref for refs in NEEDED.values() for ref in refs}


class PbSettingsSetupProgress(models.AbstractModel):
    _inherit = 'pb.settings'

    # ================================================================ reading
    @api.model
    def setup_progress(self, visible=None, menus=None):
        """See the module docstring. `visible` = `{page: [refs]}`: the refs the
        reader's page actually draws (the browser knows its gates and doors);
        `menus` = the SF21 probe of each menu (`menuProbe` in
        workspace_settings.js, with its `key`), answered for the main page's
        At a glance tiles. A page named in neither is answered on the server's
        own reading (the rule must be readable by the reader)."""
        shown = {}
        if isinstance(visible, dict):
            for page, refs in visible.items():
                if page in PAGES and isinstance(refs, (list, tuple)):
                    shown[page] = {r for r in refs[:_MAX_REFS] if isinstance(r, str)}
        if isinstance(menus, dict):
            for xmlid, refs in self._menu_refs(menus).items():
                key = (menus.get(xmlid) or {}).get('key')
                if key in MENU_DOORS and key not in shown:
                    shown[key] = refs
        pages = list(shown) if shown else list(PAGES)
        flags = self._flags()
        out = {page: self._page_progress(page, shown.get(page), flags) for page in pages}
        return {'pages': out, 'can_confirm': self._is_workspace_admin(self.env.user)}

    def _page_progress(self, page, shown, flags):
        needed, done, confirmable, skipped = [], [], [], []
        for ref in NEEDED.get(page, []):
            if shown is not None and ref not in shown:
                continue
            state = self._rule_state(ref)
            if state is None:                    # the reader cannot know: not counted
                if shown is not None:
                    skipped.append(ref)          # on their page, but not theirs to check
                continue
            needed.append(ref)
            if state == 'confirm':
                confirmable.append(ref)
            # A "This is right" mark counts only while the step is confirmable:
            # SF-R17 — once the country's tables exist, the data rule decides.
            if state is True or (state == 'confirm' and flags['confirmed'].get(ref)):
                done.append(ref)
        live_key = LIVE_KEY if page == 'main' else '%s.%s' % (LIVE_KEY, page)
        return {'needed': needed, 'done': done, 'confirmable': confirmable, 'skipped': skipped,
                'live': bool(flags['live'].get(live_key))}

    def _rule_state(self, ref):
        """True / False from the step's data rule; 'confirm' for a step with no
        rule, or whose rule says the system cannot check it here (SF-R17); None
        when this reader cannot evaluate it (left out)."""
        if not self._step_here(ref):
            return None
        method = _RULES.get(ref)
        if not method:
            return 'confirm'
        try:
            with self.env.cr.savepoint():
                result = getattr(self, method)()
            return 'confirm' if result == 'confirm' else bool(result)
        except _SKIP:
            return None
        except Exception:                                   # noqa: BLE001
            _logger.info('pb_settings: no done rule for %s', ref, exc_info=True)
            return None

    def _step_here(self, ref):
        """A shortcut step (an action xmlid) is on a page only where its action
        exists; a category step goes by its rule's model (KeyError above)."""
        if '/' not in ref and '.' in ref:
            return bool(self.env.ref(ref, raise_if_not_found=False))
        return True

    def _flags(self):
        """The page's own flags as booleans (see the module docstring)."""
        Param = self.env['ir.config_parameter'].sudo()
        rows = Param.search_read(['|', ('key', '=like', LIVE_KEY + '%'),
                                  ('key', '=like', CONFIRMED_PREFIX + '%')], ['key', 'value'])
        live, confirmed = {}, {}
        for row in rows:
            if not row['value']:
                continue
            if row['key'].startswith(CONFIRMED_PREFIX):
                confirmed[row['key'][len(CONFIRMED_PREFIX):]] = True
            elif row['key'] == LIVE_KEY or row['key'].startswith(LIVE_KEY + '.'):
                live[row['key']] = True
        return {'live': live, 'confirmed': confirmed}

    # ============================================================ the rules
    def _done_company(self):
        company = self.env.company
        name = (company.name or '').strip()
        return bool(name) and name not in STOCK_COMPANY_NAMES and bool(company.country_id)

    def _done_formula(self):
        return bool(self.env['hr.formula.config'].search_count([('state', '=', 'active')], limit=1))

    def _done_approvals(self):
        return bool(self.env['biz.approval.binding'].search_count(
            [('company_id', '=', self.env.company.id), ('active', '=', True)], limit=1))

    def _done_jobs(self):
        return bool(self.env['hr.job'].search_count([], limit=1))

    def _done_documents(self):
        return bool(self.env['pb.letter.template'].search_count([], limit=1))

    def _done_hiring_setup(self):
        Stage = self.env['hr.recruitment.stage']
        domain = [('pb_key', '!=', False)] if 'pb_key' in Stage._fields else []
        return bool(Stage.search_count(domain, limit=1))

    def _done_hiring_countries(self):
        return bool(self.env['pb.hiring.country.rule'].search_count([('recruiter_id', '!=', False)], limit=1))

    def _done_bank_layouts(self):
        """A layout of this company's own, or a bank file this company made
        with a layout. The shipped layouts alone are not "in use"."""
        company = self.env.company.id
        if self.env['pb.bank.file.layout'].search_count([('company_id', '=', company)], limit=1):
            return True
        return bool(self.env['pb.bank.file'].search_count(
            [('company_id', '=', company), ('layout_id', '!=', False)], limit=1))

    def _done_statutory(self):
        """Published tax tables for the company's own country.

        SF-R17 (owner 2026-12-07): when that country has NO published tax
        table on this database at all — for any company, or the country is not
        one the tables can name — the system has nothing to check, and the step
        answers 'confirm': "This is right" says the company handles tax itself.
        The company's own table is read under the reader's rights (SF-R8: a
        reader who may not read tax tables is left out, as before); only then
        is the "any company at all" question asked (`_country_has_tables`)."""
        code = (self.env.company.country_id.code or '').upper()
        if not code:
            return False
        Table = self.env['hr.payroll.tax.table']
        if code in Table._fields['country_code'].get_values(self.env) and Table.search_count(
                [('company_id', '=', self.env.company.id), ('country_code', '=', code),
                 ('state', '=', 'published')], limit=1):
            return True
        if self._legacy_vn_tables(code, own=True):
            return True
        return False if self._country_has_tables(Table, code) else 'confirm'

    def _legacy_vn_tables(self, code, own):
        """Vietnam's tax rates may live in the older `vietnam.tax.table` (the
        Statutory screen lists both). `own=True`: an active one of THIS company,
        under the reader's rights; `own=False`: any company, a yes/no only
        (as `_country_has_tables`). Missed by P5 — payobook has three."""
        if code != 'VN' or 'vietnam.tax.table' not in self.env:
            return False
        Legacy = self.env['vietnam.tax.table']
        domain = [('active', '=', True)]
        if own:
            return bool(Legacy.search_count(domain + [('company_id', '=', self.env.company.id)], limit=1))
        Legacy.check_access('read')
        return bool(Legacy.sudo().search_count(domain, limit=1))

    def _country_has_tables(self, Table, code):
        """Any published tax table for `code` on this database, for ANY company
        (SF-R17). Tax tables carry a company record rule, so a reader would only
        see their own companies' tables: the question is asked with `sudo()` and
        answered as a yes/no only — no record or company leaves this method. The
        reader's own right to read tax tables is checked first (no right, no
        answer: the step is left out, as SF-R8 has it)."""
        Table.check_access('read')
        if self._legacy_vn_tables(code, own=False):
            return True
        if code not in Table._fields['country_code'].get_values(self.env):
            return False
        return bool(Table.sudo().search_count([('country_code', '=', code), ('state', '=', 'published')], limit=1))

    def _done_workforce_setup(self):
        """SF-R17 (owner 2026-12-07): done when the Workforce set-up studio
        recorded its own finish (the roster first published from it,
        `pb_wfs_live_on`) OR at least one shift exists — a company that built
        its shifts by hand has set Workforce up too."""
        company = self.env.company
        if 'pb_wfs_live_on' in company._fields and company.pb_wfs_live_on:
            return True
        return bool(self.env['hr.shift.template'].search_count([], limit=1))

    def _done_leave_kinds(self):
        return bool(self.env['hr.leave.type'].search_count([], limit=1))

    def _done_goal_years(self):
        return bool(self.env['pb.goal.cycle'].search_count([('state', '=', 'open')], limit=1))

    def _done_country_packs(self):
        """A country pack switched on for this company: Learning's own switch,
        `pb_training.pack.<cc>.<company>` = '1' (a system parameter, so only an
        administrator can read it; anybody else does not get the step)."""
        self.env['pb.training.requirement']                     # KeyError: Learning not here
        Param = self.env['ir.config_parameter']
        return bool(Param.search_count([('key', '=like', 'pb_training.pack.%%.%d' % self.env.company.id),
                                        ('value', '=', '1')], limit=1))

    # ================================================================ writing
    def _is_workspace_admin(self, user):
        """Who may press "This is right" and "Go live": a platform
        administrator, or this customer's own Tenant administrator (the role
        a new tenant's administrator holds once the provisioning rails have
        taken the platform permission away — the very person First time is
        for). The same two the Outgoing email pop-up allows (`may_manage_email`)."""
        if user.has_group('base.group_system'):
            return True
        role = self.env.ref(TENANT_ADMIN_ROLE, raise_if_not_found=False)
        group = role and role.sudo().active and role.sudo().membership_group_id
        return bool(group and group in user.sudo().all_group_ids)

    def _require_system(self):
        if not self._is_workspace_admin(self.env.user):
            raise AccessError(self.env._("Only an administrator can change this."))

    def _stamp(self):
        return '%s|%s' % (self.env.uid, fields.Date.to_string(fields.Date.today()))

    @api.model
    def confirm_step(self, ref, on=True):
        """"This is right" for one needed-first step (`on=False` is its Undo).
        Only a needed step the system cannot check may be confirmed: one with
        no data rule, or whose rule answers 'confirm' right now (SF-R17)."""
        self._require_system()
        if not isinstance(ref, str) or ref not in needed_refs():
            raise UserError(self.env._("This step cannot be marked here."))
        # Undo only takes a mark away, so it is allowed whatever the rule says now.
        if on and self._rule_state(ref) != 'confirm':
            raise UserError(self.env._("This step cannot be marked here."))
        # The permission is checked above; the flag itself is a system parameter.
        self.env['ir.config_parameter'].sudo().set_param(CONFIRMED_PREFIX + ref, self._stamp() if on else False)
        return {'ref': ref, 'on': bool(on)}

    @api.model
    def go_live(self, page='main', visible=None):
        """Mark a page live. Refused while a needed step is not done."""
        self._require_system()
        if page not in PAGES:
            raise UserError(self.env._("There is no such Settings page."))
        shown = None
        if isinstance(visible, (list, tuple)):
            shown = {r for r in visible[:_MAX_REFS] if isinstance(r, str)}
        state = self._page_progress(page, shown, self._flags())
        missing = [ref for ref in state['needed'] if ref not in state['done']]
        if missing:
            raise UserError(self.env._("Some steps needed first are not done yet."))
        key = LIVE_KEY if page == 'main' else '%s.%s' % (LIVE_KEY, page)
        self.env['ir.config_parameter'].sudo().set_param(key, self._stamp())
        moved = self._move_admins_home() if page == 'main' else 0
        return {'page': page, 'live': True, 'moved': moved}

    def _move_admins_home(self):
        """Every administrator (platform or Tenant administrator) whose first
        screen is Settings now starts on Home (the dashboard where Home is not
        installed). Nobody else is touched. Done after `_require_system`."""
        settings = self.env.ref('pb_settings.action_pb_settings_hub', raise_if_not_found=False)
        home = (self.env.ref('pb_home_hub.action_pb_home_hub', raise_if_not_found=False)
                or self.env.ref('pb_dashboard.action_pb_dashboard', raise_if_not_found=False))
        if not settings or not home:
            return 0
        users = self.env['res.users'].sudo().search([('action_id', '=', settings.id)]).filtered(
            self._is_workspace_admin)
        if users:
            users.write({'action_id': home.id})
        return len(users)

    # ============================================================ post-migrate
    @api.model
    def _is_tenant_template(self):
        """(is it, which rule decided) — `pb_tenants.template_db` when set, else
        the template's usual name."""
        named = self.env['ir.config_parameter'].sudo().get_param('pb_tenants.template_db')
        dbname = self.env.cr.dbname
        if named:
            return dbname == named, 'pb_tenants.template_db parameter (%s)' % named
        return dbname == TEMPLATE_DB_DEFAULT, 'default template name (%s)' % TEMPLATE_DB_DEFAULT

    @api.model
    def _menus_installed(self):
        Module = self.env['ir.module.module'].sudo()
        out = []
        for key, xmlid in MENU_DOORS.items():
            if not self.env.ref(xmlid, raise_if_not_found=False):
                continue
            module = MENU_MODULES.get(key)
            # 'to upgrade': the post-migrate runs while the menu's module is being updated with this one
            if module and not Module.search_count([('name', '=', module),
                                                   ('state', 'in', ('installed', 'to upgrade'))]):
                continue
            out.append(key)
        return out

    @api.model
    def _mark_existing_live(self):
        """Run by this version's post-migrate (never on a fresh install): mark
        an existing database live — main and every installed menu — unless it
        is the tenant template. Returns the keys it set."""
        is_template, rule = self._is_tenant_template()
        if is_template:
            _logger.info('pb_settings P4: %s is the tenant template (%s): nothing marked live',
                         self.env.cr.dbname, rule)
            return []
        _logger.info('pb_settings P4: %s is not the tenant template (%s): marking it live',
                     self.env.cr.dbname, rule)
        Param = self.env['ir.config_parameter'].sudo()
        stamp = '%s|%s' % (self.env.uid, fields.Date.to_string(fields.Date.today()))
        keys = [LIVE_KEY] + ['%s.%s' % (LIVE_KEY, key) for key in self._menus_installed()]
        made = []
        for key in keys:
            if not Param.get_param(key):
                Param.set_param(key, stamp)
                made.append(key)
        return made
