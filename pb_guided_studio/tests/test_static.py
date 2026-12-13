import ast
import re
from pathlib import Path

from lxml import etree
from odoo.tests import TransactionCase, tagged


ROOT = Path(__file__).resolve().parents[1]
TECH = re.compile(r'@odoo/owl|@odoo-module|</?odoo[ >]|from odoo\b|odoo-javascript|odoo-python')


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestGuidedStudioStatic(TransactionCase):

    def _sources(self):
        source = ROOT / 'static/src'
        for path in source.rglob('*'):
            if path.is_file():
                yield path, path.read_text()

    def test_22_visible_words_icons_translations_and_actions(self):
        kit = (ROOT.parent / 'pb_import_kit/static/src/js/import_icons.js').read_text()
        icons = set(re.findall(r'^    (\w+):', kit, re.M))
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertNotRegex(manifest['name'] + manifest['summary'], r'(?i)odoo')
        catalogue = (ROOT / 'i18n' / (ROOT.name + '.pot')).read_text()
        for path, source in self._sources():
            self.assertNotRegex(TECH.sub('', source), r'(?i)\bodoo\b', str(path))
            self.assertNotRegex(source, '[\U0001F000-\U0001FAFF]', str(path))
            for icon in re.findall(r"""\b(?:icon|gsIcon)\(\s*['"](\w+)""", source):
                self.assertIn(icon, icons)
            if path.suffix == '.js' and '_t(' in source:
                self.assertIn('import { _t } from "@web/core/l10n/translation";', source)
                for call in re.finditer(r'\b_t\(\s*(.)', source):
                    self.assertIn(call[1], ('"', "'"), str(path))
                for msg in re.findall(r'\b_t\(\s*"((?:\\.|[^"\\])*)"', source):
                    self.assertIn('msgid "' + msg + '"', catalogue, str(path))

    def test_23_shell_has_no_screen_specific_words(self):
        forbidden = r'(?i)\b(?:leave|pay|employee|policy)\b'
        for path, source in self._sources():
            if path.suffix == '.xml':
                for text in etree.fromstring(source.encode()).xpath('//text()'):
                    self.assertNotRegex(text, forbidden)
            if path.suffix == '.js':
                for text in re.findall(r'\b_t\(\s*"([^"]*)"', source):
                    self.assertNotRegex(text, forbidden)

    # -- SHELLMOVE P1 ---------------------------------------------------------------------------------------------

    def test_24_every_animation_has_its_keyframes(self):
        """T1: an animation whose @keyframes is missing silently does nothing (S44: fade, turn, pulse, toast-in)."""
        sheet = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        frames = set(re.findall(r'@keyframes\s+([\w-]+)', sheet))
        used = set()
        for value in re.findall(r'animation(?:-name)?\s*:\s*([^;}]+)', sheet):
            used.update(re.findall(r'\bpbgs-[\w-]+', value))
        self.assertTrue(used)
        self.assertFalse(used - frames, 'animations without @keyframes')
        for name in ('pbgs-fade', 'pbgs-turn', 'pbgs-pulse', 'pbgs-toast-in'):
            self.assertIn(name, frames)

    def test_25_shell_api_names_exist(self):
        """T2: every name of the P1 API is in the code, so the next phase can be written against it."""
        js = (ROOT / 'static/src/js/guided_studio.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        props = re.search(r'static props = \[(.*?)\];', js, re.S)[1]
        for prop in ('rootClass', 'header', 'showSaved', 'skip', 'kbdHint', 'backTitles', 'groups', 'railLabel',
                     'asideLabel', 'railCoach', 'asideCoach', 'asideClass', 'state', 'crumbs', 'backLabel',
                     'footer', 'toastClose', 'progressClass'):
            self.assertIn('"%s?"' % prop, props)
        for slot in ('back', 'crumb', 'top-extra', 'primary', 'skeleton', 'state',
                     'default', 'footer-extra', 'facts', 'example', 'overlay'):
            self.assertIn('t-slot="%s"' % slot, xml)
        for option in ('initialStep', 'markSeenOnEnter', 'scroll', 'canGo', 'locked', 'beforeLeave', 'inactive',
                       'onSelect', 'capture', 'arrowsMove'):
            self.assertIn('options.%s' % option, js)
        for member in ('get rootEl()', 'async go(key, opts = {})', 'toast(message, opts = {})', 'confirm(title, line, label)',
                       'canGo:', 'closeToast()', 'toastAction()'):
            self.assertIn(member, js)
        self.assertIn('options.beforeLeave?.(...args)', js)          # D2
        self.assertIn('root.contains(target)', js)                    # D3
        self.assertIn('role="progressbar"', xml)                      # D4
        self.assertIn('aria-labelledby="pbgs-dlg-t"', xml)
        self.assertIn('<span aria-hidden="true"> › </span>', xml)
        self.assertIn('s.current.next', xml)                          # step fields
        self.assertIn('step.n ??', js)
        self.assertIn('class="pbgs-toast-slot" role="status" aria-live="polite"', xml)
        self.assertIn('t-ref="root"', xml)
        self.assertIn("ask.align === \"end\"", js)                      # P2: confirm({align: "end"})
        self.assertIn('.pbgs-side.pbgs-side--one', (ROOT / 'static/src/scss/guided_studio.scss').read_text())
        # P3: the toast can be lifted by a screen; a toast action can carry an icon
        self.assertIn('var(--pbgs-toast-bottom, 28px)', (ROOT / 'static/src/scss/guided_studio.scss').read_text())
        self.assertIn('s.state.toast.action.icon', xml)

    def test_26_every_catalogue_entry_is_translated(self):
        """T2: every msgid of the template is in both languages with a translation, and nothing extra."""
        def entries(path):
            text = path.read_text()
            found = {}
            for block in text.split('\n\n'):
                msgid = re.search(r'^msgid "(.*)"$', block, re.M)
                msgstr = re.search(r'^msgstr "(.*)"$', block, re.M)
                if msgid and msgid[1]:
                    found[msgid[1]] = msgstr[1] if msgstr else ''
            return found
        template = entries(ROOT / 'i18n' / (ROOT.name + '.pot'))
        self.assertIn('Step %(n)s of %(m)s', template)
        for lang in ('vi_VN', 'id_ID'):
            catalogue = entries(ROOT / 'i18n' / (lang + '.po'))
            self.assertEqual(set(catalogue), set(template), lang)
            for msgid, msgstr in catalogue.items():
                self.assertTrue(msgstr, '%s: %s' % (lang, msgid))
                self.assertEqual(sorted(re.findall(r'%\(\w+\)s', msgid)), sorted(re.findall(r'%\(\w+\)s', msgstr)),
                                 '%s: %s' % (lang, msgid))
                self.assertNotRegex(msgstr, r'(?i)\bodoo\b')

    def test_27_current_step_keeps_its_indigo_number(self):
        """SHELLMOVE P3 §0: the current step's dot always shows its number on indigo; the done tick and the
        warn triangle (and their colours) are for the steps that are not current."""
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        dot = re.search(r'<span class="pbgs-dot">(.*?)</span>', xml, re.S)[1]
        self.assertTrue(dot.startswith('<t t-if="s.state.step === step.key" t-esc="dot(step, step_index)"/>'), dot)
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        cur = scss.index('.pbgs-step.is-cur .pbgs-dot {')
        self.assertGreater(cur, scss.index('.pbgs-step.is-done .pbgs-dot {'))
        self.assertGreater(cur, scss.index('.pbgs-step.is-warn .pbgs-dot {'))

    # -- SETTINGSFLOW P2: index mode (standard §2.6) ----------------------------------------------------------------

    def test_28_index_mode_is_additive(self):
        """T1: the six props and two slots exist, and with none of them given the shell draws exactly what it
        drew before (top bar, progress meter, numbered dots, the whole step list, the built-in eyebrow)."""
        js = (ROOT / 'static/src/js/guided_studio.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        props = re.search(r'static props = \[(.*?)\];', js, re.S)[1]
        for prop in ('top', 'progress', 'eyebrow', 'filter', 'dotIcons', 'index'):
            self.assertIn('"%s?"' % prop, props)
        for slot in ('rail-top', 'rail-empty'):
            self.assertIn('t-slot="%s"' % slot, xml)
        # defaults: absent props keep the old markup
        self.assertIn('<header t-if="props.top !== false" class="pbgs-top">', xml)
        self.assertIn('<div t-if="props.progress !== false" class="pbgs-prog">', xml)
        self.assertIn('<span t-if="props.dotIcons" class="pbgs-dot pbgs-dot--ic">', xml)
        self.assertIn('<t t-else=""><span class="pbgs-dot"><t t-if="s.state.step === step.key" t-esc="dot(step, step_index)"/>', xml)
        self.assertIn('return keep ? this.s.steps.filter(step => keep(step)) : this.s.steps;', js)
        self.assertIn('if (this.props.eyebrow) return this.props.eyebrow;', js)
        self.assertIn('t-attf-class="pbim pbgs {{rootClass}}"', xml)
        root = re.search(r'get rootClass\(\) \{(.*?)\n    \}', js, re.S)[1]
        self.assertIn('this.props.rootClass || ""', root)
        self.assertIn('this.props.index ? "pbgs--index" : ""', root)
        # the number in a dot is the step's place in the whole list (unchanged without a filter)
        self.assertIn('step.n ?? (this.props.filter ? this.s.steps.indexOf(step) : index) + 1', js)
        # index-mode styling hangs off modifiers only; the rail's own rule is unchanged
        self.assertIn('.pbgs-steps { position: sticky; top: 72px; display: flex; flex-direction: column; gap: 2px; }', scss)
        self.assertIn('&.pbgs--index .pbgs-steps {', scss)
        self.assertIn('&.pbgs--notop .pbgs-steps', scss)
        # libsass cannot mix units inside a bare min(): one of those blanks every stylesheet (SF14)
        self.assertNotRegex(re.sub(r'unquote\("[^"]*"\)', '', scss), r'\bmin\(')

    # -- SETTINGSFLOW P4: First time on a Settings page -------------------------------------------------------------

    def test_29_first_time_parts_are_additive(self):
        """T8: `meter`, `fold`, `nextKey` / `backKey`, `GsRing` and an optional second button on `GsDone` exist,
        and without them the shell draws and moves exactly as before."""
        js = (ROOT / 'static/src/js/guided_studio.js').read_text()
        parts = (ROOT / 'static/src/js/parts.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        props = re.search(r'static props = \[(.*?)\];', js, re.S)[1]
        for prop in ('meter', 'fold'):
            self.assertIn('"%s?"' % prop, props)
        # Next / Back: the neighbour in the list unless the screen names another step
        self.assertIn('options.nextKey ? options.nextKey() : steps[studio.index + 1]?.key', js)
        self.assertIn('options.backKey ? options.backKey() : steps[studio.index - 1]?.key', js)
        # the meter: the step count unless a `meter` is given
        self.assertIn('return m ? {now: m.now, max: m.max || 1} : {now: this.s.count, max: this.s.steps.length};', js)
        self.assertIn('if (this.props.meter) return this.props.meter.label;', js)
        # the fold is drawn only when the prop is given (and never adds words of its own)
        self.assertIn('if (!fold) return false;', js)
        for block in re.findall(r'<t t-if="foldBefore\([^"]*\)">(.*?)</t>\n', xml):
            self.assertNotRegex(re.sub(r'<[^>]+>', '', re.sub(r'"[^"]*"', '""', block)), r'\w')
        self.assertIn('.pbgs-fold {', scss)
        # the ring and the done card
        self.assertIn('export class GsRing extends Component', parts)
        self.assertIn('static props = ["title","line","backLabel","openLabel?","onBack","onOpen?"];', parts)
        self.assertIn('<button t-if="props.openLabel" class="pbgs-btn pbgs-btn--out"', xml)
        self.assertIn('<t t-name="pb_guided_studio.Ring">', xml)
        self.assertIn('.pbgs-mring-v {', scss)

    # -- SETTINGSFLOW P6: fields and the list editor ------------------------------------------------------------------

    def test_30_list_editor_contract(self):
        """T7: GsListEditor — add (Enter in the add row), edit one cell at a time, archive only after a confirm,
        read-only rows for a reader without rights, an empty state, a message under the cell, pages of 50 with
        "Show more", sideways scroll inside the card."""
        js = (ROOT / 'static/src/js/list_editor.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertIn('pb_guided_studio/static/src/js/list_editor.js', manifest['assets']['web.assets_backend'])
        self.assertIn('export const GS_LIST_PAGE = 50;', js)
        props = re.search(r'static props = \[(.*?)\];', js, re.S)[1]
        for prop in ('label', 'columns', 'rows', 'onSave'):
            self.assertIn('"%s"' % prop, props)
        for prop in ('onAdd', 'addLabel', 'total', 'onMore', 'readonly', 'empty', 'onRemove', 'removeAsk', 'confirm', 'isOff'):
            self.assertIn('"%s?"' % prop, props)
        template = re.search(r'<t t-name="pb_guided_studio.ListEditor">(.*?)</div></t>', xml, re.S)[1]
        # every column type the contract names
        for kind in ('text', 'number', 'select', 'switch'):
            self.assertIn("col.type === '%s'" % kind, template)
        self.assertIn('t-if="locked(row, col)"', template)                       # read-only rows / static cells
        self.assertIn('if (this.props.readonly || col.type === "static") return true;', js)
        self.assertIn('t-on-keydown="onAddKey"', template)                         # Enter adds
        self.assertIn('if (ev.key === "Enter") {', js)
        self.assertIn('class="pbgs-lst-err" role="alert"', template)              # the message under the cell
        self.assertIn('t-esc="emptyWords"', template)                              # empty state
        self.assertIn('t-if="more"', template)                                     # Show more
        self.assertIn('(this.props.total || 0) > this.props.rows.length', js)
        # archive is asked first, always; a switch can ask first too
        remove = re.search(r'async remove\(row\) \{(.*?)\n    \}', js, re.S)[1]
        self.assertLess(remove.index('this.props.confirm'), remove.index('this.props.onRemove(row)'))
        self.assertIn('const spec = col.ask(row, value);', js)
        # sideways scroll inside the card, never the page
        self.assertIn('.pbgs-lst { display:flex; flex-direction:column; overflow-x:auto; min-width:0; }', scss)
        # words: a literal per _t, no screen words, in the catalogue (test_22, test_23, test_26 cover them)
        self.assertIn('import { _t } from "@web/core/l10n/translation";', js)

    def test_32_list_editor_date_and_optional_cells(self):
        """SETTINGSFLOW P7a: a "date" cell (the browser's own date picker, "YYYY-MM-DD") and `optional` text or
        date cells that may be left empty. Additive: a column without them behaves exactly as in P6."""
        js = (ROOT / 'static/src/js/list_editor.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        template = re.search(r'<t t-name="pb_guided_studio.ListEditor">(.*?)</div></t>', xml, re.S)[1]
        self.assertIn('<input t-elif="col.type === \'date\'" type="date"', template)
        self.assertIn('date: "minmax(132px,.9fr)"', js)
        self.assertIn('if (!value && !col.optional) {', js)
        self.assertIn('_t("Choose a date.")', js)
        # the text cell's own refusal is unchanged for a column that is not optional
        self.assertIn('_t("This cannot be empty.")', js)

    def test_31_fields_and_list_editor_are_additive(self):
        """T9: the P6 parts are NEW names; the shell's existing parts and templates are unchanged, so Add employee,
        Leave policies and Workforce setup draw exactly what they drew before."""
        parts = (ROOT / 'static/src/js/parts.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        self.assertIn('export class GsField extends Component', parts)
        self.assertIn('<t t-name="pb_guided_studio.Field">', xml)
        for kind in ('text', 'number', 'select', 'color', 'secret', 'image'):
            self.assertIn("type === '%s'" % kind, xml)
        # the write-only secret: a saved value is never drawn, only "Set" and Replace
        field = re.search(r'<t t-name="pb_guided_studio.Field">(.*?)</div></t>', xml, re.S)[1]
        secret = field[field.index("t-elif=\"type === 'secret'\""):field.index("t-elif=\"type === 'image'\"")]
        self.assertNotIn('props.value', secret)
        self.assertIn('type="password" autocomplete="new-password"', secret)
        # the parts every other screen uses keep their exact props
        self.assertIn('static props = ["options","value","onChange","usual?","disabled?"];', parts)
        self.assertIn('static props = ["label","value","onChange","line?","disabled?","saved?"];', parts)
        self.assertIn('static props = ["label","value","suffix","onChange","disabled?","step?","error?"];', parts)
        # new styles hang off new class names only
        for rule in re.findall(r'^    (\.pbgs-(?:fld|lst)[^{]*)\{', scss, re.M):
            self.assertRegex(rule.strip(), r'^\.pbgs-(?:fld|lst)')
        before = re.sub(r'<!--.*?-->', '', xml.split('<t t-name="pb_guided_studio.Field">')[0], flags=re.S)
        self.assertNotIn('pbgs-fld', before)
        self.assertNotIn('pbgs-lst', before)

    def test_33_row_panel_is_additive(self):
        """SETTINGSFLOW P7b: a list row may open a side panel (GsListEditor `onOpen`, `openLabel`, `openRow`) and the
        panel itself is a new part (GsRowPanel): 340px beside the list, a drawer below 1240px, a full-width sheet
        under 700px. Without `onOpen` the list draws exactly what it drew before."""
        js = (ROOT / 'static/src/js/list_editor.js').read_text()
        parts = (ROOT / 'static/src/js/parts.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        scss = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        props = re.search(r'static props = \[(.*?)\];', js, re.S)[1]
        for prop in ('onOpen', 'openLabel', 'openRow'):
            self.assertIn('"%s?"' % prop, props)
        self.assertIn('if (this.props.onOpen) widths.push("40px");', js)
        template = re.search(r'<t t-name="pb_guided_studio.ListEditor">(.*?)</div></t>', xml, re.S)[1]
        self.assertIn('<div t-if="props.onOpen" class="pbgs-lst-c" role="cell">', template)
        # a click on a box, a choice or a button is never taken for "open the row"
        self.assertIn('ev.target.closest("input, select, textarea, button, a, label")', js)
        self.assertIn('export class GsRowPanel extends Component', parts)
        self.assertIn('<t t-name="pb_guided_studio.RowPanel">', xml)
        panel = xml[xml.index('<t t-name="pb_guided_studio.RowPanel">'):]
        self.assertIn('role="dialog"', panel)
        self.assertIn('if (ev.key === "Escape")', parts)
        self.assertIn('.pbgs-rp-wrap.is-open { display:grid; grid-template-columns:minmax(0,1fr) 340px;', scss)
        self.assertIn('@media (max-width:699px)', scss)
        before = re.sub(r'<!--.*?-->', '', xml.split('<t t-name="pb_guided_studio.RowPanel">')[0], flags=re.S)
        self.assertNotIn('pbgs-rp', before)

    def test_34_review_fixes_number_typos_and_panel_escape(self):
        """SETTINGSFLOW review fixes (2026-12-08). (7) A typo in a number ("40,5", "1.000.000") is refused, never
        saved as 0 or as another number: a browser number box reports such text as "" (read as 0) or silently
        drops what it cannot use ("40,5" -> 405), so number cells and number fields are text boxes (inputmode
        "decimal") read by one strict parser. (10) Escape inside the row panel closes it only when the focus is
        not in a box: an Escape in a box belongs to the box, and the focus moves to the panel's title so the
        next Escape closes it."""
        js = (ROOT / 'static/src/js/list_editor.js').read_text()
        parts = (ROOT / 'static/src/js/parts.js').read_text()
        xml = (ROOT / 'static/src/xml/guided_studio.xml').read_text()
        # 7 — one strict parser: digits, one ".", a leading "-"; "" is 0
        parser = js[js.index('export function gsParseNumber(raw) {'):]
        parser = parser[:parser.index('\n}') + 2]
        self.assertIn(r'/^-?(?:\d+(?:\.\d*)?|\.\d+)$/.test(text) ? Number(text) : NaN', parser)
        self.assertIn('if (!text) return 0;', parser)
        number = js[js.index('} else if (col.type === "number") {'):js.index('if (String(value) === this.shown(row, col)) return;')]
        self.assertIn('value = gsParseNumber(value);', number)
        self.assertNotIn('? 0 : Number(value)', number)
        self.assertIn('import { gsParseNumber } from "./list_editor";', parts)
        self.assertIn('return gsParseNumber(raw);', parts)
        commit = parts[parts.index('    async commit(ev) {'):parts.index('    onKey(ev) {', parts.index('    async commit(ev) {'))]
        self.assertLess(commit.index('!Number.isFinite(value)'), commit.index('this.props.onCommit(value)'))
        self.assertIn('this.state.bad = _t("Type a number, %s or more.", this.props.min ?? 0);', commit)
        # no number box left in the list or the field: the browser never rewrites what was typed
        listed = re.search(r'<t t-name="pb_guided_studio.ListEditor">(.*?)</div></t>', xml, re.S)[1]
        field = re.search(r'<t t-name="pb_guided_studio.Field">(.*?)</div></t>', xml, re.S)[1]
        for template in (listed, field):
            self.assertNotIn('type="number"', template)
            self.assertNotIn("t-att-type", template)
            self.assertIn('inputmode', template)
        self.assertNotIn('props.error', field)
        self.assertIn('<small t-if="error" class="pbgs-fld-err" role="alert" t-esc="error"/>', field)
        self.assertIn('get error() { return this.props.error || this.state.bad; }', parts)
        # 10 — the row panel's Escape
        panel = parts[parts.index('export class GsRowPanel'):]
        on_key = panel[panel.index('    onKey(ev) {'):]
        self.assertIn('t.isContentEditable || (t.closest && t.closest("input, textarea, select"))', on_key)
        self.assertLess(on_key.index('this.head.el?.focus();'), on_key.index('this.close();'))
        self.assertIn('<h2 t-ref="head" tabindex="-1"', xml)

    def test_35_tidy_small_text_reads_at_4_5(self):
        """SETTINGSFLOW tidy T3: the shell's small text colour is >= 4.5:1 on every light background it sits on
        (white card, soft, canvas, line2, rail hover), worked out from the tokens the way the browser mixes them."""
        sheet = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        block = sheet[sheet.index('// SETTINGSFLOW tidy (2026-12-09)'):]
        self.assertIn('--pbgs-quiet: color-mix(in srgb, var(--pbgs-muted) 85%, var(--pbgs-ink));', block)
        for sel in ('.pbgs-step small', '.pbgs-step.is-soon small', '.pbgs-steps h3', '.pbgs-dot', '.pbgs-lab'):
            self.assertIn(sel, block)
        self.assertIn('{ color: var(--pbgs-quiet); }', block)

        def rgb(h):
            return [int(h[i:i + 2], 16) for i in (1, 3, 5)]

        def lum(c):
            c = [x / 255 for x in c]
            c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

        def ratio(a, b):
            a, b = lum(a), lum(b)
            return (max(a, b) + 0.05) / (min(a, b) + 0.05)

        muted = rgb(re.search(r'--pbgs-muted: var\(--pbim-muted, (#[0-9A-Fa-f]{6})\)', sheet)[1])
        ink = rgb(re.search(r'--pbgs-ink: var\(--pbim-text, (#[0-9A-Fa-f]{6})\)', sheet)[1])
        quiet = [round(.85 * m + .15 * i) for m, i in zip(muted, ink)]
        for bg in ('#FFFFFF', '#FAFAFD', '#F4F5FB', '#EEF0F6', '#ECEDF6'):
            self.assertGreaterEqual(ratio(quiet, rgb(bg)), 4.5, bg)
        # the Hiring board's dark theme (muted #A5A8B8, text #D6D4E0 on #14131C / #1C1B26)
        dark = [round(.85 * m + .15 * i) for m, i in zip(rgb('#A5A8B8'), rgb('#D6D4E0'))]
        for bg in ('#14131C', '#1C1B26'):
            self.assertGreaterEqual(ratio(dark, rgb(bg)), 4.5, bg)

    def test_36_escape_closes_the_in_page_question_through_the_hotkey_service(self):
        """OPENROLE P6 (OR20): the web client's hotkey service takes Escape before any window listener, so the
        in-page question (`studio.confirm`) registers "escape" through that service while it is open — the safe
        answer, the same as its keep button — and removes it on close and on destroy. Code, not comments (OR3)."""
        src = (ROOT / 'static/src/js/guided_studio.js').read_text()
        code = re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', src, flags=re.S))
        self.assertIn('const hotkey = useService("hotkey");', code)
        confirm = code[code.index('confirm(title, line, label) {'):code.index('closeDialog(ok) {')]
        self.assertIn('removeEscape = hotkey.add("escape", () => studio.closeDialog(false)', confirm)
        self.assertLess(confirm.index('removeEscape?.();'), confirm.index('hotkey.add("escape"'),
                        'a second question never leaves the first one registered')
        close = code[code.index('closeDialog(ok) {'):]
        close = close[:close.index('},')]
        self.assertIn('removeEscape?.();', close)
        self.assertIn('removeEscape = null;', close)
        destroy = code[code.index('onWillDestroy(() => {'):]
        self.assertIn('removeEscape?.();', destroy[:destroy.index('});')])
        # additive: the old window listener's Escape (capture screens) is still there, and no prop changed
        self.assertIn('if (ev.key === "Escape") {', code)
        self.assertIn('studio.closeDialog(false);', code)

    def test_37_dark_look_is_tokens_only_and_complete(self):
        """OPENROLE P8 (D5, case 10): a dark look for every guided screen, in tokens. `.pbgs-choice` no longer
        paints a literal white; the dark block defines every token the light block defines; it follows the app's
        own switch (OS preference unless the product says light, and `data-theme="dark"`); the light values of
        the new tokens are the literals they replaced (a light screen draws as before); no bare Sass min()/max()."""
        sheet = (ROOT / 'static/src/scss/guided_studio.scss').read_text()
        body = re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', sheet, flags=re.S))
        choice = re.search(r'\.pbgs-choice \{([^}]*)\}', body)[1]
        self.assertIn('background:var(--pbgs-card)', choice.replace(' ', ''))
        self.assertNotRegex(choice, r'\bwhite\b|#fff\b|#ffffff\b')
        light = body[body.index('@mixin pbgs-light-tokens {'):]
        light = light[:light.index('\n}\n')]
        self.assertIn('@include pbgs-light-tokens;', body[body.index('.pbim.pbgs {'):][:80], 'the root keeps them')
        light_tokens = set(re.findall(r'(--pbgs-[\w-]+)\s*:', light)) | {'--pbgs-quiet'}
        mixin = body[body.index('@mixin pbgs-dark-tokens {'):]
        mixin = mixin[:mixin.index('\n}\n')]
        self.assertIn('@include pbgs-dark-kit;', mixin)
        kit = body[body.index('@mixin pbgs-dark-kit {'):]
        mixin = kit[:kit.index('\n}\n')] + mixin
        dark_tokens = set(re.findall(r'(--pbgs-[\w-]+)\s*:', mixin))
        self.assertGreater(len(light_tokens), 40)
        self.assertEqual(light_tokens - dark_tokens, set(), 'a light token with no dark value')
        self.assertIn('color-scheme: dark;', mixin)
        for kit in ('--pbim-surface', '--pbim-bg', '--pbim-text', '--pbim-primary', '--pbim-line'):
            self.assertIn(kit + ':', mixin, 'a screen written in kit tokens follows the dark look')
        self.assertRegex(body, r'@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme="light"\]\) '
                               r'\.pbim\.pbgs \{ @include pbgs-dark-tokens; \}')
        self.assertIn('html[data-theme="dark"] .pbim.pbgs, body[data-theme="dark"] .pbim.pbgs '
                      '{ @include pbgs-dark-tokens; }', body)
        # the new light tokens carry exactly the old literals
        for token, value in (('--pbgs-hover', '#ECEDF6'), ('--pbgs-on-p', '#fff'), ('--pbgs-knob', '#fff'),
                             ('--pbgs-warn-ink', '#7A3A06'), ('--pbgs-err-ink', '#8A1240'),
                             ('--pbgs-quiet-bg', '#F8F9FC'), ('--pbgs-ex-bg', 'var(--pbgs-p-dark)'),
                             ('--pbgs-ex-muted', '#d8d3f2'), ('--pbgs-toast-bg', 'var(--pbgs-ink)')):
            self.assertRegex(light, r'%s: %s;' % (re.escape(token), re.escape(value)), token)
        # outside the token blocks, the parts paint through tokens (the toast's own dark chip excepted)
        rules = body[body.index('height: 100%;'):body.index('@mixin pbgs-dark-kit')]
        # the screens' additive API: the same switch, and a light island for an embedded foreign screen
        self.assertIn('@mixin pbgs-dark {', body)
        self.assertIn('@mixin pbgs-light-island {', body)
        self.assertIn('@mixin pbgs-dark-filter {', body)
        for sel, decl in re.findall(r'([^{};]+)\{([^{}]*)\}', rules):
            if re.search(r'#[0-9A-Fa-f]{3,8}\b|\bwhite\b', decl.replace('white-space', '')):
                self.assertIn('pbgs-toast', sel, sel.strip())
        self.assertNotRegex(re.sub(r'unquote\("[^"]*"\)|color-mix\([^;]*', '', body), r'(?<![\w-])(min|max)\(',
                            'no bare Sass min()/max() (LP13)')
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertGreaterEqual(tuple(map(int, manifest['version'].split('.'))), (19, 0, 1, 9, 6))
