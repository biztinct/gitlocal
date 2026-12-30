import { Component, onMounted, onWillUnmount, useEffect, useRef, useState, xml } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useBus, useService } from "@web/core/utils/hooks";
import { renderToElement } from "@web/core/utils/render";
import { session } from "@web/session";
import { hubPlace } from "@pb_hub/js/hub_place";
import { ic } from "@pb_import_kit/js/import_icons";
import { LEARN_LENSES } from "@pb_learn/hub/learn_hub";
import { choices, duration, matchesScreen, Playback, preferencesFor, startingGuide } from "./office_logic";

const languages = { en: "English", vi: "Tiếng Việt", id: "Bahasa Indonesia" };

class Player extends Component {
    static template = "pb_help_videos.Player";
    static props = { guide: Object };

    setup() {
        const guide = this.props.guide;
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
        return this.state.guide?.title || _t("Help videos");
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
                    const guide = (await list()).find((g) => g.key === key);
                    if (guide) {
                        show([startingGuide(guide, lang)], opener);
                        return true;
                    }
                } catch {
                    // Use the same message for a missing file and lost access.
                }
                notification.add(_t("This video is not available."), { type: "warning" });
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
            const names = { Payroll: _t("Payroll"), People: _t("People"), Workforce: _t("Workforce") };
            const groups = new Map();
            for (const guide of await this.videos.list()) {
                if (!groups.has(guide.group)) groups.set(guide.group, []);
                groups.get(guide.group).push(guide);
            }
            this.state.groups = Array.from(groups, ([key, guides]) => ({ key, title: names[key], guides }));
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

// The host modules are optional. Use their existing header anchors so an
// absent app cannot break template loading or require an extra installation.
const headers = {
    pb_pay_hub: { runs: ".pbr--embedded .pbr-head" },
    pb_new_hire_studio: { "": ".pbnh .pbgs-crumb" },
    pb_workforce: {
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
            const selector = headers[tag]?.[lens];
            if (!selector) return;
            let cancelled = false;
            let observer, button;
            videos.list().then((rows) => {
                if (cancelled) return;
                const guides = rows.filter((g) => matchesScreen(g.screen, tag, lens, tab));
                const root = document.querySelector(".o_action_manager");
                if (!guides.length || !root) return;
                button = renderToElement("pb_help_videos.Hint", { ic, guides });
                if (tag === "pb_new_hire_studio" || (tag === "pb_workforce" && lens === "timeoff")) {
                    button.classList.add("pbhvo-compact");
                    button.title = button.querySelector(".pbhvo-label").textContent;
                }
                button.addEventListener("click", () => videos.show(guides));
                // The board loads after its shell, and can replace the header on refresh.
                const attach = () => {
                    if (!button.isConnected) root.querySelector(selector)?.append(button);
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
            const lens = place.ready && place.tag === tag ? place.lens : "";
            return [tag, lens, place.subs[tag + ":" + lens] || "", place.seq];
        });
    }
}

registry.category("main_components").add("pb_help_videos.Hint", { Component: ScreenHint });
