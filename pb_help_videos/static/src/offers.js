import { onMounted, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { hubPlace } from "@pb_hub/js/hub_place";
import { CoachHost } from "@pb_learn/coach/coach";
import { esc, ic, tx } from "@pb_learn/engine/runtime";
import { LearnJourney } from "@pb_learn/journey/journey";
import { inMenu } from "@pb_learn/journey/library";
import { duration } from "./office_logic";

function chip(guide) {
    const { key, titles } = guide;
    return {
        route: "video", key, icon: "play",
        label: {
            en: "Watch: " + titles.en + " · " + duration(guide, "en"),
            vi: "Xem: " + titles.vi + " · " + duration(guide, "vi"),
        },
    };
}

function currentScreen(env) {
    const tag = env.services.action?.currentController?.action?.tag;
    if (!tag) return null;
    const screen = { tag };
    if (hubPlace.ready && hubPlace.tag === tag && hubPlace.lens) {
        screen.lens = hubPlace.lens;
        const tab = hubPlace.subs[tag + ":" + screen.lens];
        if (tab) screen.tab = tab;
    }
    return screen;
}

// Run alongside dispatch. Capture the particular question and answer, never
// "the last message" when a slow lookup finishes. A consent card or a screen
// change is not an answer. Never write into the route, prompt or history.
async function withOffers(env, turns, text, dispatch, scroll) {
    const question = turns.at(-1);
    const pending = Promise.resolve().then(() =>
        env.services.orm.call("pb.help.videos", "offer", [text, currentScreen(env)])
    ).catch(() => []);
    const result = await dispatch();
    const index = turns.indexOf(question);
    if (index < 0) return result;
    const answer = turns.slice(index + 1).find((turn) =>
        ["guide", "note", "practice", "choose"].includes(turn.kind) ||
        (!turn.kind && turn.role === "assistant"));
    if (answer) {
        pending.then((rows) => {
            const chips = rows.filter((row) => row.role === "office").map(chip);
            if (!chips.length || !turns.includes(answer)) return;
            answer.extra = [...(answer.extra || []), ...chips];
            scroll();
        }).catch(() => {}); // Optional help must not interrupt the chat.
    }
    return result;
}

// Look up the optional embedded chat when the drawer resolves its registry
// entry. Only the embedded component's router calls _dispatch. Desk records,
// reports, direct replies to cards and full-page chat bypass this method.
const installed = new WeakSet();
patch(CoachHost.prototype, {
    toggleLang() {
        super.toggleLang(...arguments);
        this.env.bus.trigger("PB-VIDEO-LANGUAGE", this.state.lang);
    },

    _chatEntry() {
        const entry = super._chatEntry(...arguments);
        const proto = entry?.Component?.prototype;
        if (proto?._dispatch && !installed.has(proto)) {
            patch(proto, {
                _dispatch(text) {
                    return withOffers(this.env, this.state.messages, text,
                        () => super._dispatch(...arguments), () => this._scrollToBottom());
                },
            });
            installed.add(proto);
        }
        return entry;
    },

    _fallbackDispatch(text) {
        return withOffers(this.env, this.state.turns, text,
            () => super._fallbackDispatch(...arguments), () => this._scrollFallback());
    },

    _runChip(chip, turn, opener) {
        if (chip.route === "video") {
            return this.env.services.pb_help_videos.open(chip.key, opener, this.state.lang);
        }
        return super._runChip(...arguments);
    },
});

patch(LearnJourney.prototype, {
    toggleLang() {
        super.toggleLang(...arguments);
        this.env.bus.trigger("PB-VIDEO-LANGUAGE", this.state.lang);
    },

    setup() {
        super.setup(...arguments);
        this.lessonVideos = useState({ guides: [] });
        this.videoPlayer = useService("pb_help_videos");
        onMounted(() => {
            this.videoPlayer.list().then((guides) => {
                this.lessonVideos.guides = guides;
            }).catch(() => {}); // The lesson remains usable without help.
        });
    },

    _stationActions(station, compact) {
        const actions = super._stationActions(...arguments);
        if (!inMenu(station)) return actions;
        const matches = this.lessonVideos.guides.filter((row) => row.learn?.includes(station.key));
        if (!matches.length) return actions;
        const [guide] = matches;
        const keys = matches.map(row => row.key).join(",");
        const label = matches.length > 1 ? tx({
            en: "Videos · " + matches.length, vi: "Video · " + matches.length,
        }) : tx({
            en: (compact ? "Video · " : "Watch the video · ") + duration(guide, "en"),
            vi: (compact ? "Video · " : "Xem video · ") + duration(guide, "vi"),
        });
        const style = compact ? "lrn-lib-chip" : "lrn-btn";
        return actions + `<button type="button" class="${style}" aria-haspopup="dialog"
            data-pbhv-lesson="${esc(keys)}">${ic("play")}${esc(label)}</button>`;
    },

    onClick(event) {
        const button = event.target.closest("[data-pbhv-lesson]");
        if (button) {
            this.videoPlayer.open(button.dataset.pbhvLesson, button, this.state.lang);
            return;
        }
        return super.onClick(...arguments);
    },
});
