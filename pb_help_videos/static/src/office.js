import { Component, onMounted, onWillUnmount, useEffect, useRef, useState, xml } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";
import { renderToElement } from "@web/core/utils/render";
import { session } from "@web/session";
import { openHub } from "@pb_hub/js/hub_nav";
import { hubPlace } from "@pb_hub/js/hub_place";
import { ic } from "@pb_import_kit/js/import_icons";
import { patch } from "@web/core/utils/patch";
import { LearnHub, LEARN_LENSES } from "@pb_learn/hub/learn_hub";
import { officeArea, choices, duration, matchesScreen, Playback, preferencesFor, startingGuide } from "./office_logic";

const languages = { en: "English", vi: "Tiếng Việt", id: "Bahasa Indonesia" };

// The guide can be in a different language from the account.
function label(lang, en, vi, fallback) {
    return lang === "vi" ? vi : lang === "en" ? en : fallback;
}

function videoTitle(lang) {
    return label(lang, "Help videos", "Video hướng dẫn", _t("Help videos"));
}

class Player extends Component {
    static template = "pb_help_videos.Player";
    static props = { guide: Object };
    _t = _t;

    setup() {
        const guide = this.props.guide;
        this.label = (en, vi, fallback) => label(guide.page_lang, en, vi, fallback);
        this.preferences = useService("pb_help_videos").preferences;
        this.languages = languages;
        this.state = useState(choices(guide, this.preferences.saved));
        const video = useRef("video");
        onMounted(() => {
            this.playback = new Playback(video.el, guide.src);
            this.playback.voice(this.state.voice);
            this.setTrack();
            video.el.focus({ preventScroll: true });
        });
        onWillUnmount(() => this.playback.stop());
    }

    change(name, value) {
        this.preferences.set(name, value);
        this.state[name] = value;
        if (name === "voice") {
            this.state.error = false;
            this.playback.voice(value, true);
        }
        this.setTrack();
    }

    setTrack() {
        const lang = this.state.captions;
        this.state.trackError = false;
        this.playback.captions(lang, languages[lang], () => { this.state.trackError = true; });
    }
}

class GuideRows extends Component {
    static template = "pb_help_videos.GuideRows";
    static props = { guides: Array, select: Function };
    ic = ic;
    duration = duration;
}

class GuideDialog extends Component {
    static template = "pb_help_videos.GuideDialog";
    static components = { Dialog, GuideRows, Player };
    static props = { guides: Array, close: Function };

    setup() {
        this.state = useState({ guide: this.props.guides.length === 1 ? this.props.guides[0] : null });
        const heading = useRef("heading");
        useEffect((title) => {
            const modal = heading.el?.closest('[role="dialog"]');
            modal?.setAttribute("aria-label", title);
            modal?.setAttribute("aria-modal", "true");
        }, () => [this.title]);
    }

    get title() {
        return this.state.guide?.title || videoTitle(this.props.guides[0].page_lang);
    }

    get closeLabel() {
        return label(this.props.guides[0].page_lang, "Close", "Đóng", _t("Close"));
    }

    select(guide) {
        this.state.guide = guide;
    }
}

registry.category("services").add("pb_help_videos", {
    dependencies: ["orm", "dialog", "notification"],
    start(env, { orm, dialog, notification }) {
        const list = () => orm.call("pb.help.videos", "office_guides", []);
        function show(guides, opener = document.activeElement) {
            dialog.add(GuideDialog, { guides }, {
                onClose: () => opener?.focus({ preventScroll: true }),
            });
        }
        return {
            list, show,
            preferences: preferencesFor(session.db, user.userId),
            async open(key, opener = document.activeElement, lang) {
                try {
                    const keys = new Set(key.split(","));
                    const matches = (await list()).filter(g => keys.has(g.key));
                    if (matches.length) {
                        show(matches.map(g => startingGuide(g, lang)), opener);
                        return true;
                    }
                } catch {
                    // Use the same message for a missing file and lost access.
                }
                notification.add(label(lang, "This video is not available.", "Video này không khả dụng.",
                    _t("This video is not available.")), { type: "warning" });
                return false;
            },
        };
    },
});

class Library extends Component {
    static template = "pb_help_videos.Library";
    static components = { GuideRows };
    static props = { embedded: Boolean };

    setup() {
        this.videos = useService("pb_help_videos");
        this.state = useState({ loading: true, groups: [] });
        onMounted(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.error = false;
        try {
            const names = { Payroll: _t("Payroll"), People: _t("People"), Workforce: _t("Workforce"), Hiring: _t("Hiring"), "Set-up": _t("Set-up"),
                "Across areas": _t("Across areas") };
            const groups = new Map();
            for (const guide of await this.videos.list()) {
                const area = officeArea(guide);
                if (!groups.has(area)) groups.set(area, []);
                groups.get(area).push(guide);
            }
            this.state.groups = Array.from(groups, ([key, guides]) => ({ key, title: names[key] || _t("Help videos"), guides }));
        } catch {
            this.state.error = true;
        } finally {
            this.state.loading = false;
        }
    }

    select(guide) {
        this.videos.show([guide]);
    }
}

registry.category(LEARN_LENSES).add("help_videos", {
    key: "help_videos", icon: "video", label: _t("Help videos"), Component: Library,
}, { sequence: 20 });

// The hub copies registry entries once. Refresh just this tab when either
// language switch changes, without altering the account or hub selection.
patch(LearnHub.prototype, {
    setup() {
        super.setup(...arguments);
        const lens = this.config.lenses.find(l => l.key === "help_videos");
        if (!lens) return;
        try {
            lens.label = videoTitle(JSON.parse(localStorage.getItem("pbLearnPrefs") || "{}").lang);
        } catch {
            // Storage is optional.
        }
        useBus(this.env.bus, "PB-VIDEO-LANGUAGE", ({ detail }) => {
            lens.label = videoTitle(detail);
            this.render(true);
        });
    },
});

// The host modules are optional. Use their existing header anchors so an
// absent app cannot break template loading or require an extra installation.
// These embedded screens share the location bar above the working area.
// It stays visible while the run picker or the ledger details are open.
const payHeader = ".pbhub:not(.pbhub-off) > .pbhub-location";
const workforceHeader = ".pbim.pbms > .pbms-top";
const holidayTools = ".pbhd-wrap .hd-actions";
// Settings and the workspace cards mount the same components in place.
// Match the component itself. The inbox also has approval header actions.
const setupSlots = {
    pb_access_board: ".pbva-access .pbva-head-actions",
    pb_approval_matrix: '[data-coach="am-hero"] .pbam-hero-actions, .pbam-wrap .pbam-bhead',
    pb_company_profile: ".pbco-top",
    pb_workforce_setup_studio: ".pbws > .pbgs-top, .pbws .pbws-q-t",
    pb_formula_studio: ".pbfs-cfgsw .cs-head",
    pb_statutory: ".sta-board .ppl-head-actions",
    pb_doc_studio: ".pbds-hero, .pbds-dz-top",
    pb_bank_layouts: ".pbbl-hero",
};
const headers = {
    pb_home_hub: { approvals: payHeader, askhr: payHeader, coming_up: payHeader },
    pb_compliance_hub: { filings: payHeader, audit: payHeader },
    pb_insights_hub: { report_builder: payHeader },
    payai_chat_full: { "": ".payai-full-header" },
    pb_holidays: { "": holidayTools },
    pb_timeoff: { timeoff: ".pbto-hero .hero-tools" },
    pb_leave_set_up: { "": ".pblsu .pbgs-crumb" },
    pb_leave_policies: { "": ".pblp-board .pbgs-crumb" },
    pb_pay_hub: { runs: ".pbr--embedded .pbr-head",
        import: payHeader, payslips: payHeader, results: payHeader, adjust: payHeader,
        settle: payHeader, awards: payHeader, loans: payHeader,
        deliver: '.pbpd-picker-head, [data-coach="dl-slips"] .lane-h' },
    pb_contracts: { "": '[data-coach="ct-head"]' },
    pb_hiring_hub: { roles: payHeader, applicants: payHeader, offers: payHeader },
    pb_people_hub: { employees: payHeader, probation: payHeader, orgchart: payHeader,
        joining: payHeader, updates: payHeader,
        exits: ".exb-head-actions", contracts: ".ctl--embedded .ctl-head-actions" },
    pb_new_hire_studio: { "": ".pbnh .pbgs-crumb" },
    pb_workforce: {
        today: workforceHeader, approvals: workforceHeader, patterns: workforceHeader,
        holidays: workforceHeader,
        overtime: '[data-coach="wf-ot-queue"] .panel-h',
        time: '[data-coach="wf-exceptions"] .pbaf-panel.exceptions .panel-h',
        schedule: ".pbsc .pbsc-tools",
        timeoff: '[data-coach="wf-leave-queue"] .panel-h',
        close: '[data-coach="wf-close"]',
    },
};

class ScreenHint extends Component {
    static template = xml`<t/>`;
    static props = {};

    setup() {
        const actions = useService("action");
        const videos = useService("pb_help_videos");
        const place = useState(hubPlace);
        const state = useState({ action: actions.currentController?.action?.tag });
        useBus(this.env.bus, "ACTION_MANAGER:UI-UPDATED", () => {
            state.action = actions.currentController?.action?.tag;
        });
        useEffect((tag, lens, tab) => {
            // Time publishes its own tab after the shell mounts. Exceptions
            // keeps its original panel button, the other tabs share the shell.
            const learning = tag === "pb_learning_hub";
            // Leave set-up has no breadcrumb when mounted inside Settings.
            // Only attach to the actual builder, never the Settings home page.
            const embedded = tag === "pb_settings_hub" || (tag === "pb_workforce" && lens === "workspace_settings");
            const useShell = tag === "pb_workforce" && (
                (lens === "time" && tab !== "exceptions") || (lens === "timeoff" && tab !== "overview"));
            const selector = embedded ? ".pblsu .pbgs-stage .pbgs-q"
                : learning ? payHeader : useShell ? workforceHeader : headers[tag]?.[lens];
            const setupTag = tag === "pb_workforce_setup" ? "pb_workforce_setup_studio" : tag;
            const setupHost = embedded || lens === "workspace_settings" || (tag === "pb_people_hub" && lens === "access");
            const slots = setupHost ? Object.entries(setupSlots) : setupSlots[setupTag] ? [[setupTag, setupSlots[setupTag]]] : [];
            if (!selector && !slots.length) return;
            let cancelled = false;
            let observer, button;
            videos.list().then((rows) => {
                if (cancelled) return;
                const screenTag = embedded ? "pb_leave_set_up" : tag === "pb_timeoff" ? "pb_workforce" : tag;
                const holidays = tag === "pb_holidays" || (screenTag === "pb_workforce" &&
                    (lens === "holidays" || (lens === "timeoff" && tab === "holidays")));
                const holidayGuides = rows.filter(g => g.key === "office.add-public-holidays");
                const guides = learning ? rows.filter(g => g.role === "office")
                    : holidays ? holidayGuides : rows.filter(g => matchesScreen(g.screen, screenTag, lens, tab));
                const root = document.querySelector(".o_action_manager");
                const setup = slots.map(([key, target]) => ({
                    target, items: rows.filter(g => g.screen?.tag === key),
                })).filter(entry => entry.items.length);
                if (!root || (!guides.length && !setup.length && !(embedded && holidayGuides.length))) return;
                // The board loads after its shell, and can replace the header on refresh.
                // The bank guide belongs to the whole Pay out screen. Keep the
                // original lane button for readers with only the sending guide.
                const slot = !learning && guides.some(g => g.key === "office.download-the-bank-file") ? payHeader : selector;
                const attach = () => {
                    if (button?.isConnected) return;
                    const holidayBoard = embedded && holidayGuides.length &&
                        root.querySelector(".pbsf-embed--holidays " + holidayTools);
                    const active = setup.find(entry => root.querySelector(entry.target));
                    const header = holidayBoard || (active && root.querySelector(active.target)) ||
                        (slot && guides.length && root.querySelector(slot));
                    if (!header) return;
                    const current = holidayBoard ? holidayGuides : active ? active.items : guides;
                    button = renderToElement(learning ? "pb_help_videos.LearningLink" : "pb_help_videos.Hint",
                        { ic, guides: current });
                    button.title = button.querySelector(".pbhvo-label").textContent;
                    button.addEventListener("click", () => learning
                        ? openHub(actions, { xmlid: "pb_learn.action_learn_hub", lens: "help_videos" })
                        : videos.show(current));
                    if (tag === "payai_chat_full") {
                        const wrap = document.createElement("div");
                        wrap.className = "pbim pbhvo-chat";
                        wrap.append(button);
                        button = wrap;
                    }
                    header.append(button);
                };
                observer = new MutationObserver(attach);
                observer.observe(root, { childList: true, subtree: true });
                attach();
            }).catch(() => {}); // Optional help must never block the working screen.
            return () => {
                cancelled = true;
                observer?.disconnect();
                button?.remove();
            };
        }, () => {
            const tag = state.action;
            const lens = tag === "pb_timeoff" ? "timeoff" : place.ready && place.tag === tag ? place.lens : "";
            return [tag, lens, place.subs[tag + ":" + lens] || "", place.seq];
        });
    }
}

registry.category("main_components").add("pb_help_videos.Hint", { Component: ScreenHint });
