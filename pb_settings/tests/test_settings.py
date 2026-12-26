# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""IA redesign Cycle 3 — the Settings hub's gates.

The hub is a DESCRIPTOR: eight categories, their gates and their cards live in
one JS array, and everything the surface does follows from it. Two whole classes
of defect are therefore invisible at runtime.

  * a card naming an action xmlid that does not resolve renders normally and
    answers a click with silence — nothing errors, nothing logs, and the tile
    looks exactly like a working one (W79). The hub probes at open time, so the
    bad card would simply never appear, which means the BEHAVIOUR test can never
    catch it either: the way to tell "absent" from "wrong" is to read the source
    and check the name.
  * a gate naming a group xmlid that does not resolve FAILS OPEN, on purpose —
    an unresolvable group means the module is not installed, and treating that
    as "denied" would hide a category for the wrong reason. Which means a
    TYPO in a group name silently ungates its category, and the only place that
    is visible is here.

So these tests read the descriptor back out of the file and check every name in
it against the database. They are the floor, not the proof: the live Chrome run
is what shows the surface mounts (W10).
"""
import os
import re

from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged

_JS = None


def _js():
    """The descriptor file's source, read once."""
    global _JS
    if _JS is None:
        path = get_module_path('pb_settings')
        with open(path + '/static/src/js/settings_hub.js', encoding='utf-8') as fh:
            _JS = fh.read()
    return _JS


def _icons():
    """Every key in the shared Lucide registry."""
    path = get_module_path('pb_import_kit')
    with open(path + '/static/src/js/import_icons.js', encoding='utf-8') as fh:
        src = fh.read()
    return set(re.findall(r"^\s{4}([A-Za-z][A-Za-z0-9]*):\s*'", src, re.M))


_RE_XMLID = re.compile(r"""xmlid:\s*["']([\w.]+)["']""")
_RE_TAG = re.compile(r"""\btag:\s*["']([\w.]+)["']""")
_RE_ICON = re.compile(r"""\bicon:\s*["']([A-Za-z0-9_]+)["']""")
_RE_KEY = re.compile(r"""^\s{8}key:\s*["'](\w+)["']""", re.M)
_RE_CARD_ID = re.compile(r"""\{\s*id:\s*["'](\w+)["']""")
# Every gate group is bound to an UPPER_CASE module-level const whose value ends
# in `.group_…`. Matching the shape rather than a fixed list of names means a
# gate added in a later cycle is checked automatically instead of quietly
# skipped — and a gate that fails to resolve is invisible at runtime, because
# group resolution deliberately fails OPEN.
#
# ACCESS P9 amendment: `export const` counts too. The company-details
# permission is exported so the ⌘K row for the same surface can import it
# instead of restating it, and a gate that stops being checked the moment it
# gains the word `export` is a gate that fails in exactly the direction this
# one guards (group resolution FAILS OPEN).
_RE_GROUP_CONST = re.compile(
    r"""^(?:export\s+)?const\s+[A-Z][A-Z0-9_]*\s*=\s*["']([\w.]+\.group_\w+)["']""",
    re.M)
# Python-style implicit string concatenation is a JS SyntaxError, and Odoo's
# asset pipeline concatenates without ever parsing — so one of these blanks the
# whole backend with a clean server log (W74).
_RE_ADJACENT_STRINGS = re.compile(r"""["']\s*\n\s*["']""")

# A source gate written the obvious way fails on the paragraph that explains it
# (W101, and W114's fifth and sixth bites) — the comment above `setCat` has to
# be able to name `soleCard`. Every gate below reads the CODE, not the file.
_RE_BLOCK_COMMENT = re.compile(r'/\*.*?\*/', re.S)
_RE_LINE_COMMENT = re.compile(r'(?<![:"\'])//[^\n]*')


def _code(src):
    """The file with its `/* … */` and `//` comments removed."""
    return _RE_LINE_COMMENT.sub('', _RE_BLOCK_COMMENT.sub('', src))


@tagged('post_install', '-at_install')
class TestSettingsDescriptor(TransactionCase):
    """Every name the descriptor uses must exist on this database."""

    def test_every_action_xmlid_in_the_descriptor_resolves(self):
        # Scoped to the CATEGORIES array. The file names one other xmlid — the
        # hub's own `ir.actions.client`, which the return chip navigates to —
        # and that one is checked by TestSettingsAction instead.
        body = _js().split('export const CATEGORIES = [', 1)[1].split('\n];', 1)[0]
        xmlids = _RE_XMLID.findall(body)
        self.assertTrue(xmlids, "the descriptor names no act_window at all")
        for xmlid in xmlids:
            rec = self.env.ref(xmlid, raise_if_not_found=False)
            self.assertTrue(
                rec, "Settings card points at %s, which does not resolve — the "
                     "card would render and open nothing (W79)" % xmlid)
            self.assertEqual(
                rec._name, 'ir.actions.act_window',
                "%s is a %s; the hub opens xmlid cards as native act_windows "
                "and would hand doAction something it cannot show"
                % (xmlid, rec._name))

    def test_every_gate_group_in_the_descriptor_resolves(self):
        groups = _RE_GROUP_CONST.findall(_js())
        self.assertGreaterEqual(
            len(groups), 8,
            "expected the gate constants to be found; got %s" % groups)
        for xmlid in groups:
            rec = self.env.ref(xmlid, raise_if_not_found=False)
            self.assertTrue(
                rec, "gate %s does not resolve. Group resolution FAILS OPEN, so "
                     "a typo here ungates its whole category silently" % xmlid)
            self.assertEqual(rec._name, 'res.groups')

    def test_the_descriptor_is_eight_categories_with_unique_keys(self):
        """The obsolete raw Roles & Access category stays retired.

        Cycle 3 fixed this order to the mockup's and said so here. P9 adds
        "Your company" — the first category that is the CUSTOMER's rather than
        the platform's or the payroll team's — and puts it at the END rather
        than anywhere in the middle, so every position a reader has already
        learnt is unmoved and the remembered key in `pbst.cat.v1` still names
        the category it always did. The assertion is amended at the site rather
        than loosened into "contains", because the order is still the rule
        (W76.3).
        """
        keys = _RE_KEY.findall(_js())
        self.assertEqual(
            keys,
            ['formula', 'structures', 'statutory', 'integrations',
             'payroll', 'org', 'nav', 'company', 'email'],
            "the category order is the mockup's plus P9's appended one; the "
            "localStorage key pbst.cat.v1 also remembers one of these by name")
        self.assertEqual(len(set(keys)), len(keys))

    def test_the_cockpit_tags_are_exactly_the_agreed_list(self):
        # Client-action cards are probed against the JS registry at open time, so
        # a renamed or mistyped tag makes its card vanish rather than break —
        # which is the right runtime behaviour and a terrible way to find out.
        # Pinning the set here is the only place a rename becomes loud.
        #
        # Integrations Cycle 2 adds `pb_mapping_studio` — a sixth door, and the
        # method lost the word "five" from its name rather than keeping a name
        # that lies about its own assertion (W76.3: amend at the site).
        #
        # RIZE P11 amendment: the source is read with its comments STRIPPED.
        # The soft-registry paragraph has to be able to SHOW a worked example
        # (`tag: "pb_vendors_board"`), and a gate that reads the file rather
        # than the code counted that as a seventh shipped door — W101/W114's
        # fifth bite, which every other gate in this file already guards
        # against. The assertion itself is unchanged: these six are what the
        # DESCRIPTOR ships, and a category registered by a later module is not
        # in this file at all.
        #
        # ACCESS P9 amendment: a SEVENTH door, `pb_company_profile`. It is the
        # first tag in this list that is not a payroll cockpit or the
        # platform's — it is the customer's own letterhead — and it is the one
        # card of the appended "company" category.
        self.assertEqual(
            sorted(set(_RE_TAG.findall(_code(_js())))),
            ['pb_company_profile', 'pb_formula_studio', 'pb_integrations',
             'pb_mapping_studio', 'pb_statutory', 'pb_structures',
             'pb_tenants'],
            "the tags are the payroll cockpits plus Tenants and Your company. "
            "The hub's own "
            "return door is an XMLID, not a tag — a bare tag reaches the action "
            "service with no NAME, and the breadcrumb reads 'Unnamed'")

    def test_no_two_cards_share_an_id(self):
        # The ids are the t-key of the card loop. Two identical keys make OWL
        # reuse one node for two cards, and the second one silently does not
        # render.
        ids = _RE_CARD_ID.findall(_js())
        self.assertTrue(ids)
        dupes = {i for i in ids if ids.count(i) > 1}
        self.assertFalse(dupes, "duplicate card ids: %s" % sorted(dupes))

    def test_every_icon_name_is_in_the_shared_registry(self):
        # `ic()` falls back to a checkmark for an unknown name, so a typo is a
        # wrong icon rather than an error (W2 — never a per-module icon file).
        known = _icons()
        self.assertIn('calculator', known, "the icon registry did not parse")
        for name in set(_RE_ICON.findall(_js())):
            self.assertIn(
                name, known,
                "icon '%s' is not in pb_import_kit's IC registry — ic() would "
                "silently render its fallback" % name)

    def test_a_single_card_category_opens_its_one_door_directly(self):
        """Integrations Cycle 1's rule — and Cycle 2 proving it self-retires.

        Two halves, because each fails in the opposite direction and both are
        invisible at runtime. The RULE lives in `setCat`, which is a click
        handler — reading it out of the source is the only way to tell "the
        category has one card and the hub still renders a page for it" from
        "the category has two cards".

        The second half used to assert that Integrations had exactly ONE card,
        with a note saying the moment Cycle 2 added a Mapping Studio card the
        section page would return on its own and the assertion would say so.
        It has, and it did. The assertion is REVERSED at the site rather than
        deleted (W76.3), because the property that matters is unchanged and is
        now the more interesting one: the generic rule was not edited, and the
        category it was written for no longer triggers it.

        The source is read with its comments stripped (W101/W114): the
        paragraph above `setCat` has to be able to say `soleCard` out loud.
        """
        src = _code(_js())
        self.assertIn(
            'soleCard(', src,
            "the single-card rule is gone from settings_hub.js — a category "
            "with one door would render a page whose only content is that door")
        setcat = src.split('setCat(key)', 1)[1].split('\n    }', 1)[0]
        self.assertIn('this.openCard(sole)', setcat,
                      "setCat must navigate for a single-card category")
        self.assertNotIn(
            'localStorage.setItem', setcat.split('this.openCard(sole)', 1)[0],
            "a category that is skipped must not become the remembered one")

        body = _js().split('export const CATEGORIES = [', 1)[1].split('\n];', 1)[0]
        block = body.split('key: "integrations"', 1)[1].split('cards: [', 1)[1]
        block = block.split('\n    },', 1)[0]
        self.assertEqual(
            _RE_CARD_ID.findall(block), ['integrations', 'mapping'],
            "Integrations grew its second door in Cycle 2, so the generic rule "
            "no longer fires for it and the section page is correct again")

        # …and the rule is still live for whichever category has one card. A
        # gate that only recorded the reversal would pass on a hub that had
        # dropped `soleCard` altogether.
        sole = _code(_js()).split('soleCard(cat) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('cards.length === 1', sole,
                      "the single-card rule must stay generic, not become a "
                      "special case for a key")

    def test_a_card_may_carry_its_own_arrival_context(self):
        # `openHub` merges an arbitrary context (hub_nav.js:63); forwarding it
        # is what lets a later card deep-link a cockpit onto a lens without
        # every such card editing openCard.
        opencard = _code(_js()).split('openCard(card) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('card.context', opencard)

    def test_no_python_style_implicit_string_concatenation(self):
        for fname in ('settings_hub.js', 'settings_palette.js',
                      'company_profile.js', 'settings_homes.js',
                      'workspace_settings.js'):
            path = get_module_path('pb_settings') + '/static/src/js/' + fname
            with open(path, encoding='utf-8') as fh:
                src = fh.read()
            self.assertFalse(
                _RE_ADJACENT_STRINGS.search(src),
                "%s has two adjacent string literals across a newline. That is "
                "Python; in JavaScript it is a SyntaxError, and one unparseable "
                "file blanks web.assets_backend for every user with a clean "
                "server log (W74)" % fname)


@tagged('post_install', '-at_install')
class TestSoftCategoryRegistry(TransactionCase):
    """The seam RIZE P11 added, and the four pieces that make it one.

    A module that mounts a category here DEPENDS on this hub, so this hub can
    never import it back — the registry is what lets the dependency run one way
    only. It is `pb_people_hub`'s shape, the one P7 gave `pb_payhub` (R73), P8
    `pb_home_hub` (R83) and P9 `pb_insights_hub` (R96), applied to CATEGORIES
    because that is the unit this hub is made of.

    Four things have to be true together and each fails silently on its own:
    the category name is EXPORTED so the other module can name it, the
    resolution happens once in a FUNCTION rather than in a getter (a fresh
    array per render recreates every card on every keystroke, W21), the
    component reads the COMBINED list rather than the literal one, and the
    action probe covers the bolted-on cards too — a registered `act_window`
    card whose xmlid was never probed renders and opens nothing (W79).
    """

    def test_a_later_module_can_bolt_a_category_on_without_editing_this_hub(self):
        src = _code(_js())
        self.assertIn('export const SETTINGS_CATEGORIES = "pb_settings_category"',
                      src, 'the category registry must be exported by name')
        self.assertIn('export function extraCategories()', src,
                      'categories are resolved ONCE in a function')
        self.assertNotIn('get extraCategories', src,
                         'a getter would rebuild the list on every render')
        self.assertIn('export function allCategories()', src,
                      'the shipped eight and the registered ones must be '
                      'combined in one place, so every rule below sees both')

    def test_the_component_reads_the_combined_list_everywhere(self):
        """A bolted-on category that is filtered by `this.all` but gated
        against `CATEGORIES` is a category that renders ungated — and group
        resolution FAILS OPEN, so nothing about that is visible at runtime."""
        src = _code(_js())
        setup = src.split('setup() {', 1)[1].split('onWillStart', 1)[0]
        self.assertIn('this.all = allCategories()', setup,
                      'the combined list is resolved once, in setup')
        gates = src.split('_resolveGroups() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('this.all.flatMap', gates)
        self.assertNotIn('CATEGORIES.flatMap', gates,
                         'gate resolution must cover the registered '
                         'categories too')
        cats = src.split('get categories() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('this.all.filter', cats)
        self.assertNotIn('CATEGORIES.filter', cats)

    def test_the_action_probe_covers_registered_cards(self):
        src = _code(_js())
        probe = src.split('export function settingsActionXmlids()', 1)[1]
        probe = probe.split('\n}', 1)[0]
        self.assertIn('allCategories()', probe,
                      'a registered act_window card whose xmlid is never '
                      'probed renders and answers a click with silence (W79)')

    def test_the_eight_shipped_categories_are_still_the_first_eight(self):
        """A bolted-on category lands AFTER what this hub ships, and a
        REPLACEMENT keeps the position the reader learnt.

        `allCategories` used to be a plain spread of the shipped array and the
        registry. It is now a spread of `shipped` — the shipped array with any
        registered category of the SAME KEY swapped in, in place — followed by
        the genuinely new ones. That seam is what lets the module owning the
        Access home replace "Navigation" with the lens that draws the rail,
        without editing this file and without the word appearing twice.

        What must stay true either way: the eight this hub ships come first, in
        their own order, and nothing a later module registers can push Formula
        Engine off the top of the list.
        """
        src = _code(_js())
        self.assertLess(
            src.index('export const CATEGORIES'), src.index('allCategories()'),
            'the shipped array must be declared before the combining helper')
        combined = src.split('export function allCategories()', 1)[1]
        combined = combined.split('\n}', 1)[0]
        self.assertIn('CATEGORIES.map(', combined,
                      'the shipped order is what the combined list is built on')
        self.assertIn('...shipped', combined)
        self.assertLess(combined.index('...shipped'),
                        combined.index('extra.filter('),
                        'the shipped categories come first')


@tagged('post_install', '-at_install')
class TestSettingsProbe(TransactionCase):
    """`pb.settings.resolve_actions` — the existence probe."""

    def test_it_answers_true_for_a_real_action_and_false_for_an_invented_one(self):
        res = self.env['pb.settings'].resolve_actions([
            'base.action_res_users', 'pb_settings.no_such_action_at_all',
        ])
        self.assertEqual(res, {
            'base.action_res_users': True,
            'pb_settings.no_such_action_at_all': False,
        })

    def test_it_ignores_junk_rather_than_raising(self):
        # The caller is a template descriptor; one malformed entry must not take
        # the whole Settings hub down with it.
        res = self.env['pb.settings'].resolve_actions(
            [None, 42, '', 'nodot', 'base.action_res_users'])
        self.assertEqual(res, {'base.action_res_users': True})

    def test_it_is_bounded(self):
        res = self.env['pb.settings'].resolve_actions(
            ['base.action_res_users'] * 10 + ['a.b%s' % i for i in range(200)])
        self.assertLessEqual(
            len(res), 50,
            "a forged call must not turn one RPC into an unbounded "
            "ir.model.data walk")

    def test_the_probe_writes_nothing(self):
        # A settings surface has every reason to be read-only and no reason not
        # to be, so say it out loud rather than relying on the next contributor
        # reading the method (W25's shape).
        path = get_module_path('pb_settings') + '/models/pb_settings.py'
        with open(path, encoding='utf-8') as fh:
            src = fh.read()
        for forbidden in ('.create(', '.write(', '.unlink(', 'sudo('):
            self.assertNotIn(
                forbidden, src,
                "pb.settings is a read-only probe; found %s" % forbidden)


@tagged('post_install', '-at_install')
class TestSettingsAction(TransactionCase):
    """The client action itself."""

    def test_it_exists_and_carries_a_name(self):
        act = self.env.ref('pb_settings.action_pb_settings_hub')
        self.assertEqual(act.tag, 'pb_settings_hub')
        # The chip and the cog navigate to this XMLID, not to the tag. Both
        # spellings reach the same component; only this one carries the name.
        self.assertIn('pb_settings.action_pb_settings_hub', _js())
        # The NAME is load-bearing, not decoration: it is what puts "Settings"
        # in the breadcrumb, and the breadcrumb is the return path from the four
        # native admin actions the hub opens (a back chip cannot be rendered
        # inside Odoo's own views).
        self.assertEqual(act.name, 'Settings')

    def test_it_has_no_menu_and_exactly_one_rail_item(self):
        """CYCLE 5 REVERSED THE RAIL HALF OF THIS TEST.

        Cycle 3 asserted there must be "no rail record for this hub at all
        yet" — the cog and the palette were the only doors, and a rail item
        would have BEEN the cutover two cycles early. The cutover has happened:
        Settings is the whole SYSTEM section, and the four SETUP items and six
        ADMIN items it replaced are retired. The reversal is written at the site
        rather than silently deleted, because a gate whose history is invisible
        is one the next reader will "fix" back (W76.3).

        The MENU half is unchanged and still matters: the rail, the cog and the
        palette are three doors to one place, and an `ir.ui.menu` would be a
        fourth that nothing else in the product uses.
        """
        act = self.env.ref('pb_settings.action_pb_settings_hub')
        menus = self.env['ir.ui.menu'].sudo().with_context(
            active_test=False).search([('action', '!=', False)])
        hits = [m.complete_name for m in menus
                if m.action._name == 'ir.actions.client' and m.action.id == act.id]
        self.assertFalse(hits, "the Settings hub must not be on a menu: %s" % hits)
        if 'pb.sidebar.item' in self.env:
            items = self.env['pb.sidebar.item'].sudo().with_context(
                active_test=False).search([('action_tag', '=', 'pb_settings_hub')])
            self.assertEqual(len(items), 1, "exactly one rail item opens Settings")
            self.assertTrue(items.active)
            self.assertEqual(items.section_id.technical_key, 'system')
            self.assertEqual(items.sequence, 10)
            self.assertFalse(items.groups_id,
                             "the Settings rail item is UNGATED on purpose — "
                             "the hub hides the categories a persona cannot "
                             "open, which is the narrower answer (W95)")

    def test_the_payroll_defaults_card_opens_the_unreachable_settings_form(self):
        # The whole point of that card: `res.config.settings` had no rail item
        # and its native menu is hidden behind base.group_system, so the payroll
        # defaults screen existed and could not be opened in-product.
        act = self.env.ref('om_hr_payroll.action_hr_payroll_configuration')
        self.assertEqual(act.res_model, 'res.config.settings')
        self.assertIn('om_hr_payroll', act.context or '')


@tagged('post_install', '-at_install')
class TestSettingsGatesMatchTheAcls(TransactionCase):
    """A gate must not offer a card the target's own ACL would refuse.

    This is the gate that would have caught the live finding: the hub's first
    version gated Formula Engine on the payroll manager tiers, `hr.formula.
    config` grants read to the FORMULA groups, and neither implies the other —
    so a payroll manager saw the card and got an access dialog (W29). Group
    resolution fails open by design, so nothing about that is visible at
    runtime; only comparing the gate against `ir.model.access` can see it.
    """

    # category key -> (the model its card reads, the gate constants in the file)
    CARD_MODELS = {
        'formula': 'hr.formula.config',
        'structures': 'hr.payroll.structure',
        'statutory': 'vietnam.insurance.policy',
        'integrations': 'hr.integration.connector',
    }

    def _gate_of(self, key):
        """The group xmlids the descriptor gates a category on."""
        src = _js()
        block = src.split('key: "%s"' % key, 1)[1].split('cards:', 1)[0]
        const = re.search(r'groups:\s*(\w+)', block).group(1)
        listed = re.search(r'^const\s+%s\s*=\s*\[([^\]]*)\]' % const, src, re.M).group(1)
        names = [n.strip() for n in listed.split(',') if n.strip()]
        out = []
        for n in names:
            m = re.search(r'^const\s+%s\s*=\s*["\']([\w.]+)["\']' % n, src, re.M)
            self.assertTrue(m, "gate constant %s is not defined" % n)
            out.append(m.group(1))
        return out

    def test_every_gate_group_can_actually_read_its_card_model(self):
        Access = self.env['ir.model.access'].sudo()
        for key, model in self.CARD_MODELS.items():
            if model not in self.env:
                continue
            allowed = set()
            for a in Access.search([('model_id.model', '=', model),
                                    ('perm_read', '=', True)]):
                if a.group_id:
                    xid = a.group_id.get_external_id().get(a.group_id.id)
                    if xid:
                        allowed.add(xid)
            if not allowed:
                continue        # granted to everyone; nothing to prove
            for gate in self._gate_of(key):
                self.assertIn(
                    gate, allowed,
                    "the %s category is offered to %s, which cannot READ %s — "
                    "that card can only produce an access dialog (W29). "
                    "Groups that can: %s"
                    % (key, gate, model, sorted(allowed)))


@tagged('post_install', '-at_install')
class TestRailCGates(TransactionCase):
    """ACCESS P5, Rail C — the three categories the customer does not own.

    The hub decides visibility in the browser, and for most of it that is the
    right place. Three categories are the PLATFORM's — the fleet of customer
    databases, the raw permission table, and the settings screen that carries
    the developer-mode links — and for those "the browser decides" is not an
    answer, because the browser is the thing being defended against.

    So each of these asks the server directly, the way a tampered client would.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # A database whose administrator account is switched off — the golden
        # template ships that way so it cannot be logged into — refuses to
        # create ANY user, because the constraint that says a database must
        # have an administrator reads the group's user list and that leaves
        # archived accounts out. Switch one on inside the transaction.
        if not cls.env.ref('base.group_system').user_ids:
            admin = cls.env.ref('base.user_admin', raise_if_not_found=False)
            if admin:
                admin.sudo().write({'active': True})
        cls.plain = cls.env['res.users'].create({
            'name': 'Rail C Plain', 'login': 'pbst_rail_plain',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.boss = cls.env['res.users'].create({
            'name': 'Rail C System', 'login': 'pbst_rail_system',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id,
                                  cls.env.ref('base.group_system').id])],
        })

    def _gates(self, user, categories):
        return self.env['pb.settings'].with_user(user).resolve_gates(categories)

    def test_a_platform_category_is_refused_however_the_payload_is_edited(self):
        """The tamper case, which is the whole point of the method.

        The payload says the category is open to everybody (no permissions named
        at all) and carries a made-up key alongside. The server must still
        refuse the platform-only one, because the answer for those does not come
        from the payload.
        """
        res = self._gates(self.plain, [
            {'key': 'org', 'groups': [], 'cards': [
                {'id': 'tenants', 'tag': 'pb_tenants'},
                {'id': 'companies', 'xmlid': 'base.action_res_company_form'}]},
            {'key': 'payroll', 'groups': [], 'cards': []},
        ])
        self.assertFalse(res['is_system'])
        self.assertEqual(res['categories'],
                         {'org': False, 'payroll': False})
        self.assertFalse(res['cards']['org:tenants'])
        self.assertFalse(res['cards']['org:companies'])

    def test_a_platform_door_is_refused_wherever_it_is_put(self):
        """Card-level, not only category-level.

        The Navigation category is REPLACED on databases that have the Access
        home, so its key is not on the platform-only list — but the raw list
        views behind the shipped version of it still are.
        """
        res = self._gates(self.plain, [
            {'key': 'nav', 'groups': [], 'cards': [
                {'id': 'sidebar_items',
                 'xmlid': 'pb_sidebar.action_pb_sidebar_item'},
                {'id': 'screens', 'tag': 'pb_access_board'}]},
        ])
        self.assertTrue(res['categories']['nav'],
                        "the Navigation category itself is not the platform's")
        self.assertFalse(res['cards']['nav:sidebar_items'])
        self.assertTrue(res['cards']['nav:screens'],
                        "the lens that replaces those list views is not the "
                        "platform's and must still be offered")

    def test_a_system_administrator_still_sees_everything(self):
        res = self._gates(self.boss, [
            {'key': 'org', 'groups': ['base.group_system'], 'cards': [
                {'id': 'tenants', 'tag': 'pb_tenants'}]},
        ])
        self.assertTrue(res['is_system'])
        self.assertTrue(res['categories']['org'])
        self.assertTrue(res['cards']['org:tenants'])

    def test_an_ordinary_category_keeps_the_rule_it_always_had(self):
        res = self._gates(self.plain, [
            {'key': 'open_to_all', 'groups': [], 'cards': []},
            {'key': 'admin_only', 'groups': ['base.group_system'], 'cards': []},
            {'key': 'never_installed',
             'groups': ['pb_settings.group_that_does_not_exist'], 'cards': []},
        ])
        self.assertTrue(res['categories']['open_to_all'],
                        "a category naming no permissions is everybody's")
        self.assertFalse(res['categories']['admin_only'])
        self.assertTrue(
            res['categories']['never_installed'],
            "a permission this database has never heard of means the module is "
            "not installed; reading it as 'denied' hides a category for the "
            "wrong reason")

    def test_the_call_cannot_be_turned_into_an_unbounded_walk(self):
        junk = [{'key': 'k%d' % i, 'groups': [], 'cards': []}
                for i in range(200)]
        res = self._gates(self.plain, junk)
        self.assertLessEqual(len(res['categories']), 40)

    def test_malformed_entries_are_skipped_rather_than_raising(self):
        res = self._gates(self.plain, [
            None, 'nonsense', {'nokey': 1}, {'key': ''},
            {'key': 'good', 'groups': None, 'cards': [None, {'tag': 'x'}]},
        ])
        self.assertEqual(list(res['categories']), ['good'])
        self.assertEqual(res['cards'], {})

    def test_the_browser_fallback_names_the_same_platform_categories(self):
        """The JS copy of the platform-only set is a FALLBACK, and a fallback
        that has drifted from the rule it stands in for is worse than none."""
        from odoo.addons.pb_settings.models.pb_settings import (
            PLATFORM_ONLY_ACTIONS, PLATFORM_ONLY_CATEGORIES,
            PLATFORM_ONLY_TAGS)
        src = _code(_js())
        for name, values in (('PLATFORM_ONLY_CATEGORIES', PLATFORM_ONLY_CATEGORIES),
                             ('PLATFORM_ONLY_ACTIONS', PLATFORM_ONLY_ACTIONS),
                             ('PLATFORM_ONLY_TAGS', PLATFORM_ONLY_TAGS)):
            block = src.split('export const %s = ' % name, 1)[1].split('];', 1)[0]
            found = set(re.findall(r'"([\w.]+)"', block))
            self.assertEqual(
                found, set(values),
                "settings_hub.js's %s has drifted from the server's" % name)


@tagged('post_install', '-at_install')
class TestSettingsGroupsNavP2(TransactionCase):
    """NAV P2 — eighteen categories on a text list became seven rail groups."""

    GROUPS = ['company', 'access', 'payroll', 'hr', 'workflows',
              'integrations', 'system']

    # Every category known today, and the group the owner's menu puts it in.
    EXPECTED = {
        'formula': 'payroll', 'structures': 'payroll', 'statutory': 'payroll',
        'payroll': 'payroll', 'org': 'company', 'company': 'company',
        'group': 'company', 'nav': 'access', 'access': 'access',
        'vendors': 'access', 'integrations': 'integrations', 'hiring': 'hr',
        'announcements': 'hr', 'journeys': 'hr', 'approvals': 'workflows',
        'guided_setup': 'system', 'about': 'system', 'payai_can_act': 'system',
        'demo_data': 'system',
    }

    def test_the_seven_groups_in_their_fixed_order(self):
        src = _js()
        block = src.split('export const SETTINGS_GROUPS = [', 1)[1].split('\n];', 1)[0]
        keys = re.findall(r'\{ key: "(\w+)"', block)
        self.assertEqual(keys, self.GROUPS)
        known = _icons()
        for icon in re.findall(r'icon: "(\w+)"', block):
            self.assertIn(icon, known)
        # R4: every rail word fits the 64px label box (INTEGRATIONS did not).
        for label in re.findall(r'label: _t\("([^"]+)"\)', block):
            for word in label.split():
                self.assertLessEqual(len(word), 9, label)

    def test_every_known_category_lands_in_its_group(self):
        src = _js()
        block = src.split('export const GROUP_OF_CATEGORY = {', 1)[1].split('\n};', 1)[0]
        got = dict(re.findall(r'(\w+): "(\w+)"', block))
        for key, group in self.EXPECTED.items():
            self.assertEqual(got.get(key), group, key)
        self.assertTrue(set(got.values()) <= set(self.GROUPS))
        # Unknown or absent -> SYSTEM, and a descriptor's own `group` wins.
        fn = _code(src).split('export function groupOf(cat) {', 1)[1].split('\n}', 1)[0]
        self.assertIn('cat.group || GROUP_OF_CATEGORY[cat.key]', fn)
        self.assertIn('"system"', fn)

    def test_the_rail_is_the_rail_standard(self):
        scss = open(get_module_path('pb_settings') + '/static/src/scss/settings_hub.scss',
                    encoding='utf-8').read()
        nav = scss.split('.pbst-nav {', 1)[1].split('}', 1)[0]
        self.assertIn('flex: 0 0 80px', nav)   # RAIL FIT 2026-11-02
        btn = scss.split('.pbst-nav__b {', 1)[1].split('svg', 1)[0]
        self.assertIn('width: 68px', btn)
        self.assertIn('font-size: 10px', btn)
        self.assertIn('text-transform: uppercase', btn)
        self.assertNotIn('.pbst-nav__l { display: none; }', scss,
                         'R5: the rail keeps its labels on small laptops')
        # SETTINGSFLOW P2 (owner-approved "Guided set-up" look): the page is the
        # shared guided studio; the seven groups are the rail's HEADINGS, in
        # their fixed order, one step per category under each.
        xml = open(get_module_path('pb_settings') + '/static/src/xml/settings_hub.xml',
                   encoding='utf-8').read()
        self.assertIn('<SettingsStudio', xml)
        self.assertIn('groups="groupLabels"', xml)
        build = _code(_js()).split('_buildSteps() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('for (const g of SETTINGS_GROUPS)', build)
        self.assertIn('groupOf(c) === g.key', build)

    def test_an_old_category_deep_link_lands_on_its_group(self):
        src = _code(_js())
        self.assertIn('_arrivalGroup()', src)
        arrival = src.split('_arrivalGroup() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('ctx.pb_lens', arrival)
        self.assertIn('groupOf(cat)', arrival)


# ---------------------------------------------------------------------------
# SETTINGSFLOW P1 — one home per setting (ledger SF-R1, SF-R2, SF-R3).
# ---------------------------------------------------------------------------

def _pb_js(module, rel):
    with open(os.path.join(get_module_path(module), rel), encoding='utf-8') as fh:
        return fh.read()


_RE_HOME = re.compile(
    r"""^\s{4}(\w+):\s*(hub|lens)\("(\w+)",\s*\[([^\]]*)\]\),\s*$""", re.M)
_RE_REGISTERED = re.compile(
    r"""(?:SETTINGS_CATEGORIES\)|["']pb_settings_category["']\)|\bcategories)"""
    r"""\.add\(\s*["'](\w+)["']""")
_RE_ANY_CARD_ID = re.compile(r"""\bid:\s*["'](\w+)["']""")


def _homes():
    """MENU_HOMES read back: {menu: (kind, probe, [refs])}."""
    src = _pb_js('pb_settings', 'static/src/js/settings_homes.js')
    body = src.split('export const MENU_HOMES = {', 1)[1].split('\n};', 1)[0]
    return {menu: (kind, probe, re.findall(r'"([\w/]+)"', refs))
            for menu, kind, probe, refs in _RE_HOME.findall(body)}


def _retired():
    src = _pb_js('pb_settings', 'static/src/js/settings_homes.js')
    block = src.split('export const RETIRED = [', 1)[1].split('];', 1)[0]
    return re.findall(r'"([\w/]+)"', block)


def _category_sources():
    """{category key: [source text of every file that registers it]}.

    The shipped CATEGORIES, the native sections, and every module that adds
    one to the soft registry. Read from the repository the module sits in.
    """
    found = {}
    hub = _js()
    body = hub.split('export const CATEGORIES = [', 1)[1].split('\n];', 1)[0]
    for key in _RE_KEY.findall(body):
        found.setdefault(key, []).append(body)
    native = _pb_js('pb_settings', 'static/src/js/native_settings.js')
    sections = native.split('const sections = {', 1)[1].split('\n};', 1)[0]
    for key in re.findall(r'^\s{4}(\w+): \{', sections, re.M):
        # A native card's id IS its key (native_settings.js registers it so).
        found.setdefault(key, []).append('id: "%s"' % key)
    root = os.path.dirname(get_module_path('pb_settings'))
    for module in sorted(os.listdir(root)):
        static = os.path.join(root, module, 'static', 'src')
        if not os.path.isdir(static):
            continue
        for dirpath, _dirs, files in os.walk(static):
            for name in files:
                if not name.endswith('.js'):
                    continue
                with open(os.path.join(dirpath, name), encoding='utf-8') as fh:
                    src = fh.read()
                if 'SETTINGS_CATEGORIES' not in src and 'pb_settings_category' not in src:
                    continue
                for key in _RE_REGISTERED.findall(_code(src)):
                    found.setdefault(key, []).append(src)
    return found


@tagged('post_install', '-at_install')
class TestSettingsHomes(TransactionCase):
    """Every setting has one home: its menu's Settings page, or the main one."""

    def test_t0_the_list_parses_and_names_every_menu(self):
        homes = _homes()
        self.assertEqual(
            sorted(homes),
            sorted(['home', 'calendar', 'pay', 'people', 'hiring', 'workforce',
                    'expenses', 'insights', 'compliance', 'talent', 'learning']),
            "MENU_HOMES lost a menu, or a line no longer reads as hub(...)/lens(...)")
        self.assertEqual(homes['workforce'][:2], ('lens', 'workspace_settings'))
        for menu, (kind, probe, _refs) in homes.items():
            if menu != 'workforce':
                self.assertEqual(kind, 'hub', menu)
        src = _code(_pb_js('pb_settings', 'static/src/js/settings_homes.js'))
        # Asked at call time: the registries fill as modules load.
        self.assertIn('present: () => registry.category("actions").contains(tag)', src)
        self.assertIn('present: () => registry.category("pb_mission_lens").contains(key)', src)

    def test_t1_every_ref_names_a_registered_category_or_card(self):
        sources = _category_sources()
        refs = [r for _k, _p, rs in _homes().values() for r in rs]
        self.assertTrue(refs)
        # A retired card is gone from its source on purpose (step 4), so only
        # its category is checked: the belt must still name a real category.
        for ref in _retired():
            self.assertIn(ref.partition('/')[0], sources, ref)
        for ref in refs:
            key, _sep, card = ref.partition('/')
            self.assertIn(key, sources,
                          "%s names a Settings category nobody registers" % ref)
            if card:
                ids = {i for src in sources[key] for i in _RE_ANY_CARD_ID.findall(src)}
                self.assertIn(card, ids,
                              "%s names a card the category %s does not have"
                              % (ref, key))

    def test_t2_no_ref_has_two_homes(self):
        seen = {}
        for menu, (_k, _p, refs) in _homes().items():
            for ref in refs:
                self.assertNotIn(ref, seen, "%s is under %s and %s"
                                 % (ref, seen.get(ref), menu))
                seen[ref] = menu
        for ref in _retired():
            self.assertNotIn(ref, seen, "%s is retired AND owned by %s"
                             % (ref, seen.get(ref)))

    def test_t3_the_owner_decisions(self):
        homes = _homes()
        self.assertNotIn('statutory', homes['compliance'][2],
                         "Insurance and tax lives in Payroll › Settings only")
        self.assertIn('statutory', homes['pay'][2])
        self.assertIn('employee_self_service', homes['workforce'][2])
        self.assertIn('journeys', homes['people'][2])
        self.assertIn('ask_hr', homes['home'][2])

    def test_t4_the_menu_pages_read_the_one_list(self):
        ws = _code(_pb_js('pb_settings', 'static/src/js/workspace_settings.js'))
        self.assertRegex(ws, r'import \{[^}]*\bMENU_HOMES\b[^}]*\} from "\./settings_homes"')
        self.assertNotRegex(ws, r'const catalogue = \{',
                            "a second, literal copy of who owns what (SF-R2)")
        self.assertIn('openNativeSection(this.action, card)', ws)
        self.assertIn('c.viewXmlids.some(id => present[id])', ws)
        hub = _code(_js())
        self.assertRegex(hub, r'import \{[^}]*\bmenuOwner\b[^}]*\} from "\./settings_homes"')
        cards = hub.split('cardsOf(cat) {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('isRetired(cat, k)', cards)
        self.assertIn('menuOwner(cat, k)', cards)
        self.assertIn('openNativeSection(this.actionService, card)', hub)
        manifest = _pb_js('pb_settings', '__manifest__.py')
        self.assertLess(manifest.index("'pb_settings/static/src/js/settings_homes.js'"),
                        manifest.index("'pb_settings/static/src/js/settings_hub.js'"))

    def test_t5_the_four_retired_cards(self):
        self.assertEqual(sorted(_retired()), sorted(
            ['structures', 'payroll', 'approvals/inbox', 'voice/voice_actions']))
        approvals = _code(_pb_js('pb_approval_config', 'static/src/js/palette.js'))
        self.assertNotRegex(approvals, r'\bid:\s*"inbox"')
        self.assertIn('palette.add("approval_inbox"', approvals,
                      "the inbox keeps its ⌘K row")
        voice_path = get_module_path('pb_voice')
        if voice_path:
            voice = _code(_pb_js('pb_voice', 'static/src/js/voice_palette.js'))
            self.assertNotRegex(voice, r'\bid:\s*"voice_actions"')
            self.assertIn('palette.add("voice_library"', voice)

    def test_t6_a_remembered_group_that_is_gone_lands_on_the_first_group(self):
        """`pbst.group.v1 = "hr"` after the HR group emptied (SF7): the page
        opens on the first group, not on the group of the first category."""
        resolve = _code(_js()).split('async _resolve() {', 1)[1].split('\n    }', 1)[0]
        self.assertIn('const remembered = catKept && this.all.find(', resolve)
        self.assertIn('.find((k) => k && usable.includes(k))', resolve)
        self.assertIn('pick || usable[0] || ""', resolve)
