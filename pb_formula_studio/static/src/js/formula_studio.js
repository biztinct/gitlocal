/** @odoo-module **/

import { Component, useState, useRef, useEffect, useExternalListener, onWillStart, onMounted, onPatched, onWillUnmount, markup } from "@odoo/owl";
import * as SrcVocab from "./source_vocab";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { useHotkey } from "@web/core/hotkeys/hotkey_hook";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { loadPDFJSAssets } from "@web/core/utils/pdfjs";
import { GridStudio } from "./grid/grid_studio";
import { FindReplace } from "./grid/find_replace";
import { CommandPalette } from "./palette/command_palette";
import { HoverCard } from "./hover_card";
// WDGAP W2-C — "Work back from take-home", opened at the root.
import { openTakeHome } from "./take_home";
import { parseFormula as parseFlowFormula, evalFlowNode } from "./formula_flow_eval";
import { DocDrop } from "@biz_doc_ocr/js/doc_drop";
import { detectDocumentCells } from './payslip_document_tools';
import { PayslipDocumentDesigner } from './payslip_document_designer';
import {
    applyPayslipTableBorder,
    deletePayslipTable,
    deletePayslipTableColumn,
    deletePayslipTableRow,
    insertPayslipTableColumn,
    insertPayslipTableRow,
    mergePayslipTableCellDown,
    mergePayslipTableCellRight,
    payslipTableContext,
    splitPayslipTableCell,
} from "./payslip_table_tools";
import {
    alignPayslipImage,
    cleanPayslipImages,
    decoratePayslipImages,
    resizePayslipImage,
} from "./payslip_image_tools";
// IA Cycle 4 — the ONE Studio change this cycle makes. Arriving here from the
// Settings hub's cog path used to be a one-way trip: the Studio renders no
// control panel, so there is no Odoo breadcrumb, and nothing in it said where
// the user had come from. `hubBack` reads the `pb_back` the caller wrote into
// the action context and returns null when nobody sent one — so the chip is
// ABSENT on every other route rather than inert (W5/W29), and nothing else in
// this file or its templates changes.
// `openHub` joins it in Integrations Cycle 2, and JOURNEY J1 makes it the whole
// story: the mapping overlay is retired and the Mapping button is a DOOR into
// the full-screen board, pre-scoped to the scheme on screen. A link that hands
// over a board hands over a return door with it (W5) — see `openMapping`.
import { HubBackChip, hubBack, openHub, goBack } from "@pb_hub/js/hub_nav";
import { _t } from "@web/core/l10n/translation";
import { ROLES, roleMeta, roleIcon, roleLabel, roleHint } from "./mapping/mapping_roles";

// COLROLES P2 — "People & Data" is the fifth outline group, matching PEOPLE_GROUP
// in pb_formula_studio.py. It is deliberately LAST: the payroll reads top-down and
// the data it travels with collects underneath.
const PEOPLE_GROUP = "People & Data";
// RD50 — employer contributions get their own section, as every serious
// payroll product shows them: a cost to the company, never netted against the
// employee's pay. Must match `EMPLOYER_GROUP` in pb_formula_studio.py.
const EMPLOYER_GROUP = "Employer contributions";
const GROUPS = ["Inputs", "Earnings", "Deductions", EMPLOYER_GROUP, "Totals", PEOPLE_GROUP];

// The facts a payslip document may state about the person and the period, in
// the order the picker offers them. One list, because saving the document
// DELETES every token not named here — a key added to `PAYSLIP_META_KEYS` in
// hr_payroll_formula's formula_config.py but forgotten here would print
// correctly until the first time somebody opened the editor, and then vanish.
const PS_META_FIELDS = [
    { key: "employee_name", name: "Employee name", badge: "NAME", source: "Employee record" },
    { key: "employee_id", name: "Employee ID", badge: "ID", source: "Employee record" },
    { key: "position", name: "Position", badge: "ROLE", source: "Employee record" },
    { key: "department", name: "Department", badge: "DEPT", source: "Employee record" },
    { key: "contract_type", name: "Contract type", badge: "TYPE", source: "Employment contract" },
    { key: "date_joined", name: "Starting date", badge: "JOIN", source: "Employee record" },
    { key: "date_left", name: "Leaving date", badge: "LEFT", source: "Employee record" },
    { key: "period", name: "Pay period", badge: "PER", source: "Payslip period" },
    { key: "date_from", name: "Period start", badge: "FROM", source: "Payslip period" },
    { key: "date_to", name: "Period end", badge: "TO", source: "Payslip period" },
    { key: "month", name: "Month number", badge: "MM", source: "Payslip period" },
    { key: "month_name", name: "Month name", badge: "MONTH", source: "Payslip period" },
    { key: "month_name_en", name: "Month name (English)", badge: "MONTH", source: "Payslip period" },
    { key: "year", name: "Year", badge: "YYYY", source: "Payslip period" },
    { key: "company_name", name: "Company name", badge: "CO", source: "Company record" },
];
const PS_META_KEYS = PS_META_FIELDS.map((f) => f.key);
const PS_META_TOKEN_RE = () => new RegExp(`\\{\\{pb_meta:(${PS_META_KEYS.join("|")})\\}\\}`, "g");
const CAT_COLOR = { info: "#0E7490", earn: "#4F46E5", ded: "#B45309", employer: "#7C3AED", total: "#059669", people: "#64748B" };
// SPOTLIGHT — the three arrow meanings on the Cards view (same values as
// --cyan / --i / --pink in studio.scss; SVG attributes cannot read CSS vars)
const ARROW_IN = "#0E7490", ARROW_SELF = "#5A4BB0", ARROW_OUT = "#DB2777";

// COLROLES P2 — the role vocabulary moved DOWN to `mapping/mapping_roles.js` in
// JOURNEY J1, because the mapping board's lane chips need it too and they now
// live in the full-screen host, which has no business importing this module. One
// list, three readers (this outline, the grid's lens, the chips).
const OPSYM = { "+": "+", "-": "−", "*": "×", "/": "÷", "^": "^" };


// W18 (D-F2) — keyboard-shortcut registry for the shortcuts overlay. The GRID rows
// are a static table living in this ONE file, right next to `paletteCommands` and
// `_setupCommandLayer` (which register the actual hotkeys), so W99 and W18 can never
// drift apart — one file to update. The "Command layer" section is derived from
// `paletteCommands` labels in `shortcutSections` (a binding-per-row), keeping the
// ⌘F row honest against the real Find command.
const SHORTCUT_GRID = [
    { title: _t("Grid navigation"), rows: [
        { keys: ["←", "↑", "→", "↓"], label: _t("Move between cells") },
        { keys: ["Tab"], label: _t("Next column · Shift+Tab for previous") },
        { keys: ["Shift", "←/→"], label: _t("Extend the column selection") },
        { keys: ["Enter"], label: _t("Edit the focused formula cell") },
        { keys: ["F2"], label: _t("Edit the focused formula cell") },
    ] },
    { title: _t("Grid editing"), rows: [
        { keys: ["A–Z", "0–9"], label: _t("Start typing to edit a formula cell") },
        { keys: ["Enter"], label: _t("Save the edit") },
        { keys: ["Esc"], label: _t("Cancel the edit · clear selection") },
        { keys: ["Ctrl", "Z"], label: _t("Undo the last saved formula") },
    ] },
    { title: _t("Drag-fill"), rows: [
        { keys: ["Enter"], label: _t("Confirm the proposed fill") },
        { keys: ["Esc"], label: _t("Cancel the fill") },
    ] },
];

// Searchable many2one combobox (substring filter on name+code+col, keyboard nav).
// Menu is position:fixed so it escapes the .pbcfg scroll-container clipping.

export class PbFormulaStudio extends Component {
    static template = "pb_formula_studio.PbFormulaStudio";
    static components = { GridStudio, FindReplace, CommandPalette, HoverCard, HubBackChip, DocDrop, PayslipDocumentDesigner };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.notif = useService("notification");
        this.action = useService("action");
        this.dialog = useService("dialog");
        this.overlay = useService("overlay");
        // Read ONCE, from props, never written back — the arrival protocol's
        // rule since Cycle 1. Null unless a caller passed `pb_back`.
        this.back = hubBack(this.props);
        this.state = useState({
            loaded: false,
            empty: false,
            canEdit: true,
            // Approval Matrix P4 — what the business published for changing
            // this scheme; null until the first load answers.
            schemeRoute: null,
            view: "cards",
            config: {},
            configs: [],
            // Command Center — visual tool launcher ("Tools" button / ⌘K)
            cmdOpen: false, cmdQuery: "", cmdActive: 0,
            components: [],
            componentQuery: "",
            samples: [],
            scenarios: [],              // F14 — what-if overlays per component
            preview: { sample_id: false, values: {} },
            // RD46 — preview the formulas against a REAL person. `auditMode`
            // means we arrived from a payslip to explain a payment, so the
            // formulas are locked; the picker on its own does NOT lock them,
            // because trying a change against a real case is the point.
            personPicker: false,        // false | "runs" | "people"
            personRuns: [],
            personRunId: false,
            personPeople: [],
            personBusy: false,
            personPayslipId: false,
            personAnon: false,
            auditMode: false,
            // dependency-graph payload from get_intelligence (Feature 1); the
            // grid-highlight primitives (Feature 2) walk state.graph.edges.
            graph: { nodes: [], edges: [], execution_order: [], unused: [], cycles: [] },
            insightsOpen: false,        // T1.4: downstream list expander
            cycleHighlight: [],         // T1.6: cols to flash in the outline
            selectedId: null,
            arrowsOn: true,
            formulaShort: false,
            flowOpen: false,
            flowStack: [],
            flowZoom: null,
            aiOpen: false,
            aiMsgs: [],
            aiProposal: null,
            aiLlm: false,
            // T5.3 — Explain modal (progressive: deterministic floor first, LLM replaces)
            explainOpen: false,
            explainLang: "en",
            explainText: "",
            explainSource: "deterministic",
            explainBusy: false,
            // F7 — version history rail
            historyOpen: false,
            historyBusy: false,
            historyData: null,       // {code, name, config_name, current, versions:[]}
            historyDiffSeq: null,    // which version's diff-vs-current is expanded
            historyDiffRuns: null,
            // F8 — simulate-before-activate
            simOpen: false,
            simBusy: false,
            simProgress: 0,          // 0..100 during the chunked drive
            simResult: null,         // folded distribution payload
            simId: null,
            // F13 — Problems rail + lint + rename-refactor
            probOpen: false,
            probData: null,          // {ok, count, counts, problems:[]}
            probBusy: false,
            simplifyData: null,      // W54 — {ok, suggestions:[]}
            simplifyBusy: null,      // rule_id currently applying
            renameId: null,          // rule being renamed inline on the card
            renameVal: "",
            renameBusy: false,
            renameErr: "",
            // F11 — rate (bracket) tables
            rateTables: [],
            ratesOpen: false,
            rateEdit: null,          // {id, code, name, note, brackets:[{lower, rate}]}
            rateBusy: false,
            rateErr: "",
            ratePreviewIncome: 40000000,
            ratePreview: null,       // {value, result, compiled}
            // COLROLES P4 — reclassification review. `rows` carry an `accept` flag
            // that only ever leaves this object as a list of ids to write.
            reclassOpen: false,
            reclassBusy: false,
            reclassData: null,       // {rows:[{id,code,name,from,to,tier,reason,accept}], counts, error}
            // JOURNEY J1 — the mapping OVERLAY is gone. It mounted the same
            // `MappingCanvas` as the full-screen surface and neither shell was a
            // superset of the other, so the board a user met depended on the door
            // they came through. The full-screen host absorbed everything this one
            // had (the Employee/Contract toolkit, the reconciliation dialog,
            // template save/delete) and `openMapping` is now a DOOR into it,
            // pre-scoped to the scheme on screen. Nothing about the mapping board
            // lives in this component any more — which is why there is no
            // `map*`/`rcn*`/`tmpl*` state left here.
            // F9 — payslip studio
            psOpen: false,
            psBusy: false,
            psData: null,            // {ok, config, sections, tray, samples, sample_id, colors, can_edit}
            psLang: "en",            // en | vi label lens
            psDragId: null,          // rule id currently dragged
            psOverComp: null,        // rule id being hovered during a drag (insert-before)
            psOverZone: null,        // section id or 'tray' currently hovered
            psEditSec: null,         // section id whose title is inline-editing
            psThemeOpen: false,      // W73 — theme panel open
            psLogoV: 0,              // W73 — logo cache-buster (bumped on upload/clear)
            psImportOpen: false,     // uploaded payslip → reviewed layout draft
            psImportBusy: false,
            psImportDraft: null,
            psImportError: "",
            psImportApplyTheme: true,
            psImportApplyContent: true,
            psImportApplyLayout: true,
            psDeleteOpen: false,     // guarded removal of imported / section template
            psDeleteKind: null,      // imported | section
            psDeleteBusy: false,
            psRichOpen: false,       // header / section / footer rich-content editor
            psDocumentOpen: false,
            psRichTarget: null,
            psRichTitle: "",
            psRichDraft: "",
            psRichBusy: false,
            psRichQuery: "",
            psRichMode: "both",     // label | value | both
            psRichUsedIds: [],
            psRichUsedMetaKeys: [],
            psRichTableActive: false,
            psRichTableLabel: "",
            psRichBorderScope: "table", // table | cell
            psRichImageBusy: false,
            // F12 — raw-Excel mode on the card (per-user preference)
            rawMode: (typeof localStorage !== "undefined" && localStorage.getItem("pbfs_raw_mode") === "1"),
            // COLROLES P2 — the lens. 'payroll' shows only the columns that make
            // pay; 'all' shows everything. Default 'payroll' when the key is absent,
            // so a first visit lands on the decluttered view. Persisted per user
            // (a preference, not per-config state).
            lens: (typeof localStorage !== "undefined" && localStorage.getItem("pbfs_lens") === "all") ? "all" : "payroll",
            // SPOTLIGHT (owner decision 2026-10-11) — how the two side lists
            // treat components unrelated to the selected one.
            //   'all'     : every row stays, unrelated rows fade (Spotlight)
            //   'related' : only the rows that feed or use the selection show;
            //               the rest fold behind one "Show the other N" line
            // Per-user preference, like the lens. Default Spotlight.
            focus: (typeof localStorage !== "undefined" && localStorage.getItem("pbfs_focus") === "related") ? "related" : "all",
            // the two fold-outs under 'related' — never persisted, re-fold on every visit
            focusMore: { ol: false, tp: false },
            // Expansion of the tucked-away People & data row under the Payroll lens.
            // Deliberately NOT persisted: it re-collapses every visit so the sidebar
            // opens quiet, and expanding it is a cheap, obvious gesture.
            peopleOpen: false,
            rawBuffer: "",
            rawFor: null,            // component id the current buffer belongs to
            rawValid: null,          // {valid, message} from validate_formula_live
            rawDirty: false,
            rawBusy: false,
            // B3 — release bundles + sign-off
            releaseOpen: false,
            releaseBusy: false,
            releaseTab: "pending",
            releaseData: null,
            releaseNarrative: "",
            releaseList: [],
            releaseDetail: null,
            releaseExpandId: null,
            releaseLatestId: false,
            // W86 — one-action rollback (revert the latest release)
            rollbackOpen: false,
            rollbackBusy: false,
            rollbackData: null,        // rollback_preview payload
            rollbackConfirm: "",       // typed release-name confirmation
            rollbackSimBusy: false,
            rollbackSimProgress: 0,
            rollbackSimResult: null,
            rollbackSimId: null,
            rollbackApplying: false,
            // B4 — legislation packs
            legisOpen: false,
            legisBusy: false,
            legisPacks: [],
            legisCanEdit: false,
            legisSel: null,
            legisDetail: null,
            legisCoverage: null,
            legisApplying: false,
            // B2 — config branches
            branchOpen: false,
            branchBusy: false,
            branchData: null,
            branchDiff: null,
            branchExpandId: null,
            branchNewName: "",
            branchNewNote: "",
            branchCreating: false,
            // B5 — scheme variants
            variantOpen: false,
            variantBusy: false,
            variantData: null,
            variantDiff: null,
            variantExpandId: null,
            variantNewName: "",
            variantCreating: false,
            variantSyncing: false,
            // B7 — client review shares
            shareOpen: false,
            shareBusy: false,
            shareData: null,
            shareNewClient: "",
            shareNewRelease: false,
            shareCreating: false,
            shareCopied: null,
            // B9 — dependency map (full-screen graph navigation)
            depOpen: false,
            depNodes: [],
            depEdges: [],
            depFocus: null,
            depHidden: [],
            depCritical: [],
            depCriticalOn: false,
            depZoom: 1,
            depPan: { x: 0, y: 0 },
            depDragging: false,
            // B8 — what-if sliders + cost projection
            whatifOpen: false,
            whatifBusy: false,
            whatifData: null,        // {components, currency}
            whatifTarget: null,      // selected constant code
            whatifBase: 0,           // its current value
            whatifMult: 1,           // slider 0..2 (×)
            whatifResult: null,      // sim result (sampled or full)
            whatifHeadlineName: "",
            // B1 — execution replay
            replayOpen: false,
            replayBusy: false,
            replayData: null,        // {seeded, steps, config, samples, sample_id}
            replayStep: -1,          // -1 = only inputs seeded; k = steps[0..k] computed
            replayPlaying: false,
            // F15 — comments & annotations
            notesOpen: false,
            notesBusy: false,
            notesData: null,         // {ok, notes:[], open_reviews}
            noteDraft: "",
            noteReview: false,
            aiModel: "",
            wizardOpen: false,
            wizardStep: 1,
            wizardForm: { name: "", country_code: "VN", cycle_type: "regular", template: "vn_standard" },
            wizardTemplates: [],
            wizardBusy: false,
            configPickerOpen: false,
            // Config Switcher — WOW gallery selector + health board
            // (supersedes both the old dropdown AND the Bureau cockpit)
            configSwitcherOpen: false,
            csBoard: null,       // {cards, can_edit, company} from bureau_board
            csBusy: false,
            csCloningId: null,
            csQuery: "",
            csCountry: "",
            csState: "", csHistory: false,
            csCycle: "",
            csDivision: "",
            csSort: "attention",   // attention | recent | name | health
            confirmDel: null,
            // responsive header: Tools ▾ overflow (visible ≤1280 via CSS)
            moreOpen: false,
            // grid workbench: slide-in drawers over the full-width spreadsheet
            outlineDrawer: false,
            outlineCollapsed: false,
            previewCollapsed: false,
            outlineWidth: 320,
            previewWidth: 360,
            workspaceWidth: 0,
            previewDrawer: false,
            // header: the lifecycle menu on the state chip
            stateMenuOpen: false,
            // The status + meta payload the Health tab reads. The five-sub-tab
            // settings panel that used to own it is gone (SCHEMECTX P3).
            settings: null,
            // WDGAP W2-F — "Tax year starts in" on the Health tab: a change
            // waiting for the "finished payslips are not changed" answer.
            taxYearBusy: false,
            taxYearPending: null,
            // W97 — period comparison view (state.view === 'compare')
            cmpRuns: [],
            cmpA: null,
            cmpB: null,
            cmpCurrency: "",
            cmpBusy: false,
            cmpProgress: 0,
            cmpResult: null,
            cmpId: null,
            cmpSort: "delta",
            cmpSortDir: -1,
            cmpMoversOpen: false,
            // W48 — payrun anomaly narration over the compare fold
            cmpNarrate: null,        // {blocks, source, lang}
            cmpNarrateBusy: false,
            cmpNarrateLang: "en",
            // W95 (WP-H) — budget-vs-actual mode of the compare view
            cmpMode: "period",        // "period" | "budget"
            budgets: [],              // budgets for the picked config
            budgetSel: null,          // chosen budget id (side A in budget mode)
            budgetCanEdit: false,
            budgetEditOpen: false,
            budgetEdit: null,         // {id,name,period_label,note,rows[],orphans[]}
            budgetBusy: false,
            budgetSeedRun: null,      // run id chosen in the seed-from-run picker
            // W98 (WP-H) — offer calculator overlay
            offerOpen: false,
            offerInputs: [],          // [{code,col,name,value}]
            offerSamples: [],
            offerResult: null,        // {rows, net_code, net_value, subtotals}
            offerCurrency: "",
            offerBusy: false,
            // W82 — tests-on-save chip: the verdict from the last save RPC
            // ({has_tests,total,passed,failed,pending,failures:[]}), cleared on
            // config switch. null = no save yet this session.
            tests: null,
            testsFailOpen: false,        // failures popover under the chip
            // test & validate workbench
            test: { samples: [], inputComponents: [], currency: "" },
            testSampleId: null,
            testDetail: null,
            // W83 — coverage strip payload {pct, asserted, exercised, untested, orphan_inputs}
            testCoverage: null,
            coverageOpen: false,   // expandable untested list
            testGenOpen: false,
            // W84 — Generate dropdown sub-panels: null | 'boundary' | 'ai'
            genMode: null,
            boundaryCands: null,   // {candidates, reachable, unreachable}
            boundaryPicks: [],     // selected candidate keys
            boundaryBase: null,    // base sample id to clone inputs from
            boundaryBusy: false,
            boundaryResult: null,  // {created, skipped, capped}
            // W49 — AI-proposed profiles
            aiProps: null,         // accepted proposals [{name, inputs, rationale}]
            aiPicks: [],           // selected proposal indices
            aiRejected: [],        // [{name, reason}]
            aiBusy: false,
            aiError: "",
            testInputsOpen: true,
            randomCount: 3,
            randomMin: 5000000,
            randomMax: 50000000,
            testBusy: false,
            // inline component editor
            editMode: false,
            editScope: "simple",
            editId: null,
            draft: {},
            editBusy: false,
            liveValid: null,
            // WDGAP PR-A — the one function list (server table), and whether
            // the editor shows all of it or only the everyday ones.
            fnList: [],
            fnAllOpen: false,
            editError: "",
            labelsMsg: "",
            advOpen: false,
            fieldMeta: {},
            // WP-A — Studio Command Layer
            findOpen: false,        // W14 find & replace drawer
            paletteOpen: false,     // W99 command palette
            hoverCard: null,        // W100 hover card: {compId, x, y} | null
            // WP-F · W18 — keyboard-shortcuts overlay
            shortcutsOpen: false,
            // WP-F · W4 — pinned sample rows (client-session only; cleared on config
            // switch). `pinnedSamples` holds up to 2 extra sample ids (never the
            // active one, D-F4); `previewExtra` caches their computed value maps.
            pinnedSamples: [],
            previewExtra: {},
            // WP-F · W8 — collapse-by-category fold state {catKey: true}. Client-only
            // (D-F5); cleared on config switch. The grid owns the fold pipeline; the
            // parent just holds the flag map and relays toggles.
            folds: {},
            // WP-F · W104 — snippet library. Loaded once per load(); insertion +
            // ${CODE} resolution happen in the grid (D-F8).
            snippets: [],
            pendingSnippet: null,   // snippet id queued by the palette for the grid to insert
            snipManageOpen: false,  // manage-snippets scrim (managers only)
            snipEdit: null,         // {id, name, category, body, description} being edited | null
            snipBusy: false,
        });
        this.formulaRef = useRef("formulaInput");
        this.testFileRef = useRef("testFile");
        this.workRef = useRef("work");
        this.rawEditorRef = useRef("rawEditor");
        this.depCanvasRef = useRef("depCanvas");
        this._rawNeedsSeed = false;
        this._psRichNeedsSeed = false;
        this._psRichNativeRemoveClick = (ev) => this._psRichRemoveTokenFromEvent(ev);
        this._psRichNativeRemoveImageClick = (ev) => this._psRichRemoveImageFromEvent(ev);
        this._liveTimer = null;
        this._offerTimer = null;   // W98 — debounced offer recompute
        this._offerToken = 0;      // monotonic supersede token (C8)
        // Tools ▾ closes on any outside click; Esc closes the grid drawers.
        // Esc goes through the hotkey service — a plain window keydown listener
        // never fires because the service intercepts Escape at capture phase.
        useExternalListener(window, "mousedown", (ev) => {
            if (this.state.moreOpen && !ev.target.closest(".pbfs-more")) {
                this.state.moreOpen = false;
            }
            // W82 — the test-failures popover closes on any outside click.
            if (this.state.testsFailOpen && !ev.target.closest(".pbfs-testchip-wrap")) {
                this.state.testsFailOpen = false;
            }
            if (this.state.stateMenuOpen && !ev.target.closest(".pbfs-statewrap")) {
                this.state.stateMenuOpen = false;
            }
        });
        useHotkey("escape", () => {
            if (this.state.shortcutsOpen) {          // W18 — front of the Escape ladder (D-F1)
                this.state.shortcutsOpen = false;
            } else if (this.state.cmdOpen) {          // Command Center overlay
                this.closeCommand();
            } else if (this.state.offerOpen) {        // W98 — offer calculator overlay
                this.closeOfferCalc();
            } else if (this.state.budgetEditOpen) {  // W95 — budget editor overlay
                this.closeBudgetEditor();
            } else if (this.state.snipManageOpen) {  // W104 — manage-snippets overlay
                this.closeSnipManage();
            } else if (this.state.paletteOpen) {
                this.state.paletteOpen = false;
            } else if (this.state.findOpen) {
                this.state.findOpen = false;
            } else if (this.state.testsFailOpen) {
                this.state.testsFailOpen = false;
            } else if (this.state.outlineDrawer || this.state.previewDrawer) {
                this.closeDrawers();
            } else if (this.state.moreOpen) {
                this.state.moreOpen = false;
            } else if (this.state.stateMenuOpen) {
                this.state.stateMenuOpen = false;
            }
        }, { global: true, bypassEditableProtection: false });
        // Command Center — autofocus its search box whenever it opens
        this.cmdInputRef = useRef("cmdInput");
        useEffect(() => {
            if (this.state.cmdOpen && this.cmdInputRef.el) this.cmdInputRef.el.focus();
        }, () => [this.state.cmdOpen]);
        this._setupCommandLayer();   // WP-A: ⌘K palette, ⌘F find, hover-card listeners
        onWillStart(async () => {
            const a = this.props.action || {};
            const cfgId = (a.params && a.params.config_id) || (a.context && a.context.config_id);
            const openWiz = (a.params && a.params.open_wizard) || (a.context && a.context.open_wizard);
            // Load the requested scheme first. Loading the company's default
            // before following an explicit link wastes a full set of RPCs.
            if ((a.params && a.params.pbfs_readonly)
                || (a.context && a.context.pbfs_readonly)) {
                this.state.auditMode = true;
                this.state.canEdit = false;
            }
            await this.loadInitial(cfgId, openWiz);
            try {
                const s = await this.orm.call("pb.formula.studio", "ai_status", []);
                this.state.aiLlm = s.llm; this.state.aiModel = s.model;
            } catch (e) { /* non-fatal */ }
            // arriving from the native list's "New" → jump straight into the guided wizard
            if ((a.params && a.params.open_wizard) || (a.context && a.context.open_wizard)) {
                await this.openWizard();
            }
            // arriving from a config row → open that config's Settings surface
            // COLROLES P4 — arriving from an import that produced people columns:
            // open the structure AND its people-mapping board, which is the next
            // thing that has to happen and the thing nobody ever found on their own.
            const peopleSignal = (a.params && a.params.pbfs_open_people_mapping)
                || (a.context && a.context.pbfs_open_people_mapping);
            // RD46 — arriving from a payslip's "Show the calculation": load that
            // person's numbers and lock the formulas. Read BEFORE the config
            // branch below so `load()` sees `auditMode` and computes `canEdit`
            // with it (the flag is set before the initial load above).
            const slipId = (a.params && a.params.pbfs_preview_payslip_id)
                || (a.context && a.context.pbfs_preview_payslip_id);
            if (cfgId) {
                if (!this.state.config || this.state.config.id !== cfgId) await this.load(cfgId);
                if ((a.params && a.params.open_settings) || (a.context && a.context.open_settings)) {
                    await this.openSettings();
                }
                const ruleId = Number(a.params?.pbpb_show_component);
                if (ruleId && this.state.components.some(component => component.id === ruleId)) {
                    this.state.view = "cards";
                    this.selectComponent(ruleId);
                }
                if (peopleSignal && this.state.config) this.openMapping("employee");
                // BLUEPRINT B4 — arriving from the guided setup's Connect step:
                // open the payslip designer straight away on this scheme, and
                // remember the door we came through so closing the designer
                // walks back through it (see `closePayslip`). Read from params
                // OR context, like every other arrival key here.
                const psSignal = (a.params && a.params.pbfs_open_payslip)
                    || (a.context && a.context.pbfs_open_payslip);
                if (psSignal && this.state.config) {
                    this._psBack = hubBack(this.props);
                    await this.openPayslip();
                }
                if (slipId && this.state.config) {
                    await this.pickPerson(slipId);
                    this.state.previewDrawer = true;   // the panel IS the answer
                }
            } else if (!openWiz && !this.state.empty) {
                // Fresh entry (left-menu "Formula Engine" / dashboard) with no target
                // config → land on the Payroll-configurations picker so the user
                // chooses which scheme to open. Skip the option for the wizard flow
                // and when there are no configs yet (the build panel shows instead).
                this.openConfigSwitcher();
            }
            // BLUEPRINT B1 — `open_switcher` says "land on the Payroll
            // configurations picker", and it has to work even when a config is
            // already loaded: the guided setup's back chip returns HERE, and a
            // chip labelled "Payroll configurations" that lands on a grid is a
            // chip that lied. Read last so it wins over the branches above.
            if ((a.params && a.params.open_switcher) || (a.context && a.context.open_switcher)) {
                this.openConfigSwitcher();
            }
        });
        onMounted(() => { this._bindArrowEvents(); this._observeWorkspace(); this.redrawArrows(); });
        // Clear every pending debounce/open timer on unmount so a fired callback
        // never sets state on a destroyed component (W100 review finding — the
        // 350 ms hover-open timer was the reported case, but none of the studio's
        // debounce timers were being cleared).
        onWillUnmount(() => {
            this._arrowsDestroyed = true;
            cancelAnimationFrame(this._arrowFrame);
            if (this._workObserver) this._workObserver.disconnect();
            for (const remove of this._arrowListeners || []) remove();
            for (const t of [this._hoverTimer, this._rawTimer, this._replayTimer,
                this._whatifTimer, this._liveTimer, this._testTimer, this._rateTimer]) {
                clearTimeout(t);
            }
        });
        onPatched(() => {
            this._bindArrowEvents();
            this._observeWorkspace();
            this.redrawArrows();
            // F12 — seed the raw textarea imperatively (uncontrolled, so the caret
            // never jumps mid-edit); only when a re-seed was requested.
            if (this._rawNeedsSeed && this.rawEditorRef.el) {
                this.rawEditorRef.el.value = this.state.rawBuffer;
                this._rawNeedsSeed = false;
            }
            // The contenteditable document is intentionally browser-owned.
            // Updating the reactive Used badges can nevertheless make OWL
            // reconcile its nominally empty editor node. Restore the captured
            // draft only when that reconciliation changed the live DOM; when it
            // did not, leave the nodes and current caret completely untouched.
            if (this._psRichNeedsSeed && this.state.psRichOpen) {
                const richEditor = this._psRichEditor();
                if (richEditor && richEditor.innerHTML !== this.state.psRichDraft) {
                    richEditor.innerHTML = this.state.psRichDraft || "";
                    this._psRichRange = null;
                    this._psRichCellEl = null;
                }
                if (richEditor) {
                    this._psRichDecorateImages(richEditor);
                    this._psRichBindTokenControls(richEditor);
                    this._psRichRestoreSelectedImage(richEditor);
                }
                this._psRichNeedsSeed = false;
            }
            requestAnimationFrame(() => { this.applyZoom(); this.applyInlineFit(); });
        });
    }

    async loadInitial(configId, openWizard) {
        if (configId || openWizard) {
            return this.load(configId);
        }
        // A menu entry lands on the configuration picker. Fetching the default
        // scheme's components, sample calculation and graph behind that picker
        // made every visit pay for a payroll the reader had not chosen.
        this.state.configSwitcherOpen = true;
        await this._loadCsBoard();
        this.state.canEdit = !!this.state.csBoard.can_edit && !this.state.auditMode;
        if (this.state.csBoard.ok && !this.state.csBoard.cards.length) {
            this.state.empty = true;
            this.state.loaded = true;
            this.state.configSwitcherOpen = false;
        }
    }

    async load(configId) {
        // W82 — drop a stale test verdict when the user switches to another
        // config; a reload of the SAME config (after a save) keeps the chip.
        const prevCfgId = this.state.config && this.state.config.id;
        const wasLoaded = this.state.loaded;
        // The picker closes before the RPC returns. Cover the previous scheme
        // with the existing loading view until ALL of the new scheme is ready,
        // including its dependency graph and health data. Same-scheme saves
        // retain their current view.
        if (configId && configId !== prevCfgId) this.state.loaded = false;
        let d;
        try {
            d = await this.orm.call("pb.formula.studio", "get_studio_data", [configId || false]);
        } catch (e) {
            this.state.loaded = wasLoaded;
            throw e;
        }
        this.state.empty = d.empty;
        this.state.configs = d.configs || [];
        // RD46 — audit mode reuses the SAME flag a read-only Formula User
        // lands with, rather than a second lock that would have to be kept in
        // step with the first.
        this.state.canEdit = d.can_edit !== false && !this.state.auditMode;
        if (d.empty) { this.state.loaded = true; return; }
        if (prevCfgId && d.config && prevCfgId !== d.config.id) {
            this.state.tests = null;
            this.state.testsFailOpen = false;
            this.state.pinnedSamples = [];   // W4 — pins are per-config, client-session only
            this.state.previewExtra = {};
            this.state.folds = {};           // W8 — folds are per-config, client-session only
            this.state.peopleOpen = false;   // COLROLES — a new structure opens quiet
            // WDGAP W2-F — the Health tab's status and tax year belong to the
            // scheme they were read for; another scheme reads its own.
            this.state.settings = null;
            this.state.taxYearPending = null;
        }
        this.state.config = d.config;
        if (!this.state.settings && this.state.view === "health") {
            this.loadSettings();
        }
        // Approval Matrix P4 — what the business published for changing THIS
        // scheme, so the buttons can say what pressing them will actually do.
        // Never awaited into the critical path: a studio that would not open
        // because the approval set-up could not be read would be a worse
        // screen than one whose buttons read "Activate" for a second.
        this.orm.call("pb.formula.studio", "scheme_route", [d.config.id])
            .then((route) => { this.state.schemeRoute = route || null; })
            .catch(() => { this.state.schemeRoute = null; });
        this.state.components = d.components;
        this.state.samples = d.samples;
        this.state.scenarios = d.scenarios || [];
        this.state.rateTables = d.rate_tables || [];
        this.state.preview = d.preview || { sample_id: false, values: {} };
        if (d.field_meta) this.state.fieldMeta = d.field_meta;
        if (!this.state.selectedId || !d.components.some(c => c.id === this.state.selectedId)) {
            const firstFormula = d.components.find(c => c.type === "formula") || d.components[0];
            this.state.selectedId = firstFormula ? firstFormula.id : null;
        }
        // Dependency graph in a second call — keeps get_studio_data untouched and
        // the client BFS helpers (upstreamOf/downstreamOf) run off state.graph.edges.
        try {
            this.state.graph = await this.orm.call("pb.formula.studio", "get_intelligence", [d.config.id]);
        } catch (e) {
            this.state.graph = { nodes: [], edges: [], execution_order: [], unused: [], cycles: [] };
        }
        this.state.cycleHighlight = [];
        // F13 — problems tally in a third call (pure metadata; feeds the
        // toolbar badge and the Problems rail). Non-fatal if it fails.
        try {
            this.state.probData = await this.orm.call("pb.formula.studio", "get_problems", [d.config.id]);
        } catch (e) {
            this.state.probData = null;
        }
        // W104 — snippet library (global; company-scoped server-side). Non-fatal.
        try {
            this.state.snippets = await this.orm.call("pb.formula.studio", "list_snippets", []);
        } catch (e) {
            this.state.snippets = [];
        }
        // WDGAP PR-A — every function a formula can use, from the engine's one
        // table (never a second hand-kept list). Once per session; non-fatal.
        if (!this.state.fnList.length) {
            try {
                this.state.fnList = await this.orm.call("hr.formula.rule", "pb_formula_functions", []);
            } catch (e) {
                this.state.fnList = [];
            }
        }
        this.state.loaded = true;
    }

    // ---- dependency-graph BFS (pure; over state.graph.edges [fromCol,toCol]) ----
    // edges point in data-flow direction (dependency -> consumer), so a column's
    // upstream = follow edges backward, downstream = follow edges forward.
    _bfsGraph(startCol, dir) {
        const edges = (this.state.graph && this.state.graph.edges) || [];
        const seen = new Set();
        const queue = [startCol];
        const out = [];
        while (queue.length) {
            const cur = queue.shift();
            for (const e of edges) {
                const from = e[0], to = e[1];
                let next = null;
                if (dir === "down" && from === cur) next = to;
                else if (dir === "up" && to === cur) next = from;
                if (next && next !== startCol && !seen.has(next)) {
                    seen.add(next);
                    out.push(next);
                    queue.push(next);
                }
            }
        }
        return out;
    }
    // transitive inputs feeding `col`
    upstreamOf(col) { return this._bfsGraph(col, "up"); }
    // transitive dependents fed by `col`
    downstreamOf(col) { return this._bfsGraph(col, "down"); }

    // ---- Feature 1 intelligence: derived views over state.graph ----------
    _colsToComps(cols) {
        return cols.map(col => this.byCol(col)).filter(Boolean)
            .sort((a, b) => this.colToNum(a.col) - this.colToNum(b.col));
    }
    // T1.4 — impact of the selected component (client BFS; instant, no RPC).
    get selectedImpact() {
        const c = this.selected;
        if (!c) return { down: [], payvis: [], up: [] };
        const down = this._colsToComps(this.downstreamOf(c.col));
        return {
            down,
            payvis: down.filter(x => x.appears_on_payslip),
            up: this._colsToComps(this.upstreamOf(c.col)),
        };
    }
    toggleInsights() { this.state.insightsOpen = !this.state.insightsOpen; }

    // T1.5 — execution order + unused panels (map graph cols -> live components).
    get execOrderItems() {
        return (this.state.graph.execution_order || []).map(col => {
            const c = this.byCol(col);
            return c ? { id: c.id, col, name: c.name, is_valid: c.is_valid }
                     : { id: "x" + col, col, name: col, is_valid: true };
        });
    }
    get unusedItems() {
        return (this.state.graph.unused || [])
            .map(col => { const c = this.byCol(col); return c ? { id: c.id, col, name: c.name, type: c.type } : null; })
            .filter(Boolean);
    }

    // T1.6 — circular-reference explainer (cycles come from get_intelligence).
    get graphCycles() { return this.state.graph.cycles || []; }
    // the cycle the selected component participates in, or null
    get selectedCycle() {
        const c = this.selected;
        if (!c) return null;
        return this.graphCycles.find(cy => (cy.cols || []).includes(c.col)) || null;
    }
    // ---- W82 — tests-on-save chip -----------------------------------------
    // Fold a save RPC's `tests` payload into state; toast (danger) when tests
    // NEWLY fail (were clean/absent before, or the failure count grew). Called
    // AFTER load() so the config reload can't wipe the fresh verdict.
    _applyTests(tests) {
        if (!tests) return;
        const prev = this._lastTests || null;
        this.state.tests = tests;
        this._lastTests = tests;
        if (tests.has_tests && tests.failed > 0) {
            const wasClean = !prev || !prev.has_tests || !prev.failed;
            const grew = prev && prev.failed !== undefined && tests.failed > prev.failed;
            if (wasClean || grew) {
                const f = (tests.failures && tests.failures[0]) || null;
                const detail = f ? _t(" — %(sample)s: %(code)s", { sample: f.sample, code: f.code }) : "";
                this.notif.add(
                    _t("%(count)s sample tests failing%(detail)s", { count: tests.failed, detail }),
                    { type: "danger", title: _t("Tests failing") });
            }
        }
    }
    // Chip descriptor for the toolbar (null when no tests exist on this config).
    get testChip() {
        const t = this.state.tests;
        if (!t || !t.has_tests) return null;
        const kind = t.failed > 0 ? "fail" : "pass";
        return { kind, label: `${t.passed}/${t.total}`, failed: t.failed,
                 passed: t.passed, total: t.total };
    }
    toggleTestsFail() {
        const t = this.state.tests;
        if (!t || !t.failed) { this.openTests(); return; }
        this.state.testsFailOpen = !this.state.testsFailOpen;
    }
    // Jump from a failing chip/row into the Tests workbench for that sample.
    async openTestsFailure(sampleId) {
        this.state.testsFailOpen = false;
        await this.openTest();          // loads the Tests workbench + sets the view
        if (sampleId) this.state.testSampleId = sampleId;
    }
    async openTests() { this.state.testsFailOpen = false; await this.openTest(); }

    // ---- Grid Studio callbacks (T2.2/T2.3): save a formula and live-validate ----
    // Mirrors the inline editor's round-trip: save_formula → reload → recompute
    // the preview for the CURRENTLY selected sample (load() only computes sample[0]).
    async gridSaveFormula(ruleId, formula) {
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        const r = await this.orm.call("pb.formula.studio", "save_formula", [ruleId, formula]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not save formula"), { type: "warning" }); return; }
        await this.load(cfgId);
        this._applyTests(r.tests);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4 — keep pinned sample rows in sync
    }
    async gridValidateLive(formula, excludeRuleId) {
        try {
            return await this.orm.call("pb.formula.studio", "validate_formula_live",
                [this.state.config.id, formula, excludeRuleId]);
        } catch (e) { return { valid: true, message: "" }; }
    }
    async gridBulkUpdate(ruleIds, vals) {
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        try {
            const r = await this.orm.call("pb.formula.studio", "bulk_update_components", [ruleIds, vals]);
            if (r && r.ok === false) { this.notif.add(r.msg || _t("Bulk update failed"), { type: "warning" }); return; }
            this.notif.add(_t("Updated %(count)s components", { count: (r && r.updated) || ruleIds.length }), { type: "success" });
        } catch (e) {
            this.notif.add(_t("Bulk update failed"), { type: "warning" });
            return;
        }
        await this.load(cfgId);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4
    }
    async gridTranslateFormula(ruleId, targetCols) {
        try { return await this.orm.call("pb.formula.studio", "translate_formula", [ruleId, targetCols]); }
        catch (e) { return []; }
    }
    // F111 — display-only reorder (letters frozen); refresh from the server so
    // the grid re-sorts by the new sequence.
    async gridReorder(dragId, beforeId) {
        if (this._lockedNotice()) return;
        const cfgId = this.state.config.id;
        try {
            const r = await this.orm.call("pb.formula.studio", "reorder_component", [cfgId, dragId, beforeId || false]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Reorder failed"), { type: "warning" }); return; }
        } catch (e) { this.notif.add(_t("Reorder failed"), { type: "danger" }); return; }
        await this.load(cfgId);
    }
    async gridGroupByCategory() {
        if (this._lockedNotice()) return;
        const cfgId = this.state.config.id;
        try {
            const d = await this.orm.call("pb.formula.studio", "group_columns_by_category", [cfgId]);
            if (d && d.ok === false) { this.notif.add(_t("Grouping failed"), { type: "warning" }); return; }
            this.notif.add(_t("Columns grouped by category"), { type: "success" });
        } catch (e) { this.notif.add(_t("Grouping failed"), { type: "danger" }); return; }
        await this.load(cfgId);
    }
    async gridBulkSaveFormulas(items) {
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        let r;
        try {
            r = await this.orm.call("pb.formula.studio", "bulk_save_formulas", [items]);
        } catch (e) { this.notif.add(_t("Fill failed"), { type: "warning" }); return; }
        this.notif.add(_t("Filled %(count)s columns", { count: items.length }), { type: "success" });
        await this.load(cfgId);
        this._applyTests(r && r.tests);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4
    }

    // ==== WP-L · W17 — smart paste from Excel ==============================
    // The grid sends the raw pasted run; ONE server ladder normalizes each cell
    // to the canonical row-2 form AND validates it (D-L5). The ghost shows
    // exactly what a commit will store — no preview/commit divergence (S-I1).
    async gridStagePaste(entries) {
        // A thrown RPC must surface as an error, not as "n of n can't be
        // pasted" (C7) — rethrow so the grid's catch shows its danger toast.
        const r = await this.orm.call("pb.formula.studio", "stage_paste",
            [this.state.config.id, entries]);
        return (r && r.entries) || [];
    }
    // All-or-nothing commit through ONE bulk_save_formulas (reason='bulk',
    // note='smart paste') — N formulas → N version rows, one reason (C4/D-L6).
    async gridPasteCommit(items) {
        if (!items || !items.length) return;
        if (this._lockedNotice()) return;
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        let r;
        try {
            r = await this.orm.call("pb.formula.studio", "bulk_save_formulas",
                [items, "bulk", "smart paste"]);
        } catch (e) { this.notif.add(_t("Paste failed"), { type: "warning" }); return; }
        const saved = (r && r.saved) != null ? r.saved : items.length;
        this.notif.add(_t("Pasted %(count)s formulas", { count: saved }), { type: "success" });
        await this.load(cfgId);
        this._applyTests(r && r.tests);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4
    }

    // ==== WP-F · W4 — pinned sample rows ====================================
    // Extra display-only value rows in the grid: 2–3 samples side by side. Client
    // state only (D-F4); every formula save recomputes them alongside the active
    // preview via ONE Promise.all (C8 — per-save, never per-keystroke).
    _sampleNameOf(sid) { const s = this.state.samples.find(x => x.id === sid); return s ? s.name : "—"; }
    // Formatter used by the grid's extra rows — mirrors previewVal but reads a
    // supplied values map instead of state.preview.
    previewValFrom(col, values) {
        const v = values ? values[col] : undefined;
        return (v === undefined) ? "—" : this.fmtTyped(this.byCol(col), v);
    }
    // The prop the grid receives; excludes the active sample so it is never shown
    // twice (invariant: the active sample is never rendered as an extra).
    get extraPinnedPreviews() {
        const activeId = this.state.preview.sample_id;
        const out = [];
        for (const sid of this.state.pinnedSamples) {
            if (sid === activeId) continue;
            const ex = this.state.previewExtra[sid];
            out.push({ sample_id: sid, name: this._sampleNameOf(sid), values: (ex && ex.values) || {} });
        }
        return out;
    }
    // Can we pin the active sample? Need room (≤2) and a spare sample to keep
    // active afterwards (so active ∉ pinnedSamples stays true, D-F4).
    get canPinSample() {
        if (this.state.samples.length < 2 || this.state.pinnedSamples.length >= 2) return false;
        const sid = this.state.preview.sample_id;
        return this.state.samples.some(s => s.id !== sid && !this.state.pinnedSamples.includes(s.id));
    }
    // Pin the active sample and advance the active row to the next free sample, so
    // pinning gives immediate feedback (new pinned row + a fresh active row).
    async pinActiveSample() {
        const sid = this.state.preview.sample_id;
        if (!sid || this.state.pinnedSamples.includes(sid)) return;
        if (this.state.pinnedSamples.length >= 2) {
            this.notif.add(_t("You can pin up to 2 extra sample rows"), { type: "info" }); return;
        }
        const nextActive = this.state.samples.find(s => s.id !== sid && !this.state.pinnedSamples.includes(s.id));
        if (!nextActive) { this.notif.add(_t("Add more sample data to pin another row"), { type: "info" }); return; }
        const cfgId = this.state.config.id;
        // reuse the already-computed active values — no extra RPC for the pin itself
        this.state.pinnedSamples = [...this.state.pinnedSamples, sid];
        this.state.previewExtra = { ...this.state.previewExtra,
            [sid]: { sample_id: sid, values: { ...this.state.preview.values } } };
        this.state.preview = await this.orm.call("pb.formula.studio", "compute_preview", [cfgId, nextActive.id]);
    }
    unpinSample(sid) {
        this.state.pinnedSamples = this.state.pinnedSamples.filter(x => x !== sid);
        const ex = { ...this.state.previewExtra };
        delete ex[sid];
        this.state.previewExtra = ex;
    }
    // Recompute all pinned samples after a formula-changing save (D-F4). ONE
    // Promise.all; no-op when nothing is pinned.
    async _refreshPinned(cfgId) {
        const pins = this.state.pinnedSamples;
        if (!pins.length) return;
        const results = await Promise.all(pins.map(sid =>
            this.orm.call("pb.formula.studio", "compute_preview", [cfgId, sid])));
        const ex = {};
        pins.forEach((sid, i) => { ex[sid] = results[i]; });
        this.state.previewExtra = ex;
    }

    // ==== WP-F · W8 — collapse by category ==================================
    // The grid owns the fold pipeline + focus relocation; the parent just flips the
    // per-category flag (D-F5). formatSum below formats a summary Σ with vnd (D-F6).
    onToggleFold(catKey) {
        const folds = { ...this.state.folds };
        if (folds[catKey]) delete folds[catKey]; else folds[catKey] = true;
        this.state.folds = folds;
    }

    // ==== WP-F · W104 — snippet library =====================================
    // Insertion + ${CODE} resolution live in the grid (D-F8). From the palette we
    // just queue the snippet id and switch to the grid; the grid consumes it in
    // _afterPatch (starting an editor on the focused formula cell if needed).
    requestSnippetInsert(sid) {
        if (this.state.empty) return;
        if (this._lockedNotice()) return;   // read-only: say so, never a silent no-op
        if (this.state.view !== "grid") this.setView("grid");
        this.state.pendingSnippet = sid;
    }
    onSnippetConsumed() { this.state.pendingSnippet = null; }

    // ---- manage overlay (managers only) ----
    openSnipManage() {
        if (this._lockedNotice()) return;   // managers only (same guard as other writes)
        this.state.snipManageOpen = true;
        this.state.snipEdit = null;
    }
    closeSnipManage() { this.state.snipManageOpen = false; this.state.snipEdit = null; }
    newSnippet() { this.state.snipEdit = { id: null, name: "", category: "other", body: "", description: "" }; }
    editSnippet(s) { this.state.snipEdit = { id: s.id, name: s.name, category: s.category, body: s.body, description: s.description }; }
    cancelSnipEdit() { this.state.snipEdit = null; }
    onSnipField(field, ev) { if (this.state.snipEdit) this.state.snipEdit[field] = ev.target.value; }
    get snipCategories() {
        return [["proration", "Proration"], ["cap", "Cap / floor"], ["bracket", "Bracket / rate table"],
                ["rounding", "Rounding"], ["other", "Other"]];
    }
    async saveSnippet() {
        const e = this.state.snipEdit;
        if (!e || this.state.snipBusy) return;
        if (!(e.name || "").trim() || !(e.body || "").trim()) {
            this.notif.add(_t("A snippet needs a name and a body"), { type: "warning" }); return;
        }
        this.state.snipBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "save_snippet", [{
                id: e.id || false, name: e.name, category: e.category,
                body: e.body, description: e.description,
            }]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not save snippet"), { type: "warning" }); return; }
            this.state.snippets = await this.orm.call("pb.formula.studio", "list_snippets", []);
            this.state.snipEdit = null;
            this.notif.add(_t("Snippet saved"), { type: "success" });
        } catch (err) {
            this.notif.add(_t("Could not save snippet"), { type: "danger" });
        } finally {
            this.state.snipBusy = false;
        }
    }
    async deleteSnippet(s) {
        if (this.state.snipBusy) return;
        this.state.snipBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "delete_snippet", [s.id]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not delete snippet"), { type: "warning" }); return; }
            this.state.snippets = await this.orm.call("pb.formula.studio", "list_snippets", []);
            if (this.state.snipEdit && this.state.snipEdit.id === s.id) this.state.snipEdit = null;
        } catch (err) {
            this.notif.add(_t("Could not delete snippet"), { type: "danger" });
        } finally {
            this.state.snipBusy = false;
        }
    }

    // ==== WP-A — Studio Command Layer (W14 find · W99 palette · W100 hover) ====

    // D-A4 — one shared search index, rebuilt only when state.components is
    // replaced wholesale (identity compared by array reference, which load()
    // always swaps). W14 filters it, W99 fuzzy-scores it, W100 resolves against it.
    get searchIndex() {
        const comps = this.state.components;
        if (this._searchIndexSrc !== comps) {
            this._searchIndexSrc = comps;
            this._searchIndex = comps.map(c => {
                const formula = c.type === "formula" ? (c.excel_formula || "")
                    : c.type === "constant" ? String(c.constant_value ?? "") : "";
                return {
                    id: c.id, col: c.col, code: c.code || "", name: c.name || "",
                    category: c.category || "", type: c.type, formula,
                    is_valid: c.is_valid !== false,
                    _code: (c.code || "").toLowerCase(), _name: (c.name || "").toLowerCase(),
                    _cat: (c.category || "").toLowerCase(), _formula: formula.toLowerCase(),
                    _col: (c.col || "").toLowerCase(),
                };
            });
        }
        return this._searchIndex;
    }

    // ---- W14 find & replace ----
    openFind() { if (this.state.empty) return; this.state.paletteOpen = false; this.state.findOpen = true; }
    closeFind() { this.state.findOpen = false; }
    // Commit checked + valid hits through the extended bulk_save_formulas
    // (reason='bulk', note = the find/replace summary). One batch → N version rows.
    async findCommit(items, note) {
        if (!items || !items.length) return { ok: false, saved: 0 };
        if (this._lockedNotice()) return { ok: false };
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        let r;
        try {
            r = await this.orm.call("pb.formula.studio", "bulk_save_formulas", [items, "bulk", note]);
        } catch (e) { this.notif.add(_t("Replace failed"), { type: "warning" }); return { ok: false }; }
        await this.load(cfgId);
        this._applyTests(r && r.tests);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4
        return r || { ok: true };
    }
    // A code/name hit → jump to the component and open its rename flow. Codes are
    // referential identities (C5) — never string-replaced.
    findRename(id) {
        this.state.findOpen = false;
        this.setView("cards");
        this.selectComponent(id);
        requestAnimationFrame(() => this.startRename());
    }
    // A formula hit → reveal the component in the grid.
    findJump(id) {
        this.selectComponent(id);
        if (this.state.view !== "grid") this.setView("grid");
        requestAnimationFrame(() => this.selectComponent(id));   // re-run scroll after the view swap mounts
    }

    // ---- W99 command palette ----
    openPalette() { if (this.state.empty) return; this.state.findOpen = false; this.state.paletteOpen = true; }
    closePalette() { this.state.paletteOpen = false; }
    // Registry-driven descriptors; every run() calls an existing method (no new RPC).
    get paletteCommands() {
        const cmds = [];
        const add = (id, section, label, keywords, run, sublabel) => cmds.push({ id, section, label, keywords, run, sublabel });
        add("view.cards", _t("Views"), _t("Cards view"), "cards components overview", () => this.setView("cards"));
        add("view.grid", _t("Views"), _t("Grid view"), "grid spreadsheet table", () => this.setView("grid"));
        add("view.test", _t("Views"), _t("Tests view"), "tests samples validate check", () => this.setView("test"));
        add("view.compare", _t("Views"), _t("Compare periods"), "compare periods payrun delta difference month", () => this.openCompare());
        add("view.budget", _t("Views"), _t("Compare vs budget"), "budget variance vs actual target plan compare", () => this.openCompareBudget());
        add("act.offer", _t("Actions"), _t("Offer calculator"), "offer calculator hypothetical hire net breakdown simulate salary", () => this.openOfferCalc());
        add("act.takehome", _t("Actions"), _t("Take-home calculator"), "take-home net to gross gross up work back salary agreed net", () => this.openTakeHome());
        add("view.settings", _t("Views"), _t("Settings"), "settings configuration setup", () => this.openSettings());
        add("view.health", _t("Views"), _t("Health"), "health order unused circular execution intelligence lifecycle", () => this.openHealth());
        add("view.shortcuts", _t("Views"), _t("Keyboard shortcuts"), "keyboard shortcuts hotkeys keys help ?", () => this.openShortcuts());
        // COLROLES P2 — flip the lens without reaching for the sidebar control.
        add("view.lens", "Views",
            this.lensAll ? _t("Show payroll columns only") : _t("Show every column"),
            "lens payroll everything people data columns hide show identity bank",
            () => this.toggleLens(),
            this.lensAll ? _t("Hide people & data columns") : _t("Include people & data columns"));
        if (this.state.canEdit) add("act.new", _t("Actions"), _t("New component"), "add new create column", () => this.addComponentQuick());
        if (this.state.canEdit) add("act.import", _t("Actions"), _t("Import from Excel…"), "import excel upload spreadsheet workbook", () => this.importExcelInto());
        add("act.find", _t("Actions"), _t("Find & replace"), "find search replace formula", () => this.openFind());
        add("act.release", _t("Actions"), _t("Release preview"), "release sign-off bundle approve", () => this.openReleases());
        add("act.problems", _t("Actions"), _t("Problems"), "problems lint errors warnings", () => this.openProblems());
        add("act.ai", "Actions", "PayAI assistant", "ai assistant copilot chat", () => this.openAI());
        if (this.selected) add("act.explain", "Actions", "Explain " + this.selected.code, "explain formula describe", () => this.openExplain());
        if (this.state.canEdit) add("act.snipmanage", "Actions", "Manage snippets…", "snippet library manage create edit delete", () => this.openSnipManage());
        // W104 — Snippets section: insert a reusable fragment into the focused cell
        for (const s of this.state.snippets) {
            add("snip." + s.id, "Snippets", s.name, "snippet " + (s.category || "") + " " + (s.name || "").toLowerCase(),
                () => this.requestSnippetInsert(s.id), s.description || s.category);
        }
        for (const c of this.searchIndex) {
            add("cmp." + c.id, "Components", c.col + " · " + c.code, c._code + " " + c._name + " " + c._col,
                () => this.findJump(c.id), c.name);
        }
        for (const cfg of this.state.configs) {
            if (cfg.id === (this.state.config && this.state.config.id)) continue;
            add("cfg." + cfg.id, "Configs", cfg.name, "config switch " + (cfg.name || "").toLowerCase(), () => this.pickConfig(cfg.id));
        }
        return cmds;
    }

    // ---- Command Center (visual tool launcher; "Tools" button / ⌘K) ----
    openCommand() {
        if (this.state.empty) return;
        this.state.paletteOpen = false;
        this.state.findOpen = false;
        this.state.cmdQuery = "";
        this.state.cmdActive = 0;
        this.state.cmdOpen = true;
    }
    closeCommand() { this.state.cmdOpen = false; }
    setCmdQuery(ev) { this.state.cmdQuery = ev.target.value; this.state.cmdActive = 0; }
    // Run a tool then close. The run() is deferred to the next frame so the
    // Command Center overlay fully unmounts FIRST — launching in the same tick
    // raced the closing overlay against the tool's own overlay render, and some
    // tools set non-reactive instance state in their open* method (e.g. the
    // dep-map's _depByCol) that the combined render then read before it applied.
    // Deferring makes a card-launch behave exactly like a direct toolbar click.
    runCommand(tool) {
        this.closeCommand();
        if (tool && tool.run) requestAnimationFrame(() => tool.run());
    }
    // Hand off to the full text palette (components, configs, snippets…).
    cmdToPalette() { this.closeCommand(); this.openPalette(); }
    onCmdKey(ev) {
        const flat = this.commandView.flat;
        if (ev.key === "Enter") {
            ev.preventDefault();
            if (flat.length) this.runCommand(flat[Math.min(this.state.cmdActive, flat.length - 1)]);
            return;
        }
        if (!flat.length) return;
        if (ev.key === "ArrowDown" || ev.key === "ArrowRight") {
            ev.preventDefault();
            this.state.cmdActive = (this.state.cmdActive + 1) % flat.length;
        } else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") {
            ev.preventDefault();
            this.state.cmdActive = (this.state.cmdActive - 1 + flat.length) % flat.length;
        }
    }
    // Lanes of tools rendered as cards. Live stats come straight from state.
    get commandLanes() {
        const cfg = this.state.config || {};
        const T = (key, name, desc, icon, accent, run, stat) => ({ key, name, desc, icon, accent, run, stat: stat || null });
        return [
            { id: "analyze", label: _t("Analyze"), tools: [
                T("replay", _t("Execution replay"), _t("Watch a payslip compute step by step"), "replay", "blue", () => this.openReplay()),
                T("whatif", _t("What-if"), _t("Slide a rate and project the payroll cost"), "whatif", "teal", () => this.openWhatif()),
                T("depmap", _t("Dependency map"), _t("The whole configuration as a graph"), "depmap", "blue", () => this.openDepMap()),
                T("simulate", _t("Simulate"), _t("Run this configuration against last period's real payslips before putting it live"), "simulate", "amber", () => this.openSimulate()),
                T("offer", _t("Offer calculator"), _t("Type hypothetical inputs, see the full breakdown"), "offer", "green", () => this.openOfferCalc()),
                T("takehome", _t("Take-home calculator"), _t("Work back from a take-home figure to the pay that gives it"), "offer", "indigo", () => this.openTakeHome()),
            ] },
            { id: "design", label: _t("Design"), tools: [
                T("payslip", _t("Payslip Studio"), _t("Design the payslip layout"), "payslip", "indigo", () => this.openPayslip()),
                T("mapping", _t("Mapping"), _t("Open the mapping board on this scheme — spreadsheet columns, system fields, employee and contract records"), "mapping", "pink", () => this.openMapping()),
                T("rates", _t("Rate tables"), _t("PIT brackets and other rate tables"), "rates", "amber", () => this.openRates(), this.state.rateTables.length || null),
                T("export", _t("Export workbook"), _t("Download the config as a living Excel file with real formulas"), "export", "teal", () => this.exportLivingWorkbook()),
                T("importexcel", _t("Import from Excel"), _t("Read a payroll workbook into this configuration"), "importexcel", "green", () => this.importExcelCfg()),
            ] },
            { id: "govern", label: _t("Govern"), tools: [
                T("problems", _t("Problems"), _t("Lint checks and rename-refactor"), "problems", "rose", () => this.openProblems(), this.problemCount || null),
                T("branches", _t("Branches"), _t("Fork this config, trial a change, merge back"), "branches", "blue", () => this.openBranches(), cfg.branch_count || null),
                T("variants", _t("Variants"), _t("One master scheme, many synced variants"), "variants", "teal", () => this.openVariants(), cfg.variant_count || null),
                T("reclassify", _t("Review classification"), _t("Re-check what each column is for, and accept only the changes you agree with"), "reclassify", "teal", () => this.openReclassify()),
                T("categories", _t("Review categories"), _t("Read the net-pay formula and file every component as an earning, a deduction, an employer cost or information"), "categories", "green", () => this.openCategoryReview()),
                T("legislation", _t("Legislation"), _t("Roll a statutory change across every configuration"), "legislation", "amber", () => this.openLegislation()),
                T("releases", _t("Releases"), _t("Review and sign off formula changes"), "releases", "green", () => this.openReleases()),
                T("regenerate", _t("Refresh the formulas"), _t("Work every generated formula out again from its components"), "regenerate", "blue", () => this.regenerateFormulas()),
            ] },
            { id: "collab", label: _t("Collaborate"), tools: [
                T("share", _t("Share for review"), _t("A read-only link for your client"), "share", "blue", () => this.openShare()),
                T("payai", _t("Ask PayAI"), _t("Describe a rule in plain English and let AI draft it"), "payai", "indigo", () => this.openAI()),
            ] },
        ];
    }
    // Query-filtered lanes + a flat list carrying a global index (fi) for keyboard nav.
    get commandView() {
        const q = (this.state.cmdQuery || "").trim().toLowerCase();
        const lanes = [];
        let i = 0;
        for (const l of this.commandLanes) {
            const tools = (q ? l.tools.filter(t => (t.name + " " + t.desc).toLowerCase().includes(q)) : l.tools)
                .map(t => ({ ...t, fi: i++ }));
            if (tools.length) lanes.push({ ...l, tools });
        }
        const flat = [];
        lanes.forEach(l => l.tools.forEach(t => flat.push(t)));
        return { lanes, flat };
    }

    // ---- W100 hover cards (pure client-side, zero RPC) ----
    _hoverTargetEl(el) {
        return el && el.closest && el.closest(
            "[data-hover-comp],[data-hover-col],.g2-chead[data-col-id],.g2-cell.g2-formula[data-col-id],.ol-item[data-col],.fchip.fref[data-hover-col]");
    }
    _onHoverMove(ev) {
        const t = this._hoverTargetEl(ev.target);
        if (!t) { this._killHover(); return; }
        let comp = null;
        const cid = t.getAttribute("data-hover-comp") || t.getAttribute("data-col-id");
        if (cid) comp = this.state.components.find(c => c.id === parseInt(cid, 10));
        if (!comp) {
            const col = t.getAttribute("data-hover-col") || t.getAttribute("data-col");
            if (col) comp = this.byCol(col);
        }
        if (!comp) { this._killHover(); return; }
        if (this.state.hoverCard && this.state.hoverCard.compId === comp.id) return;
        clearTimeout(this._hoverTimer);
        const r = t.getBoundingClientRect();
        this._hoverPending = { compId: comp.id, x: r.left, y: r.bottom + 6 };
        this._hoverTimer = setTimeout(() => {
            if (this._hoverPending) this.state.hoverCard = this._hoverPending;   // 350 ms open delay (D-A6)
        }, 350);
    }
    _killHover() {
        clearTimeout(this._hoverTimer);
        this._hoverPending = null;
        if (this.state.hoverCard) this.state.hoverCard = null;
    }
    get hoverCardData() {
        const h = this.state.hoverCard;
        if (!h) return null;
        const c = this.state.components.find(x => x.id === h.compId);
        if (!c) return null;
        return {
            name: c.name, code: c.code, col: c.col, category: c.category || "", type: c.type,
            tokens: c.type === "formula" ? this.chips(c.excel_formula || "") : [],
            constant: c.type === "constant" ? String(c.constant_value ?? "") : "",
            value: this.previewVal(c.col),
            valid: c.is_valid !== false,
            message: c.validation_message || "",
        };
    }
    get hoverCardStyle() {
        const h = this.state.hoverCard;
        if (!h) return "";
        const w = 320, x = Math.max(8, Math.min(h.x, window.innerWidth - w - 8));
        const y = Math.max(8, Math.min(h.y, window.innerHeight - 200));
        return `left:${Math.round(x)}px; top:${Math.round(y)}px;`;
    }

    // Registered once from setup() (hooks must run synchronously in setup).
    _setupCommandLayer() {
        useHotkey("control+k", () => this.openCommand(), { global: true, bypassEditableProtection: true });
        // ⌘⇧K keeps the full text palette (components, configs, snippets…) one chord away.
        useHotkey("control+shift+k", () => this.openPalette(), { global: true, bypassEditableProtection: true });
        useHotkey("control+f", () => this.openFind(), { global: true, bypassEditableProtection: true });
        // Odoo folds Cmd(meta) into the "control" token on macOS (hotkey_service
        // lines 76-77), so a single registration covers ⌘K/⌘F and Ctrl+K/Ctrl+F.
        useExternalListener(window, "mouseover", (ev) => this._onHoverMove(ev));
        useExternalListener(window, "scroll", () => this._killHover(), { capture: true });
        useExternalListener(window, "keydown", () => this._killHover());
        // W18 (D-F1) — "?" opens the shortcuts overlay. A window keydown (not a
        // useHotkey token: shifted-punctuation parsing is layout-dependent) guarded
        // so it never fires while typing in any field or while another modal is up.
        useExternalListener(window, "keydown", (ev) => this._onGlobalHelpKey(ev));
        // Escape must close the overlay even when the grid scroller has focus: the
        // grid's navigator consumes Escape (clear-selection + stopPropagation,
        // grid_studio.js onKeydown), so the bubble-phase hotkey ladder never fires
        // on that path. Capture phase runs first; only intercept while the overlay
        // (always the topmost layer) is actually open.
        useExternalListener(window, "keydown", (ev) => {
            if (ev.key === "Escape" && this.state.shortcutsOpen) {
                ev.preventDefault();
                ev.stopPropagation();
                this.closeShortcuts();
            }
        }, { capture: true });
    }
    _onGlobalHelpKey(ev) {
        if (ev.key !== "?" || this.state.shortcutsOpen) return;
        const t = ev.target, tag = t && t.tagName;
        if (t && (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || t.isContentEditable)) return;
        if (this.state.paletteOpen || this.state.findOpen || this.state.aiOpen || this.state.snipManageOpen) return;
        ev.preventDefault();
        this.openShortcuts();
    }

    // ---- W18 shortcuts overlay ----
    openShortcuts() { this.state.paletteOpen = false; this.state.shortcutsOpen = true; }
    closeShortcuts() { this.state.shortcutsOpen = false; }
    // Command-layer rows are DERIVED from paletteCommands (binding-per-row, D-F2) so
    // the ⌘F row matches the real Find command; the grid rows are the static table.
    get shortcutSections() {
        const find = this.paletteCommands.find(c => c.id === "act.find");
        const cmd = [
            { keys: ["⌘/Ctrl", "K"], label: _t("Command palette") },
            { keys: ["⌘/Ctrl", "F"], label: (find && find.label) || _t("Find & replace") },
            { keys: ["?"], label: _t("Keyboard shortcuts (this panel)") },
            { keys: ["Esc"], label: _t("Close palette · find · drawers") },
        ];
        return [{ title: _t("Command layer"), rows: cmd }, ...SHORTCUT_GRID];
    }

    // ---- F14 scenario columns (what-if overlays) ----
    async reloadScenarios() {
        const r = await this.orm.call("pb.formula.studio", "list_scenarios", [this.state.config.id]);
        this.state.scenarios = (r && r.scenarios) || [];
    }
    async gridScenarioCreate(ruleId) {
        if (this._lockedNotice()) return null;
        const r = await this.orm.call("pb.formula.studio", "create_scenario", [ruleId]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not create scenario"), { type: "warning" }); return null; }
        await this.reloadScenarios();
        return r.scenario;
    }
    async gridScenarioSave(sid, formula) {
        const r = await this.orm.call("pb.formula.studio", "save_scenario_formula", [sid, formula]);
        const sc = this.state.scenarios.find(s => s.id === sid);
        if (sc) { sc.override_formula = formula; if (r) { sc.valid = r.valid; sc.message = r.message; } }
        return r || { ok: true };
    }
    async gridScenarioEval(sid, sampleId) {
        try { return await this.orm.call("pb.formula.studio", "eval_scenario", [sid, sampleId]); }
        catch (e) { return { ok: false }; }
    }
    async gridScenarioPromote(sid) {
        if (this._lockedNotice()) return { ok: false };
        const cfgId = this.state.config.id;
        const sampleId = this.state.preview.sample_id;
        const r = await this.orm.call("pb.formula.studio", "promote_scenario", [sid]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Promote failed"), { type: "warning" }); return { ok: false }; }
        this.notif.add(_t("Promoted into %(code)s", { code: r.code }), { type: "success" });
        await this.load(cfgId);   // the rule changed → refresh grid + scenarios + version history
        this._applyTests(r.tests);
        await this._rd46RestorePreview(cfgId, sampleId);
        await this._refreshPinned(cfgId);   // W4
        return r;
    }
    async gridScenarioDiscard(sid) {
        await this.orm.call("pb.formula.studio", "discard_scenario", [sid]);
        this.state.scenarios = this.state.scenarios.filter(s => s.id !== sid);
        return { ok: true };
    }

    isCycleMember(col) { return this.state.cycleHighlight.includes(col); }
    showCyclePath(cycle) {
        this.state.cycleHighlight = (cycle && cycle.cols) ? cycle.cols.slice() : [];
        // reveal the first member in the outline
        const first = this.state.cycleHighlight[0];
        if (first) this.scrollToCol(first);
    }
    clearCycleHighlight() { this.state.cycleHighlight = []; }

    // ---- selectors ----
    get selected() { return this.state.components.find(c => c.id === this.state.selectedId) || null; }
    byCol(col) { return this.state.components.find(c => c.col === col); }
    colToNum(col) { let n = 0; for (const ch of String(col || "").toUpperCase()) { const c = ch.charCodeAt(0) - 64; if (c < 1 || c > 26) return 0; n = n * 26 + c; } return n; }
    // Excel range start:end -> the existing component column letters within the span (sorted).
    expandRange(start, end) {
        const a = this.colToNum(start), b = this.colToNum(end);
        const lo = Math.min(a, b), hi = Math.max(a, b);
        return this.state.components
            .map(c => c.col)
            .filter(col => { const n = this.colToNum(col); return n >= lo && n <= hi; })
            .sort((x, y) => this.colToNum(x) - this.colToNum(y));
    }
    groupItems(g) { return this.state.components.filter(c => c.group === g); }
    get visibleGroups() { return GROUPS.filter(g => this.groupItems(g).length); }
    get componentSearch() { return (this.state.componentQuery || "").trim(); }
    outlineGroupItems(group) {
        const normalize = value => String(value || "").normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase();
        const words = normalize(this.componentSearch).split(/\s+/).filter(Boolean);
        return this.groupItems(group).filter(c => {
            const text = normalize(`${c.name} ${c.code} ${c.col}`);
            return words.every(word => text.includes(word));
        });
    }
    get outlineGroups() {
        const groups = this.componentSearch || this.lensAll ? this.visibleGroups : this.payrollGroups;
        return groups.filter(group => this.outlineGroupItems(group).length);
    }
    get outlineMatchCount() { return this.outlineGroups.reduce((n, group) => n + this.outlineGroupItems(group).length, 0); }
    clearComponentSearch() { this.state.componentQuery = ""; }
    onComponentSearchKey(ev) { if (ev.key === "Escape") { this.clearComponentSearch(); ev.stopPropagation(); } }

    // ==== COLROLES P2 — the lens =============================================
    // Two lenses over the SAME loaded payload (no reload, no RPC): 'payroll'
    // shows the four pay groups and tucks the rest behind one row; 'all' renders
    // People & Data as an ordinary fifth group.
    roleOf(c) { return (c && c.column_role) || "payroll"; }
    // Thin delegates onto the shared vocabulary — the templates call these by
    // name, so the indirection stays even though the data moved.
    roleMeta(role) { return roleMeta(role); }
    roleIcon(role) { return roleIcon(role); }
    roleLabel(role) { return roleLabel(role); }
    roleHint(role) { return roleHint(role); }
    get roleOptions() {
        return ROLES.map(r => ({ ...r, label: roleLabel(r.key), hint: roleHint(r.key) }));
    }

    // ==== SOURCING S4 — where a value comes from ==============================
    // Thin delegates onto `source_vocab`, which the grid component imports too.
    // The words and the sentence live in exactly one module so five surfaces
    // cannot paraphrase the same fact five ways.
    // Namespaced import (`SrcVocab.*`) rather than bare names: a method called
    // `srcOf` that calls a module function also called `srcOf` is a recursion
    // waiting for somebody to add a `this.`.
    srcOf(c) { return SrcVocab.srcOf(c); }
    srcIcon(kind) { return SrcVocab.srcIcon(kind); }
    srcLabel(kind) { return SrcVocab.srcLabel(kind); }
    srcDeclared(c) { return SrcVocab.srcDeclared(c); }
    srcActual(c) { return SrcVocab.srcActual(c); }
    srcDisagrees(c) { return SrcVocab.srcDisagrees(c); }
    srcIsFed(c) { return SrcVocab.srcIsFed(c); }
    srcSentence(c) { return SrcVocab.srcSentence(c, this.hasAnyRun); }
    get hasAnyRun() {
        return (this.state.components || []).some(c => SrcVocab.srcActual(c));
    }
    // The four pay groups — People & Data is rendered separately under the
    // Payroll lens and inline (via visibleGroups) under Everything.
    get payrollGroups() { return this.visibleGroups.filter(g => g !== PEOPLE_GROUP); }
    // every row the outline is currently listing (lens-aware) — the base the
    // "Show the other N" line counts against
    get outlineItems() { return (this.lensAll ? this.visibleGroups : this.payrollGroups).flatMap(g => this.groupItems(g)); }
    get peopleItems() { return this.groupItems(PEOPLE_GROUP); }
    get peopleCount() { return this.peopleItems.length; }
    get lensAll() { return this.state.lens === "all"; }
    setLens(lens) {
        const v = lens === "all" ? "all" : "payroll";
        if (this.state.lens === v) return;
        this.state.lens = v;
        try { localStorage.setItem("pbfs_lens", v); } catch (e) { /* private mode */ }
    }
    toggleLens() { this.setLens(this.lensAll ? "payroll" : "all"); }
    togglePeople() { this.state.peopleOpen = !this.state.peopleOpen; }

    // ---- SPOTLIGHT — related rows vs. the rest -----------------------------
    get focusRelated() { return this.state.focus === "related"; }
    setFocus(v) {
        const f = v === "related" ? "related" : "all";
        if (this.state.focus === f) return;
        this.state.focus = f;
        this.state.focusMore = { ol: false, tp: false };
        try { localStorage.setItem("pbfs_focus", f); } catch (e) { /* private mode */ }
        this.redrawArrows();
    }
    toggleFocusMore(k) { this.state.focusMore[k] = !this.state.focusMore[k]; this.redrawArrows(); }
    // One object per render: the columns that FEED the selection (teal) and
    // the columns that USE it (pink). Templates bind it once with t-set so the
    // formula regex runs once per list, not once per row.
    get relSets() {
        const s = this.selected;
        const deps = new Set(s ? this.depColsOf(s) : []);
        const uses = new Set();
        if (s) for (const c of this.state.components) {
            if (c.id !== s.id && c.type === "formula" && this.depColsOf(c).includes(s.col)) uses.add(c.col);
        }
        return { deps, uses, any: deps.size + uses.size > 0, sel: s ? s.col : null };
    }
    isRelated(col, rel) { return !!rel && (col === rel.sel || rel.deps.has(col) || rel.uses.has(col)); }
    // the row's relationship class: active / dep / use / quiet / ''
    rowRel(c, rel) {
        if (!rel || !rel.sel) return "";
        if (c.col === rel.sel) return "active";
        if (rel.deps.has(c.col)) return "dep";
        if (rel.uses.has(c.col)) return "use";
        return rel.any && !this.focusRelated ? "quiet" : "";
    }
    // 'related' mode: does this row stay in the list?
    rowShown(c, rel, k) {
        if (!this.focusRelated || !rel || !rel.any) return true;
        return this.isRelated(c.col, rel) || this.state.focusMore[k];
    }
    // how many rows of `items` the fold-out line is hiding
    hiddenCount(items, rel) {
        if (!this.focusRelated || !rel || !rel.any) return 0;
        return items.filter(c => !this.isRelated(c.col, rel)).length;
    }
    // "Depends on" / "Used by" pills carry names; clicking one jumps to it
    jumpToName(name) {
        const c = this.state.components.find(x => x.name === name || x.code === name);
        if (c) this.selectComponent(c.id);
    }
    get sampleName() {
        // RD46 — a real person's label wins over the sample list, because when
        // one is loaded that IS what the panel is showing.
        if (this.state.preview && this.state.preview.label) return this.state.preview.label;
        const s = this.state.samples.find(s => s.id === this.state.preview.sample_id);
        return s ? s.name : "—";
    }
    get previewIsPerson() { return !!this.state.personPayslipId; }
    // RD48 — the selected component's error FOR THE PERSON ON SCREEN, or none.
    // Empty when a sample is loaded, so the stored message keeps its old
    // meaning everywhere it already had one.
    get personError() {
        if (!this.previewIsPerson || !this.selected) return "";
        const errs = (this.state.preview && this.state.preview.errors) || {};
        return errs[this.selected.code] || "";
    }
    selectComponent(id) {
        this.state.selectedId = id;
        if (this.state.rawMode) this._seedRaw();   // F12 — re-seed the text editor
        // reveal the outcome row in the live preview so the output arrow latches to it
        requestAnimationFrame(() => {
            const comp = this.state.components.find(x => x.id === id);
            const pv = comp && this._panelOnCanvas(".pbfs-test");
            if (pv) { const row = pv.querySelector(`.tp-row[data-col="${comp.col}"]`); if (row) row.scrollIntoView({ block: "nearest" }); }
            this.drawArrows();
            // grid workbench: jump the spreadsheet to the picked column + flash it
            if (this.state.view === "grid") {
                const th = document.querySelector(`.g2-table th[data-col-id="${id}"]`);
                if (th) {
                    th.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
                    th.classList.add("g2-jump");
                    setTimeout(() => th.classList.remove("g2-jump"), 1200);
                }
            }
        });
    }
    toggleStateMenu() { this.state.stateMenuOpen = !this.state.stateMenuOpen; }

    /** One whole sentence, so it translates as one (never a split t-esc). */
    get stageLine() {
        return _t("This configuration is %s", this.stageLabel());
    }

    /** The retire button's word — what pressing it does, not what it is about. */
    get retireVerb() {
        return this.schemeVerb(_t("Retire this configuration"),
                               _t("Propose retiring it"));
    }

    /**
     * The two lifecycle moves that are not "advance": go back to draft, and
     * retire. They lived only in the Settings panel's action bar; they belong
     * beside the state they change (SCHEMECTX P3, owner ruling 2026-09-19).
     */
    async pickStateAction(what) {
        this.state.stateMenuOpen = false;
        if (what === "draft") { await this.setDraftCfg(); return; }
        if (what === "archive") { await this.archiveCfg(); }
    }

    setView(v) {
        this.state.view = v;
        this.state.stateMenuOpen = false;
        // grid = full-width workbench; drawers start closed on every switch
        this.state.outlineDrawer = false;
        this.state.previewDrawer = false;
        this.state.moreOpen = false;
    }

    // ---- responsive header: Tools ▾ overflow ----
    toggleMore() { this.state.moreOpen = !this.state.moreOpen; }
    pickTool(tool) {
        this.state.moreOpen = false;
        if (tool === "replay") this.openReplay();
        else if (tool === "whatif") this.openWhatif();
        else if (tool === "payslip") this.openPayslip();
        else if (tool === "mapping") this.openMapping();
        else if (tool === "rates") this.openRates();
    }

    // ---- grid workbench drawers ----
    toggleDrawer(which) {
        if (which === "outline") this.state.outlineDrawer = !this.state.outlineDrawer;
        else this.state.previewDrawer = !this.state.previewDrawer;
    }
    closeDrawers() { this.state.outlineDrawer = false; this.state.previewDrawer = false; }

    // ---- formatting ----
    vnd(n) {
        if (n === null || n === undefined || isNaN(n)) return "—";
        const cur = this.state.config.currency || "₫";
        return cur + Math.round(n).toLocaleString("en-US");
    }
    // F11 — typed cell display: format a value by its component's number_format
    // (percentage shows ×100 with %, integer/number drop the currency symbol).
    fmtTyped(comp, v) {
        // RD52 — A TEXT COMPONENT IS NEVER MONEY.
        //
        // `isNaN("0071002638698")` is FALSE — JavaScript coerces a numeric
        // string — so a bank account number fell straight through to the
        // currency formatter and the panel showed ₫71,002,638,698. ID card
        // numbers, insurance book numbers and PIT numbers all read as enormous
        // sums. The component knows what it is; ask it before formatting.
        if (comp && (comp.is_text_component || comp.value_kind === "string"
                     || comp.value_kind === "boolean" || comp.value_kind === "date")) {
            return (v === null || v === undefined || v === "") ? "—" : String(v);
        }
        if (typeof v === "string" && v.trim() !== "" && isNaN(Number(v))) return v;
        if (v === null || v === undefined || isNaN(v)) return "—";
        const nf = comp && comp.number_format;
        if (nf === "percentage") return (Math.round(v * 10000) / 100).toLocaleString("en-US") + "%";
        if (nf === "integer") return Math.round(v).toLocaleString("en-US");
        if (nf === "number") return (Math.round(v * 100) / 100).toLocaleString("en-US");
        return this.vnd(v);   // currency (default)
    }
    previewVal(col) {
        const v = this.state.preview.values[col];
        return (v === undefined) ? "—" : this.fmtTyped(this.byCol(col), v);
    }
    stageCls() { return { draft: "draft", testing: "testing", validated: "validated", active: "active", archived: "muted" }[this.state.config.state] || "muted"; }
    stageLabel() { return { draft: _t("Draft"), testing: _t("Testing"), validated: _t("Validated"), active: _t("Active"), archived: _t("Archived") }[this.state.config.state] || this.state.config.state; }
    nextLabel() { return { draft: _t("Start testing"), testing: _t("Validate"), validated: _t("Activate"), active: _t("Active") }[this.state.config.state] || _t("Advance"); }
    isDeduction(c) { return c.group === "Deductions"; }
    // RD47 — THE MINUS SIGN IS ABOUT ARITHMETIC, NOT ABOUT FILING.
    //
    // It used to be drawn whenever a component sat in the Deductions column,
    // which conflated two different questions: "where do I look for this?" and
    // "is this taken off net pay?". `TAXABLEINCOM` and `OTNONTAXABLE` are
    // working figures the net formula neither adds nor subtracts — the
    // classifier calls them `info` — yet both were shown as negative amounts,
    // ₫10,890,152 of Taxable Income rendered as −₫10,890,152.
    //
    // A minus now means exactly one thing: the net pay formula subtracts this.
    // Where the classifier has no verdict the column is still the best guess
    // available, so the old behaviour is the fallback rather than the rule.
    showsMinus(c) {
        if (!c) return false;
        if (c.net_role) return c.net_role === "deduction";
        return this.isDeduction(c);
    }
    // A component that reduces the total: grouped as a Deduction OR whose own
    // formula is defined as a negative value (e.g. Loan Repayment = "=-F2", which
    // the name/group heuristic misses). Used to render "+deduction" as "−".
    isNegativeComponent(c) {
        if (!c) return false;
        if (this.isDeduction(c)) return true;
        return (c.excel_formula || "").replace(/^=/, "").trim().startsWith("-");
    }
    ring(score) { const C = 2 * Math.PI * 19; return { dash: C, offset: C * (1 - (score || 0) / 100) }; }
    catKey(group) { return { Inputs: "info", Earnings: "earn", Deductions: "ded", [EMPLOYER_GROUP]: "employer", Totals: "total", [PEOPLE_GROUP]: "people" }[group] || "earn"; }
    colOf(c) { return c ? CAT_COLOR[this.catKey(c.group)] : "#4F46E5"; }

    // ---- dependency highlighting ----
    depColsOf(c) {
        if (!c || c.type !== "formula" || !c.excel_formula) return [];
        const out = [];
        const add = (col) => { if (this.byCol(col) && !out.includes(col)) out.push(col); };
        // expand A#:B# ranges first, blanking them so endpoints aren't re-counted as plain refs
        const rest = c.excel_formula.replace(/([A-Za-z]+)\d+:([A-Za-z]+)\d+/g, (full, s, e) => {
            this.expandRange(s.toUpperCase(), e.toUpperCase()).forEach(add); return " ";
        });
        (rest.match(/[A-Za-z]+\d+/g) || []).forEach(x => add(x.replace(/\d+$/, "").toUpperCase()));
        return out;
    }
    isDep(col) { return this.depColsOf(this.selected).includes(col); }
    isOutcome(col) { return this.selected && this.selected.col === col; }
    // SPOTLIGHT — the rail colours are fixed now (teal feeds in, pink goes
    // out), so rows no longer carry a per-category --depc. Kept as a no-op
    // because the templates and Learn's replica still call it.
    depStyle() { return ""; }

    // ---- formula chips (IF / function aware) ----
    setFormulaForm(short) { this.state.formulaShort = short; }

    // ---- raw-Excel mode on the card (F12) ----
    // Same excel_formula + validate_formula_live + save_formula path the grid
    // uses, so both the chip editor and raw text write identical formulas.
    get rawActive() {
        return this.state.rawMode && this.selected && this.selected.type === "formula" && this.state.canEdit;
    }
    setRawMode(on) {
        if (this.state.rawMode === on) return;
        this.state.rawMode = on;
        try { localStorage.setItem("pbfs_raw_mode", on ? "1" : "0"); } catch (e) { /* private mode */ }
        if (on) {
            // preserve an in-progress edit for the SAME component across a
            // Chips↔Text round-trip; only seed fresh for a different component.
            const cid = this.selected ? this.selected.id : null;
            if (this.state.rawFor !== cid) this._seedRaw();
            else this._rawNeedsSeed = true;   // just re-push the buffer into the remounted textarea
        }
    }
    _seedRaw() {
        const c = this.selected;
        this.state.rawBuffer = (c && c.excel_formula) || "";
        this.state.rawFor = c ? c.id : null;
        this.state.rawValid = null;
        this.state.rawDirty = false;
        this._rawNeedsSeed = true;   // onPatched pushes it into the textarea
    }
    onRawInput(ev) {
        this.state.rawBuffer = ev.target.value;
        this.state.rawDirty = this.selected ? (ev.target.value !== (this.selected.excel_formula || "")) : false;
        if (this._rawTimer) clearTimeout(this._rawTimer);
        this._rawTimer = setTimeout(() => this._rawValidate(), 260);
    }
    async _rawValidate() {
        if (!this.selected) return;
        this.state.rawValid = await this.gridValidateLive(this.state.rawBuffer, this.selected.id);
    }
    onRawKeydown(ev) {
        // Ctrl/Cmd+Enter saves; plain Enter inserts a newline (formulas can be long)
        if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); this.saveRaw(); }
    }
    async saveRaw() {
        const c = this.selected;
        if (!c || this.state.rawBusy || !this.state.rawDirty) return;
        if (this._lockedNotice()) return;
        this.state.rawBusy = true;
        try {
            await this.gridSaveFormula(c.id, this.state.rawBuffer);   // save + full reload + recompute
            this.state.rawDirty = false;
            this.state.rawValid = { valid: true, message: "" };
            this._seedRaw();   // re-seed from the refreshed component
        } finally {
            this.state.rawBusy = false;
        }
    }
    revertRaw() { this._seedRaw(); }

    // ---- comments & annotations (F15) ----
    openNotes() {
        const c = this.selected;
        if (!c) return;
        this.state.notesOpen = true;
        this.state.notesData = null;
        this.state.noteDraft = "";
        this.state.noteReview = false;
        this._loadNotes(c.id);
    }
    closeNotes() { this.state.notesOpen = false; }
    async _loadNotes(ruleId) {
        this.state.notesBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "list_notes", [ruleId]);
            if (this.state.notesOpen && this.selected && this.selected.id === ruleId) {
                this.state.notesData = r;
            }
        } catch (e) { this.state.notesData = { ok: false, notes: [] }; }
        finally { this.state.notesBusy = false; }
    }
    onNoteInput(ev) { this.state.noteDraft = ev.target.value; }
    toggleNoteReview() { this.state.noteReview = !this.state.noteReview; }
    onNoteKeydown(ev) {
        if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); this.postNote(); }
    }
    async postNote() {
        const c = this.selected;
        const body = (this.state.noteDraft || "").trim();
        if (!c || !body) return;
        const r = await this.orm.call("pb.formula.studio", "post_note", [c.id, body, this.state.noteReview]);
        if (r && r.ok) {
            this.state.notesData = r;
            this.state.noteDraft = "";
            this.state.noteReview = false;
            await this.load(this.state.config.id);   // refresh card badge + problems tally
            this.state.notesOpen = true;              // keep the rail open after reload
        }
    }
    async resolveNote(n) {
        await this.orm.call("pb.formula.studio", n.resolved ? "reopen_note" : "resolve_note", [n.id]);
        await this._loadNotes(this.selected.id);
        await this.load(this.state.config.id);
        this.state.notesOpen = true;
    }
    async deleteNote(n) {
        await this.orm.call("pb.formula.studio", "delete_note", [n.id]);
        await this._loadNotes(this.selected.id);
        await this.load(this.state.config.id);
        this.state.notesOpen = true;
    }
    // resolve a review note directly from the Problems rail
    async resolveProblemNote(p) {
        if (!p.note_id) return;
        await this.orm.call("pb.formula.studio", "resolve_note", [p.note_id]);
        await this._loadProblems();
        await this.load(this.state.config.id);
        this.state.probOpen = true;
    }

    // ---- Execution replay (B1) ----
    openReplay() {
        this.state.replayOpen = true;
        this.state.replayData = null;
        this.state.replayStep = -1;
        this.state.replayPlaying = false;
        this._loadReplay(this.state.preview.sample_id);
    }
    closeReplay() {
        this.state.replayPlaying = false;
        if (this._replayTimer) { clearTimeout(this._replayTimer); this._replayTimer = null; }
        this.state.replayOpen = false;
    }
    async _loadReplay(sampleId) {
        this.state.replayBusy = true;
        try {
            this.state.replayData = await this.orm.call("pb.formula.studio", "replay_trace",
                [this.state.config.id, sampleId || false]);
            this.state.replayStep = -1;
        } catch (e) {
            this.state.replayData = { ok: false };
        } finally {
            this.state.replayBusy = false;
        }
    }
    replaySetSample(ev) {
        this.state.replayPlaying = false;
        this._loadReplay(parseInt(ev.target.value, 10));
    }
    get replaySteps() { return (this.state.replayData && this.state.replayData.steps) || []; }
    get replayCurrent() {
        const k = this.state.replayStep;
        return (k >= 0 && k < this.replaySteps.length) ? this.replaySteps[k] : null;
    }
    get replayDone() { return this.state.replayStep >= this.replaySteps.length - 1; }
    // value computed for a step index (visible once we've stepped past it)
    replayStepComputed(idx) { return idx <= this.state.replayStep; }
    replayFmt(item) { return this.fmtTyped({ number_format: item.number_format }, item.value); }
    replayProgressPct() {
        const n = this.replaySteps.length;
        return n ? Math.round(100 * (this.state.replayStep + 1) / n) : 0;
    }
    replayNext() {
        if (this.state.replayStep < this.replaySteps.length - 1) this.state.replayStep++;
        else this.state.replayPlaying = false;
    }
    replayPrev() { if (this.state.replayStep >= 0) this.state.replayStep--; }
    replayReset() { this.state.replayPlaying = false; this.state.replayStep = -1; }
    replayPlayPause() {
        if (this.state.replayPlaying) { this.state.replayPlaying = false; return; }
        if (this.replayDone) this.state.replayStep = -1;   // restart from the top
        this.state.replayPlaying = true;
        this._replayTick();
    }
    _replayTick() {
        if (!this.state.replayPlaying || !this.state.replayOpen) return;
        if (this.state.replayStep >= this.replaySteps.length - 1) { this.state.replayPlaying = false; return; }
        this.state.replayStep++;
        this._replayTimer = setTimeout(() => this._replayTick(), 650);
    }
    replaySeekPct(ev) {
        const n = this.replaySteps.length;
        if (!n) return;
        const pct = parseInt(ev.target.value, 10) / 100;
        this.state.replayStep = Math.min(n - 1, Math.max(-1, Math.round(pct * n) - 1));
    }

    // ---- What-if sliders + cost projection (B8) ----
    async openWhatif() {
        this.state.whatifOpen = true;
        this.state.whatifResult = null;
        this.state.whatifTarget = null;
        this.state.whatifData = await this.orm.call("pb.formula.studio", "whatif_components", [this.state.config.id]);
        // default to the first slidable constant with a non-zero value
        const first = (this.state.whatifData.components || []).find(c => c.value) || (this.state.whatifData.components || [])[0];
        if (first) this.whatifSelectTarget(first.code);
    }
    closeWhatif() {
        this._whatifToken = (this._whatifToken || 0) + 1;   // cancel any in-flight run
        this.state.whatifOpen = false;
    }
    get whatifComp() {
        return (this.state.whatifData && this.state.whatifData.components || []).find(c => c.code === this.state.whatifTarget) || null;
    }
    get whatifCandidate() { return (this.state.whatifBase || 0) * this.state.whatifMult; }
    whatifSelectTarget(code) {
        const c = (this.state.whatifData.components || []).find(x => x.code === code);
        if (!c) return;
        this.state.whatifTarget = code;
        this.state.whatifBase = c.value || 0;
        this.state.whatifMult = 1;
        this.state.whatifResult = null;
        this._runWhatif(200);
    }
    onWhatifTargetChange(ev) { this.whatifSelectTarget(ev.target.value); }
    onWhatifSlide(ev) {
        this.state.whatifMult = parseInt(ev.target.value, 10) / 100;   // 0..200 → 0..2×
        if (this._whatifTimer) clearTimeout(this._whatifTimer);
        this._whatifTimer = setTimeout(() => this._runWhatif(200), 300);   // sampled, debounced
    }
    whatifRunFull() { this._runWhatif(null); }   // exhaustive commit run
    whatifFmtVal(v) {
        const c = this.whatifComp;
        return this.fmtTyped({ number_format: c ? c.number_format : "number" }, v);
    }
    whatifPctChange() {
        const b = this.state.whatifBase;
        return b ? Math.round((this.state.whatifMult - 1) * 1000) / 10 : 0;
    }
    async _runWhatif(limit) {
        if (!this.state.whatifTarget) return;
        const code = this.state.whatifTarget, val = this.whatifCandidate;
        this.state.whatifBusy = true;
        const token = this._whatifToken = (this._whatifToken || 0) + 1;
        try {
            const prep = await this.orm.call("pb.formula.studio", "whatif_prepare",
                [this.state.config.id, code, val, limit || false], {}, { silent: true });
            if (token !== this._whatifToken) { if (prep && prep.sim_id) this.orm.call("pb.formula.studio", "whatif_drop", [prep.sim_id], {}, { silent: true }); return; }
            if (!prep || prep.ok === false || !prep.sim_id) { this.state.whatifResult = { empty: true }; return; }
            this.state.whatifHeadlineName = prep.headline_name || "";
            const ids = prep.payslip_ids || [];
            const CH = 120;
            for (let i = 0; i < ids.length; i += CH) {
                await this.orm.call("pb.formula.studio", "whatif_batch",
                    [{ sim_id: prep.sim_id, payslip_ids: ids.slice(i, i + CH) }], {}, { silent: true });
                if (token !== this._whatifToken) { this.orm.call("pb.formula.studio", "whatif_drop", [prep.sim_id], {}, { silent: true }); return; }
            }
            const res = await this.orm.call("pb.formula.studio", "whatif_result", [prep.sim_id], {}, { silent: true });
            if (token === this._whatifToken) {
                const r = (res && res.result) || null;
                if (r) r.sampled = !!limit;
                this.state.whatifResult = r;
            }
            this.orm.call("pb.formula.studio", "whatif_drop", [prep.sim_id], {}, { silent: true }).catch(() => {});
        } catch (e) { /* transient — keep last result */ }
        finally { if (token === this._whatifToken) this.state.whatifBusy = false; }
    }
    // histogram bar geometry (reuse the F8 idea)
    whatifBarPct(n) {
        const r = this.state.whatifResult;
        if (!r || !r.histogram) return 0;
        let mx = 0;
        for (const b of r.histogram) mx = Math.max(mx, b.neg, b.pos);
        return mx ? Math.round(100 * n / mx) : 0;
    }
    get whatifHistLabels() {
        // SCHEMECTX P1 — the sign follows the scheme, not Vietnam. A rupee
        // scheme showed its bands in dong.
        const c = this.state.config.currency || "₫";
        return { lt10k: `< ${c}10k`, lt100k: `< ${c}100k`, lt1m: `< ${c}1M`, lt10m: `< ${c}10M`, ge10m: `≥ ${c}10M` };
    }

    // ---- Release bundles + sign-off (B3) ----
    openReleases() {
        this.state.releaseOpen = true;
        this.state.releaseTab = "pending";
        this.state.releaseData = null;
        this.state.releaseDetail = null;
        this.state.releaseExpandId = null;
        this._loadReleasePreview();
        this._loadReleaseList();
    }
    closeReleases() { this.state.releaseOpen = false; }
    setReleaseTab(t) { this.state.releaseTab = t; }
    async _loadReleasePreview() {
        this.state.releaseBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "release_preview", [this.state.config.id]);
            this.state.releaseData = r;
            this.state.releaseNarrative = (r && r.narrative) || "";
        } catch (e) { this.state.releaseData = { ok: false }; }
        finally { this.state.releaseBusy = false; }
    }
    async _loadReleaseList() {
        try {
            const r = await this.orm.call("pb.formula.studio", "list_releases", [this.state.config.id]);
            this.state.releaseList = (r && r.releases) || [];
            this.state.releaseLatestId = (r && r.latest_id) || false;
        } catch (e) { this.state.releaseList = []; this.state.releaseLatestId = false; }
    }
    onReleaseNarrative(ev) { this.state.releaseNarrative = ev.target.value; }
    reasonLabel(reason) {
        return { edit: "edited", bulk: "bulk edit", fill: "drag-fill", import: "import",
                 restore: "restored", rename: "renamed", lifecycle: "lifecycle" }[reason] || reason;
    }
    async approveRelease() {
        if (this._lockedNotice()) return;
        if (this.state.releaseBusy) return;
        this.state.releaseBusy = true;
        try {
            const r = await this._schemePropose("release",
                { note: this.state.releaseNarrative });
            if (!r) { return; }
            await this._loadReleasePreview();
            await this._loadReleaseList();
            this.state.releaseTab = "history";
        } catch (e) {
            this.notif.add(_t("Sign-off failed"), { type: "danger" });
        } finally {
            this.state.releaseBusy = false;
        }
    }
    async toggleReleaseDetail(rel) {
        if (this.state.releaseExpandId === rel.id) {
            this.state.releaseExpandId = null;
            this.state.releaseDetail = null;
            return;
        }
        this.state.releaseExpandId = rel.id;
        this.state.releaseDetail = null;
        try {
            const r = await this.orm.call("pb.formula.studio", "release_detail", [rel.id]);
            if (this.state.releaseExpandId === rel.id) this.state.releaseDetail = r;
        } catch (e) { this.state.releaseDetail = { changes: [] }; }
    }

    // ---- W86 — one-action rollback (revert the latest release atomically) ----
    async openRollback(rel) {
        if (this._lockedNotice()) return;
        this.state.rollbackOpen = true;
        this.state.rollbackData = null;
        this.state.rollbackConfirm = "";
        this.state.rollbackSimResult = null;
        this.state.rollbackSimId = null;
        this.state.rollbackBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "rollback_preview", [rel.id]);
            this.state.rollbackData = r;
        } catch (e) { this.state.rollbackData = { ok: false }; }
        finally { this.state.rollbackBusy = false; }
    }
    closeRollback() {
        this.state.rollbackOpen = false;
        const id = this.state.rollbackSimId;   // discard the transient sim — no residue
        this.state.rollbackSimId = null;
        this.state.rollbackSimResult = null;
        if (id) this.orm.call("pb.formula.studio", "simulate_drop", [id], {}, { silent: true }).catch(() => {});
    }
    onRollbackConfirm(ev) { this.state.rollbackConfirm = ev.target.value; }
    get rollbackConfirmOk() {
        const d = this.state.rollbackData;
        return !!(d && d.release && this.state.rollbackConfirm.trim() === d.release.name);
    }
    async runRollbackSim() {
        const d = this.state.rollbackData;
        if (!d || !d.release) return;
        const CHUNK = 100;
        this.state.rollbackSimBusy = true;
        this.state.rollbackSimProgress = 0;
        this.state.rollbackSimResult = null;
        try {
            const prep = await this.orm.call("pb.formula.studio", "rollback_simulate_prepare",
                [d.release.id, null], {}, { silent: true });
            if (!prep || prep.ok === false || !prep.sim_id) {
                this.notif.add((prep && prep.msg) || _t("No historical payslips to simulate against"), { type: "warning" });
                return;
            }
            this.state.rollbackSimId = prep.sim_id;
            const ids = prep.payslip_ids || [];
            if (!ids.length) { this.state.rollbackSimResult = { empty: true }; return; }
            for (let i = 0; i < ids.length; i += CHUNK) {
                await this.orm.call("pb.formula.studio", "simulate_batch",
                    [{ sim_id: prep.sim_id, payslip_ids: ids.slice(i, i + CHUNK) }], {}, { silent: true });
                this.state.rollbackSimProgress = Math.round(100 * Math.min(i + CHUNK, ids.length) / ids.length);
                if (!this.state.rollbackOpen) return;   // user closed → abandon
            }
            const res = await this.orm.call("pb.formula.studio", "simulate_result", [prep.sim_id], {}, { silent: true });
            if (this.state.rollbackOpen) this.state.rollbackSimResult = (res && res.result) || null;
        } catch (e) {
            this.notif.add(_t("Simulation failed"), { type: "danger" });
        } finally { this.state.rollbackSimBusy = false; }
    }
    async applyRollback() {
        const d = this.state.rollbackData;
        if (!d || !d.release || !this.rollbackConfirmOk) return;
        if (this.state.rollbackApplying) return;
        this.state.rollbackApplying = true;
        try {
            const r = await this._schemePropose("rollback",
                { release_id: d.release.id });
            if (!r) { return; }
            this.closeRollback();
            // Only a change that actually happened moves the formulas on screen.
            if (r.applied) { await this.load(this.state.config.id); }
            await this._loadReleasePreview();
            await this._loadReleaseList();
        } catch (e) {
            this.notif.add(_t("Rollback failed"), { type: "danger" });
        } finally { this.state.rollbackApplying = false; }
    }

    // ---- Config Switcher health board (folds in the old Bureau cockpit) ----
    async _loadCsBoard() {
        this.state.csBusy = true;
        try {
            this.state.csBoard = await this.orm.call("pb.formula.studio", "bureau_board", []);
        } catch (e) { this.state.csBoard = { ok: false, cards: [], can_edit: false, company: "" }; }
        finally { this.state.csBusy = false; }
    }
    async csClone(card, ev) {
        if (ev) ev.stopPropagation();
        if (this._lockedNotice()) return;
        this.state.csCloningId = card.id;
        try {
            const r = await this.orm.call("pb.formula.studio", "bureau_clone", [card.id]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Clone failed"), { type: "warning" }); return; }
            this.notif.add(_t("Cloned as “%(name)s”", { name: r.name }), { type: "success" });
            await this._loadCsBoard();
        } finally { this.state.csCloningId = null; }
    }
    // Gallery Delete/Archive — the card already carries the server's verdict, but
    // re-ask so a config that gained payslips since the board loaded can't slip
    // through with a Delete dialog.
    async csRemove(card, ev) {
        if (ev) ev.stopPropagation();
        if (this._lockedNotice()) return;
        let verdict = null;
        try {
            verdict = await this.orm.call("pb.formula.studio", "config_delete_eligibility", [card.id]);
        } catch (e) { /* fall back to the card's own verdict */ }
        const fresh = verdict && verdict.ok ? verdict : card;
        this.askDeleteConfig({
            id: card.id,
            name: card.name,
            rule_count: card.rule_count,
            state: card.state,
            can_delete: fresh.can_delete,
            delete_blocked_by: fresh.delete_blocked_by,
        }, null);
    }

    // ---- Legislation packs (B4) ----
    openLegislation() {
        this.state.legisOpen = true;
        this.state.legisSel = null;
        this.state.legisDetail = null;
        this.state.legisCoverage = null;
        this._loadLegisPacks();
    }
    closeLegislation() { this.state.legisOpen = false; }
    async _loadLegisPacks() {
        this.state.legisBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "legislation_packs", []);
            this.state.legisPacks = (r && r.packs) || [];
            this.state.legisCanEdit = !!(r && r.can_edit);
            // keep the current selection on refresh; on first open land on the
            // pack that needs a rollout, else the first one
            const cur = this.state.legisSel;
            const pick = (cur && this.state.legisPacks.find(p => p.id === cur))
                || this.state.legisPacks.find(p => p.drift > 0)
                || this.state.legisPacks[0];
            if (pick) await this.legisSelect(pick.id);
        } catch (e) { this.state.legisPacks = []; }
        finally { this.state.legisBusy = false; }
    }

    /**
     * What a studio door says back, now that a press can become a request.
     *
     * A legislation pack, a rate table: statutory numbers, and where a route
     * is published they travel it. The answer comes back `ok` with `pending`
     * on it, and a toast saying "Applied · 12 values updated" over a scheme
     * nothing has touched is a control that lies. Returns true when the change
     * really happened.
     */
    _saidSoFar(r, okMsg) {
        if (r && r.pending) {
            this.notif.add(r.message || _t("Sent for approval."),
                           { type: "info" });
            return false;
        }
        if (okMsg) { this.notif.add(okMsg, { type: "success" }); }
        return true;
    }
    async legisSelect(packId) {
        this.state.legisSel = packId;
        this.state.legisDetail = null;
        this.state.legisCoverage = null;
        try {
            const [detail, cov] = await Promise.all([
                this.orm.call("pb.formula.studio", "legislation_detail", [packId]),
                this.orm.call("pb.formula.studio", "legislation_coverage", [packId]),
            ]);
            if (this.state.legisSel !== packId) return;   // superseded by a newer click
            this.state.legisDetail = detail;
            this.state.legisCoverage = cov;
        } catch (e) { /* keep the panes empty */ }
    }
    legisStateLabel(s) { return { draft: _t("Draft"), published: _t("Published"), superseded: _t("Superseded") }[s] || s; }
    // format a statutory value by its number_format (percentage ×100, else ₫)
    legisVal(fmt, v) {
        if (v === null || v === undefined || isNaN(v)) return "—";
        if (fmt === "percentage") return (Math.round(v * 10000) / 100).toLocaleString("en-US") + "%";
        if (fmt === "integer") return Math.round(v).toLocaleString("en-US");
        if (fmt === "number") return (Math.round(v * 100) / 100).toLocaleString("en-US");
        return "₫" + Math.round(v).toLocaleString("en-US");
    }
    get legisSelPack() {
        return (this.state.legisPacks || []).find(p => p.id === this.state.legisSel) || null;
    }
    get legisDriftConfigs() {
        const b = this.state.legisCoverage && this.state.legisCoverage.board;
        return (b || []).filter(x => x.status === "drift");
    }
    async legisApplyOne(configId) {
        if (this._lockedNotice()) return;
        if (this.state.legisApplying) return;
        this.state.legisApplying = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "legislation_apply",
                [this.state.legisSel, configId]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Apply failed"), { type: "warning" }); return; }
            if (!this._saidSoFar(r, _t("Applied · %(count)s values updated", { count: r.total_changed }))) { return; }
            await this.legisSelect(this.state.legisSel);
            await this._afterLegisApply(configId);
        } catch (e) { this.notif.add(_t("Apply failed"), { type: "danger" }); }
        finally { this.state.legisApplying = false; }
    }
    async legisApplyAll() {
        if (this._lockedNotice()) return;
        if (this.state.legisApplying) return;
        const ids = this.legisDriftConfigs.map(x => x.config_id);
        if (!ids.length) return;
        this.state.legisApplying = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "legislation_apply",
                [this.state.legisSel, false, ids]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Roll-out failed"), { type: "warning" }); return; }
            if (!this._saidSoFar(r, _t("Rolled out to %(configs)s configurations · %(values)s values updated", { configs: r.configs_touched, values: r.total_changed }))) { return; }
            await this.legisSelect(this.state.legisSel);
            await this._afterLegisApply(null);
        } catch (e) { this.notif.add(_t("Roll-out failed"), { type: "danger" }); }
        finally { this.state.legisApplying = false; }
    }
    async _afterLegisApply(configId) {
        // refresh the pack coverage roll-ups; reload the open config if it changed
        await this._loadLegisPacks();
        if (configId && this.state.config && this.state.config.id === configId) {
            await this.load(configId);
        }
    }

    // ---- Config branches (B2) ----
    openBranches() {
        this.state.branchOpen = true;
        this.state.branchDiff = null;
        this.state.branchExpandId = null;
        this.state.branchNewName = "";
        this.state.branchNewNote = "";
        this._loadBranches();
    }
    closeBranches() { this.state.branchOpen = false; }
    async _loadBranches() {
        this.state.branchBusy = true;
        try {
            this.state.branchData = await this.orm.call("pb.formula.studio", "list_branches", [this.state.config.id]);
        } catch (e) { this.state.branchData = { ok: false, branches: [] }; }
        finally { this.state.branchBusy = false; }
    }
    onBranchName(ev) { this.state.branchNewName = ev.target.value; }
    onBranchNote(ev) { this.state.branchNewNote = ev.target.value; }
    get branchParentId() {
        // branch the mainline: if we're viewing a branch, its parent is the target
        const cfg = this.state.branchData && this.state.branchData.config;
        return (cfg && cfg.is_branch) ? cfg.parent_id : (cfg ? cfg.id : this.state.config.id);
    }
    async createBranch() {
        if (this._lockedNotice()) return;
        if (this.state.branchCreating) return;
        this.state.branchCreating = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "branch_create",
                [this.branchParentId, this.state.branchNewName, this.state.branchNewNote]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not create branch"), { type: "warning" }); return; }
            this.notif.add(_t("Branch “%(name)s” created", { name: r.name }), { type: "success" });
            this.state.branchNewName = ""; this.state.branchNewNote = "";
            await this._loadBranches();
        } catch (e) { this.notif.add(_t("Branch creation failed"), { type: "danger" }); }
        finally { this.state.branchCreating = false; }
    }
    async toggleBranchDiff(b) {
        if (this.state.branchExpandId === b.id) {
            this.state.branchExpandId = null; this.state.branchDiff = null; return;
        }
        this.state.branchExpandId = b.id;
        this.state.branchDiff = null;
        try {
            const r = await this.orm.call("pb.formula.studio", "branch_diff", [b.id]);
            if (this.state.branchExpandId === b.id) this.state.branchDiff = r;
        } catch (e) { this.state.branchDiff = { ok: false }; }
    }
    async openBranchConfig(b) {
        this.state.branchOpen = false;
        await this.load(b.id);
        this.state.view = "cards";
    }
    async openParentConfig() {
        const cfg = this.state.branchData && this.state.branchData.config;
        if (!cfg || !cfg.parent_id) return;
        this.state.branchOpen = false;
        await this.load(cfg.parent_id);
        this.state.view = "cards";
    }
    async mergeBranch(b) {
        if (this._lockedNotice()) return;
        if (this.state.branchBusy) return;
        this.state.branchBusy = true;
        try {
            const r = await this._schemePropose("merge", { branch_id: b.id });
            if (!r) { return; }
            this.state.branchExpandId = null; this.state.branchDiff = null;
            await this._loadBranches();
        } catch (e) { this.notif.add(_t("Merge failed"), { type: "danger" }); }
        finally { this.state.branchBusy = false; }
    }
    async discardBranch(b) {
        if (this._lockedNotice()) return;
        const r = await this.orm.call("pb.formula.studio", "branch_discard", [b.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Discard failed"), { type: "warning" }); return; }
        this.notif.add(_t("Branch “%(name)s” discarded", { name: b.name }), { type: "info" });
        if (this.state.branchExpandId === b.id) { this.state.branchExpandId = null; this.state.branchDiff = null; }
        await this._loadBranches();
    }

    // ---- Scheme variants (B5) ----
    openVariants() {
        this.state.variantOpen = true;
        this.state.variantDiff = null;
        this.state.variantExpandId = null;
        this.state.variantNewName = "";
        this._loadVariants();
    }
    closeVariants() { this.state.variantOpen = false; }
    async _loadVariants() {
        this.state.variantBusy = true;
        try {
            this.state.variantData = await this.orm.call("pb.formula.studio", "list_variants", [this.state.config.id]);
        } catch (e) { this.state.variantData = { ok: false, variants: [] }; }
        finally { this.state.variantBusy = false; }
    }
    onVariantName(ev) { this.state.variantNewName = ev.target.value; }
    get variantMasterId() {
        const d = this.state.variantData;
        return (d && d.master) ? d.master.id : this.state.config.id;
    }
    async createVariant() {
        if (this._lockedNotice()) return;
        if (this.state.variantCreating) return;
        this.state.variantCreating = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "variant_create",
                [this.variantMasterId, this.state.variantNewName]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not create variant"), { type: "warning" }); return; }
            this.notif.add(_t("Variant “%(name)s” created", { name: r.name }), { type: "success" });
            this.state.variantNewName = "";
            await this._loadVariants();
        } catch (e) { this.notif.add(_t("Variant creation failed"), { type: "danger" }); }
        finally { this.state.variantCreating = false; }
    }
    async toggleVariantDiff(v) {
        if (this.state.variantExpandId === v.id) { this.state.variantExpandId = null; this.state.variantDiff = null; return; }
        this.state.variantExpandId = v.id;
        this.state.variantDiff = null;
        try {
            const r = await this.orm.call("pb.formula.studio", "variant_diff", [v.id]);
            if (this.state.variantExpandId === v.id) this.state.variantDiff = r;
        } catch (e) { this.state.variantDiff = { ok: false }; }
    }
    async _refreshVariantDiff(v) {
        if (this.state.variantExpandId === v.id) {
            this.state.variantDiff = await this.orm.call("pb.formula.studio", "variant_diff", [v.id]);
        }
    }
    async openVariantConfig(v) {
        this.state.variantOpen = false;
        await this.load(v.id);
        this.state.view = "cards";
    }
    async openMasterConfig() {
        const d = this.state.variantData;
        if (!d || !d.master) return;
        this.state.variantOpen = false;
        await this.load(d.master.id);
        this.state.view = "cards";
    }
    async syncVariant(v) {
        if (this._lockedNotice()) return;
        if (this.state.variantSyncing) return;
        this.state.variantSyncing = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "variant_sync", [v.id]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Sync failed"), { type: "warning" }); return; }
            this.notif.add(_t("Synced %(components)s components · %(overrides)s overrides kept", { components: r.synced, overrides: r.preserved }), { type: "success" });
            await this._refreshVariantDiff(v);
            await this._loadVariants();
        } catch (e) { this.notif.add(_t("Sync failed"), { type: "danger" }); }
        finally { this.state.variantSyncing = false; }
    }
    async pushToVariants() {
        if (this._lockedNotice()) return;
        if (this.state.variantSyncing) return;
        this.state.variantSyncing = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "variant_push", [this.variantMasterId]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Push failed"), { type: "warning" }); return; }
            this.notif.add(_t("Pushed to %(variants)s variants · %(updates)s updates", { variants: r.variants, updates: r.total_synced }), { type: "success" });
            this.state.variantExpandId = null; this.state.variantDiff = null;
            await this._loadVariants();
        } catch (e) { this.notif.add(_t("Push failed"), { type: "danger" }); }
        finally { this.state.variantSyncing = false; }
    }
    async toggleOverride(v, row) {
        if (this._lockedNotice()) return;
        const turnOn = !row.overridden;
        const r = await this.orm.call("pb.formula.studio", "variant_toggle_override", [v.id, row.code, turnOn]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not change override"), { type: "warning" }); return; }
        this.notif.add(turnOn
            ? _t("“%(name)s” protected from sync", { name: row.name })
            : _t("“%(name)s” now inherits from master", { name: row.name }), { type: "info" });
        await this._refreshVariantDiff(v);
        await this._loadVariants();
    }
    async detachVariant(v) {
        if (this._lockedNotice()) return;
        const r = await this.orm.call("pb.formula.studio", "variant_detach", [v.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Detach failed"), { type: "warning" }); return; }
        this.notif.add(_t("“%(name)s” detached — now a standalone configuration", { name: v.name }), { type: "info" });
        if (this.state.variantExpandId === v.id) { this.state.variantExpandId = null; this.state.variantDiff = null; }
        await this._loadVariants();
    }

    // ---- Client review shares (B7) ----
    openShare() {
        this.state.shareOpen = true;
        this.state.shareNewClient = "";
        this.state.shareNewRelease = false;
        this.state.shareCopied = null;
        this._loadShares();
    }
    closeShare() { this.state.shareOpen = false; }
    async _loadShares() {
        this.state.shareBusy = true;
        try {
            this.state.shareData = await this.orm.call("pb.formula.studio", "list_review_shares", [this.state.config.id]);
        } catch (e) { this.state.shareData = { ok: false, shares: [] }; }
        finally { this.state.shareBusy = false; }
    }
    onShareClient(ev) { this.state.shareNewClient = ev.target.value; }
    onShareRelease(ev) { this.state.shareNewRelease = ev.target.value ? parseInt(ev.target.value) : false; }
    async createShare() {
        if (this._lockedNotice()) return;
        if (this.state.shareCreating) return;
        this.state.shareCreating = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "create_review_share",
                [this.state.config.id, this.state.shareNewRelease, this.state.shareNewClient, ""]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not create link"), { type: "warning" }); return; }
            this.notif.add(_t("Review link created"), { type: "success" });
            this.state.shareNewClient = "";
            await this._loadShares();
            this._copyShare(r.share);
        } catch (e) { this.notif.add(_t("Failed to create link"), { type: "danger" }); }
        finally { this.state.shareCreating = false; }
    }
    async _copyShare(s) {
        try {
            await navigator.clipboard.writeText(s.url);
            this.state.shareCopied = s.token;
            this.notif.add(_t("Link copied to clipboard"), { type: "info" });
        } catch (e) { /* clipboard unavailable — the field is selectable */ }
    }
    copyShare(s) { this._copyShare(s); }
    async revokeShare(s) {
        if (this._lockedNotice()) return;
        const r = await this.orm.call("pb.formula.studio", "revoke_review_share", [s.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Revoke failed"), { type: "warning" }); return; }
        this.notif.add(_t("Link revoked"), { type: "info" });
        await this._loadShares();
    }
    shareStatusLabel(st) {
        return { active: _t("Active"), viewed: _t("Viewed"), signed: _t("Signed off"), revoked: _t("Revoked"), expired: _t("Expired") }[st] || st;
    }

    // ---- Dependency map (B9) — full-screen graph navigation ----
    openDepMap() {
        this.state.depFocus = null;
        this.state.depHidden = [];
        this.state.depCriticalOn = false;
        this.state.depZoom = 1;
        this.state.depPan = { x: 0, y: 0 };
        this._depFocusSet = null;
        this._buildDepMap();
        this.state.depOpen = true;
        requestAnimationFrame(() => this.fitDepMap());
    }
    closeDepMap() { this.state.depOpen = false; }

    _buildDepMap() {
        const g = this.state.graph || {};
        const raw = g.nodes || [];
        const nodes = raw.map((n) => {
            const c = this.byCol(n.col);
            return {
                id: n.id, col: n.col, code: n.code, name: n.name,
                type: c ? c.type : "formula", group: c ? c.group : "Earnings",
                valid: n.is_valid, onslip: n.appears_on_payslip,
                x: 0, y: 0, w: 160, h: 46, layer: 0,
            };
        });
        const byCol = {};
        nodes.forEach((n) => (byCol[n.col] = n));
        const edges = (g.edges || []).filter((e) => byCol[e[0]] && byCol[e[1]]);
        const incoming = {};
        nodes.forEach((n) => (incoming[n.col] = []));
        edges.forEach(([a, b]) => incoming[b].push(a));
        // longest-path layering: inputs/constants at 0, formulas walk execution order
        const layer = {};
        nodes.forEach((n) => (layer[n.col] = 0));
        const order = (g.execution_order || []).filter((c) => byCol[c]);
        order.forEach((col) => {
            let mx = -1;
            incoming[col].forEach((dep) => (mx = Math.max(mx, layer[dep] || 0)));
            layer[col] = mx + 1;
        });
        // any formula left out of the topo order (cycle remnant) still gets placed
        nodes.forEach((n) => {
            if (n.type === "formula" && !order.includes(n.col)) {
                let mx = 0;
                incoming[n.col].forEach((dep) => (mx = Math.max(mx, (layer[dep] || 0) + 1)));
                layer[n.col] = Math.max(layer[n.col], mx);
            }
        });
        const NW = 160, NH = 46, GX = 78, GY = 16;
        const layerMap = {};
        nodes.forEach((n) => {
            n.layer = layer[n.col];
            (layerMap[n.layer] = layerMap[n.layer] || []).push(n);
        });
        const keys = Object.keys(layerMap).map(Number).sort((a, b) => a - b);
        let maxRows = 1;
        keys.forEach((k) => (maxRows = Math.max(maxRows, layerMap[k].length)));
        const fullH = maxRows * (NH + GY);
        keys.forEach((k, li) => {
            const col = layerMap[k].sort((a, b) => {
                const go = GROUPS.indexOf(a.group) - GROUPS.indexOf(b.group);
                return go !== 0 ? go : this.colToNum(a.col) - this.colToNum(b.col);
            });
            const h = col.length * (NH + GY);
            const oy = (fullH - h) / 2;
            col.forEach((n, ri) => {
                n.x = 32 + li * (NW + GX);
                n.y = 32 + oy + ri * (NH + GY);
                n.w = NW; n.h = NH;
            });
        });
        this._depW = 64 + Math.max(1, keys.length) * (NW + GX) - GX;
        this._depH = 64 + fullH;
        this._depByCol = byCol;
        this._depCycleCols = new Set((g.cycles || []).flatMap((cy) => cy.cols || []));
        this.state.depNodes = nodes;
        this.state.depEdges = edges;
        this.state.depCritical = this._criticalPath(nodes, incoming, layer);
    }

    _criticalPath(nodes, incoming, layer) {
        const ordered = [...nodes].sort((a, b) => layer[a.col] - layer[b.col]);
        const best = {}, prev = {};
        ordered.forEach((n) => {
            best[n.col] = 1; prev[n.col] = null;
            (incoming[n.col] || []).forEach((dep) => {
                if ((best[dep] || 0) + 1 > best[n.col]) { best[n.col] = best[dep] + 1; prev[n.col] = dep; }
            });
        });
        let end = null, mx = -1;
        // prefer a payslip output as the endpoint when tied
        nodes.forEach((n) => {
            const b = best[n.col] + (n.onslip ? 0.5 : 0);
            if (b > mx) { mx = b; end = n.col; }
        });
        const path = [];
        let cur = end;
        while (cur) { path.unshift(cur); cur = prev[cur]; }
        return path;
    }

    // ---- dep-map derived getters + classes ----
    get depStats() {
        const layers = new Set(this.state.depNodes.map((n) => n.layer));
        return {
            nodes: this.state.depNodes.length,
            edges: this.state.depEdges.length,
            depth: layers.size,
            critical: this.state.depCritical.length,
            cycles: (this.state.graph.cycles || []).length,
        };
    }
    /** The dependency map's header figures as one quiet line. */
    get depGlance() {
        const d = this.depStats;
        return [
            { key: "nodes", n: d.nodes, label: _t("components"), tone: "", run: null },
            { key: "depth", n: d.depth, label: _t("layers deep"), tone: "", run: null },
            { key: "critical", n: d.critical, label: _t("longest chain"), tone: "", run: null },
            { key: "cycles", n: d.cycles, label: _t("cycles"), tone: d.cycles ? "rose" : "", run: null },
        ];
    }
    /** The legislation pack's coverage as one quiet line. */
    get legisGlance() {
        const c = (this.state.legisCoverage && this.state.legisCoverage.summary) || {};
        const out = [
            { key: "drift", n: c.drift || 0, label: _t("need update"), tone: c.drift ? "amber" : "", run: null },
            { key: "aligned", n: c.aligned || 0, label: _t("aligned"), tone: c.aligned ? "green" : "", run: null },
            { key: "na", n: c.na || 0, label: _t("n/a"), tone: "", run: null },
        ];
        if (c.drift) {
            out.push({ key: "emp", n: (c.employees_affected || 0).toLocaleString("en-US"), label: _t("employees affected"), tone: "", run: null });
        }
        return out;
    }
    get depGroupsPresent() {
        const seen = new Set(this.state.depNodes.map((n) => n.group));
        return GROUPS.filter((gname) => seen.has(gname));
    }
    depGroupCount(gname) { return this.state.depNodes.filter((n) => n.group === gname).length; }
    _depCritSet() { return new Set(this.state.depCritical); }
    _depCritEdge(a, b) {
        const p = this.state.depCritical;
        for (let i = 0; i < p.length - 1; i++) if (p[i] === a && p[i + 1] === b) return true;
        return false;
    }
    depHiddenGroup(gname) { return this.state.depHidden.includes(gname); }
    toggleDepGroup(gname) {
        const h = this.state.depHidden;
        this.state.depHidden = h.includes(gname) ? h.filter((x) => x !== gname) : [...h, gname];
    }
    toggleDepCritical() { this.state.depCriticalOn = !this.state.depCriticalOn; }
    setDepFocus(n) {
        if (this.state.depFocus === n.col) { this.state.depFocus = null; this._depFocusSet = null; return; }
        this.state.depFocus = n.col;
        this._depFocusSet = new Set([n.col, ...this.upstreamOf(n.col), ...this.downstreamOf(n.col)]);
    }
    clearDepFocus() { this.state.depFocus = null; this._depFocusSet = null; }
    openFromMap(n) {
        this.state.depOpen = false;
        if (this.byCol(n.col)) { this.state.view = "cards"; this.selectComponent(n.id); }
    }
    depNodeCls(n) {
        const cls = ["dep-node", "dg-" + this.catKey(n.group)];
        if (!n.valid) cls.push("invalid");
        if (this._depCycleCols && this._depCycleCols.has(n.col)) cls.push("cycle");
        if (this.state.depCriticalOn && this._depCritSet().has(n.col)) cls.push("crit");
        if (this.state.depHidden.includes(n.group)) cls.push("ghost");
        if (this.state.depFocus) {
            if (n.col === this.state.depFocus) cls.push("focus");
            else if (this._depFocusSet && this._depFocusSet.has(n.col)) cls.push("lit");
            else cls.push("dim");
        }
        return cls.join(" ");
    }
    depEdgeCls(e) {
        const cls = ["dep-edge"];
        const m = this._depByCol || {};
        const a = m[e[0]], b = m[e[1]];
        if (this._depCycleCols && this._depCycleCols.has(e[0]) && this._depCycleCols.has(e[1])) cls.push("cycle");
        if (this.state.depCriticalOn && this._depCritEdge(e[0], e[1])) cls.push("crit");
        if (this.state.depHidden.includes(a && a.group) || this.state.depHidden.includes(b && b.group)) cls.push("ghost");
        if (this.state.depFocus) {
            if (this._depFocusSet && this._depFocusSet.has(e[0]) && this._depFocusSet.has(e[1])) cls.push("lit");
            else cls.push("dim");
        }
        return cls.join(" ");
    }
    depEdgePath(e) {
        const m = this._depByCol;
        if (!m) return "";
        const a = m[e[0]], b = m[e[1]];
        if (!a || !b) return "";
        const x1 = a.x + a.w, y1 = a.y + a.h / 2;
        const x2 = b.x, y2 = b.y + b.h / 2;
        const dx = Math.max(28, Math.abs(x2 - x1) * 0.45);
        return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
    }
    depClip(name) { return (name && name.length > 20) ? name.slice(0, 19) + "…" : (name || ""); }
    get depViewBox() { return `0 0 ${this._depW || 100} ${this._depH || 100}`; }
    get depTransform() { return `translate(${this.state.depPan.x},${this.state.depPan.y}) scale(${this.state.depZoom})`; }

    // ---- pan / zoom ----
    fitDepMap() {
        const el = this.depCanvasRef && this.depCanvasRef.el;
        if (!el || !this._depW) return;
        const cw = el.clientWidth, ch = el.clientHeight;
        const s = Math.min(cw / this._depW, ch / this._depH, 1.4) * 0.94;
        this.state.depZoom = s;
        this.state.depPan = { x: (cw - this._depW * s) / 2, y: (ch - this._depH * s) / 2 };
    }
    depZoomBy(f) {
        const el = this.depCanvasRef && this.depCanvasRef.el;
        const cw = el ? el.clientWidth / 2 : 400, ch = el ? el.clientHeight / 2 : 300;
        const z0 = this.state.depZoom, z1 = Math.min(2.2, Math.max(0.15, z0 * f));
        // keep the viewport centre fixed
        this.state.depPan = {
            x: cw - (cw - this.state.depPan.x) * (z1 / z0),
            y: ch - (ch - this.state.depPan.y) * (z1 / z0),
        };
        this.state.depZoom = z1;
    }
    depZoomIn() { this.depZoomBy(1.2); }
    depZoomOut() { this.depZoomBy(1 / 1.2); }
    onDepWheel(ev) { this.depZoomBy(ev.deltaY < 0 ? 1.1 : 1 / 1.1); }
    onDepDown(ev) {
        if (ev.target.closest && ev.target.closest(".dep-node")) return; // let node clicks through
        this.state.depDragging = true;
        this._depPanStart = { x: ev.clientX - this.state.depPan.x, y: ev.clientY - this.state.depPan.y };
    }
    onDepMove(ev) {
        if (!this.state.depDragging) return;
        this.state.depPan = { x: ev.clientX - this._depPanStart.x, y: ev.clientY - this._depPanStart.y };
    }
    onDepUp() { this.state.depDragging = false; }

    // ---- inline component editor ----
    get editing() { return this.state.editMode && this.selected && this.selected.id === this.state.editId; }
    get draftType() { return this.state.draft.column_type || "formula"; }

    async enterEdit(id) {
        if (this._lockedNotice()) return;
        const rid = id || this.state.selectedId;
        if (!rid) return;
        const d = await this.orm.call("pb.formula.studio", "get_component_edit", [rid]);
        if (!d || !d.ok) { this.notif.add(_t("Could not open the component."), { type: "warning" }); return; }
        delete d.ok;
        this.state.draft = d;
        this.state.labelsMsg = "";
        this.state.editId = rid;
        this.state.editScope = "simple";
        this.state.advOpen = false;
        this.state.editError = "";
        this.state.editMode = true;
        this.state.liveValid = d.column_type === "formula"
            ? { valid: !!this.selected?.is_valid, message: this.selected?.validation_message || "" }
            : null;
    }
    cancelEdit() {
        this.state.editMode = false;
        this.state.editId = null;
        this.state.draft = {};
        this.state.liveValid = null;
        this.state.editError = "";
        if (this._liveTimer) { clearTimeout(this._liveTimer); this._liveTimer = null; }
    }
    setEditScope(scope) { this.state.editScope = scope; }
    toggleAdvanced() { this.state.advOpen = !this.state.advOpen; }

    // ---- COLROLES P2 — role picker on the Cell Editor ----------------------
    // Changing the role is one click; the CONSEQUENCES of that change (stop
    // printing it on the payslip, stop showing it in the grid) are offered as a
    // separate, explicit chip. Never silent — a role change must not quietly
    // rewrite two other switches behind the operator's back.
    get draftRole() { return this.state.draft.column_role || "payroll"; }
    setDraftRole(role) {
        if (this.draftRole === role) return;
        this.state.draft.column_role = role;
        // a person is choosing it, so the picker stops reading "auto-classified"
        this.state.draft.column_role_source = "user";
    }
    get roleDefaultsOffered() {
        return this.state.editMode && this.draftRole !== "payroll"
            && (this.state.draft.appears_on_payslip || this.state.draft.is_visible_in_grid);
    }
    applyRoleDefaults() {
        this.state.draft.appears_on_payslip = false;
        this.state.draft.is_visible_in_grid = false;
    }
    setDraftField(field, ev) {
        const t = ev.target;
        let v = t.type === "checkbox" ? t.checked : t.value;
        if (t.type === "number") v = v === "" ? 0 : parseFloat(v);
        this.state.draft[field] = v;
    }
    // ---- FILLIN P2 C3: the usual answer and the words for each value ----
    // Which control the usual answer takes is the SERVER's judgement (the
    // rule's own `value_label_control`), asked again as the words are typed.
    get labelView() { return this.state.draft.value_label_view || { control: "", options: [] }; }
    get usualControl() { return this.labelView.control || ""; }
    get usualOptions() { return this.labelView.options || []; }
    get usualNumber() { return String(this.state.draft.default_value || 0); }
    get usualKnown() { return this.usualOptions.some((o) => this.isUsual(o)); }
    isUsual(o) { return Math.abs(Number(o.value) - Number(this.state.draft.default_value || 0)) < 1e-9; }
    setUsual(v) {
        if (v === "" || v === null || v === undefined) return;
        const n = Number(v);
        if (isFinite(n)) this.state.draft.default_value = n;
    }
    setValueLabels(text) {
        this.state.draft.value_labels = text;
        clearTimeout(this._labelsTimer);
        this._labelsTimer = setTimeout(async () => {
            try {
                const r = await this.orm.silent.call("pb.formula.studio", "studio_value_labels",
                    [text, this.state.draft.value_kind || "money"]);
                if (this.state.draft.value_labels !== text) return;   // typed on
                this.state.draft.value_label_view = { control: r.control || "", options: r.options || [] };
                this.state.labelsMsg = r.ok ? "" : (r.msg || "");
            } catch { /* a hint, never an error dialog */ }
        }, 300);
    }
    setDraftType(type) {
        this.state.draft.column_type = type;
        if (type === "formula") this.scheduleLiveValidate();
        else this.state.liveValid = null;
    }

    // formula builder
    get paletteColumns() { return this.state.components.filter(c => c.id !== this.state.editId); }
    get paletteOps() { return [{ t: "+", g: "+" }, { t: "-", g: "−" }, { t: "*", g: "×" }, { t: "/", g: "÷" }, { t: "(", g: "(" }, { t: ")", g: ")" }]; }
    // WDGAP PR-A — the everyday functions stay one click away; "All functions"
    // opens the whole list, grouped, each with its help line. All of it comes
    // from the server's one table, so everything offered here really works.
    get paletteFns() {
        const everyday = ["IF", "SUM", "ROUND", "MIN", "MAX", "AND", "OR"];
        const list = this.state.fnList || [];
        if (!list.length) return everyday.map(name => ({ name, signature: name + "(…)", help: "" }));
        return everyday.map(name => list.find(f => f.name === name)).filter(Boolean);
    }
    get paletteFnGroups() {
        const groups = [];
        for (const fn of this.state.fnList || []) {
            let g = groups.find(x => x.key === fn.category);
            if (!g) { g = { key: fn.category, label: fn.category_label, fns: [] }; groups.push(g); }
            g.fns.push(fn);
        }
        return groups;
    }
    toggleFnAll() { this.state.fnAllOpen = !this.state.fnAllOpen; }
    fnTitle(fn) { return fn.help ? `${fn.signature} — ${fn.help}` : fn.signature; }
    // The function the person is typing, with its help line and an example —
    // shown under the palette: the innermost call still open at the end of
    // the draft, or, once every bracket is closed, the outermost one.
    get draftFnHelp() {
        const f = (this.state.draft.excel_formula || "").replace(/"[^"]*"/g, '""');
        const known = (name) => (this.state.fnList || []).find(fn => fn.name === name);
        const stack = [];
        let first = null;
        const re = /([A-Za-z_][A-Za-z0-9_]*)\s*\(|\(|\)/g;
        let m;
        while ((m = re.exec(f))) {
            if (m[1]) {
                const name = m[1].toUpperCase();
                stack.push(name);
                if (!first && known(name)) first = name;
            } else if (m[0] === "(") {
                stack.push(null);
            } else {
                stack.pop();
            }
        }
        for (let i = stack.length - 1; i >= 0; i--) {
            if (stack[i] && known(stack[i])) return known(stack[i]);
        }
        return first ? known(first) : null;
    }
    get draftChips() { return this.chips(this.state.draft.excel_formula || ""); }

    insertToken(text) {
        const inp = this.formulaRef.el;
        const cur = this.state.draft.excel_formula || "";
        let start = cur.length, end = cur.length;
        if (inp) { start = inp.selectionStart ?? cur.length; end = inp.selectionEnd ?? start; }
        const next = cur.slice(0, start) + text + cur.slice(end);
        this.state.draft.excel_formula = next;
        const caret = start + text.length;
        requestAnimationFrame(() => { if (this.formulaRef.el) { this.formulaRef.el.focus(); this.formulaRef.el.setSelectionRange(caret, caret); } });
        this.scheduleLiveValidate();
    }
    onFormulaInput(ev) {
        this.state.draft.excel_formula = ev.target.value;
        this.scheduleLiveValidate();
    }
    scheduleLiveValidate() {
        if (this._liveTimer) clearTimeout(this._liveTimer);
        this._liveTimer = setTimeout(() => this.runLiveValidate(), 260);
    }
    async runLiveValidate() {
        if (this.draftType !== "formula") { this.state.liveValid = null; return; }
        const f = this.state.draft.excel_formula || "";
        try {
            const r = await this.orm.call("pb.formula.studio", "validate_formula_live",
                [this.state.config.id, f, this.state.editId]);
            this.state.liveValid = { valid: r.valid, message: r.message };
        } catch (e) { /* non-fatal */ }
    }
    async saveComponent() {
        if (this.state.editBusy) return;
        this.state.editBusy = true;
        this.state.editError = "";
        try {
            const r = await this.orm.call("pb.formula.studio", "save_component",
                [this.state.editId, this.state.draft]);
            if (!r || !r.ok) {
                const msg = (r && r.msg) ? r.msg : _t("Could not save component");
                this.notif.add(msg, { type: "warning" });
                this.state.editError = msg;
                if (this.draftType === "formula") this.state.liveValid = { valid: false, message: msg };
                return;
            }
            this.notif.add(_t("Component saved"), { type: "success" });
            const cid = this.state.config.id;
            this.cancelEdit();
            await this.load(cid);
            this._applyTests(r.tests);
        } finally { this.state.editBusy = false; }
    }

    chips(formula) {
        if (!formula) return [{ kind: "src", text: "From contract / import" }];
        const re = /("[^"]*")|([A-Za-z_]+)(?=\()|([A-Za-z]+\d+:[A-Za-z]+\d+)|([A-Za-z]+\d+)|(\d+\.?\d*)|([+\-*/^])|([()])|(,)|(<=|>=|<>|[<>=])/g;
        const out = []; let m; const f = formula.replace(/^=/, "");
        while ((m = re.exec(f))) {
            if (m[1]) out.push({ kind: "num", text: m[1] });
            else if (m[2]) out.push({ kind: "func", text: m[2].toUpperCase() });
            else if (m[3]) {
                const [s, e] = m[3].split(":");
                const sc = s.replace(/\d+$/, "").toUpperCase(), ec = e.replace(/\d+$/, "").toUpperCase();
                const cols = this.expandRange(sc, ec);
                out.push({
                    kind: "range", start: sc, end: ec, count: cols.length,
                    startName: (this.byCol(sc) || {}).name || sc,
                    endName: (this.byCol(ec) || {}).name || ec,
                    names: cols.map(col => (this.byCol(col) || {}).name || col),
                });
            }
            else if (m[4]) { const col = m[4].replace(/\d+$/, "").toUpperCase(); const r = this.byCol(col); out.push({ kind: "ref", col, text: r ? r.name : col }); }
            else if (m[5]) out.push({ kind: "num", text: (+m[5]).toLocaleString("en-US") });
            else if (m[6]) out.push({ kind: "op", text: OPSYM[m[6]] || m[6] });
            else if (m[7]) out.push({ kind: "paren", text: m[7] });
            else if (m[8]) out.push({ kind: "comma", text: "," });
            else if (m[9]) out.push({ kind: "op", text: m[9] });
        }
        // Deduction components (Social/Health/Unemployment Insurance, PIT, Loan…)
        // are stored as NEGATIVE values, so a "full net" formula adds them with a
        // "+". Rendering that as a uniform "+" is misleading — it reads as if
        // deductions are added. When a "+" operator sits directly before a
        // deduction chip, display it as "−" (and flag it so we can tint it) so the
        // line reads "Gross − SI − HI − … − PIT" — matching the real arithmetic.
        // Display-only: the stored formula is untouched.
        for (let i = 0; i < out.length - 1; i++) {
            const t = out[i], nxt = out[i + 1];
            if (t.kind === "op" && t.text === "+" && nxt.kind === "ref") {
                const comp = this.byCol(nxt.col);
                if (this.isNegativeComponent(comp)) { t.text = "−"; t.ded = true; }
            }
        }
        return out;
    }

    // ---- tiny Excel-ish parser (client-side; no backend change) ----
    // WDGAP PR-A — the parser and evaluator live in formula_flow_eval.js
    // (moved unchanged, plus the date functions) so the date cases can run
    // against them outside the browser.
    parseFormula(formula) { return parseFlowFormula(formula); }
    evalNode(a) {
        return evalFlowNode(a, { values: this.state.preview.values, expandRange: (s, e) => this.expandRange(s, e) });
    }
    fmtNum(v) { return (Number.isInteger(v) ? v.toString() : String(v)); }

    // ---- flowchart model (result at bottom, leaves at top) ----
    dnode(a) {
        if (!a) return { kind: "num", label: "?", value: 0, children: [] };
        if (a.t === "num") return { kind: "num", label: this.fmtNum(a.v), value: a.v, children: [] };
        if (a.t === "str") return { kind: "num", label: '"' + a.v + '"', value: 0, children: [] };
        if (a.t === "ref") { const c = this.byCol(a.col) || {}; return { kind: "ref", col: a.col, label: c.name || a.col, sub: "Col " + a.col, value: this.state.preview.values[a.col], formula: c.type === "formula", children: [] }; }
        if (a.t === "op") return { kind: "op", label: OPSYM[a.op] || a.op, value: this.evalNode(a), children: [this.dnode(a.l), this.dnode(a.r)] };
        if (a.t === "cmp") return { kind: "op", label: a.op, value: this.evalNode(a), children: [this.dnode(a.l), this.dnode(a.r)] };
        if (a.t === "range") { const cols = this.expandRange(a.start, a.end); return { kind: "fn", label: a.start + ":" + a.end, value: this.evalNode(a), children: cols.map(col => this.dnode({ t: "ref", col })) }; }
        if (a.t === "fn") {
            if (a.name === "IF") { const g = a.args; return { kind: "if", label: "IF", value: this.evalNode(a), children: [this.dnode(g[0]), this.dnode(g[1] || { t: "num", v: 0 }), this.dnode(g[2] || { t: "num", v: 0 })] }; }
            const kids = (a.args || []).flatMap(x => x.t === "range" ? this.expandRange(x.start, x.end).map(col => this.dnode({ t: "ref", col })) : [this.dnode(x)]);
            return { kind: "fn", label: a.name, value: this.evalNode(a), children: kids };
        }
        return { kind: "num", label: "?", value: 0, children: [] };
    }
    nodeColor(n) {
        if (n.kind === "ref") { const c = this.byCol(n.col); return CAT_COLOR[this.catKey(c ? c.group : "Earnings")]; }
        if (n.kind === "num") return "#64748B";
        if (n.kind === "if") return "#B45309";
        if (n.kind === "result") return "#312E81";
        return "#4F46E5";
    }
    fmtNode(n) { return n.kind === "num" ? n.label : this.vnd(n.value); }
    buildFlow(comp) {
        if (!comp || comp.type !== "formula") return null;
        const ast = this.parseFormula(comp.excel_formula);
        const root = { kind: "result", label: comp.name, col: comp.col, value: this.evalNode(ast), children: [this.dnode(ast)] };
        const slotW = 188, boxH = 52, diaH = 92, levelGap = 124, padX = 28, padY = 72;
        let leaf = 0, maxDepth = 0;
        const place = (n, depth) => {
            n.depth = depth; if (depth > maxDepth) maxDepth = depth;
            if (!n.children || !n.children.length) { n.x = leaf * slotW + slotW / 2 + padX; leaf++; }
            else { n.children.forEach(c => place(c, depth + 1)); n.x = n.children.reduce((s, c) => s + c.x, 0) / n.children.length; }
        };
        place(root, 0);
        const width = Math.max(leaf * slotW + padX * 2, 360);
        const height = (maxDepth + 1) * levelGap + padY * 2;
        const yOf = n => (maxDepth - n.depth) * levelGap + padY + (n.kind === "if" ? 20 : 26);
        const nodes = [], edges = [], labels = [];
        let idc = 0;
        const OPCLS = { "+": "op-add", "−": "op-sub", "×": "op-mul", "÷": "op-div", "%": "op-pct", "^": "op-pow",
            "=": "op-cmp", "<": "op-cmp", ">": "op-cmp", "<=": "op-cmp", ">=": "op-cmp", "<>": "op-cmp" };
        const collect = (n) => {
            n.y = yOf(n); n._id = "n" + (idc++);
            nodes.push({ id: n._id, x: n.x, y: n.y, kind: n.kind, label: n.label, value: this.fmtNode(n), sub: n.sub || "", color: this.nodeColor(n), ref: n.col, formula: !!n.formula, opCls: (n.kind === "op" ? (OPCLS[n.label] || "op-mul") : "") });
            (n.children || []).forEach(collect);
        };
        collect(root);
        const eWalk = (n) => {
            const ph = (n.kind === "if" ? diaH : boxH);
            (n.children || []).forEach((c, ci) => {
                const chh = (c.kind === "if" ? diaH : boxH);
                const ay = c.y + chh / 2, by = n.y - ph / 2, ax = c.x, bx = n.x;
                const d = `M ${ax} ${ay} C ${ax} ${(ay + by) / 2} ${bx} ${(ay + by) / 2} ${bx} ${by}`;
                edges.push({ d, color: this.nodeColor(c) });
                if (n.kind === "if") { const lab = ci === 0 ? _t("if") : (ci === 1 ? _t("Yes") : _t("No")); labels.push({ text: lab, cls: ci === 1 ? "yes" : (ci === 2 ? "no" : ""), x: (ax + bx) / 2, y: (ay + by) / 2 }); }
                eWalk(c);
            });
        };
        eWalk(root);
        return { nodes, edges, labels, width, height };
    }
    get inlineFlow() { return this.buildFlow(this.selected); }
    get modalComp() { const col = this.state.flowStack[this.state.flowStack.length - 1]; return this.byCol(col); }
    get modalFlow() { return this.modalComp ? this.buildFlow(this.modalComp) : null; }
    get modalCrumbs() { return this.state.flowStack.map(c => ({ col: c, name: (this.byCol(c) || {}).name || c })); }

    openExpand() { if (this.selected && this.selected.type === "formula") { this.state.flowStack = [this.selected.col]; this.state.flowZoom = null; this.state.flowOpen = true; } }
    flowDrill(col) {
        if (!this.byCol(col)) return;
        this.state.flowZoom = null;
        if (this.state.flowOpen) {
            if (this.state.flowStack[this.state.flowStack.length - 1] !== col) this.state.flowStack = [...this.state.flowStack, col];
        } else { this.state.flowStack = [col]; this.state.flowOpen = true; }
    }
    crumbTo(i) { this.state.flowZoom = null; this.state.flowStack = this.state.flowStack.slice(0, i + 1); }
    closeFlow() { this.state.flowOpen = false; }
    flowNodeClick(ev, n) { if (ev) ev.stopPropagation(); if (n && n.formula) this.flowDrill(n.ref); }

    // ---- Grab-to-pan the flow canvas (drag empty space to move the diagram) ----
    onPanStart(ev) {
        // left button only; don't hijack clicks on nodes / buttons (drill-in must work)
        if (ev.button !== 0 || ev.target.closest(".node-box, .node-diamond, button, a")) return;
        const el = ev.currentTarget;
        this._pan = { el, x: ev.clientX, y: ev.clientY, sl: el.scrollLeft, st: el.scrollTop, id: ev.pointerId };
        try { el.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
        el.classList.add("grabbing");
    }
    onPanMove(ev) {
        const p = this._pan;
        if (!p) return;
        p.el.scrollLeft = p.sl - (ev.clientX - p.x);
        p.el.scrollTop = p.st - (ev.clientY - p.y);
    }
    onPanEnd() {
        const p = this._pan;
        if (!p) return;
        try { p.el.releasePointerCapture(p.id); } catch (e) { /* ignore */ }
        p.el.classList.remove("grabbing");
        this._pan = null;
    }

    // ---- expand-modal zoom (fit by default, +/- to blow up/down) ----
    _fitZoom() {
        const canvas = document.querySelector(".fc-modal .fc-canvas");
        const flow = this.modalFlow;
        if (!canvas || !flow) return 1;
        const pad = 28;
        return Math.min((canvas.clientWidth - pad) / flow.width, (canvas.clientHeight - pad) / flow.height, 1.5);
    }
    applyZoom() {
        if (!this.state.flowOpen) return;
        const canvas = document.querySelector(".fc-modal .fc-canvas");
        const wrap = canvas && canvas.querySelector(".fc-zoomwrap");
        const stage = wrap && wrap.querySelector(".fc-stage");
        const flow = this.modalFlow;
        if (!canvas || !wrap || !stage || !flow) return;
        const fit = this._fitZoom();
        const z = (this.state.flowZoom != null ? this.state.flowZoom : fit);
        this._curZoom = z;
        stage.style.transformOrigin = "top left";
        stage.style.transform = "scale(" + z + ")";
        wrap.style.width = (flow.width * z) + "px";
        wrap.style.height = (flow.height * z) + "px";
        wrap.style.margin = "0 auto";        // centre horizontally; scrolls when zoomed in
        const lbl = document.querySelector(".fc-zoom .zlabel");
        if (lbl) lbl.textContent = Math.round(z * 100) + "%";
    }
    zoomIn() { this.state.flowZoom = (this._curZoom || this._fitZoom()) * 1.2; this.applyZoom(); }
    zoomOut() { this.state.flowZoom = Math.max(0.15, (this._curZoom || this._fitZoom()) / 1.2); this.applyZoom(); }
    zoomFit() { this.state.flowZoom = null; this.applyZoom(); }
    // Mouse-wheel zoom, anchored on the cursor (point under the pointer stays put).
    onWheel(ev) {
        if (!this.state.flowOpen) return;
        ev.preventDefault();
        const canvas = ev.currentTarget;
        const prev = this._curZoom || this._fitZoom();
        const next = Math.max(0.15, Math.min(prev * (ev.deltaY < 0 ? 1.1 : 1 / 1.1), 4));
        if (next === prev) return;
        const rect = canvas.getBoundingClientRect();
        const ox = canvas.scrollLeft + (ev.clientX - rect.left);
        const oy = canvas.scrollTop + (ev.clientY - rect.top);
        const ratio = next / prev;
        this.state.flowZoom = next;
        this.applyZoom();
        canvas.scrollLeft = ox * ratio - (ev.clientX - rect.left);
        canvas.scrollTop = oy * ratio - (ev.clientY - rect.top);
    }
    // inline flow always fits its window (Expand to see complex ones bigger)
    applyInlineFit() {
        const container = document.querySelector(".pbfs-editor .fc-inline");
        const wrap = container && container.querySelector(".fc-zoomwrap");
        const stage = wrap && wrap.querySelector(".fc-stage");
        const flow = this.inlineFlow;
        if (!container || !wrap || !stage || !flow) return;
        const pad = 18;
        const z = Math.min((container.clientWidth - pad) / flow.width, (container.clientHeight - pad) / flow.height, 1);
        stage.style.transformOrigin = "top left";
        stage.style.transform = "scale(" + z + ")";
        wrap.style.width = (flow.width * z) + "px";
        wrap.style.height = (flow.height * z) + "px";
    }

    // ---- dependency arrows (imperative SVG over the two left panes) ----
    toggleArrows() { this.state.arrowsOn = !this.state.arrowsOn; this.redrawArrows(); }
    redrawArrows() {
        if (this._arrowsDestroyed || this._arrowFrame) return;
        this._arrowFrame = requestAnimationFrame(() => {
            this._arrowFrame = requestAnimationFrame(() => {
                this._arrowFrame = null;
                if (!this._arrowsDestroyed) this.drawArrows();
            });
        });
    }
    _bindArrowEvents() {
        const targets = [document.querySelector(".pbfs-outline"), document.querySelector(".pbfs-editor"), document.querySelector(".pbfs-test"), window];
        if (this._arrowTargets && targets.every((el, i) => el === this._arrowTargets[i])) return;
        for (const remove of this._arrowListeners || []) remove();
        this._arrowTargets = targets;
        this._arrowListeners = [];
        for (const el of targets) {
            if (!el) continue;
            const event = el === window ? "resize" : "scroll";
            const listener = () => this.redrawArrows();
            el.addEventListener(event, listener, { passive: true });
            this._arrowListeners.push(() => el.removeEventListener(event, listener));
        }
    }

    _observeWorkspace() {
        const work = this.workRef.el;
        if (!work || work === this._observedWorkspace) return;
        if (this._workObserver) this._workObserver.disconnect();
        this._observedWorkspace = work;
        this._workObserver = new ResizeObserver(([entry]) => {
            const width = Math.round(entry.contentRect.width);
            if (width !== this.state.workspaceWidth) this.state.workspaceWidth = width;
            this.redrawArrows();
        });
        this._workObserver.observe(work);
    }
    get panelWidths() {
        // Reserve room for the calculation card as well as both resize handles.
        const available = Math.max(484, (this.state.workspaceWidth || 1200) - 316);
        let outline = this.state.outlineCollapsed ? 44 : Math.max(220, Math.min(500, this.state.outlineWidth));
        let preview = this.state.previewCollapsed ? 44 : Math.max(260, Math.min(500, this.state.previewWidth));
        const excess = Math.max(0, outline + preview - available);
        if (excess) {
            const roomLeft = Math.max(0, outline - (this.state.outlineCollapsed ? 44 : 220));
            const roomRight = Math.max(0, preview - (this.state.previewCollapsed ? 44 : 260));
            const room = roomLeft + roomRight;
            if (room) { outline -= excess * roomLeft / room; preview -= excess * roomRight / room; }
        }
        return { outline: Math.round(outline), preview: Math.round(preview) };
    }
    get panelStyle() {
        const widths = this.panelWidths;
        return `--pbfs-outline-width:${widths.outline}px;--pbfs-preview-width:${widths.preview}px`;
    }
    togglePanel(which) {
        this.state[which + "Collapsed"] = !this.state[which + "Collapsed"];
        this.redrawArrows();
    }
    resizePanel(which, width) {
        const other = which === "outline" ? "preview" : "outline";
        const min = which === "outline" ? 220 : 260;
        const max = Math.max(min, Math.min(500, (this.state.workspaceWidth || 1200) - 316 - this.panelWidths[other]));
        this.state[which + "Width"] = Math.round(Math.max(min, Math.min(max, width)));
        this.redrawArrows();
    }
    startPanelResize(which, event) {
        if (event.button !== 0 || this.state[which + "Collapsed"]) return;
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        this._panelDrag = { which, pointerId: event.pointerId, x: event.clientX, width: this.panelWidths[which] };
    }
    movePanelResize(event) {
        const drag = this._panelDrag;
        if (!drag || drag.pointerId !== event.pointerId) return;
        const delta = (event.clientX - drag.x) * (drag.which === "outline" ? 1 : -1);
        this.resizePanel(drag.which, drag.width + delta);
    }
    endPanelResize(event) {
        if (this._panelDrag && this._panelDrag.pointerId === event.pointerId) this._panelDrag = null;
    }
    keyboardPanelResize(which, event) {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        if (this.state[which + "Collapsed"]) this.togglePanel(which);
        let width = this.panelWidths[which];
        if (event.key === "Home") width = 0;
        else if (event.key === "End") width = 500;
        else width += (event.key === "ArrowRight" ? 1 : -1) * (which === "outline" ? 1 : -1) * (event.shiftKey ? 40 : 20);
        this.resizePanel(which, width);
    }
    // scrollIntoView on an element inside a closed drawer scrolls the action
    // container horizontally to "reveal" the off-canvas panel, displacing the
    // whole workspace — only ever scroll to rows inside an on-canvas panel.
    _panelOnCanvas(sel) {
        const el = document.querySelector(sel);
        if (!el) return null;
        const st = getComputedStyle(el);
        return st.display !== "none" && st.visibility !== "hidden" ? el : null;
    }
    scrollToCol(col) {
        const panel = this._panelOnCanvas(".pbfs-outline");
        const row = panel && panel.querySelector(`.ol-item[data-col="${col}"]`);
        if (!row) return;
        row.scrollIntoView({ behavior: "smooth", block: "center" });
        row.classList.add("pulse"); setTimeout(() => row.classList.remove("pulse"), 950);
    }
    _arrow(layer, sx, sy, tipx, ty, color, onClick, dur, clampPt) {
        const NS = "http://www.w3.org/2000/svg";
        const rtl = tipx < sx;                       // pointing left?
        const basex = tipx + (rtl ? 14 : -14);
        const dx = basex - sx, c1 = sx + dx * 0.45, c2 = sx + dx * 0.55;
        const d = `M ${sx} ${sy} C ${c1} ${sy} ${c2} ${ty} ${basex} ${ty}`;
        const p = document.createElementNS(NS, "path");
        p.setAttribute("d", d); p.setAttribute("fill", "none"); p.setAttribute("stroke", color);
        p.setAttribute("stroke-width", "2.6"); p.setAttribute("stroke-linecap", "round");
        p.style.pointerEvents = "stroke";
        if (onClick) { p.style.cursor = "pointer"; p.addEventListener("click", onClick); }
        layer.appendChild(p);
        const dot = document.createElementNS(NS, "circle");
        dot.setAttribute("r", "3.6"); dot.setAttribute("fill", color); dot.style.pointerEvents = "none";
        const am = document.createElementNS(NS, "animateMotion");
        am.setAttribute("dur", dur + "s"); am.setAttribute("repeatCount", "indefinite"); am.setAttribute("path", d);
        dot.appendChild(am); layer.appendChild(dot);
        const head = document.createElementNS(NS, "polygon");
        head.setAttribute("points", `${tipx},${ty} ${basex},${ty - 7} ${basex},${ty + 7}`);
        head.setAttribute("fill", color);
        if (onClick) { head.style.cursor = "pointer"; head.style.pointerEvents = "auto"; head.addEventListener("click", onClick); }
        layer.appendChild(head);
        if (clampPt) { const t = document.createElementNS(NS, "circle"); t.setAttribute("cx", clampPt[0]); t.setAttribute("cy", clampPt[1]); t.setAttribute("r", "4"); t.setAttribute("fill", color); layer.appendChild(t); }
    }
    drawArrows() {
        const layer = document.getElementById("pbfsArrows");
        const work = document.querySelector(".pbfs-work");
        if (!layer || !work) return;
        const card = document.querySelector(".pbfs-editor .ed-card");
        const outline = document.querySelector(".pbfs-outline");
        const editor = document.querySelector(".pbfs-editor");
        const preview = document.querySelector(".pbfs-test");
        layer.innerHTML = "";
        const wr = work.getBoundingClientRect();
        layer.setAttribute("width", wr.width); layer.setAttribute("height", wr.height);
        layer.style.width = wr.width + "px"; layer.style.height = wr.height + "px";
        const c = this.selected;
        if (!this.state.arrowsOn || !card || !outline || !editor || !c || c.type !== "formula") return;
        // a hidden or off-canvas panel (display:none, drawer mode) has a useless
        // rect — drawing to it produces a line sweeping across the screen
        const anchorable = (el) => {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const st = getComputedStyle(el);
            return r.width > 5 && st.visibility !== "hidden" && st.position !== "absolute" && !el.classList.contains("pbfs-panel-collapsed");
        };
        if (!anchorable(outline)) return;
        const deps = this.depColsOf(c);
        const cardR = card.getBoundingClientRect(), olR = outline.getBoundingClientRect(), edR = editor.getBoundingClientRect();
        // anchor arrowheads near the editor's vertical centre so they stay visible while scrolling
        const centerY = edR.top + edR.height / 2 - wr.top;
        const edTop = edR.top - wr.top + 34, edBot = edR.bottom - wr.top - 34;
        const gap = 34, n = deps.length;
        // ---- input arrows: dependency rows -> left edge of the card ----
        deps.forEach((col, i) => {
            const row = outline.querySelector(`.ol-item[data-col="${col}"]`);
            if (!row) return;
            const rr = row.getBoundingClientRect();
            let sy = rr.top + rr.height / 2 - wr.top;
            const bandTop = olR.top - wr.top + 8, bandBot = olR.bottom - wr.top - 8;
            const clamped = sy < bandTop || sy > bandBot;
            sy = Math.max(bandTop, Math.min(bandBot, sy));
            const sx = olR.right - wr.left - 6;
            const tipx = cardR.left - wr.left + 6;
            let ty = centerY - (n - 1) * gap / 2 + i * gap;
            ty = Math.max(edTop, Math.min(edBot, ty));
            // SPOTLIGHT — lines carry one meaning each: teal feeds in
            this._arrow(layer, sx, sy, tipx, ty, ARROW_IN, () => this.scrollToCol(col), (7.5 + i * 0.7), clamped ? [sx, sy] : null);
        });
        // ---- output arrows: right edge of the card -> the live preview ----
        //   indigo: this component's own result row
        //   pink:   every component that USES it (its direct dependents)
        if (preview && anchorable(preview)) {
            const pvR = preview.getBoundingClientRect();
            const pT = pvR.top - wr.top + 8, pB = pvR.bottom - wr.top - 8;
            const uses = Array.from(this.relSets.uses);
            const targets = [{ col: c.col, color: ARROW_SELF }].concat(uses.map(col => ({ col, color: ARROW_OUT })));
            const m = targets.length, ogap = 30;
            targets.forEach((t, i) => {
                const row = preview.querySelector(`.tp-row[data-col="${t.col}"]`);
                const sx = cardR.right - wr.left + 4;
                let sy = centerY - (m - 1) * ogap / 2 + i * ogap;
                sy = Math.max(edTop, Math.min(edBot, sy));
                const tipx = pvR.left - wr.left + 4;
                let ty = sy, clampedOut = false;
                if (row) {
                    const orr = row.getBoundingClientRect();
                    ty = orr.top + orr.height / 2 - wr.top;
                    clampedOut = ty < pT || ty > pB;
                    ty = Math.max(pT, Math.min(pB, ty));
                } else if (i > 0) {
                    return;   // a used-by row folded away under "Related only" — no line to nowhere
                }
                this._arrow(layer, sx, sy, tipx, ty, t.color, () => this.scrollToPreviewCol(t.col), 8.5 + i * 0.6, clampedOut ? [tipx, ty] : null);
            });
        }
    }
    scrollToPreviewCol(col) {
        const panel = this._panelOnCanvas(".pbfs-test");
        const row = panel && panel.querySelector(`.tp-row[data-col="${col}"]`);
        if (!row) return;
        row.scrollIntoView({ behavior: "smooth", block: "center" });
        row.classList.add("pulse"); setTimeout(() => row.classList.remove("pulse"), 950);
    }

    // ---- sample switching ----
    // Cycle the active sample among the NON-pinned samples so a pinned sample is
    // never also the active one (W4 invariant, D-F4).
    // ==================================================================
    // RD46 — preview against a real person.
    //
    // The panel used to offer made-up samples only, and on a scheme with none
    // it showed a column of zeros — which reads as "the formulas produce
    // nothing" rather than "nobody has given me anyone to try". Picking a pay
    // run and then a person fills it with that employee's real numbers.
    //
    // ALWAYS A COPY. The server evaluates on an in-memory record and writes
    // nothing, so a formula edited while somebody's real pay is on screen
    // cannot reach their payslip. That is why the picker does NOT lock editing:
    // trying a change against a real case is the whole point of it. Locking
    // happens only in audit mode, which is a different door (a payslip's
    // "Show the calculation").
    // ==================================================================
    async openPersonPicker() {
        this.state.personBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "preview_runs",
                [this.state.config.id]);
            this.state.personRuns = (r && r.runs) || [];
            this.state.personPicker = "runs";
        } finally {
            this.state.personBusy = false;
        }
    }
    closePersonPicker() { this.state.personPicker = false; }

    // WDGAP W2-C — work back from take-home, for the real person on screen.
    // The card is a calculator: it reads this person's payslip inputs and
    // writes nothing. Without a person there is nobody's pay to work from,
    // so the picker opens instead of an empty card.
    openTakeHome() {
        const cfg = this.state.config;
        if (!cfg || !cfg.id) { return; }
        this.state.cmdOpen = false;
        this.state.paletteOpen = false;
        if (!this.state.personPayslipId) {
            this.notif.add(_t("Pick a real employee first — the calculator works from their own pay."),
                { type: "info" });
            this.state.previewDrawer = true;
            this.state.previewCollapsed = false;
            this.openPersonPicker();
            return;
        }
        // One card at a time: a double click must not stack two.
        if (this._takeHomeOpen) { return; }
        this._takeHomeOpen = true;
        openTakeHome(this.overlay, { configId: cfg.id, payslipId: this.state.personPayslipId },
            () => { this._takeHomeOpen = false; });
    }

    async pickPersonRun(runId) {
        this.state.personBusy = true;
        this.state.personRunId = runId;
        try {
            const r = await this.orm.call("pb.formula.studio", "preview_people",
                [runId, this.state.config.id]);
            this.state.personPeople = (r && r.people) || [];
            this.state.personPicker = "people";
        } finally {
            this.state.personBusy = false;
        }
    }

    async pickPerson(payslipId) {
        this.state.personBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "preview_from_payslip",
                [this.state.config.id, payslipId, this.state.personAnon]);
            if (r && r.ok) {
                this.state.preview = r;
                this.state.personPayslipId = payslipId;
                this.state.personPicker = false;
            } else {
                this.notif.add(_t("Could not read that payslip's numbers."),
                    { type: "warning" });
            }
        } finally {
            this.state.personBusy = false;
        }
    }

    // Back to the made-up samples. Explicit rather than implicit: leaving a
    // real person on screen by accident is how somebody ends up reading one
    // employee's pay as if it were the scheme's typical case.
    async clearPerson() {
        this.state.personPayslipId = false;
        const sid = this.state.samples.length ? this.state.samples[0].id : false;
        this.state.preview = sid
            ? await this.orm.call("pb.formula.studio", "compute_preview",
                [this.state.config.id, sid])
            : { sample_id: false, values: {} };
    }

    async keepPersonAsSample() {
        if (!this.state.personPayslipId) return;
        const r = await this.orm.call("pb.formula.studio", "preview_keep_as_sample",
            [this.state.config.id, this.state.personPayslipId, true]);
        if (r && r.ok) {
            this.notif.add(_t("Kept as sample “%s”", r.name || ""), { type: "success" });
            await this.load(this.state.config.id);
        } else {
            this.notif.add(_t("Could not keep that as a sample."), { type: "warning" });
        }
    }

    // Re-apply whatever the panel was showing after a reload. A person preview
    // has no sample id, so the old `if (sampleId)` guard silently dropped it and
    // the panel fell back to a sample the moment a formula was saved — exactly
    // when you most want to see the effect on the person you are looking at.
    async _rd46RestorePreview(cfgId, sampleId) {
        if (this.state.personPayslipId) {
            const r = await this.orm.call("pb.formula.studio", "preview_from_payslip",
                [cfgId, this.state.personPayslipId, this.state.personAnon]);
            if (r && r.ok) { this.state.preview = r; return; }
        }
        if (sampleId) {
            this.state.preview = await this.orm.call("pb.formula.studio",
                "compute_preview", [cfgId, sampleId]);
        }
    }

    // Audit mode is a lock against changing a live scheme by accident while
    // explaining one person's pay. It is NOT a permission boundary — the ACL is
    // that, and it is unchanged — so the way out is offered plainly rather than
    // hidden.
    leaveAuditMode() {
        this.state.auditMode = false;
        this.state.canEdit = true;
    }

    async cycleSample() {
        this.state.personPayslipId = false;   // RD46 — a sample replaces the person

        const avail = this.state.samples.filter(s => !this.state.pinnedSamples.includes(s.id));
        if (avail.length < 2) return;
        const idx = avail.findIndex(s => s.id === this.state.preview.sample_id);
        const next = avail[(idx + 1) % avail.length];   // idx === -1 → first available
        this.state.preview = await this.orm.call("pb.formula.studio", "compute_preview", [this.state.config.id, next.id]);
    }

    // ---- lifecycle ----
    async advance() {
        const r = await this.orm.call("pb.formula.studio", "advance", [this.state.config.id]);
        if (!r.ok) { this.notif.add(r.message || _t("Action blocked"), { type: "warning" }); }
        else { this.notif.add(_t("Now %(state)s", { state: r.state || "" }), { type: "success" }); }
        await this.load(this.state.config.id);
    }
    async runValidate() {
        const r = await this.orm.call("pb.formula.studio", "validate", [this.state.config.id]);
        this.notif.add(r.ok ? _t("Validation complete") : (r.message || _t("Validation failed")), { type: r.ok ? "success" : "warning" });
        await this.load(this.state.config.id);
    }
    async runTests() {
        const r = await this.orm.call("pb.formula.studio", "run_tests", [this.state.config.id]);
        if (r.ok) this.notif.add(_t("%(passed)s/%(total)s tests passed", { passed: r.passed, total: r.total }), { type: r.failed ? "warning" : "success" });
        else this.notif.add(r.message || _t("Test run failed"), { type: "danger" });
        await this.load(this.state.config.id);
    }

    // ---- config settings surface ----
    /**
     * SCHEMECTX P3 — Settings opens the guided journey, in edit mode.
     *
     * Everything this configuration's settings panel edited now lives in the
     * journey, on the step where the decision belongs, so there is ONE screen
     * that describes a payroll configuration instead of two that can disagree.
     *
     * `pb_blueprint` depends on this module and not the other way round, so
     * this has to PROBE rather than import: the action tag may not be
     * registered, the service model may not exist, and `bp_adopt` may refuse
     * (another company). Every one of those falls back to the old panel while
     * it is still here, and to a plain sentence once it is gone.
     */
    async openApplicationSources() {
        if (!this.state.config?.id) { return; }
        const action = await this.orm.call("hr.formula.config", "action_application_source_settings", [[this.state.config.id]]);
        return this.action.doAction(action);
    }

    async openSettings() {
        if (!this.state.config || !this.state.config.id) return;
        const cid = this.state.config.id;
        if (registry.category("actions").contains("pb_blueprint")) {
            let adopted = null;
            try {
                adopted = await this.orm.call("pb.blueprint.studio", "bp_adopt", [cid]);
            } catch (e) {
                adopted = null;         // not installed, or the call blew up
            }
            if (adopted && adopted.ok) {
                const signal = { config_id: cid, mode: adopted.mode || "edit" };
                this.action.doAction({
                    type: "ir.actions.client",
                    tag: "pb_blueprint",
                    target: "current",
                    params: { ...signal },
                    context: { ...signal, pb_back: {
                        label: this.state.config.name || _t("Back"),
                        tag: "pb_formula_studio",
                        context: { config_id: cid },
                    } },
                }, { clearBreadcrumbs: true });
                return;
            }
            if (adopted && adopted.reason) {
                // A refusal with a reason is an answer, not a reason to show a
                // second screen that would refuse the same thing differently.
                this.notif.add(adopted.reason, { type: "warning", sticky: true });
                return;
            }
        }
        await this.openSettingsPanel();
    }

    /**
     * The fallback, and it is deliberately still here.
     *
     * `pb_blueprint` is a separate module. A studio installed without it must
     * say where the settings went rather than show a blank tab — which is
     * exactly the dead end the design bar forbids.
     */
    openSettingsPanel() {
        this.setView("settings");
    }

    /**
     * The Health tab: where this configuration is in its life, and what the
     * engine can see wrong with it.
     *
     * The execution order, the unused components and the circular references
     * were a sub-tab of the Settings panel and have no home in the journey —
     * they are about the SHAPE of a configuration rather than a decision
     * anybody takes during setup. They get a tab of their own, with the
     * lifecycle rail and its actions, which is the other half of the same
     * question.
     */
    /** The stage rail on the Health tab, read from the configuration itself. */
    healthStageCls(stage) {
        const order = ["draft", "testing", "validated", "active"];
        const current = (this.state.config && this.state.config.state) || "draft";
        if (current === "archived") return "muted";
        const cur = order.indexOf(current), i = order.indexOf(stage);
        return i < cur ? "done" : (i === cur ? "current" : "todo");
    }

    async openHealth() {
        if (!this.state.config || !this.state.config.id) return;
        this.setView("health");
        if (!this.state.settings) { await this.loadSettings(); }
    }
    /**
     * The status and the option lists, for the Health tab.
     *
     * `get_config_settings` stays exactly where it was: it is now the guided
     * setup's backend as well as this tab's, and one contract read by two
     * screens is the whole point of the change (rule 8a).
     */
    async loadSettings() {
        const d = await this.orm.call("pb.formula.studio", "get_config_settings", [this.state.config.id]);
        if (!d || !d.ok) { this.notif.add(_t("Could not read this configuration's health."), { type: "warning" }); return; }
        this.state.settings = d;
    }

    /**
     * WDGAP W2-F (F-4) — "Tax year starts in", the scheme form's own field.
     * The server answers with the scheme form's warning when finished
     * payslips exist; nothing is saved until the person says "Change it".
     */
    async onTaxYearChange(ev) {
        const ty = this.state.settings && this.state.settings.tax_year;
        const month = ev.target.value;
        if (!ty || !month || month === ty.month) { return; }
        ev.target.value = ty.month;     // the select shows what is saved
        await this._saveTaxYear(month, false);
    }

    async confirmTaxYear() {
        const pending = this.state.taxYearPending;
        if (pending) { await this._saveTaxYear(pending.month, true); }
    }

    cancelTaxYear() { this.state.taxYearPending = null; }

    async _saveTaxYear(month, confirmed) {
        if (!this.state.config || this.state.taxYearBusy) { return; }
        this.state.taxYearBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "save_tax_year_start",
                [this.state.config.id, month, confirmed]);
            if (r && r.needs_confirm) {
                this.state.taxYearPending = { month, label: r.month_label, warning: r.warning };
                return;
            }
            this.state.taxYearPending = null;
            if (r && r.ok) {
                if (r.tax_year) { this.state.settings.tax_year = r.tax_year; }
                if (r.msg) { this.notif.add(r.msg, { type: "success" }); }
            } else {
                this.notif.add((r && r.msg) || _t("The tax year could not be changed."), { type: "warning" });
            }
        } catch (e) {
            this.state.taxYearPending = null;
            this.notif.add(_t("The tax year could not be changed."), { type: "warning" });
        } finally {
            this.state.taxYearBusy = false;
        }
    }
    // ---- W97 — period comparison view ----
    async openCompare() {
        if (this.state.empty) return;
        this.state.view = "compare";
        this.state.cmpResult = null;
        this.state.cmpId = null;
        this.state.cmpBusy = false;
        this.state.cmpProgress = 0;
        this.state.cmpMoversOpen = false;
        await this._loadCompareRuns();
        if (this.state.cmpMode === "budget") await this._loadBudgets();
    }
    async openCompareBudget() {
        this.state.cmpMode = "budget";
        await this.openCompare();
    }
    async _loadCompareRuns() {
        try {
            const r = await this.orm.call("pb.formula.studio", "compare_runs", [this.state.config.id]);
            this.state.cmpRuns = (r && r.runs) || [];
            this.state.cmpCurrency = (r && r.currency) || "";
            if (this.state.cmpRuns.length >= 2) {
                this.state.cmpB = this.state.cmpRuns[0].id;    // newest period = B (the "after")
                this.state.cmpA = this.state.cmpRuns[1].id;    // prior period  = A (the "before")
            } else { this.state.cmpA = null; this.state.cmpB = null; }
        } catch (e) { this.state.cmpRuns = []; }
    }
    onCmpPick(side, ev) {
        const v = parseInt(ev.target.value, 10) || null;
        if (side === "a") this.state.cmpA = v; else this.state.cmpB = v;
    }
    async runCompare() {
        if (!this.state.cmpA || !this.state.cmpB) { this.notif.add(_t("Pick two periods to compare"), { type: "warning" }); return; }
        if (this.state.cmpA === this.state.cmpB) { this.notif.add(_t("Pick two different periods"), { type: "warning" }); return; }
        const CHUNK = 100;
        this.state.cmpBusy = true;
        this.state.cmpProgress = 0;
        this.state.cmpResult = null;
        this.state.cmpMoversOpen = false;
        this.state.cmpNarrate = null;
        try {
            const prep = await this.orm.call("pb.formula.studio", "compare_prepare",
                [this.state.config.id, this.state.cmpA, this.state.cmpB, this.experience.outcome || false], {}, { silent: true });
            if (!prep || prep.ok === false || !prep.cmp_id) {
                this.notif.add((prep && prep.msg) || _t("Comparison failed"), { type: "warning" });
                return;
            }
            this.state.cmpId = prep.cmp_id;
            const pairs = prep.pairs || [];
            if (!pairs.length) { this.state.cmpResult = { empty: true, matched: 0 }; return; }
            for (let i = 0; i < pairs.length; i += CHUNK) {
                await this.orm.call("pb.formula.studio", "compare_batch",
                    [{ cmp_id: prep.cmp_id, pairs: pairs.slice(i, i + CHUNK) }], {}, { silent: true });
                this.state.cmpProgress = Math.round(100 * Math.min(i + CHUNK, pairs.length) / pairs.length);
                if (this.state.view !== "compare") return;   // user navigated away → abandon
            }
            const res = await this.orm.call("pb.formula.studio", "compare_result",
                [prep.cmp_id], {}, { silent: true });
            if (this.state.view === "compare") this.state.cmpResult = (res && res.result) || null;
        } catch (e) {
            this.notif.add(_t("Comparison failed"), { type: "danger" });
        } finally { this.state.cmpBusy = false; }
    }
    cmpSetSort(key) {
        if (this.state.cmpSort === key) this.state.cmpSortDir = -this.state.cmpSortDir;
        else { this.state.cmpSort = key; this.state.cmpSortDir = -1; }
    }
    get cmpComponents() {
        const r = this.state.cmpResult;
        if (!r || !r.components) return [];
        const key = this.state.cmpSort || "delta";
        const dir = this.state.cmpSortDir || -1;
        const arr = r.components.slice();
        arr.sort((a, b) => {
            if (key === "code") return dir * String(a.code).localeCompare(String(b.code));
            return dir * (Math.abs(a[key] ?? 0) - Math.abs(b[key] ?? 0));
        });
        return arr;
    }
    get cmpMaxDelta() {
        const r = this.state.cmpResult;
        if (!r || !r.components) return 0;
        let m = 0;
        for (const c of r.components) m = Math.max(m, Math.abs(c.delta || 0));
        return m;
    }
    // delta-pct heat tint: 0..0.16 alpha green (up) / red (down)
    cmpHeat(delta) {
        const m = this.cmpMaxDelta;
        if (!m || !delta) return "";
        const a = Math.min(0.16, 0.16 * Math.abs(delta) / m).toFixed(3);
        return delta > 0 ? `background: rgba(15,138,99,${a});` : `background: rgba(220,38,38,${a});`;
    }
    toggleCmpMovers() { this.state.cmpMoversOpen = !this.state.cmpMoversOpen; }
    // W48 — narrate the finished comparison (deterministic floor, LLM polish when keyed)
    async openNarrate() {
        if (!this.state.cmpId || this.state.cmpNarrateBusy) return;
        this.state.cmpNarrateBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "narrate_comparison",
                [this.state.cmpId, this.state.cmpNarrateLang], {}, { silent: true });
            this.state.cmpNarrate = (r && r.ok) ? r : null;
            if (!this.state.cmpNarrate) this.notif.add(_t("Could not narrate this comparison"), { type: "warning" });
        } catch (e) {
            this.notif.add(_t("Narration failed"), { type: "warning" });
        } finally { this.state.cmpNarrateBusy = false; }
    }
    async setNarrateLang(lang) {
        if (this.state.cmpNarrateLang === lang) return;
        this.state.cmpNarrateLang = lang;
        if (this.state.cmpNarrate) await this.openNarrate();   // re-narrate in the new language
    }
    copyNarrate() {
        const t = ((this.state.cmpNarrate && this.state.cmpNarrate.blocks) || []).join("\n");
        if (t && navigator.clipboard) {
            navigator.clipboard.writeText(t).then(() => this.notif.add(_t("Narrative copied"), { type: "success" }));
        }
    }

    // ==== W95 (WP-H) — budget vs actual ====
    async setCmpMode(mode) {
        if (this.state.cmpMode === mode) return;
        this.state.cmpMode = mode;
        this.state.cmpResult = null;      // a mode switch invalidates the prior fold
        this.state.cmpNarrate = null;
        if (mode === "budget") await this._loadBudgets();
    }
    async _loadBudgets() {
        try {
            const r = await this.orm.call("pb.formula.studio", "budget_list", [this.state.config.id]);
            this.state.budgets = (r && r.budgets) || [];
            this.state.budgetCanEdit = !!(r && r.can_edit);
            if (this.state.budgets.length && !this.state.budgets.find((b) => b.id === this.state.budgetSel)) {
                this.state.budgetSel = this.state.budgets[0].id;
            } else if (!this.state.budgets.length) {
                this.state.budgetSel = null;
            }
        } catch (e) { this.state.budgets = []; }
    }
    onBudgetPick(ev) { this.state.budgetSel = parseInt(ev.target.value, 10) || null; }
    async runBudgetCompare() {
        if (!this.state.budgetSel) { this.notif.add(_t("Pick or create a budget first"), { type: "warning" }); return; }
        if (!this.state.cmpB) { this.notif.add(_t("Pick a payrun to measure against"), { type: "warning" }); return; }
        const CHUNK = 100;
        this.state.cmpBusy = true;
        this.state.cmpProgress = 0;
        this.state.cmpResult = null;
        this.state.cmpNarrate = null;
        try {
            const prep = await this.orm.call("pb.formula.studio", "budget_prepare",
                [this.state.config.id, this.state.budgetSel, this.state.cmpB], {}, { silent: true });
            if (!prep || prep.ok === false || !prep.cmp_id) {
                this.notif.add((prep && prep.msg) || _t("Budget comparison failed"), { type: "warning" });
                return;
            }
            this.state.cmpId = prep.cmp_id;
            const pairs = prep.pairs || [];
            for (let i = 0; i < pairs.length; i += CHUNK) {
                await this.orm.call("pb.formula.studio", "compare_batch",
                    [{ cmp_id: prep.cmp_id, pairs: pairs.slice(i, i + CHUNK) }], {}, { silent: true });
                this.state.cmpProgress = pairs.length ? Math.round(100 * Math.min(i + CHUNK, pairs.length) / pairs.length) : 100;
                if (this.state.view !== "compare") return;
            }
            const res = await this.orm.call("pb.formula.studio", "compare_result",
                [prep.cmp_id], {}, { silent: true });
            if (this.state.view === "compare") this.state.cmpResult = (res && res.result) || null;
        } catch (e) {
            this.notif.add(_t("Budget comparison failed"), { type: "danger" });
        } finally { this.state.cmpBusy = false; }
    }
    // — editor overlay (manager-gated writes; reads open) —
    async openBudgetEditor(budgetId) {
        if (this._lockedNotice()) return;     // read-only: say so, never a silent no-op
        this.state.budgetBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "budget_get",
                [this.state.config.id, budgetId || false]);
            if (!r || !r.ok) { this.notif.add(_t("Could not open the budget editor"), { type: "warning" }); return; }
            const head = r.budget || {};
            this.state.budgetEdit = {
                id: head.id || null,
                name: head.name || "",
                period_label: head.period_label || "",
                note: head.note || "",
                rows: (r.components || []).map((c) => ({ ...c, amount: c.amount || 0 })),
                orphans: (r.orphans || []).map((o) => ({ ...o })),
            };
            this.state.budgetSeedRun = (this.state.cmpRuns[0] && this.state.cmpRuns[0].id) || null;
            this.state.budgetEditOpen = true;
        } catch (e) {
            this.notif.add(_t("Could not open the budget editor"), { type: "danger" });
        } finally { this.state.budgetBusy = false; }
    }
    newBudget() { this.openBudgetEditor(null); }
    closeBudgetEditor() { this.state.budgetEditOpen = false; this.state.budgetEdit = null; }
    onBudgetHead(field, ev) { if (this.state.budgetEdit) this.state.budgetEdit[field] = ev.target.value; }
    onBudgetAmount(code, ev) {
        const e = this.state.budgetEdit; if (!e) return;
        const row = e.rows.find((r) => r.code === code) || e.orphans.find((r) => r.code === code);
        if (row) row.amount = ev.target.value;
    }
    dropOrphan(code) {
        const e = this.state.budgetEdit; if (!e) return;
        e.orphans = e.orphans.filter((o) => o.code !== code);
    }
    onSeedRunPick(ev) { this.state.budgetSeedRun = parseInt(ev.target.value, 10) || null; }
    async seedBudgetFromRun() {
        const e = this.state.budgetEdit;
        if (!e || !this.state.budgetSeedRun) { this.notif.add(_t("Pick a payrun to seed from"), { type: "warning" }); return; }
        this.state.budgetBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "budget_seed_from_run",
                [this.state.config.id, this.state.budgetSeedRun], {}, { silent: true });
            const amounts = (r && r.amounts) || {};
            for (const row of e.rows) row.amount = amounts[row.code] != null ? amounts[row.code] : row.amount;
            this.notif.add(_t("Amounts seeded from the payrun"), { type: "success" });
        } catch (err) {
            this.notif.add(_t("Could not seed from that payrun"), { type: "warning" });
        } finally { this.state.budgetBusy = false; }
    }
    // seed from an on-screen PERIOD compare (client-side, no RPC) — uses the "after" sums
    get canSeedFromCompare() {
        const r = this.state.cmpResult;
        return !!(r && !r.empty && r.mode !== "budget" && r.components && r.components.length);
    }
    seedBudgetFromCompare() {
        const e = this.state.budgetEdit; const r = this.state.cmpResult;
        if (!e || !this.canSeedFromCompare) return;
        const bycode = {};
        for (const c of r.components) bycode[c.code] = c.sum_b;
        for (const row of e.rows) if (bycode[row.code] != null) row.amount = bycode[row.code];
        this.notif.add(_t("Amounts seeded from the on-screen comparison"), { type: "success" });
    }
    async saveBudget() {
        const e = this.state.budgetEdit;
        if (!e || this.state.budgetBusy) return;
        if (!(e.name || "").trim()) { this.notif.add(_t("A budget needs a name"), { type: "warning" }); return; }
        const lines = {};
        for (const row of e.rows) {
            const v = String(row.amount ?? "").trim();
            if (v !== "" && Number(v) !== 0) lines[row.code] = Number(v);
        }
        for (const o of e.orphans) {   // kept orphan lines persist unless dropped
            const v = String(o.amount ?? "").trim();
            if (v !== "") lines[o.code] = Number(v);
        }
        this.state.budgetBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "budget_save", [{
                id: e.id || false, config_id: this.state.config.id,
                name: e.name, period_label: e.period_label, note: e.note, lines,
            }]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not save budget"), { type: "warning" }); return; }
            await this._loadBudgets();
            this.state.budgetSel = r.budget.id;
            this.state.budgetEditOpen = false;
            this.state.budgetEdit = null;
            this.notif.add(_t("Budget saved"), { type: "success" });
        } catch (err) {
            this.notif.add(_t("Could not save budget"), { type: "danger" });
        } finally { this.state.budgetBusy = false; }
    }
    async deleteBudget(b) {
        if (this._lockedNotice() || this.state.budgetBusy) return;
        this.state.budgetBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "budget_delete", [b.id]);
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not delete budget"), { type: "warning" }); return; }
            if (this.state.budgetSel === b.id) this.state.budgetSel = null;
            if (this.state.budgetEdit && this.state.budgetEdit.id === b.id) this.closeBudgetEditor();
            await this._loadBudgets();
            this.notif.add(_t("Budget deleted"), { type: "success" });
        } catch (err) {
            this.notif.add(_t("Could not delete budget"), { type: "danger" });
        } finally { this.state.budgetBusy = false; }
    }
    get budgetEditByGroup() {
        const e = this.state.budgetEdit;
        if (!e) return [];
        const order = ["Earnings", "Deductions", EMPLOYER_GROUP, "Totals", "Inputs"];
        const seen = {};
        const groups = [];
        for (const row of e.rows) {
            const g = row.group || "Earnings";
            if (!seen[g]) { seen[g] = { group: g, rows: [] }; groups.push(seen[g]); }
            seen[g].rows.push(row);
        }
        groups.sort((a, b) => (order.indexOf(a.group) + 99) - (order.indexOf(b.group) + 99) || a.group.localeCompare(b.group));
        return groups;
    }

    // ==== W98 (WP-H) — offer calculator (read-only, in-memory) ====
    async openOfferCalc() {
        if (this.state.empty) return;
        this.state.moreOpen = false;
        this.state.offerOpen = true;
        this.state.offerResult = null;
        try {
            const d = await this.orm.call("pb.formula.studio", "get_test_data", [this.state.config.id]);
            this.state.offerCurrency = (d && d.currency) || "";
            this.state.offerSamples = (d && d.samples) || [];
            this.state.offerInputs = ((d && d.input_components) || []).map((i) => ({
                code: i.code, col: i.col, name: i.name || i.code, value: i.default || 0,
            }));
        } catch (e) { this.state.offerInputs = []; }
        this._offerRun();
    }
    closeOfferCalc() { this.state.offerOpen = false; }
    onOfferInput(code, ev) {
        const row = this.state.offerInputs.find((i) => i.code === code);
        if (row) row.value = ev.target.value;
        this._offerSchedule();
    }
    _offerSchedule() {
        if (this._offerTimer) clearTimeout(this._offerTimer);
        this._offerTimer = setTimeout(() => this._offerRun(), 320);   // C8 — one RPC per pause
    }
    async _offerRun() {
        const token = ++this._offerToken;
        const inputs = {};
        for (const i of this.state.offerInputs) {
            const v = String(i.value ?? "").trim();
            // Send the raw value — the server coerces numeric strings and passes
            // text inputs (name/department columns) through to the evaluator.
            if (v !== "") inputs[i.code] = v;
        }
        this.state.offerBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "offer_calc",
                [this.state.config.id, inputs], {}, { silent: true });
            if (token !== this._offerToken) return;   // superseded by a newer keystroke
            if (!r || !r.ok) { this.state.offerResult = null; if (r && r.msg) this.notif.add(r.msg, { type: "warning" }); return; }
            this.state.offerResult = r;
        } catch (e) {
            if (token === this._offerToken) this.state.offerResult = null;
        } finally {
            if (token === this._offerToken) this.state.offerBusy = false;
        }
    }
    async offerFromSample(ev) {
        const sid = parseInt(ev.target.value, 10);
        if (!sid) return;
        try {
            const r = await this.orm.call("pb.formula.studio", "offer_sample_inputs", [sid]);
            const vals = (r && r.inputs) || {};
            for (const i of this.state.offerInputs) if (vals[i.code] != null) i.value = vals[i.code];
            this._offerRun();
        } catch (e) { this.notif.add(_t("Could not load that sample"), { type: "warning" }); }
    }
    get offerGroups() {
        const r = this.state.offerResult;
        if (!r || !r.rows) return [];
        const order = ["Earnings", "Deductions", EMPLOYER_GROUP, "Totals", "Inputs"];
        const seen = {}, groups = [];
        for (const row of r.rows) {
            const g = row.group || "Earnings";
            if (!seen[g]) { seen[g] = { group: g, rows: [] }; groups.push(seen[g]); }
            seen[g].rows.push(row);
        }
        groups.sort((a, b) => (order.indexOf(a.group) + 99) - (order.indexOf(b.group) + 99));
        return groups;
    }
    copyOfferSummary() {
        const r = this.state.offerResult;
        if (!r) return;
        const cur = this.state.offerCurrency || "";
        const money = (v) => cur + Math.round(v || 0).toLocaleString("en-US");
        const lines = [];
        lines.push("Offer — " + (this.state.config.name || ""));
        lines.push(new Date().toLocaleDateString("en-GB"));
        lines.push("");
        lines.push("Inputs:");
        for (const i of this.state.offerInputs) lines.push("  " + (i.name || i.code) + ": " + i.value);
        lines.push("");
        lines.push("Breakdown (payslip components):");
        for (const row of r.rows) {
            if (row.appears_on_payslip) lines.push("  " + row.code + " (" + row.name + "): " + this.offerVal(row));
        }
        if (r.net_code) { lines.push(""); lines.push("Net (" + r.net_code + "): " + money(r.net_value)); }
        const text = lines.join("\n");
        if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => this.notif.add(_t("Offer summary copied"), { type: "success" }));
    }
    offerMoney(v) { return (this.state.offerCurrency || "") + Math.round(v || 0).toLocaleString("en-US"); }
    offerVal(row) {
        // The server formats every non-money value by its value type (days,
        // multipliers, rates); only an amount gets the currency prefix.
        if (row.display) return row.display;
        return this.offerMoney(row.value || 0);
    }

    // ---- Test & Validate workbench ----
    async openTest() {
        await this.loadTestData();
        this.state.view = "test";
    }
    async loadTestData(keepSel) {
        const d = await this.orm.call("pb.formula.studio", "get_test_data", [this.state.config.id]);
        if (!d || !d.ok) return;
        this.state.test = d;
        // W83 — coverage strip: one extra RPC per load (not per-sample).
        this.state.testCoverage = await this.orm.call(
            "pb.formula.studio", "get_test_coverage", [this.state.config.id]);
        if (!keepSel || !d.samples.some(s => s.id === this.state.testSampleId)) {
            const first = d.samples[0];
            if (first) { await this.selectSample(first.id); } else { this.state.testSampleId = null; this.state.testDetail = null; }
        } else {
            await this.loadSampleDetail(this.state.testSampleId);
        }
    }
    async selectSample(id) { this.state.testSampleId = id; await this.loadSampleDetail(id); }
    async loadSampleDetail(id) {
        const d = await this.orm.call("pb.formula.studio", "get_sample_detail", [id]);
        this.state.testDetail = (d && d.ok) ? d : null;
    }
    get testSample() { return this.state.test.samples.find(s => s.id === this.state.testSampleId) || null; }
    tcell(v) { return (v === null || v === undefined || v === "") ? "—" : this.vnd(v); }
    toggleTestGen() {
        this.state.testGenOpen = !this.state.testGenOpen;
        if (!this.state.testGenOpen) this.state.genMode = null;
    }
    // W83 — coverage strip
    toggleCoverage() { this.state.coverageOpen = !this.state.coverageOpen; }
    coverageJump(ruleId) { this.state.coverageOpen = false; this.findJump(ruleId); }
    // W84 — boundary-value generation panel (inside the Generate dropdown)
    backToGenMenu() { this.state.genMode = null; }
    async openBoundaryPanel() {
        this.state.genMode = "boundary";
        this.state.boundaryResult = null;
        this.state.boundaryBusy = true;
        this.state.boundaryCands = null;
        const r = await this.orm.call("pb.formula.studio", "boundary_candidates", [this.state.config.id]);
        this.state.boundaryBusy = false;
        this.state.boundaryCands = (r && r.ok) ? r : { candidates: [], reachable: 0, unreachable: 0 };
        // default: all reachable edges checked
        this.state.boundaryPicks = this.state.boundaryCands.candidates.filter(c => c.reachable).map(c => c.key);
        if (this.state.boundaryBase === null) {
            const first = this.state.test.samples[0];
            this.state.boundaryBase = first ? first.id : null;
        }
    }
    toggleBoundaryPick(key) {
        const p = this.state.boundaryPicks, i = p.indexOf(key);
        if (i >= 0) p.splice(i, 1); else p.push(key);
    }
    setBoundaryBase(ev) { const v = parseInt(ev.target.value, 10); this.state.boundaryBase = isNaN(v) ? null : v; }
    async runBoundaryGen() {
        const picks = (this.state.boundaryCands.candidates || [])
            .filter(c => c.reachable && this.state.boundaryPicks.includes(c.key));
        if (!picks.length) { this.notif.add(_t("Select at least one reachable edge."), { type: "warning" }); return; }
        this.state.boundaryBusy = true;
        const r = await this.orm.call("pb.formula.studio", "generate_boundary_samples",
            [this.state.config.id, picks, this.state.boundaryBase]);
        this.state.boundaryBusy = false;
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not generate"), { type: "warning" }); return; }
        this.state.boundaryResult = { created: r.created, skipped: r.skipped, capped: r.capped };
        const summary = `${r.created} created` + (r.skipped ? `, ${r.skipped} skipped` : "") + (r.capped ? `, ${r.capped} over cap` : "");
        this.notif.add(_t("Boundary samples: %(summary)s", { summary }), { type: r.created ? "success" : "info" });
        await this.loadTestData(true);   // refresh samples + coverage strip
        if (r.created) {
            const gen = this.state.test.samples.filter(s => s.source_type === "generated");
            const last = gen[gen.length - 1];
            if (last) { this.state.testGenOpen = false; this.state.genMode = null; await this.selectSample(last.id); }
        }
    }
    // W84 — confirm characterization baselines (unconfirmed → chip-neutral until confirmed)
    get hasUnconfirmed() { return (this.state.test.samples || []).some(s => s.expected_confirmed === false); }
    async confirmBaseline(id) {
        const r = await this.orm.call("pb.formula.studio", "confirm_sample_expected", [id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not confirm"), { type: "warning" }); return; }
        this.state.testDetail = r; this._syncSampleVerdict(r); this._applyTests(r.tests);
        this.notif.add(_t("Baseline confirmed"), { type: "success" });
    }
    async confirmAllBaselines() {
        const r = await this.orm.call("pb.formula.studio", "confirm_all_samples", [this.state.config.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not confirm"), { type: "warning" }); return; }
        this.state.test.samples = r.samples; this._applyTests(r.tests);
        if (this.state.testSampleId) await this.loadSampleDetail(this.state.testSampleId);
        this.notif.add(_t("%(count)s baselines confirmed", { count: r.confirmed }), { type: "success" });
    }
    // W49 — AI-proposed profiles (LLM proposes inputs; engine computes the baseline)
    async openAiPanel() {
        this.state.genMode = "ai";
        this.state.aiBusy = true; this.state.aiError = "";
        this.state.aiProps = null; this.state.aiPicks = []; this.state.aiRejected = [];
        const r = await this.orm.call("pb.formula.studio", "ai_propose_samples", [this.state.config.id]);
        this.state.aiBusy = false;
        if (!r || !r.ok) { this.state.aiError = (r && r.reason) || _t("AI is unavailable."); this.state.aiProps = []; return; }
        this.state.aiProps = r.proposals || [];
        this.state.aiRejected = r.rejected || [];
        this.state.aiPicks = this.state.aiProps.map((_p, i) => i);   // all checked by default
    }
    toggleAiPick(i) {
        const p = this.state.aiPicks, k = p.indexOf(i);
        if (k >= 0) p.splice(k, 1); else p.push(i);
    }
    async acceptAiSamples() {
        const chosen = (this.state.aiProps || []).filter((_p, i) => this.state.aiPicks.includes(i));
        if (!chosen.length) { this.notif.add(_t("Select at least one profile."), { type: "warning" }); return; }
        this.state.aiBusy = true;
        const r = await this.orm.call("pb.formula.studio", "create_ai_samples", [this.state.config.id, chosen]);
        this.state.aiBusy = false;
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not add samples"), { type: "warning" }); return; }
        this.notif.add(_t("%(count)s AI profiles added", { count: r.created }), { type: "success" });
        this.state.testGenOpen = false; this.state.genMode = null;
        await this.loadTestData(true);
        const gen = this.state.test.samples.filter(s => s.source_type === "generated");
        const last = gen[gen.length - 1];
        if (last) await this.selectSample(last.id);
    }
    toggleTestInputs() { this.state.testInputsOpen = !this.state.testInputsOpen; }
    setRandomField(field, ev) { const v = parseFloat(ev.target.value); this.state[field] = isNaN(v) ? 0 : v; }
    onTestInput(code, ev) {
        const val = ev.target.value;
        if (this._testTimer) clearTimeout(this._testTimer);
        this._testTimer = setTimeout(async () => {
            const r = await this.orm.call("pb.formula.studio", "save_sample_inputs", [this.state.testSampleId, { [code]: val }]);
            if (r && r.ok) { this.state.testDetail = r; this._syncSampleVerdict(r); }
        }, 320);
    }
    _syncSampleVerdict(detail) {
        const s = this.state.test.samples.find(x => x.id === detail.id);
        if (s) { s.verdict = detail.verdict; s.has_expected = detail.has_expected; s.expected_confirmed = detail.expected_confirmed; }
    }
    async addManualSample() {
        this.state.testGenOpen = false;
        const r = await this.orm.call("pb.formula.studio", "add_manual_sample", [this.state.config.id]);
        if (!r || !r.ok) { this.notif.add(_t("Could not add sample"), { type: "warning" }); return; }
        this.state.test.samples = r.samples;
        await this.selectSample(r.sample_id);
        this.state.testInputsOpen = true;  // manual samples are about editing inputs
    }
    async generateRandom() {
        this.state.testGenOpen = false;
        const r = await this.orm.call("pb.formula.studio", "generate_random_samples",
            [this.state.config.id, this.state.randomCount, this.state.randomMin, this.state.randomMax]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not generate"), { type: "warning" }); return; }
        this.notif.add(_t("%(count)s random samples added", { count: this.state.randomCount }), { type: "success" });
        this.state.test.samples = r.samples;
        const last = r.samples[r.samples.length - 1];
        if (last) await this.selectSample(last.id);
    }
    async generateFromWizard(source) {
        this.state.testGenOpen = false;
        const r = await this.orm.call("pb.formula.studio", "cfg_generate_wizard", [this.state.config.id, source]);
        if (r && r.ok && r.action) {
            this.action.doAction(r.action, { onClose: () => this.loadTestData(true) });
        }
    }
    async snapshotExpected() {
        const r = await this.orm.call("pb.formula.studio", "snapshot_expected", [this.state.testSampleId]);
        if (r && r.ok) { this.state.testDetail = r; this._syncSampleVerdict(r); this.notif.add(_t("Baseline saved"), { type: "success" }); }
    }
    async clearExpected() {
        const r = await this.orm.call("pb.formula.studio", "clear_expected", [this.state.testSampleId]);
        if (r && r.ok) { this.state.testDetail = r; this._syncSampleVerdict(r); }
    }
    async deleteSample(id) {
        const s = this.state.test.samples.find(x => x.id === id);
        if (!window.confirm(`Delete ${s ? s.name : "this sample"}?`)) return;
        const r = await this.orm.call("pb.formula.studio", "delete_sample", [id]);
        if (r && r.ok) {
            this.state.test.samples = r.samples;
            if (this.state.testSampleId === id) {
                const first = r.samples[0];
                if (first) await this.selectSample(first.id); else { this.state.testSampleId = null; this.state.testDetail = null; }
            }
        }
    }
    async renameSample(ev) {
        const name = ev.target.value;
        await this.orm.call("pb.formula.studio", "rename_sample", [this.state.testSampleId, name]);
        const s = this.state.test.samples.find(x => x.id === this.state.testSampleId);
        if (s) s.name = name;
    }
    async runAllTests() {
        const r = await this.orm.call("pb.formula.studio", "cfg_run_tests", [this.state.config.id]);
        this.notif.add((r && r.notif) || _t("Tests run"), { type: "success" });
        await this.loadTestData(true);
    }
    // ---- jump from a test sample into the Cards (formula) view ----
    async openInFormulaView() {
        if (!this.state.testSampleId) return;
        await this.load(this.state.config.id);  // refresh cards sample list so the preview header resolves
        // keep the W4 invariant (active ∉ pinnedSamples): jumping to a pinned sample unpins it
        this.state.pinnedSamples = this.state.pinnedSamples.filter(x => x !== this.state.testSampleId);
        this.state.preview = await this.orm.call("pb.formula.studio", "compute_preview",
            [this.state.config.id, this.state.testSampleId]);
        this.state.view = "cards";
    }
    // ---- Excel template export / import ----
    async exportTestTemplate() {
        const r = await this.orm.call("pb.formula.studio", "export_test_template", [this.state.config.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not export template"), { type: "warning" }); return; }
        const bin = atob(r.file_b64);
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        const url = URL.createObjectURL(new Blob([bytes], { type: r.mimetype }));
        const a = document.createElement("a");
        a.href = url; a.download = r.filename; a.click();
        URL.revokeObjectURL(url);
        this.notif.add(_t("Template downloaded"), { type: "success" });
    }
    // W41 — export the whole config as a *living* .xlsx (real Excel formulas,
    // one row per sample, rate tables on a reference sheet). Clones the
    // exportTestTemplate blob-download path (D-L3).
    async exportLivingWorkbook() {
        if (this.state.empty) return;
        const r = await this.orm.call("pb.formula.studio", "export_living_workbook", [this.state.config.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not export workbook"), { type: "warning" }); return; }
        const bin = atob(r.file_b64);
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        const url = URL.createObjectURL(new Blob([bytes], { type: r.mimetype }));
        const a = document.createElement("a");
        a.href = url; a.download = r.filename; a.click();
        URL.revokeObjectURL(url);
        this.notif.add(r.note || _t("Workbook downloaded"), { type: r.note ? "info" : "success" });
    }
    triggerImport() { if (this.testFileRef.el) this.testFileRef.el.click(); }
    async onImportFile(ev) {
        const file = ev.target.files && ev.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = async (e) => {
            const b64 = String(e.target.result).split(",")[1] || "";
            const r = await this.orm.call("pb.formula.studio", "import_test_samples",
                [this.state.config.id, b64, file.name]);
            ev.target.value = "";  // allow re-importing the same file
            if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Could not import"), { type: "warning" }); return; }
            this.notif.add(_t("%(count)s samples imported", { count: r.count }), { type: "success" });
            this.state.test.samples = r.samples;
            if (r.first_id) await this.selectSample(r.first_id);
        };
        reader.readAsDataURL(file);
    }

    // ---- Approval Matrix P4: a change to a live scheme is proposed ----
    /** Does a change to this scheme have to be agreed before it happens? */
    get schemeNeedsApproval() {
        return !!(this.state.schemeRoute && this.state.schemeRoute.mode === "steps");
    }
    /** The button's word: what pressing it does, not what it is about.
     *  `propose` is the SPECIFIC wording for this button — four buttons that
     *  all read "Propose for approval" tell the reader what the press costs
     *  and not what it does, and the retire button is the one that makes that
     *  dangerous. */
    schemeVerb(direct, propose) {
        if (!this.schemeNeedsApproval) { return direct; }
        return propose || _t("Propose for approval");
    }
    get schemeRouteLine() {
        return (this.state.schemeRoute && this.state.schemeRoute.msg) || "";
    }

    /**
     * One press, one record. The server decides what happens next: where the
     * business published a real route the change goes to the people on it and
     * this returns `applied:false`; where it published "no approval needed",
     * or nothing at all, the change happens now and is still written down.
     * Every caller below reloads only when something actually changed.
     */
    async _schemePropose(kind, opts = {}) {
        const r = await this.orm.call("pb.formula.studio", "scheme_propose",
            [this.state.config.id, kind, opts.branch_id || false,
             opts.release_id || false, opts.note || ""]);
        if (!r || !r.ok) {
            this.notif.add((r && r.msg) || _t("That change could not be sent in."),
                { type: "warning" });
            return null;
        }
        this.notif.add(r.msg, { type: "success" });
        return r;
    }

    async _cfgLifecycle(method, okMsg) {
        const r = await this.orm.call("pb.formula.studio", method, [this.state.config.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Action blocked"), { type: "warning" }); }
        else { this.notif.add(r.notif || okMsg, { type: "success" }); }
        if (r && r.settings) { this.state.settings = r.settings; }
        else if (r && r.status && this.state.settings) { this.state.settings.status = r.status; }
        await this.load(this.state.config.id);
    }
    setDraftCfg() { return this._cfgLifecycle("cfg_set_draft", "Back to draft"); }
    async archiveCfg() {
        if (!window.confirm(_t("Retire this configuration?"))) { return; }
        const r = await this._schemePropose("archive");
        if (r) { await this.load(this.state.config.id); }
    }
    regenerateFormulas() { return this._cfgLifecycle("cfg_regenerate_formulas", _t("The formulas were worked out again")); }
    async importExcelCfg() {
        const r = await this.orm.call("pb.formula.studio", "cfg_import_excel", [this.state.config.id]);
        if (r && r.ok && r.action) {
            this.action.doAction(r.action, { onClose: () => this.load(this.state.config.id) });
        }
    }

    // ---- config picker ----
    toggleConfigPicker() { this.state.configPickerOpen = !this.state.configPickerOpen; }
    async pickConfig(id) { this.state.configPickerOpen = false; this.state.selectedId = null; await this.load(id); }

    // ---- Config Switcher (gallery selector + health board with filters) ----
    openConfigSwitcher() {
        this.state.configPickerOpen = false;
        this.state.configSwitcherOpen = true;
        if (!this.state.csBoard) this._loadCsBoard();   // lazy — refetched on clone
    }
    async closeConfigSwitcher() {
        // On first entry there is no workspace behind the picker yet. Only
        // load the default if the reader explicitly dismisses the picker.
        if (!this.state.config.id && !this.state.empty) await this.load();
        this.state.configSwitcherOpen = false;
    }
    async refreshCsBoard() { await this._loadCsBoard(); }
    async chooseConfig(id) {
        this.state.configSwitcherOpen = false;
        if (id === (this.state.config && this.state.config.id)) return;
        this.state.selectedId = null;
        try {
            await this.load(id);
        } catch (error) {
            // First entry has no previous workspace to restore on failure.
            this.state.configSwitcherOpen = true;
            throw error;
        }
        this.state.view = "cards";
    }
    onCsSearch(ev) { this.state.csQuery = ev.target.value; }
    csClearQuery() { this.state.csQuery = ""; }
    csSetCountry(v) { this.state.csCountry = this.state.csCountry === v ? "" : v; }
    csSetState(v) { this.state.csState = this.state.csState === v ? "" : v; }
    csSetCycle(v) { this.state.csCycle = this.state.csCycle === v ? "" : v; }
    csSetDivision(v) { this.state.csDivision = this.state.csDivision === v ? "" : v; }
    csSetSort(v) { this.state.csSort = v; }
    csClearFilters() { this.state.csQuery = ""; this.state.csCountry = ""; this.state.csState = ""; this.state.csCycle = ""; this.state.csDivision = ""; }
    get csHasFilters() { return !!(this.state.csQuery || this.state.csCountry || this.state.csState || this.state.csCycle || this.state.csDivision); }
    get csAllCards() { return (this.state.csBoard && this.state.csBoard.cards) || []; }
    csIsHistorical(c) { return c.state === "archived" || c.active === false || ["merged", "discarded"].includes(c.branch_state); }
    get csHistoryCount() { return this.csAllCards.filter(c => this.csIsHistorical(c)).length; }
    get csCards() { return this.csAllCards.filter(c => !!this.state.csHistory === this.csIsHistorical(c)); }
    get csCanEdit() { return !!(this.state.csBoard && this.state.csBoard.can_edit); }
    csCountryLabel(cc) {
        return { VN: _t("Vietnam"), ID: _t("Indonesia"), IN: _t("India"), SG: _t("Singapore"),
                 MY: _t("Malaysia"), TH: _t("Thailand"), KH: _t("Cambodia"), PH: _t("Philippines") }[cc] || cc;
    }
    csHintCount(count) {
        return count === 1 ? _t("1 hint") : _t("%s hints", count);
    }
    csCycleLabel(ct) {
        return { regular: _t("Regular"), mid_cycle: _t("Mid-cycle"), end_cycle: _t("End-cycle"),
                 full_final: _t("Full & Final") }[ct] || ct;
    }
    csStateLabel(s) {
        return { draft: _t("Draft"), testing: _t("Testing"), validated: _t("Validated"),
                 active: _t("Active"), archived: _t("Archived") }[s] || s;
    }
    csRingStroke(score) { return (score >= 80) ? "#059669" : (score >= 50 ? "#D97706" : (score > 0 ? "#DC2626" : "#CBD5E1")); }
    // a card wants attention if it has hard errors or unreleased changes
    csAttention(c) { return ((c.problem_counts && c.problem_counts.error) || 0) > 0 ? "err" : (c.pending_changes ? "warn" : ""); }

    // ---- BLUEPRINT B1: half-finished setups -------------------------------
    // A configuration somebody is still setting up is NOT a configuration with
    // a bad health score, and scoring it as one is how a half-built draft gets
    // read as broken and deleted. The card swaps the health ring for a progress
    // ring and offers the one action that makes sense: carry on where you were.
    bpSetup(c) {
        return (c && c.blueprint && registry.category("actions").contains("pb_blueprint"))
            ? c.blueprint : null;
    }
    bpRing(c) {
        const s = this.bpSetup(c);
        const C = 2 * Math.PI * 19;
        const done = s ? (s.step_no || 1) / (s.total || 6) : 0;
        return { dash: C, offset: C * (1 - done) };
    }
    bpResume(c, ev) {
        if (ev) ev.stopPropagation();
        this.state.configSwitcherOpen = false;
        this.action.doAction(
            { type: "ir.actions.client", tag: "pb_blueprint", params: { config_id: c.id } },
            { clearBreadcrumbs: false });
    }
    _csFacet(key, labeler) {
        const m = {};
        for (const c of this.csCards) { const v = c[key] || ""; if (v) m[v] = (m[v] || 0) + 1; }
        return Object.keys(m).map(v => ({ v, n: m[v], label: labeler ? labeler.call(this, v) : v }))
                     .sort((a, b) => b.n - a.n || String(a.label).localeCompare(String(b.label)));
    }
    get csCountryFacets() { return this._csFacet("country", this.csCountryLabel); }
    get csStateFacets() { return this._csFacet("state", this.csStateLabel); }
    get csCycleFacets() { return this._csFacet("cycle_type", this.csCycleLabel); }
    get csDivisionFacets() { return this._csFacet("division"); }
    get csFiltered() {
        let cfgs = this.csCards.slice();
        const q = (this.state.csQuery || "").trim().toLowerCase();
        if (q) cfgs = cfgs.filter(c => (c.name || "").toLowerCase().includes(q) || (c.code || "").toLowerCase().includes(q) || (c.division || "").toLowerCase().includes(q));
        if (this.state.csCountry) cfgs = cfgs.filter(c => c.country === this.state.csCountry);
        if (this.state.csState) cfgs = cfgs.filter(c => c.state === this.state.csState);
        if (this.state.csCycle) cfgs = cfgs.filter(c => c.cycle_type === this.state.csCycle);
        if (this.state.csDivision) cfgs = cfgs.filter(c => c.division === this.state.csDivision);
        if (this.state.csSort === "name") cfgs.sort((a, b) => String(a.name).localeCompare(String(b.name)));
        else if (this.state.csSort === "health") cfgs.sort((a, b) => (b.score || 0) - (a.score || 0));
        else if (this.state.csSort === "attention") cfgs.sort((a, b) =>
            ((b.problem_counts && b.problem_counts.error || 0) - (a.problem_counts && a.problem_counts.error || 0))
            || (b.pending_changes - a.pending_changes) || (a.score - b.score));
        // "recent" keeps the server order
        return cfgs;
    }
    get csSummary() {
        const cfgs = this.csCards;
        return {
            total: cfgs.length,
            active: cfgs.filter(c => c.state === "active").length,
            withErrors: cfgs.filter(c => ((c.problem_counts && c.problem_counts.error) || 0) > 0).length,
            unreleased: cfgs.filter(c => c.pending_changes > 0).length,
            employees: cfgs.reduce((a, c) => a + (c.employees || 0), 0),
            shown: this.csFiltered.length,
        };
    }
    /** The gallery's figures as one quiet line (quiet board). */
    get csGlance() {
        const m = this.csSummary;
        if (this.state.csHistory) return [{key: "history", n: m.total, label: _t("archived & historical"), tone: "", run: null}];
        return [
            { key: "total", n: m.total, label: _t("configs"), tone: "", run: null },
            { key: "active", n: m.active, label: _t("active"), tone: "", run: () => this.csSetState("active") },
            { key: "errors", n: m.withErrors, label: _t("with errors"), tone: m.withErrors ? "rose" : "", run: null },
            { key: "unreleased", n: m.unreleased, label: _t("unreleased"), tone: m.unreleased ? "amber" : "", run: null },
            { key: "employees", n: m.employees ? m.employees.toLocaleString("en-US") : 0, label: _t("employees"), tone: "", run: null },
        ];
    }
    async openConfigSettings(id, ev) {
        if (ev) ev.stopPropagation();
        this.state.configPickerOpen = false;
        if (id !== (this.state.config && this.state.config.id)) { this.state.selectedId = null; await this.load(id); }
        await this.openSettings();
    }

    // ---- PayAI ----
    // Read-only (Formula User) gate: buttons stay visible, but acting on them
    // shows the upsell dialog instead of performing the write.
    _lockedNotice() {
        if (this.state.canEdit) return false;
        this.dialog.add(AlertDialog, {
            title: _t("Available in the full platform"),
            body: _t("This functionality is available in the full Payobook platform. Please contact Payobook to arrange a personalised demonstration."),
            confirmLabel: _t("Got it"),
        });
        return true;
    }
    openAI() { if (this._lockedNotice()) return; this.state.aiOpen = true; }
    closeAI() { this.state.aiOpen = false; }

    // ---- Explain modal (T5.3) ----
    openExplain() {
        const c = this.selected;
        if (!c) return;
        this.state.explainOpen = true;
        this.state.explainLang = "en";
        // deterministic floor is already in the payload → shows instantly (<200ms)
        this.state.explainText = c.explain || "";
        this.state.explainSource = "deterministic";
        this._fetchExplain();
    }
    closeExplain() { this.state.explainOpen = false; }
    setExplainLang(lang) {
        if (this.state.explainLang === lang) return;
        this.state.explainLang = lang;
        // keep the current floor visible while the new-language text loads
        if (lang === "en" && this.selected) this.state.explainText = this.selected.explain || this.state.explainText;
        this.state.explainSource = "deterministic";
        this._fetchExplain();
    }
    async _fetchExplain() {
        const c = this.selected;
        if (!c) return;
        const lang = this.state.explainLang, ruleId = c.id;
        this.state.explainBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "explain_formula_ai", [ruleId, lang]);
            // ignore stale responses (user switched lang / component / closed)
            if (this.state.explainOpen && this.state.explainLang === lang && this.selected && this.selected.id === ruleId) {
                this.state.explainText = (r && r.text) || this.state.explainText;
                this.state.explainSource = (r && r.source) || "deterministic";
            }
        } catch (e) { /* keep the floor */ }
        finally { if (this.state.explainLang === lang) this.state.explainBusy = false; }
    }

    // ---- Version history rail (F7) ----
    openHistory() {
        const c = this.selected;
        if (!c) return;
        this.state.historyOpen = true;
        this.state.historyData = null;
        this.state.historyDiffSeq = null;
        this.state.historyDiffRuns = null;
        this._loadHistory(c.id);
    }
    closeHistory() { this.state.historyOpen = false; }
    async _loadHistory(ruleId) {
        this.state.historyBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "get_rule_history", [ruleId]);
            // ignore if the user closed or switched component meanwhile
            if (this.state.historyOpen && this.selected && this.selected.id === ruleId) {
                this.state.historyData = r && r.ok ? r : null;
            }
        } catch (e) { this.state.historyData = null; }
        finally { this.state.historyBusy = false; }
    }
    async toggleDiff(seq) {
        if (this.state.historyDiffSeq === seq) {
            this.state.historyDiffSeq = null;
            this.state.historyDiffRuns = null;
            return;
        }
        const ruleId = this.selected && this.selected.id;
        if (!ruleId) return;
        this.state.historyDiffSeq = seq;
        this.state.historyDiffRuns = null;
        try {
            // diff this version (older, A) against the live head (newer, B)
            const r = await this.orm.call("pb.formula.studio", "diff_versions", [ruleId, seq, null]);
            if (this.state.historyDiffSeq === seq) this.state.historyDiffRuns = (r && r.runs) || [];
        } catch (e) { this.state.historyDiffRuns = []; }
    }
    async restoreVersion(seq) {
        const ruleId = this.selected && this.selected.id;
        if (!ruleId) return;
        if (this._lockedNotice()) return;
        try {
            const r = await this.orm.call("pb.formula.studio", "restore_version", [ruleId, seq]);
            if (!r || !r.ok) {
                this.notif.add((r && r.msg) || _t("Restore failed"), { type: "danger" });
                return;
            }
            this.notif.add(_t("Restored v%(version)s", { version: seq }), { type: "success" });
            // reflect the new formula everywhere, then refresh the rail (the
            // restore itself is a new 'restore' version — history never rewrites)
            await this.load(this.state.config.id);
            this._applyTests(r.tests);
            await this._refreshPinned(this.state.config.id);   // W4
            this.state.historyDiffSeq = null;
            this.state.historyDiffRuns = null;
            await this._loadHistory(ruleId);
        } catch (e) {
            this.notif.add(_t("Restore failed"), { type: "danger" });
        }
    }

    // ---- Simulate-before-activate (F8) ----
    // Drives the chunked simulation over SILENT RPC so the global loading
    // indicator stays hidden and the modal's own progress bar is the only
    // signal (same cadence as the Shadow cockpit).
    openSimulate() {
        if (this._lockedNotice()) return;
        if (!this.state.config || !this.state.config.id) return;
        this.state.simOpen = true;
        this.state.simResult = null;
        this.state.simProgress = 0;
        this.state.simId = null;
        this._runSimulate({});   // whole draft config vs the last actual payrun
    }
    closeSimulate() {
        this.state.simOpen = false;
        // discard the transient run — no residue (D8.2)
        const id = this.state.simId;
        this.state.simId = null;
        this.state.simResult = null;
        if (id) this.orm.call("pb.formula.studio", "simulate_drop", [id], {}, { silent: true }).catch(() => {});
    }
    async _runSimulate(overrides) {
        const SIM_CHUNK = 100;
        this.state.simBusy = true;
        this.state.simProgress = 0;
        try {
            const prep = await this.orm.call("pb.formula.studio", "simulate_prepare",
                [this.state.config.id, overrides || {}, null], {}, { silent: true });
            if (!prep || prep.ok === false || !prep.sim_id) {
                this.notif.add((prep && prep.msg) || _t("No historical payslips to simulate against"), { type: "warning" });
                this.state.simOpen = false;
                return;
            }
            this.state.simId = prep.sim_id;
            const ids = prep.payslip_ids || [];
            if (!ids.length) {
                this.notif.add(_t("No historical payslips to simulate against"), { type: "warning" });
                this.state.simResult = { empty: true };
                return;
            }
            for (let i = 0; i < ids.length; i += SIM_CHUNK) {
                await this.orm.call("pb.formula.studio", "simulate_batch",
                    [{ sim_id: prep.sim_id, payslip_ids: ids.slice(i, i + SIM_CHUNK) }], {}, { silent: true });
                this.state.simProgress = Math.round(100 * Math.min(i + SIM_CHUNK, ids.length) / ids.length);
                if (!this.state.simOpen) return;   // user closed → abandon
            }
            const res = await this.orm.call("pb.formula.studio", "simulate_result",
                [prep.sim_id], {}, { silent: true });
            if (this.state.simOpen) this.state.simResult = (res && res.result) || null;
        } catch (e) {
            this.notif.add(_t("Simulation failed"), { type: "danger" });
            this.state.simOpen = false;
        } finally {
            this.state.simBusy = false;
        }
    }
    // histogram bar geometry: share of the tallest bucket, 0..100 (%)
    simBarPct(n) {
        const r = this.state.simResult;
        if (!r || !r.histogram) return 0;
        let mx = 0;
        for (const b of r.histogram) mx = Math.max(mx, b.neg, b.pos);
        return mx ? Math.round(100 * n / mx) : 0;
    }
    get simHistLabels() {
        // SCHEMECTX P1 — the sign follows the scheme, not Vietnam. A rupee
        // scheme showed its bands in dong.
        const c = this.state.config.currency || "₫";
        return { lt10k: `< ${c}10k`, lt100k: `< ${c}100k`, lt1m: `< ${c}1M`, lt10m: `< ${c}10M`, ge10m: `≥ ${c}10M` };
    }
    fmtSigned(v) {
        const n = Math.round(v || 0);
        const s = Math.abs(n).toLocaleString("en-US");
        return (n > 0 ? "+" : n < 0 ? "−" : "") + s;
    }

    // ---- Problems rail + lint + rename-refactor (F13) ----
    get problemCount() { return (this.state.probData && this.state.probData.count) || 0; }
    // worst severity present -> drives the toolbar badge colour ('' when clean)
    get problemLevel() {
        const c = (this.state.probData && this.state.probData.counts) || {};
        if (c.error) return "error";
        if (c.warning) return "warning";
        if (c.hint) return "hint";
        return "";
    }
    get problems() { return (this.state.probData && this.state.probData.problems) || []; }
    problemsOf(sev) { return this.problems.filter(p => p.severity === sev); }
    openProblems() {
        this.state.probOpen = true;
        this._loadProblems();
    }
    closeProblems() { this.state.probOpen = false; }
    async _loadProblems() {
        if (!this.state.config || !this.state.config.id) return;
        this.state.probBusy = true;
        try {
            this.state.probData = await this.orm.call("pb.formula.studio", "get_problems", [this.state.config.id]);
        } catch (e) { /* keep last */ }
        finally { this.state.probBusy = false; }
        // W54 — simplification suggestions load in a second call (this one
        // evaluates, so it is deliberately off the eval-free get_problems path).
        try {
            this.state.simplifyData = await this.orm.call(
                "pb.formula.studio", "get_simplify_suggestions", [this.state.config.id]);
        } catch (e) { this.state.simplifyData = null; }
    }
    get simplifySuggestions() {
        return (this.state.simplifyData && this.state.simplifyData.suggestions) || [];
    }
    // split the changed span of a formula around a suggestion for a before/after
    // diff: [head, changed, tail]. `after` has no span, so highlight the BRACKET(...)
    // call by matching the head/tail against the before text.
    simplifyDiff(s, which) {
        const text = which === "after" ? (s.after || "") : (s.before || "");
        if (which === "before" && s.span) {
            return [text.slice(0, s.span[0]), text.slice(s.span[0], s.span[1]), text.slice(s.span[1])];
        }
        if (which === "after" && s.span) {
            const head = (s.before || "").slice(0, s.span[0]);
            const tail = (s.before || "").slice(s.span[1]);
            const changed = text.slice(head.length, text.length - tail.length);
            return [head, changed, tail];
        }
        return [text, "", ""];
    }
    async applySimplify(s) {
        if (!s || !s.can_apply || this.state.simplifyBusy) return;
        if (this._lockedNotice && this._lockedNotice()) return;
        this.state.simplifyBusy = s.rule_id;
        try {
            const r = await this.orm.call("pb.formula.studio", "simplify_apply", [s.rule_id]);
            if (!r || !r.ok) {
                this.notif.add((r && r.msg) || _t("Could not apply the rewrite"), { type: "danger" });
                return;
            }
            const t = r.tests || {};
            const chip = t.has_tests ? ` · tests ${t.passed}/${t.total}` : "";
            this.notif.add(r.msg + chip, { type: "success" });
            await this.load(this.state.config.id);   // fresh formula + tables + problems
            await this._loadProblems();
        } catch (e) {
            this.notif.add(_t("Could not apply the rewrite"), { type: "danger" });
        } finally {
            this.state.simplifyBusy = null;
        }
    }
    // jump to the component a problem points at (switch to Cards, select, scroll)
    gotoProblem(p) {
        if (!p || !p.rule_id) return;
        this.state.probOpen = false;
        if (this.state.view !== "cards" && this.state.view !== "grid") this.state.view = "cards";
        this.selectComponent(p.rule_id);
        if (p.col) requestAnimationFrame(() => this.scrollToCol(p.col));
    }
    probIcon(kind) {
        return {
            invalid: "alert", empty: "alert", cycle: "cycle", unused: "unplug",
            magic: "hash", offpayslip: "eye", dupe: "copy", simplify: "wand",
            // COLROLES P2 — column-role health
            noident: "idcard", refinformula: "link", bankunmapped: "bank",
            idunmapped: "unplug", nonpayslip: "eye", note: "note",
        }[kind] || "dot";
    }

    // inline code rename on the component card
    tryRename() {
        if (!this.state.canEdit) return;
        this.startRename();
    }
    startRename() {
        if (this._lockedNotice()) return;
        const c = this.selected;
        if (!c) return;
        this.state.renameId = c.id;
        this.state.renameVal = c.code || "";
        this.state.renameErr = "";
    }
    cancelRename() {
        this.state.renameId = null;
        this.state.renameVal = "";
        this.state.renameErr = "";
    }
    onRenameInput(ev) {
        // keep the input to plain identifier characters, uppercased
        this.state.renameVal = (ev.target.value || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
        this.state.renameErr = "";
    }
    onRenameKey(ev) {
        if (ev.key === "Enter") { ev.preventDefault(); this.commitRename(); }
        else if (ev.key === "Escape") { ev.preventDefault(); this.cancelRename(); }
    }
    async commitRename() {
        const id = this.state.renameId;
        if (!id) return;
        const code = (this.state.renameVal || "").trim();
        if (this.state.renameBusy) return;
        this.state.renameBusy = true;
        this.state.renameErr = "";
        try {
            const r = await this.orm.call("pb.formula.studio", "rename_component", [id, code]);
            if (!r || !r.ok) { this.state.renameErr = (r && r.msg) || _t("Rename failed"); return; }
            const n = (r.rewritten || []).length;
            this.notif.add(
                r.msg + (n ? " · " + n + (n === 1 ? " formula" : " formulas") + " updated" : ""),
                { type: "success" });
            this.cancelRename();
            await this.load(this.state.config.id);   // reflect new code + rewritten refs + fresh problems
        } catch (e) {
            this.state.renameErr = "Rename failed";
        } finally {
            this.state.renameBusy = false;
        }
    }

    // ---- Rate (bracket) tables (F11) ----
    openRates() {
        this.state.ratesOpen = true;
        this.state.rateEdit = null;
        this.state.rateErr = "";
        this.reloadRates();
    }
    closeRates() { this.state.ratesOpen = false; this.state.rateEdit = null; }
    cancelRateEdit() { this.state.rateEdit = null; this.state.rateErr = ""; }
    async reloadRates() {
        const r = await this.orm.call("pb.formula.studio", "list_rate_tables", [this.state.config.id]);
        this.state.rateTables = (r && r.tables) || [];
    }
    newRateTable() {
        if (this._lockedNotice()) return;
        this.state.rateEdit = { id: null, code: "", name: "", note: "",
            brackets: [{ lower: 0, rate: 0.05 }] };
        this.state.rateErr = "";
        this.state.ratePreview = null;
    }
    editRateTable(t) {
        if (this._lockedNotice()) return;
        this.state.rateEdit = {
            id: t.id, code: t.code, name: t.name, note: t.note,
            brackets: (t.brackets || []).map(b => ({ lower: b.lower, rate: b.rate })),
        };
        this.state.rateErr = "";
        this.state.ratePreview = null;
        this._previewBracketLater();
    }
    addBracket() {
        if (!this.state.rateEdit) return;
        const bs = this.state.rateEdit.brackets;
        const last = bs[bs.length - 1];
        bs.push({ lower: last ? Number(last.lower) + 5000000 : 0, rate: last ? last.rate : 0.05 });
    }
    removeBracket(i) {
        if (!this.state.rateEdit) return;
        this.state.rateEdit.brackets.splice(i, 1);
    }
    onBracketLower(i, ev) {
        const v = parseFloat((ev.target.value || "").replace(/[^0-9.\-]/g, ""));
        this.state.rateEdit.brackets[i].lower = isNaN(v) ? 0 : v;
        this._previewBracketLater();
    }
    // percent-typed: the input shows rate×100 with a %, we store the fraction
    onBracketRate(i, ev) {
        const v = parseFloat((ev.target.value || "").replace(/[^0-9.\-]/g, ""));
        this.state.rateEdit.brackets[i].rate = isNaN(v) ? 0 : v / 100;
        this._previewBracketLater();
    }
    ratePct(rate) {
        const n = (rate || 0) * 100;
        return (Math.round(n * 100) / 100);
    }
    setRateField(field, ev) {
        this.state.rateEdit[field] = field === "code"
            ? (ev.target.value || "").toUpperCase().replace(/[^A-Z0-9]/g, "")
            : ev.target.value;
        this.state.rateErr = "";
    }
    async saveRateTable() {
        if (this.state.rateBusy || !this.state.rateEdit) return;
        this.state.rateBusy = true;
        this.state.rateErr = "";
        try {
            const r = await this.orm.call("pb.formula.studio", "save_rate_table",
                [this.state.config.id, this.state.rateEdit]);
            if (!r || !r.ok) { this.state.rateErr = (r && r.msg) || _t("Save failed"); return; }
            if (!this._saidSoFar(r, _t("Rate table saved"))) { return; }
            await this.reloadRates();
            this.state.rateEdit = null;
            // BRACKET recompiles at compute — refresh preview so the grid/card reflect it
            await this.load(this.state.config.id);
        } catch (e) {
            this.state.rateErr = "Save failed";
        } finally {
            this.state.rateBusy = false;
        }
    }
    async deleteRateTable(t) {
        if (this._lockedNotice()) return;
        const r = await this.orm.call("pb.formula.studio", "delete_rate_table", [t.id]);
        if (!r || !r.ok) { this.notif.add((r && r.msg) || _t("Delete failed"), { type: "warning" }); return; }
        if (!this._saidSoFar(r, _t("Rate table deleted"))) { return; }
        await this.reloadRates();
    }
    setPreviewIncome(ev) {
        const v = parseFloat((ev.target.value || "").replace(/[^0-9.\-]/g, ""));
        this.state.ratePreviewIncome = isNaN(v) ? 0 : v;
        this._previewBracketLater();
    }
    _previewBracketLater() {
        if (this._rateTimer) clearTimeout(this._rateTimer);
        this._rateTimer = setTimeout(() => this._previewBracket(), 220);
    }
    async _previewBracket() {
        const e = this.state.rateEdit;
        if (!e || !e.id) { this.state.ratePreview = this._localBracketEval(); return; }
        // saved table → server truth; unsaved edits → local eval for instant feedback
        this.state.ratePreview = this._localBracketEval();
    }
    // client-side progressive eval mirroring the server (instant, no round-trip)
    _localBracketEval() {
        const e = this.state.rateEdit;
        if (!e) return null;
        const bs = [...e.brackets].map(b => ({ lower: Number(b.lower) || 0, rate: Number(b.rate) || 0 }))
            .sort((a, b) => a.lower - b.lower);
        const x = Number(this.state.ratePreviewIncome) || 0;
        let base = 0, result = 0;
        for (let i = 0; i < bs.length; i++) {
            const upper = i + 1 < bs.length ? bs[i + 1].lower : null;
            if (x > bs[i].lower) {
                const top = upper === null ? x : Math.min(x, upper);
                result = base + bs[i].rate * (top - bs[i].lower);
            }
            base += bs[i].rate * (upper === null ? 0 : (upper - bs[i].lower));
        }
        return { value: x, result: Math.max(0, result) };
    }
    rateTableUsage(t) {
        const u = (t.used_by || []);
        return u.length ? u.join(", ") : "";
    }

    /**
     * COLROLES P4 — reclassification, as a proposal rather than an act.
     *
     * `reclassify_roles` has existed since Phase 1 and has always written every row
     * it moved the moment it was called. That is fine for a migration and wrong for
     * a button: a person looking at "Bonus → Reference" wants to disagree with THAT
     * row without abandoning the other eleven. So the dialog opens on `dry_run`
     * (nothing written), every row arrives accepted, and Apply sends back only the
     * ids still ticked.
     *
     * Rows a person set by hand never appear here at all — the RPC skips
     * `column_role_source === 'user'` before it builds the diff.
     */
    async openReclassify() {
        if (!this.state.config) return;
        this.state.reclassOpen = true;
        this.state.reclassData = null;
        this.state.reclassBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "reclassify_roles",
                [this.state.config.id, true]);
            this.state.reclassData = {
                rows: (r.changed || []).map(c => ({ ...c, accept: true })),
                counts: r.counts || {},
            };
        } catch (e) {
            this.state.reclassData = { rows: [], counts: {}, error: true };
        } finally {
            this.state.reclassBusy = false;
        }
    }
    closeReclassify() { this.state.reclassOpen = false; }
    get reclassRows() { return (this.state.reclassData && this.state.reclassData.rows) || []; }
    get reclassAcceptedIds() { return this.reclassRows.filter(r => r.accept).map(r => r.id); }
    toggleReclassRow(row) { row.accept = !row.accept; }
    setReclassAll(accept) { for (const r of this.reclassRows) r.accept = accept; }
    async applyReclassify() {
        const ids = this.reclassAcceptedIds;
        if (!ids.length) { this.notif.add(_t("Nothing accepted — nothing changed."), { type: "warning" }); return; }
        this.state.reclassBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "reclassify_roles",
                [this.state.config.id, false, ids]);
            const n = (r && r.applied ? r.applied.length : 0);
            this.notif.add(_t("%s column(s) refiled", n), { type: "success" });
            this.state.reclassOpen = false;
            await this.load(this.state.config.id);
        } catch (e) {
            this.notif.add(_t("Could not apply the reclassification."), { type: "danger" });
        } finally {
            this.state.reclassBusy = false;
        }
    }

    /**
     * NETROLE P2 — "Review categories", the same door the import ends at.
     *
     * The review is a client action rather than a scrim over the studio,
     * because an import has no studio to sit over: it finishes in a
     * notification whose `next` has to be a real action. One surface, two
     * hosts. `next_action` brings you back to this scheme when you leave it,
     * so the door returns you where you came from (J1's rule).
     */
    openCategoryReview() {
        const cfg = this.state.config && this.state.config.id;
        if (!cfg) return;
        this.action.doAction({
            type: "ir.actions.client",
            tag: "pb_category_review",
            name: _t("Review component categories"),
            target: "current",
            params: {
                config_id: cfg,
                next_action: {
                    type: "ir.actions.client",
                    tag: "pb_formula_studio",
                    params: { config_id: cfg },
                    context: { config_id: cfg },
                },
            },
            context: { config_id: cfg },
        });
    }

    /**
     * JOURNEY J1 — "Mapping" is a PLACE, and this is the door into it.
     *
     * Until J1 this opened a scrim over the Formula Studio holding a second copy
     * of the mapping board's shell, and a separate "Open in Mapping Studio" link
     * inside that scrim graduated you to the full-screen one. Two shells, two
     * halves of one feature, and an escape hatch between them that read as an
     * admission. There is one board now, and pressing Mapping goes to it.
     *
     * It arrives PRE-SCOPED. The scheme on screen is the scheme the board opens
     * on (`pb_config`), so the FROM…TO sentence names it without the user
     * picking it out of a list they have no reason to read — this is the whole
     * difference between a link and a door (W5). The mode is carried too, and
     * defaults to the people board: from inside a scheme, "where does this data
     * go" is the question that brought you here.
     *
     * The back chip carries `config_id`, so the way back lands on the same
     * scheme rather than on the configuration picker. A door that returns you
     * somewhere else is a door people stop walking through.
     */
    openMapping(mode, componentId) {
        const cfg = this.state.config && this.state.config.id;
        const ctx = { pb_mode: mode || "desk" };
        if (cfg) { ctx.pb_config = cfg; }
        if (componentId) { ctx.pb_component = componentId; }
        openHub(this.action, {
            tag: "pb_mapping_studio",
            context: ctx,
            back: {
                label: _t("Formula Studio"),
                xmlid: "pb_formula_studio.action_pb_formula_studio",
                context: cfg ? { config_id: cfg } : {},
            },
        });
    }

    // ---- Payslip Studio (F9) ----
    openPayslip() {
        this.state.psOpen = true;
        this.state.psData = null;
        this.state.psEditSec = null;
        this.state.psImportOpen = false;
        this.state.psRichOpen = false;
        this.state.psDocumentOpen = false;
        this.state.psDeleteOpen = false;
        this.state.psDeleteKind = null;
        this.state.psDeleteBusy = false;
        this._loadPayslip();
    }
    /**
     * BLUEPRINT B4 — closing the designer.
     *
     * Normally it just closes and leaves you in the grid, which is right when
     * you opened it from here. But when the guided setup opened it — the only
     * case in which `_psBack` is set — the designer IS the errand, and closing
     * it has to walk back through the same door the back chip uses. Same
     * function, not a copy: `goBack` is what <HubBackChip/> calls.
     */
    closePayslip() {
        this.state.psOpen = false;
        if (this._psBack) {
            const back = this._psBack;
            this._psBack = null;
            goBack(this.action, back);
        }
    }
    async _loadPayslip(sampleId) {
        this.state.psBusy = true;
        try {
            this.state.psData = await this.orm.call("pb.formula.studio", "payslip_studio_data",
                [this.state.config.id, sampleId || false]);
        } catch (e) {
            this.state.psData = { ok: false };
        } finally {
            this.state.psBusy = false;
        }
    }
    psSetSample(ev) { this._loadPayslip(parseInt(ev.target.value, 10)); }
    psToggleLang() { this.state.psLang = this.state.psLang === "en" ? "vi" : "en"; }
    psSectionTitle(s) {
        return (this.state.psLang === "vi" && s.label_vi) ? s.label_vi : (s.label || s.identifier);
    }
    // Values passed here are either fields.Html (sanitized by Odoo on write)
    // or import text escaped server-side before its <p> wrapper is built.
    psHtml(value) { return markup(value || ""); }

    // component value formatting (typed, reusing fmtTyped)
    psVal(c) { return this.fmtTyped(c, c.value); }
    // is a line visible on the printed slip?
    psVisible(c) {
        if (c.visibility === "never") return false;
        if (c.visibility === "when_nonzero") return Math.abs(c.value || 0) > 0.0001;
        return true;
    }
    psSectionVisibleComps(s) { return s.components.filter(c => this.psVisible(c)); }
    psSectionShown(s) {
        if (!s.collapse_when_empty) return true;
        return this.psSectionVisibleComps(s).length > 0;
    }
    psSectionTotal(s) {
        let t = 0;
        for (const c of this.psSectionVisibleComps(s)) t += (c.is_deduction ? -1 : 1) * (c.value || 0);
        for (const c of (s.embedded_components || []).filter(c => this.psVisible(c))) {
            t += (c.is_deduction ? -1 : 1) * (c.value || 0);
        }
        return t;
    }
    get psNet() {
        if (!this.state.psData) return 0;
        let net = 0;
        for (const s of this.state.psData.sections) net += this.psSectionTotal(s);
        return net;
    }

    // ---- W73 payslip theme (accent / font / logo; preview + print share fields) ----
    get psTheme() {
        return (this.state.psData && this.state.psData.theme)
            || { accent: "slate", font: "system", show_logo: true, has_logo: false };
    }
    get psAccentHex() {
        const map = (this.state.psData && this.state.psData.accent_hex) || {};
        return map[this.psTheme.accent] || "#64748B";
    }
    get psFontStack() {
        return {
            system: "-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
            serif: "Georgia, 'Times New Roman', Times, serif",
            mono: "'SF Mono', 'Cascadia Code', Consolas, monospace",
        }[this.psTheme.font] || "inherit";
    }
    // The .ps-slip preview reads the SAME four fields the print does (D-L7).
    get psSlipStyle() {
        return `--ps-accent: ${this.psAccentHex}; font-family: ${this.psFontStack};`;
    }
    get psLogoUrl() {
        if (!this.psTheme.show_logo || !this.psTheme.has_logo) return null;
        return `/web/image/hr.formula.config/${this.state.config.id}/theme_logo?v=${this.state.psLogoV}`;
    }
    get psAccentSwatches() { return (this.state.psData && this.state.psData.colors) || []; }
    async _saveTheme(vals) {
        if (!this.state.psData || !this.state.psData.can_edit) return;
        const r = await this.orm.call("pb.formula.studio", "save_payslip_theme",
            [this.state.config.id, vals]);
        if (r && r.ok && r.theme) this.state.psData.theme = r.theme;
        else if (r && r.msg) this.notif.add(r.msg, { type: "warning" });
    }
    psSetAccent(key) { this._saveTheme({ accent: key }); }
    psSetFont(ev) { this._saveTheme({ font: ev.target.value }); }
    psToggleLogo() { this._saveTheme({ show_logo: !this.psTheme.show_logo }); }
    togglePsTheme() { this.state.psThemeOpen = !this.state.psThemeOpen; }
    async psUploadLogo(ev) {
        const file = ev.target.files && ev.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = async (e) => {
            const b64 = String(e.target.result).split(",")[1] || "";
            ev.target.value = "";
            await this._saveTheme({ logo: b64 });
            this.state.psLogoV++;             // bust the preview img cache
        };
        reader.readAsDataURL(file);
    }
    async psClearLogo() {
        await this._saveTheme({ logo: "" });
        this.state.psLogoV++;
    }
    psAskDeleteTemplate(kind) {
        if (!this.state.psData || !this.state.psData.can_edit) return;
        const activeKind = (this.state.psData.document || this.state.psData.layout_html) ? "imported"
            : (this.state.psData.section_template_active ? "section" : null);
        if (kind !== activeKind) return;
        this.state.psDeleteKind = kind;
        this.state.psDeleteOpen = true;
        this.state.psDeleteBusy = false;
    }
    psCancelDeleteTemplate() {
        if (this.state.psDeleteBusy) return;
        this.state.psDeleteOpen = false;
        this.state.psDeleteKind = null;
    }
    async psConfirmDeleteTemplate() {
        if (!this.state.psDeleteOpen || this.state.psDeleteBusy || !this.state.psDeleteKind) return;
        const kind = this.state.psDeleteKind;
        this.state.psDeleteBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "delete_payslip_template",
                [this.state.config.id, kind]);
            if (r && r.ok) {
                this.state.psDeleteOpen = false;
                this.state.psDeleteKind = null;
                const message = kind === "imported"
                    ? _t("Imported template deleted. Your section template is now active.")
                    : _t("Section template deleted. Components are ready in the Unplaced tray.");
                this.notif.add(message, { type: "success" });
                await this._loadPayslip(this.state.psData.sample_id);
            } else {
                this.notif.add((r && r.msg) || _t("The template could not be deleted."),
                    { type: "warning" });
            }
        } finally {
            this.state.psDeleteBusy = false;
        }
    }

    // ---- uploaded payslip → reviewable layout draft ----
    openPsImport() {
        if (!this.state.psData || !this.state.psData.can_edit) return;
        this.state.psImportOpen = true;
        this.state.psImportBusy = false;
        this.state.psImportDraft = null;
        this.state.psImportError = "";
        this.state.psImportApplyTheme = true;
        this.state.psImportApplyContent = true;
        this.state.psImportApplyLayout = true;
    }
    closePsImport() {
        if (!this.state.psImportBusy) this.state.psImportOpen = false;
    }
    async psAnalyseTemplate(file) {
        if (this.state.psImportBusy) return;
        this.state.psImportBusy = true;
        this.state.psImportError = "";
        this.state.psImportDraft = null;
        try {
            if (file.mime === "application/pdf") {
                const extracted = await this._psExtractPdf(file.data);
                if (extracted.error) throw new Error(extracted.error);
                file = { ...file, extracted_text: extracted.text, pdf_layout: extracted.layout, document: extracted.document };
            } else if (file.mime === 'image/png' || file.mime === 'image/jpeg') {
                file = { ...file, document: await this._psExtractImage(file) };
            }
            const r = await this.orm.call("pb.formula.studio", "analyse_payslip_template",
                [this.state.config.id, file]);
            if (r && r.ok) this.state.psImportDraft = r;
            else this.state.psImportError = (r && (r.msg || r.warning)) || _t("The payslip could not be analysed.");
        } catch (e) {
            this.state.psImportError = e.message || _t("The payslip could not be analysed. Try an unencrypted PDF or an image.");
        } finally {
            this.state.psImportBusy = false;
        }
    }
    async _psExtractPdf(data) {
        try {
            await loadPDFJSAssets();
            window.Util = window.pdfjsLib.Util;
            const binary = atob(data || "");
            const bytes = Uint8Array.from(binary, ch => ch.charCodeAt(0));
            const task = window.pdfjsLib.getDocument({ data: bytes });
            const pdf = await task.promise;
            if (pdf.numPages > 8) { await pdf.destroy(); return { error: _t('Use a payslip with at most 8 pages. Split longer documents before importing.') }; }
            const pageTexts = [];
            const layoutPages = [];
            const documentPages = [];
            let palette = [];
            for (let pageNo = 1; pageNo <= Math.min(pdf.numPages || 0, 8); pageNo++) {
                const page = await pdf.getPage(pageNo);
                const viewport = page.getViewport({ scale: 1 });
                if (pageNo === 1) {
                    const thumbViewport = page.getViewport({ scale: .45 });
                    const canvas = document.createElement("canvas");
                    canvas.width = Math.max(1, Math.round(thumbViewport.width));
                    canvas.height = Math.max(1, Math.round(thumbViewport.height));
                    const context = canvas.getContext("2d", { willReadFrequently: true });
                    if (context) {
                        await page.render({ canvasContext: context, viewport: thumbViewport }).promise;
                        const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
                        const counts = new Map();
                        for (let i = 0; i < pixels.length; i += 64) {
                            const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2], a = pixels[i + 3];
                            if (a < 180 || (r > 242 && g > 242 && b > 242) || (r + g + b < 105)) continue;
                            if (Math.max(r, g, b) - Math.min(r, g, b) < 12) continue;
                            const key = [r, g, b].map(value => Math.round(value / 16) * 16)
                                .map(value => Math.min(255, value));
                            const hex = `#${key.map(value => value.toString(16).padStart(2, "0")).join("")}`;
                            counts.set(hex, (counts.get(hex) || 0) + 1);
                        }
                        palette = [...counts.entries()].sort((a, b) => b[1] - a[1])
                            .slice(0, 4).map(entry => entry[0]);
                    }
                }
                const content = await page.getTextContent();
                let text = "";
                const items = [];
                const documentItems = [];
                for (const item of content.items || []) {
                    text += (item.str || "") + (item.hasEOL ? "\n" : " ");
                    if (!item.str || !item.str.trim()) continue;
                    const tx = window.pdfjsLib.Util.transform(viewport.transform, item.transform);
                    const fontHeight = Math.max(1, Math.hypot(tx[2], tx[3]));
                    const style = (content.styles && content.styles[item.fontName]) || {};
                    const fontHint = `${item.fontName || ""} ${style.fontFamily || ""}`.toLowerCase();
                    items.push({
                        text: item.str.trim().slice(0, 240),
                        x: Math.max(0, Math.min(1000, tx[4] / viewport.width * 1000)),
                        y: Math.max(0, Math.min(1000, tx[5] / viewport.height * 1000)),
                        width: Math.max(0, Math.min(1000, (item.width || 0) / viewport.width * 1000)),
                        height: Math.max(1, Math.min(100, fontHeight / viewport.height * 1000)),
                        bold: /bold|black|heavy|semibold/.test(fontHint),
                        italic: /italic|oblique/.test(fontHint),
                    });
                    documentItems.push({ text: item.str.trim(), x: tx[4], y: tx[5],
                        width: item.width || 0, font_size: fontHeight });
                }
                const renderViewport = page.getViewport({ scale: Math.min(2, 2400 / Math.max(viewport.width, viewport.height)) });
                const pageCanvas = document.createElement('canvas');
                pageCanvas.width = Math.round(renderViewport.width); pageCanvas.height = Math.round(renderViewport.height);
                const pageContext = pageCanvas.getContext('2d', { willReadFrequently: true });
                await page.render({ canvasContext: pageContext, viewport: renderViewport }).promise;
                const geometry = detectDocumentCells(pageContext.getImageData(0, 0, pageCanvas.width, pageCanvas.height).data,
                    pageCanvas.width, pageCanvas.height, viewport.width, viewport.height, documentItems, pageNo);
                documentPages.push({ width: viewport.width, height: viewport.height,
                    image: pageCanvas.toDataURL('image/jpeg', .96), fields: geometry.fields });
                pageCanvas.width = 0; pageCanvas.height = 0;
                pageTexts.push(text.trim());
                layoutPages.push({ width: viewport.width, height: viewport.height, items });
            }
            if (pdf.destroy) await pdf.destroy();
            return {
                text: pageTexts.filter(Boolean).join("\n").slice(0, 80000),
                layout: { version: 1, pages: layoutPages.slice(0, 4), palette },
                document: { version: 1, name: 'Imported payslip', pages: documentPages },
            };
        } catch (e) {
            // Scanned/password-protected PDFs continue to the configured OCR
            // provider; failure here must never block that stronger path.
            return { error: _t('The PDF could not be opened. Use an unencrypted PDF or import a JPG/PNG image.') };
        }
    }
    async _psExtractImage(file) {
        const img = new Image();
        img.src = `data:${file.mime};base64,${file.data}`;
        await img.decode();
        if (img.naturalWidth * img.naturalHeight > 20000000) throw new Error(_t('Use an image smaller than 20 megapixels.'));
        const canvas = document.createElement('canvas');
        const scale = Math.min(1, 2400 / Math.max(img.naturalWidth, img.naturalHeight));
        canvas.width = Math.round(img.naturalWidth * scale); canvas.height = Math.round(img.naturalHeight * scale);
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        const width = 612, height = 612 * canvas.height / canvas.width;
        const geometry = detectDocumentCells(ctx.getImageData(0, 0, canvas.width, canvas.height).data,
            canvas.width, canvas.height, width, height);
        return { version: 1, name: file.name, pages: [{ width, height, image: canvas.toDataURL('image/jpeg', .96), fields: geometry.fields }] };
    }
    psImportToggle(sectionIndex, matchIndex, ev) {
        const match = this.state.psImportDraft.sections[sectionIndex].matches[matchIndex];
        match.selected = ev.target.checked;
    }
    psImportSetMatch(sectionIndex, matchIndex, ev) {
        const match = this.state.psImportDraft.sections[sectionIndex].matches[matchIndex];
        if (ev.target.value.startsWith('meta:')) {
            match.meta_key = ev.target.value.slice(5);
            match.rule_id = false; match.rule_name = ''; match.rule_code = '';
            match.selected = true; match.manual = true;
            return;
        }
        const ruleId = parseInt(ev.target.value, 10) || false;
        if (ruleId && !this.state.psImportDraft.document) {
            for (const section of this.state.psImportDraft.sections) {
                for (const other of section.matches) {
                    if (other !== match && other.rule_id === ruleId) other.selected = false;
                }
            }
        }
        const option = this.state.psImportDraft.options.find(o => o.id === ruleId);
        match.rule_id = ruleId;
        match.meta_key = '';
        match.rule_name = option ? option.name : "";
        match.rule_code = option ? option.code : "";
        match.selected = Boolean(ruleId);
        match.manual = true;
    }
    psImportToggleTheme(ev) { this.state.psImportApplyTheme = ev.target.checked; }
    psImportToggleContent(ev) { this.state.psImportApplyContent = ev.target.checked; }
    psImportToggleLayout(ev) { this.state.psImportApplyLayout = ev.target.checked; }
    get psImportSelectedCount() {
        const draft = this.state.psImportDraft;
        if (!draft) return 0;
        return draft.sections.reduce((n, s) => n + s.matches.filter(m => m.selected && (m.rule_id || m.meta_key)).length, 0);
    }
    async psApplyTemplate() {
        if (!this.state.psImportDraft || this.state.psImportBusy || (!this.psImportSelectedCount && !this.state.psImportDraft.document)) return;
        this.state.psImportBusy = true;
        try {
            const payload = {
                ...this.state.psImportDraft,
                apply_theme: this.state.psImportApplyTheme,
                apply_content: this.state.psImportApplyContent,
                apply_layout: this.state.psImportApplyLayout,
            };
            const r = await this.orm.call("pb.formula.studio", "apply_payslip_template",
                [this.state.config.id, payload]);
            if (r && r.ok) {
                this.notif.add(_t("Template applied: %s fields placed, %s sections created.", r.placed, r.created_sections), { type: "success" });
                this.state.psImportOpen = false;
                await this._loadPayslip(this.state.psData.sample_id);
                if (this.state.psData.document) this.state.psDocumentOpen = true;
            } else {
                this.state.psImportError = (r && r.msg) || _t("The template could not be applied.");
            }
        } finally {
            this.state.psImportBusy = false;
        }
    }

    // ---- compact rich-content editor (stored HTML is sanitized server-side) ----
    get psDocumentComponents() {
        return (this.state.psData?.rich_components || []).map(c => ({ ...c, formatted_value: this.psVal(c) }));
    }
    async psSaveDocument(document) {
        const result = await this.orm.call('pb.formula.studio', 'save_payslip_document',
            [this.state.config.id, document, this.state.psData.document_revision]);
        if (result.ok) await this._loadPayslip(this.state.psData.sample_id);
        return result;
    }
    psDocumentPreviewStyle(page) {
        return `position:relative;width:100%;aspect-ratio:${page.width}/${page.height};`;
    }
    psDocumentPreviewFieldStyle(field, page) {
        const font = { serif: "'PB Payslip Serif','Times New Roman',serif", sans: "'PB Payslip Sans',Arial,sans-serif", mono: "'PB Payslip Mono',monospace" }[field.font];
        return `position:absolute;left:${field.x/page.width*100}%;top:${field.y/page.height*100}%;width:${field.w/page.width*100}%;height:${field.h/page.height*100}%;font-size:${field.font_size/page.width*100}cqw;font-family:${font};font-weight:${field.bold?700:400};font-style:${field.italic?'italic':'normal'};text-align:${field.align};color:${field.color};background:${field.cover?field.background:'transparent'};overflow:hidden;white-space:pre-wrap;line-height:1.15;box-sizing:border-box;padding:.16cqw .32cqw;`;
    }
    psOpenRich(target, title, htmlValue) {
        if (!this.state.psData || !this.state.psData.can_edit) return;
        this.state.psRichTarget = target;
        this.state.psRichTitle = title;
        this.state.psRichQuery = "";
        // An IMPORTED document already prints its own row labels — it is the
        // customer's own spreadsheet, and every line has a name in the cell
        // beside the one you drop a component into. Defaulting to "Label +
        // value" there makes the name appear twice ("Actual Basic salary
        // ₫47,491,935" in a row already headed "Contract Salary VND"), which
        // is exactly what happened to every chip on the reference tenant's
        // payslip (2026-09-04) — six of them before anyone noticed. Header and
        // footer blocks are free prose with no label column, so they keep the
        // label; the picker still offers all three either way.
        this.state.psRichMode = target === 'layout' ? 'value' : 'both';
        this.state.psRichUsedIds = this._psRichTokenIds(htmlValue || "");
        this.state.psRichUsedMetaKeys = this._psRichMetaKeys(htmlValue || "");
        this.state.psRichTableActive = false;
        this.state.psRichTableLabel = "";
        this.state.psRichBorderScope = "table";
        this.state.psRichDraft = this._psRichExpandTokens(htmlValue || "");
        this._psRichNeedsSeed = false;
        this._psRichRange = null;
        this._psRichCellEl = null;
        this._psRichImageEl = null;
        this._psRichSelectedImageId = null;
        this._psRichUploadedImageIds = [];
        this.state.psRichOpen = true;
        // The contenteditable subtree is browser-owned once editing begins.
        // Seed it after OWL mounts the shell so VHtml never tries to reconcile
        // nodes inserted or removed by the selection/range APIs.
        const richTarget = this.state.psRichTarget;
        const draft = this.state.psRichDraft || "";
        const seedEditor = (attempt = 0) => {
            if (!this.state.psRichOpen || this.state.psRichTarget !== richTarget) return;
            const editor = this._psRichEditor();
            if (editor) {
                editor.innerHTML = draft;
                // The document body is deliberately outside OWL's child-node
                // reconciliation. Its injected controls therefore bind at the
                // same imperative boundary instead of relying on framework
                // delegation through a contenteditable island.
                this._psRichDecorateImages(editor);
                this._psRichBindTokenControls(editor);
            }
            else if (attempt < 5) setTimeout(() => seedEditor(attempt + 1), 16);
        };
        setTimeout(seedEditor, 0);
    }
    async closePsRich() {
        if (this.state.psRichBusy || this.state.psRichImageBusy) return;
        this._psRichSelectCell(null);
        this._psRichSelectImage(null);
        this.state.psRichOpen = false;
        const uploadedIds = this._psRichUploadedImageIds || [];
        this._psRichUploadedImageIds = [];
        if (uploadedIds.length) {
            await this.orm.call("pb.formula.studio", "discard_payslip_content_images",
                [this.state.config.id, uploadedIds]);
        }
    }
    _psRichEditor() { return document.querySelector(".ps-rich-editor"); }
    _psRichEscape(value) {
        return String(value == null ? "" : value)
            .replaceAll("&", "&amp;").replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
    }
    _psRichTokenIds(htmlValue) {
        const ids = [];
        const re = /\{\{pb_component:(\d+):(label|value|both)\}\}/g;
        for (const match of String(htmlValue || "").matchAll(re)) {
            const id = parseInt(match[1], 10);
            if (id && !ids.includes(id)) ids.push(id);
        }
        return ids;
    }
    _psRichMetaKeys(htmlValue) {
        const keys = [];
        const re = PS_META_TOKEN_RE();
        for (const match of String(htmlValue || "").matchAll(re)) {
            if (!keys.includes(match[1])) keys.push(match[1]);
        }
        return keys;
    }
    _psRichComponent(ruleId) {
        return ((this.state.psData && this.state.psData.rich_components) || [])
            .find(c => c.id === parseInt(ruleId, 10));
    }
    _psRichTokenHtml(component, mode) {
        if (!component || !["label", "value", "both"].includes(mode)) return "";
        const name = this._psRichEscape(component.name || component.code || "Component");
        const value = this._psRichEscape(this.psVal(component));
        const code = this._psRichEscape(component.col || component.code || "");
        const modeLabel = mode === "label" ? "label" : mode === "value" ? "value" : "label and value";
        // Tokens must identify themselves while the document is being edited.
        // A value-only component often has no sample payslip value, so showing
        // only `— ×` made an inserted component indistinguishable from an empty
        // cell.  The identity below is editor chrome: serialization still
        // collapses the whole span to {{pb_component:id:mode}}, and the printed
        // payslip therefore contains only the requested label/value.
        const identity = `<span class="ps-component-token-identity">${code ? `<small>${code}</small>` : ""}<span>${name}</span></span>`;
        const preview = mode === "label" ? ""
            : `<span class="ps-component-token-preview"><small>Preview</small><span class="ps-component-token-value">${value}</span></span>`;
        return `<span class="ps-component-token mode-${mode}" contenteditable="false" data-ps-rule-id="${component.id}" data-ps-mode="${mode}" title="Live payroll component ${code}: ${name} · inserts ${modeLabel}">${identity}${preview}<button type="button" tabindex="-1" data-ps-remove-token="1" title="Remove ${name}">×</button></span>`;
    }
    _psRichMetaField(key) {
        return PS_META_FIELDS.find(field => field.key === key);
    }
    _psRichMetaTokenHtml(fieldOrKey) {
        const field = typeof fieldOrKey === "string" ? this._psRichMetaField(fieldOrKey) : fieldOrKey;
        if (!field) return "";
        const name = this._psRichEscape(field.name);
        return `<span class="ps-meta-token" contenteditable="false" data-ps-meta="${field.key}" title="Live ${name} — supplied by the employee or payslip period"><small>Employee detail</small><span>${name}</span><button type="button" tabindex="-1" data-ps-remove-token="1" title="Remove ${name}">×</button></span>`;
    }
    _psRichExpandTokens(htmlValue) {
        const components = String(htmlValue || "").replace(
            /\{\{pb_component:(\d+):(label|value|both)\}\}/g,
            (_token, ruleId, mode) => {
                const component = this._psRichComponent(ruleId);
                return component ? this._psRichTokenHtml(component, mode) : "";
            });
        return components.replace(
            PS_META_TOKEN_RE(),
            (_token, key) => this._psRichMetaTokenHtml(key));
    }
    get psRichMetaFields() {
        const fields = PS_META_FIELDS;
        const query = (this.state.psRichQuery || "").trim().toLowerCase();
        return query ? fields.filter(field =>
            [field.name, field.key, field.source].some(value =>
                String(value || "").toLowerCase().includes(query))) : fields;
    }
    get psRichComponents() {
        const all = (this.state.psData && this.state.psData.rich_components) || [];
        const query = (this.state.psRichQuery || "").trim().toLowerCase();
        const filtered = query ? all.filter(c =>
            [c.name, c.code, c.col, c.group].some(value =>
                String(value || "").toLowerCase().includes(query))) : all;
        return filtered.slice(0, 120);
    }
    psRichSearch(ev) { this.state.psRichQuery = ev.target.value || ""; }
    psRichSetMode(ev) { this.state.psRichMode = ev.target.value || "both"; }
    psRichIsUsed(component) { return this.state.psRichUsedIds.includes(component.id); }
    psRichMetaIsUsed(field) { return this.state.psRichUsedMetaKeys.includes(field.key); }
    _psRichBindTokenControls(editor) {
        if (!editor) return;
        for (const remove of editor.querySelectorAll("[data-ps-remove-token]")) {
            remove.removeEventListener("pointerdown", this._psRichNativeRemoveClick);
            remove.removeEventListener("click", this._psRichNativeRemoveClick);
            remove.addEventListener("pointerdown", this._psRichNativeRemoveClick);
            remove.addEventListener("click", this._psRichNativeRemoveClick);
        }
        for (const remove of editor.querySelectorAll("[data-ps-remove-image]")) {
            remove.removeEventListener("pointerdown", this._psRichNativeRemoveImageClick);
            remove.removeEventListener("click", this._psRichNativeRemoveImageClick);
            remove.addEventListener("pointerdown", this._psRichNativeRemoveImageClick);
            remove.addEventListener("click", this._psRichNativeRemoveImageClick);
        }
    }
    _psRichDecorateImages(editor) { decoratePayslipImages(editor); }
    _psRichImageId(wrapper) {
        const image = wrapper && wrapper.querySelector("img.pb-ps-inline-image");
        if (!image) return null;
        const explicit = parseInt(image.dataset.psImageId, 10);
        if (explicit) return explicit;
        const match = String(image.getAttribute("src") || "")
            .match(/\/web\/image\/ir\.attachment\/(\d+)\/datas/);
        return match ? parseInt(match[1], 10) : null;
    }
    _psRichSelectImage(wrapper) {
        const editor = this._psRichEditor();
        if (this._psRichImageEl && this._psRichImageEl.isConnected) {
            this._psRichImageEl.classList.remove("ps-rich-image-selected");
        }
        this._psRichImageEl = wrapper && editor && editor.contains(wrapper) ? wrapper : null;
        this._psRichSelectedImageId = this._psRichImageEl
            ? this._psRichImageId(this._psRichImageEl) : null;
        if (this._psRichImageEl) this._psRichImageEl.classList.add("ps-rich-image-selected");
    }
    _psRichRestoreSelectedImage(editor) {
        if (!editor || !this._psRichSelectedImageId) return;
        const id = this._psRichSelectedImageId;
        const image = editor.querySelector(`[data-ps-image-id="${id}"]`)
            || editor.querySelector(`img[src*="/web/image/ir.attachment/${id}/datas"]`);
        if (image) {
            this._psRichImageEl = image.closest(".pb-ps-inline-image-wrap");
            if (this._psRichImageEl) this._psRichImageEl.classList.add("ps-rich-image-selected");
        }
    }
    _psRichActiveImage() {
        const editor = this._psRichEditor();
        return this._psRichImageEl && this._psRichImageEl.isConnected
            && editor && editor.contains(this._psRichImageEl) ? this._psRichImageEl : null;
    }
    _psRichRefreshUsed() {
        const editor = this._psRichEditor();
        if (!editor) return;
        const ids = [...editor.querySelectorAll(".ps-component-token")]
            .map(node => parseInt(node.dataset.psRuleId, 10)).filter(Boolean);
        const metaKeys = [...editor.querySelectorAll(".ps-meta-token")]
            .map(node => node.dataset.psMeta).filter(key => this._psRichMetaField(key));
        // Capture user-owned DOM before changing reactive state. Without this,
        // the patch that refreshes the left-hand Used badges can restore the
        // pre-edit document and silently undo an insert or removal.
        this.state.psRichDraft = editor.innerHTML;
        this._psRichNeedsSeed = true;
        this.state.psRichUsedIds = [...new Set(ids)];
        this.state.psRichUsedMetaKeys = [...new Set(metaKeys)];
        this._psRichBindTokenControls(editor);
    }
    _psRichCellFromRange(range) {
        const editor = this._psRichEditor();
        if (!editor || !range) return null;
        let node = range.commonAncestorContainer;
        if (node && node.nodeType !== Node.ELEMENT_NODE) node = node.parentElement;
        const cell = node && node.closest && node.closest("td, th");
        return cell && editor.contains(cell) ? cell : null;
    }
    _psRichSelectCell(cell) {
        const editor = this._psRichEditor();
        if (this._psRichCellEl && this._psRichCellEl.isConnected) {
            this._psRichCellEl.classList.remove("ps-rich-cell-selected");
        }
        const context = cell && editor && editor.contains(cell)
            ? payslipTableContext(cell) : null;
        this._psRichCellEl = context ? cell : null;
        this.state.psRichTableActive = Boolean(context);
        this.state.psRichTableLabel = context
            ? `Row ${context.rowIndex + 1}, column ${context.cellIndex + 1} · ${context.rows.length} × ${context.columnCount}`
            : "";
        if (context) cell.classList.add("ps-rich-cell-selected");
    }
    _psRichActiveCell() {
        const editor = this._psRichEditor();
        if (this._psRichCellEl && this._psRichCellEl.isConnected
                && editor && editor.contains(this._psRichCellEl)) return this._psRichCellEl;
        return this._psRichCellFromRange(this._psRichRange);
    }
    _psRichPlaceCaret(cell) {
        const editor = this._psRichEditor();
        if (!cell || !editor || !editor.contains(cell)) {
            this._psRichSelectCell(null);
            return;
        }
        const range = document.createRange();
        range.selectNodeContents(cell);
        range.collapse(false);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        this._psRichRange = range.cloneRange();
        this._psRichSelectCell(cell);
        editor.focus();
    }
    psRichRememberSelection(ev) {
        const editor = this._psRichEditor();
        const selection = window.getSelection && window.getSelection();
        if (!editor || !selection || !selection.rangeCount) return;
        const range = selection.getRangeAt(0);
        if (!editor.contains(range.commonAncestorContainer)) return;
        this._psRichRange = range.cloneRange();
        const eventCell = ev && ev.target && ev.target.closest && ev.target.closest("td, th");
        this._psRichSelectCell(eventCell || this._psRichCellFromRange(range));
    }
    psRichCommand(command, value = null) {
        const editor = this._psRichEditor();
        if (!editor) return;
        editor.focus();
        const selection = window.getSelection();
        if (this._psRichRange && editor.contains(this._psRichRange.commonAncestorContainer)) {
            selection.removeAllRanges();
            selection.addRange(this._psRichRange);
        } else {
            const range = document.createRange();
            range.selectNodeContents(editor);
            range.collapse(false);
            selection.removeAllRanges();
            selection.addRange(range);
        }
        document.execCommand(command, false, value);
        this.psRichRememberSelection();
    }
    psRichToolbar(command, ev) {
        if (ev) ev.preventDefault();
        const image = this._psRichActiveImage();
        const imageAlignment = {
            justifyLeft: "left", justifyCenter: "center", justifyRight: "right",
        }[command];
        if (image && imageAlignment) {
            alignPayslipImage(image, imageAlignment);
            this.state.psRichDraft = this._psRichEditor().innerHTML;
            return;
        }
        this.psRichCommand(command);
    }
    psRichBlock(ev) {
        const value = ev.target.value;
        if (value) this.psRichCommand("formatBlock", value);
        ev.target.value = "";
    }
    psRichFont(ev) {
        const value = ev.target.value;
        const editor = this._psRichEditor();
        const range = this._psRichRange;
        const cell = this._psRichActiveCell();
        const hasTextSelection = Boolean(editor && range && !range.collapsed
            && editor.contains(range.commonAncestorContainer));
        if (value && cell && !hasTextSelection) {
            if (value === "inherit") cell.style.removeProperty("font-family");
            else cell.style.fontFamily = value;
            if (!cell.getAttribute("style")) cell.removeAttribute("style");
            this._psRichSelectCell(cell);
        } else if (value) {
            this.psRichCommand("fontName", value);
        }
        ev.target.value = "";
    }
    psRichInsertTable() {
        this.psRichCommand("insertHTML", '<table><tbody><tr><th>Label</th><th>Value</th></tr><tr><td>Edit me</td><td>Edit me</td></tr></tbody></table><p><br></p>');
    }
    psRichInsertTableEvent(ev) {
        if (ev) ev.preventDefault();
        this.psRichInsertTable();
    }
    async psRichUploadImage(ev) {
        const file = ev && ev.target && ev.target.files && ev.target.files[0];
        if (!file || this.state.psRichImageBusy) return;
        const input = ev.target;
        const editor = this._psRichEditor();
        if (editor) {
            this.state.psRichDraft = editor.innerHTML;
            this._psRichNeedsSeed = true;
        }
        this.state.psRichImageBusy = true;
        try {
            const data = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = event => resolve(String(event.target.result || "").split(",")[1] || "");
                reader.onerror = () => reject(new Error("read"));
                reader.readAsDataURL(file);
            });
            const result = await this.orm.call("pb.formula.studio", "upload_payslip_content_image", [
                this.state.config.id,
                { name: file.name, mime: file.type, data },
            ]);
            if (!result || !result.ok) {
                this.notif.add((result && result.msg) || _t("The image could not be uploaded."), { type: "warning" });
                return;
            }
            this._psRichUploadedImageIds.push(result.id);
            const name = this._psRichEscape(result.name || file.name || "Image");
            const url = this._psRichEscape(result.url);
            this._psRichInsertTokenHtml(
                `<span class="pb-ps-inline-image-wrap" style="display:block;text-align:left">`
                + `<img class="pb-ps-inline-image" data-ps-image-id="${result.id}" src="${url}" alt="${name}" style="width:160px;max-width:100%;height:auto">`
                + `</span>`);
            const liveEditor = this._psRichEditor();
            this._psRichDecorateImages(liveEditor);
            const image = liveEditor && liveEditor.querySelector(`[data-ps-image-id="${result.id}"]`);
            this._psRichSelectImage(image && image.closest(".pb-ps-inline-image-wrap"));
            this.notif.add(_t("Image inserted. Use the alignment and size controls to position it."), { type: "success" });
        } catch (_error) {
            this.notif.add(_t("The image could not be read."), { type: "warning" });
        } finally {
            input.value = "";
            this.state.psRichImageBusy = false;
        }
    }
    psRichImageSize(ev) {
        const size = ev && ev.target && ev.target.value;
        if (size && !resizePayslipImage(this._psRichActiveImage(), size)) {
            this.notif.add(_t("Select an image in the document first."), { type: "info" });
        }
        if (ev && ev.target) ev.target.value = "";
    }
    psRichTextColor(command, ev) {
        const value = ev && ev.target && ev.target.value;
        if (!/^#[0-9a-f]{6}$/i.test(value || "")) return;
        this.psRichCommand(command === "background" ? "hiliteColor" : "foreColor", value);
    }
    psRichTableAction(action, ev) {
        if (ev) ev.preventDefault();
        const cell = this._psRichActiveCell();
        if (!cell) { this._psRichSelectCell(null); return; }
        let next = cell;
        if (action === "row_above") next = insertPayslipTableRow(cell, false);
        else if (action === "row_below") next = insertPayslipTableRow(cell, true);
        else if (action === "column_before") next = insertPayslipTableColumn(cell, false);
        else if (action === "column_after") next = insertPayslipTableColumn(cell, true);
        else if (action === "merge_right") {
            next = mergePayslipTableCellRight(cell);
            if (!next) this.notif.add(_t("There is no compatible cell to merge on the right."), { type: "warning" });
            next = next || cell;
        } else if (action === "merge_down") {
            next = mergePayslipTableCellDown(cell);
            if (!next) this.notif.add(_t("There is no compatible cell to merge below."), { type: "warning" });
            next = next || cell;
        } else if (action === "split_cell") {
            next = splitPayslipTableCell(cell);
            if (!next) this.notif.add(_t("This cell is not merged."), { type: "warning" });
            next = next || cell;
        }
        else if (action === "delete_row") next = deletePayslipTableRow(cell);
        else if (action === "delete_column") next = deletePayslipTableColumn(cell);
        else if (action === "delete_table") {
            deletePayslipTable(cell);
            next = null;
        }
        this._psRichPlaceCaret(next);
    }
    psRichCellColor(kind, ev) {
        const value = ev && ev.target && ev.target.value;
        const cell = this._psRichActiveCell();
        if (!cell || !/^#[0-9a-f]{6}$/i.test(value || "")) return;
        if (kind === "background") cell.style.backgroundColor = value;
        else cell.style.color = value;
        this._psRichSelectCell(cell);
    }
    psRichClearCellColor(ev) {
        if (ev) ev.preventDefault();
        const cell = this._psRichActiveCell();
        if (!cell) return;
        cell.style.removeProperty("background-color");
        cell.style.removeProperty("color");
        if (!cell.getAttribute("style")) cell.removeAttribute("style");
        this._psRichSelectCell(cell);
    }
    psRichSetBorderScope(ev) {
        this.state.psRichBorderScope = ev.target.value === "cell" ? "cell" : "table";
    }
    psRichBorder(ev) {
        const preset = ev.target.value;
        const cell = this._psRichActiveCell();
        if (cell && preset) {
            applyPayslipTableBorder(cell, this.state.psRichBorderScope, preset);
            this._psRichSelectCell(cell);
        }
        ev.target.value = "";
    }
    _psRichInsertTokenHtml(token) {
        const editor = this._psRichEditor();
        if (!token || !editor) return;
        editor.focus();
        const selection = window.getSelection();
        let range = this._psRichRange;
        if (!range || !editor.contains(range.commonAncestorContainer)) {
            range = document.createRange();
            range.selectNodeContents(editor);
            range.collapse(false);
        } else {
            range = range.cloneRange();
        }
        // execCommand("insertHTML") unwraps contenteditable=false spans in some
        // table-cell contexts.  Insert the fragment through the live Range so
        // the component wrapper and its rule metadata survive serialization.
        const fragment = range.createContextualFragment(token + "\u200B");
        const last = fragment.lastChild;
        range.deleteContents();
        range.insertNode(fragment);
        if (last) {
            range.setStartAfter(last);
            range.collapse(true);
            selection.removeAllRanges();
            selection.addRange(range);
            this._psRichRange = range.cloneRange();
        }
        this._psRichRefreshUsed();
    }
    psRichInsertComponent(component, ev) {
        if (ev) ev.preventDefault();
        this._psRichInsertTokenHtml(this._psRichTokenHtml(component, this.state.psRichMode || "both"));
    }
    psRichInsertMeta(field, ev) {
        if (ev) ev.preventDefault();
        this._psRichInsertTokenHtml(this._psRichMetaTokenHtml(field));
    }
    psRichComponentDragStart(component, ev) {
        if (!ev || !ev.dataTransfer) return;
        ev.dataTransfer.effectAllowed = "copy";
        ev.dataTransfer.setData("application/x-pb-payslip-component", JSON.stringify({
            id: component.id, mode: this.state.psRichMode || "both",
        }));
    }
    psRichMetaDragStart(field, ev) {
        if (!ev || !ev.dataTransfer) return;
        ev.dataTransfer.effectAllowed = "copy";
        ev.dataTransfer.setData("application/x-pb-payslip-meta", JSON.stringify({ key: field.key }));
    }
    psRichEditorDragOver(ev) {
        const types = ev && ev.dataTransfer ? Array.from(ev.dataTransfer.types || []) : [];
        if (!types.includes("application/x-pb-payslip-component") && !types.includes("application/x-pb-payslip-meta")) return;
        ev.preventDefault();
        ev.dataTransfer.dropEffect = "copy";
    }
    psRichEditorDrop(ev) {
        if (!ev || !ev.dataTransfer) return;
        const rawMeta = ev.dataTransfer.getData("application/x-pb-payslip-meta");
        const raw = rawMeta || ev.dataTransfer.getData("application/x-pb-payslip-component");
        if (!raw) return;
        ev.preventDefault();
        let payload;
        try { payload = JSON.parse(raw); } catch (_e) { return; }
        const editor = this._psRichEditor();
        if (!editor) return;
        let range = null;
        if (document.caretRangeFromPoint) range = document.caretRangeFromPoint(ev.clientX, ev.clientY);
        else if (document.caretPositionFromPoint) {
            const pos = document.caretPositionFromPoint(ev.clientX, ev.clientY);
            if (pos) {
                range = document.createRange();
                range.setStart(pos.offsetNode, pos.offset);
                range.collapse(true);
            }
        }
        if (range && editor.contains(range.commonAncestorContainer)) this._psRichRange = range;
        if (rawMeta) {
            const field = this._psRichMetaField(payload.key);
            if (field) this.psRichInsertMeta(field);
            return;
        }
        const component = this._psRichComponent(payload.id);
        if (!component) return;
        const previousMode = this.state.psRichMode;
        this.state.psRichMode = payload.mode || "both";
        this.psRichInsertComponent(component);
        this.state.psRichMode = previousMode;
    }
    _psRichRemoveTokenFromEvent(ev) {
        const remove = ev.target && ev.target.closest && ev.target.closest("[data-ps-remove-token]");
        if (!remove) return false;
        ev.preventDefault();
        ev.stopPropagation();
        const token = remove.closest(".ps-component-token, .ps-meta-token");
        // pointerdown removes before Chromium's contenteditable selection
        // machinery can swallow the eventual click. The connected check keeps
        // the click fallback idempotent if the detached button later receives
        // the remainder of the same synthetic event sequence.
        if (token && token.isConnected) {
            token.remove();
            this._psRichRefreshUsed();
        }
        return true;
    }
    _psRichRemoveImageFromEvent(ev) {
        const remove = ev.target && ev.target.closest && ev.target.closest("[data-ps-remove-image]");
        if (!remove) return false;
        ev.preventDefault();
        ev.stopPropagation();
        const wrapper = remove.closest(".pb-ps-inline-image-wrap");
        if (wrapper && wrapper.isConnected) {
            if (wrapper === this._psRichImageEl) {
                this._psRichImageEl = null;
                this._psRichSelectedImageId = null;
            }
            wrapper.remove();
            this._psRichRefreshUsed();
        }
        return true;
    }
    psRichEditorPointerDown(ev) {
        const remove = ev.target && ev.target.closest
            && ev.target.closest("[data-ps-remove-token], [data-ps-remove-image]");
        if (remove) ev.preventDefault();
    }
    psRichEditorClick(ev) {
        if (this._psRichRemoveImageFromEvent(ev)) return;
        if (this._psRichRemoveTokenFromEvent(ev)) return;
        const image = ev.target && ev.target.closest && ev.target.closest("img.pb-ps-inline-image");
        this._psRichSelectImage(image && image.closest(".pb-ps-inline-image-wrap"));
        this.psRichRememberSelection(ev);
    }
    _psRichSerializedHtml() {
        const editor = this._psRichEditor();
        if (!editor) return this.state.psRichDraft || "";
        const clone = editor.cloneNode(true);
        for (const token of clone.querySelectorAll(".ps-component-token")) {
            const ruleId = parseInt(token.dataset.psRuleId, 10);
            const mode = token.dataset.psMode;
            const marker = ruleId && ["label", "value", "both"].includes(mode)
                ? `{{pb_component:${ruleId}:${mode}}}` : "";
            token.replaceWith(document.createTextNode(marker));
        }
        for (const token of clone.querySelectorAll(".ps-meta-token")) {
            const key = token.dataset.psMeta || "";
            const marker = PS_META_KEYS.includes(key) ? `{{pb_meta:${key}}}` : "";
            token.replaceWith(document.createTextNode(marker));
        }
        // Browsers implement fontName with the legacy <font face="…"> tag.
        // Store a modern inline style instead: Odoo's sanitizer keeps the safe
        // font-family declaration and the same HTML works in preview and PDF.
        for (const font of clone.querySelectorAll("font[face]")) {
            const span = document.createElement("span");
            const existingStyle = font.getAttribute("style");
            const color = font.getAttribute("color");
            if (existingStyle) span.setAttribute("style", existingStyle);
            span.style.fontFamily = font.getAttribute("face") || "inherit";
            if (color) span.style.color = color;
            while (font.firstChild) span.appendChild(font.firstChild);
            font.replaceWith(span);
        }
        for (const cell of clone.querySelectorAll(".ps-rich-cell-selected")) {
            cell.classList.remove("ps-rich-cell-selected");
            if (!cell.className) cell.removeAttribute("class");
        }
        cleanPayslipImages(clone);
        return clone.innerHTML;
    }
    async psSaveRich() {
        if (this.state.psRichBusy) return;
        const htmlValue = this._psRichSerializedHtml();
        this.state.psRichBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "save_payslip_content",
                [this.state.config.id, this.state.psRichTarget, htmlValue]);
            if (r && r.ok) {
                this._psRichUploadedImageIds = [];
                this.state.psRichOpen = false;
                await this._loadPayslip(this.state.psData.sample_id);
            } else this.notif.add((r && r.msg) || _t("Content could not be saved."), { type: "warning" });
        } finally {
            this.state.psRichBusy = false;
        }
    }

    // ---- drag & drop (native HTML5) ----
    psDragStart(comp, ev) {
        if (!this.state.psData.can_edit) { ev.preventDefault(); return; }
        this.state.psDragId = comp.id;
        ev.dataTransfer.effectAllowed = "move";
        try { ev.dataTransfer.setData("text/plain", String(comp.id)); } catch (e) { /* firefox */ }
    }
    psDragEnd() { this.state.psDragId = null; this.state.psOverComp = null; this.state.psOverZone = null; }
    psDragOverComp(comp, ev) {
        if (this.state.psDragId == null) return;
        ev.preventDefault(); ev.stopPropagation();
        this.state.psOverComp = comp.id;
    }
    psDragOverZone(zone, ev) {
        if (this.state.psDragId == null) return;
        ev.preventDefault();
        this.state.psOverZone = zone;
    }
    async psDrop(sectionId, ev) {
        if (ev) ev.preventDefault();
        const dragId = this.state.psDragId;
        this.state.psOverZone = null;
        if (dragId == null) return;
        const target = sectionId ? this.state.psData.sections.find(s => s.id === sectionId) : null;
        const list = (target ? target.components : this.state.psData.tray)
            .map(c => c.id).filter(id => id !== dragId);
        let idx = list.indexOf(this.state.psOverComp);
        if (idx === -1) idx = list.length;
        list.splice(idx, 0, dragId);
        this.state.psDragId = null; this.state.psOverComp = null;
        await this.orm.call("pb.formula.studio", "move_component", [dragId, sectionId || false, list]);
        await this._loadPayslip(this.state.psData.sample_id);
    }

    // ---- section ops ----
    async psCreateSection() {
        if (this._lockedNotice()) return;
        const r = await this.orm.call("pb.formula.studio", "create_section", [this.state.config.id, "New section"]);
        if (r && r.ok) { await this._loadPayslip(this.state.psData.sample_id); this.state.psEditSec = r.section_id; }
    }
    startSectionEdit(s) { if (this.state.psData.can_edit) this.state.psEditSec = s.id; }
    async psRenameSection(s, ev) {
        const label = (ev.target.value || "").trim();
        this.state.psEditSec = null;
        if (label && label !== s.label) {
            await this.orm.call("pb.formula.studio", "update_section", [s.id, { label }]);
            await this._loadPayslip(this.state.psData.sample_id);
        }
    }
    psRenameKey(s, ev) { if (ev.key === "Enter") ev.target.blur(); else if (ev.key === "Escape") this.state.psEditSec = null; }
    async psSetSectionColor(s, color) {
        await this.orm.call("pb.formula.studio", "update_section", [s.id, { color_key: color }]);
        await this._loadPayslip(this.state.psData.sample_id);
    }
    async psToggleCollapse(s) {
        await this.orm.call("pb.formula.studio", "update_section", [s.id, { collapse_when_empty: !s.collapse_when_empty }]);
        await this._loadPayslip(this.state.psData.sample_id);
    }
    async psDeleteSection(s) {
        await this.orm.call("pb.formula.studio", "delete_section", [s.id]);
        await this._loadPayslip(this.state.psData.sample_id);
    }
    async psCycleVisibility(c) {
        if (!this.state.psData.can_edit) return;
        const next = { always: "when_nonzero", when_nonzero: "never", never: "always" }[c.visibility] || "always";
        await this.orm.call("pb.formula.studio", "set_component_visibility", [c.id, next]);
        await this._loadPayslip(this.state.psData.sample_id);
    }
    psVisIcon(c) { return c.visibility; }   // used for CSS class

    async aiAsk(text) {
        if (!text || !text.trim()) return;
        this.state.aiMsgs.push({ who: "you", text });
        this.state.aiProposal = null;
        const r = await this.orm.call("pb.formula.studio", "ai_propose", [this.state.config.id, text]);
        this.state.aiMsgs.push({ who: "ai", text: r.reply || "" });
        if (r.ok && r.kind === "formula") this.state.aiProposal = r;
        const inp = document.querySelector(".pbfs-ai-input input");
        if (inp) inp.value = "";
    }
    aiAskInput(ev) { if (ev.key === "Enter") this.aiAsk(ev.target.value); }
    aiAskChip(text) { this.aiAsk(text); }
    async applyProposal() {
        const p = this.state.aiProposal;
        if (!p) return;
        if (p.target_id) {
            const r = await this.orm.call("pb.formula.studio", "apply_ai_formula", [p.target_id, p.formula]);
            if (r.ok) { this.notif.add(_t("Formula applied to %(target)s", { target: p.target_name || "" }), { type: "success" }); }
            else { this.notif.add(r.msg || _t("Could not apply"), { type: "warning" }); }
        } else {
            this.notif.add(_t("That would create a new component — open the editor to confirm name & code."), { type: "info" });
        }
        this.state.aiProposal = null;
        this.state.aiOpen = false;
        await this.load(this.state.config.id);
    }
    discardProposal() { this.state.aiProposal = null; }

    // ---- guided first-setup wizard ----
    async openWizard() {
        // Both config choosers can launch the wizard from their footer. Close
        // whichever is open, or its overlay keeps painting over the wizard and
        // the wizard only becomes visible once that one is dismissed.
        this.state.configPickerOpen = false;
        this.state.configSwitcherOpen = false;
        // BLUEPRINT B1 — when the guided setup module is installed, "New
        // configuration" is a full page rather than this pop-up. Probed through
        // the ACTIONS REGISTRY, not through a hard dependency: `pb_blueprint`
        // depends on the studio and not the other way round, so the studio must
        // stay installable on its own with this modal as the fallback.
        if (registry.category("actions").contains("pb_blueprint")) {
            return this.action.doAction(
                { type: "ir.actions.client", tag: "pb_blueprint", params: {} },
                { clearBreadcrumbs: false });
        }
        this.state.wizardStep = 1;
        this.state.wizardForm = { name: "", country_code: "VN", cycle_type: "regular", template: "vn_standard" };
        if (!this.state.wizardTemplates.length) {
            this.state.wizardTemplates = await this.orm.call("pb.formula.studio", "wizard_templates", []);
        }
        this.state.wizardOpen = true;
    }
    closeWizard() { this.state.wizardOpen = false; }
    wizardSet(field, ev) { this.state.wizardForm[field] = ev.target.value; }
    pickTemplate(key) {
        this.state.wizardForm.template = key;
        // keep the config country in lock-step with the picked template — an
        // SG structure must never be created as a VN config (currency,
        // employee matching and legislation targeting all key off it)
        const t = this.state.wizardTemplates.find((x) => x.key === key);
        if (t && t.country) { this.state.wizardForm.country_code = t.country; }
    }
    get wizardTpl() { return this.state.wizardTemplates.find(t => t.key === this.state.wizardForm.template) || {}; }
    wizardBack() { if (this.state.wizardStep > 1) this.state.wizardStep--; }
    wizardNext() {
        if (this.state.wizardStep === 1 && !this.state.wizardForm.name.trim()) { this.notif.add(_t("Give the configuration a name first."), { type: "warning" }); return; }
        if (this.state.wizardStep < 5) this.state.wizardStep++;
    }
    async wizardCreate() {
        if (this.state.wizardBusy) return;
        this.state.wizardBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "create_config", [this.state.wizardForm]);
            if (r.ok) {
                this.notif.add(_t("Created “%(name)s” with %(count)s components", { name: this.state.wizardForm.name, count: r.rule_count }), { type: "success" });
                this.state.wizardOpen = false; this.state.selectedId = null; await this.load(r.config_id);
            } else { this.notif.add(_t("Could not create configuration"), { type: "danger" }); }
        } finally { this.state.wizardBusy = false; }
    }
    async importExcel() {
        if (!this.state.wizardForm.name.trim()) { this.notif.add(_t("Give the configuration a name first."), { type: "warning" }); this.state.wizardStep = 1; return; }
        if (this.state.wizardBusy) return;
        this.state.wizardBusy = true;
        try {
            const r = await this.orm.call("pb.formula.studio", "create_config", [{ ...this.state.wizardForm, template: "blank" }]);
            if (!r.ok) { this.notif.add(_t("Could not create configuration"), { type: "danger" }); return; }
            this.state.wizardOpen = false;
            this.action.doAction(
                { type: "ir.actions.act_window", name: "Import from Excel", res_model: "hr.formula.multisheet.import.wizard",
                  view_mode: "form", views: [[false, "form"]], target: "new", context: { default_config_id: r.config_id, pbfs_studio_import: true } },
                { onClose: () => this.load(r.config_id) });
        } finally { this.state.wizardBusy = false; }
    }

    // ----- "finish setup" resume CTAs (shown when the loaded config is empty) -----
    importExcelInto() {
        const cid = this.state.config.id;
        if (!cid) return;
        this.action.doAction(
            { type: "ir.actions.act_window", name: "Import from Excel", res_model: "hr.formula.multisheet.import.wizard",
              view_mode: "form", views: [[false, "form"]], target: "new", context: { default_config_id: cid, pbfs_studio_import: true } },
            { onClose: () => this.load(cid) });
    }
    async applyStarter(key) {
        if (this.state.wizardBusy) return;
        this.state.wizardBusy = true;
        try {
            const cid = this.state.config.id;
            const r = await this.orm.call("pb.formula.studio", "apply_starter", [cid, key || "vn_standard"]);
            if (r.ok) { this.notif.add(_t("Added %(count)s components", { count: r.rule_count }), { type: "success" }); await this.load(cid); }
            else if (r.error === "not_empty") { this.notif.add(_t("This configuration already has components."), { type: "warning" }); }
            else { this.notif.add(_t("Could not apply the starter."), { type: "danger" }); }
        } finally { this.state.wizardBusy = false; }
    }
    async addComponentQuick() {
        if (this.state.wizardBusy) return;
        this.state.wizardBusy = true;
        try {
            const cid = this.state.config.id;
            const r = await this.orm.call("pb.formula.studio", "add_component", [cid, {}]);
            if (r.ok) { await this.load(cid); this.state.selectedId = r.rule_id; }
            else { this.notif.add(_t("Could not add a component."), { type: "danger" }); }
        } finally { this.state.wizardBusy = false; }
    }
    // ----- remove a whole configuration (picker trash + build-panel discard) -----
    // A config that never produced payroll can be deleted outright; one that has
    // payslips/batches/carry-forwards behind it can only be archived, so the same
    // dialog switches mode rather than offering a button that would only fail.
    askDeleteConfig(cfg, ev) {
        if (ev) ev.stopPropagation();
        if (!cfg || !cfg.id) return;
        const blocked = cfg.can_delete === false;
        this.state.confirmDel = {
            id: cfg.id,
            name: cfg.name || _t("this configuration"),
            count: (cfg.rule_count != null ? cfg.rule_count : (cfg.count || 0)),
            state: cfg.state || "draft",
            mode: blocked ? "archive" : "delete",
            blockedBy: blocked ? (cfg.delete_blocked_by || _t("existing payroll data")) : "",
        };
    }
    askArchiveConfig(cfg, ev) {
        if (ev) ev.stopPropagation();
        if (!cfg || !cfg.id) return;
        this.askDeleteConfig(cfg, null);
        if (this.state.confirmDel) this.state.confirmDel.mode = "archive";
    }
    cancelDeleteConfig() { this.state.confirmDel = null; }
    async confirmDeleteConfig() {
        const d = this.state.confirmDel;
        if (!d) return;
        const archiving = d.mode === "archive";
        const wasCurrent = d.id === this.state.config.id;
        const method = archiving ? "archive_config" : "delete_config";
        let r;
        try {
            r = await this.orm.call("pb.formula.studio", method, [d.id]);
        } catch (e) {
            this.notif.add(archiving ? _t("Could not archive configuration") : _t("Could not delete configuration"), { type: "danger" });
            this.state.confirmDel = null;
            return;
        }
        if (!r || !r.ok) {
            this.notif.add(r && r.msg ? r.msg : (archiving ? _t("Could not archive configuration") : _t("Could not delete configuration")),
                           { type: "warning" });
            // The server may have found history the card didn't know about —
            // keep the dialog open, switched to the archive path.
            if (r && r.can_archive && !archiving) {
                d.mode = "archive";
                d.blockedBy = d.blockedBy || _t("existing payroll data");
            } else {
                this.state.confirmDel = null;
            }
            return;
        }
        this.notif.add(archiving
            ? _t("Archived “%(name)s”", { name: d.name })
            : _t("Deleted “%(name)s”", { name: d.name }), { type: "success" });
        this.state.confirmDel = null;
        this.state.configPickerOpen = false;
        this.state.selectedId = null;
        if (this.state.configSwitcherOpen) await this._loadCsBoard();
        await this.load(wasCurrent ? undefined : this.state.config.id);
    }
    discardConfig() {
        const c = this.state.config;
        if (c && c.id) this.askDeleteConfig({ id: c.id, name: c.name, rule_count: c.rule_count, state: c.state });
    }

    // ----- component management (available in the normal 3-pane too) -----
    openComponentForm(id) {
        const rid = id || this.state.selectedId;
        const cid = this.state.config.id;
        if (!rid) return;
        this.action.doAction(
            { type: "ir.actions.act_window", name: "Edit component", res_model: "hr.formula.rule",
              res_id: rid, views: [[false, "form"]], target: "new" },
            { onClose: () => this.load(cid) });
    }
    async deleteComponent(id) {
        if (this._lockedNotice()) return;
        const rid = id || this.state.selectedId;
        const cid = this.state.config.id;
        if (!rid) return;
        const comp = this.state.components.find(c => c.id === rid);
        if (!window.confirm(`Delete component “${comp ? comp.name : rid}”?`)) return;
        await this.orm.call("pb.formula.studio", "delete_component", [rid]);
        this.notif.add(_t("Component deleted"), { type: "success" });
        if (this.state.selectedId === rid) this.state.selectedId = null;
        await this.load(cid);
    }
}

registry.category("actions").add("pb_formula_studio", PbFormulaStudio);
