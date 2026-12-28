const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

const source = readFileSync(require.resolve("../static/src/videos.js"), "utf8")
    .replace(/^import .*;$/gm, "").replace("export class", "class");

function player(storage = new Map()) {
    const Player = vm.runInNewContext(source + "\nHelpVideos", {
        registry: { category: () => ({ add() {} }) },
        Interaction: class {
            addListener(el, event, handler) { el[event] = handler; }
            registerCleanup() {}
        },
        localStorage: { getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v) },
    });
    const languages = ["en", "vi", "id"];
    const select = values => ({
        options: values.map(value => ({ value, textContent: value })),
        get selectedOptions() { return this.options.filter(o => o.value === this.value); },
        pick(value) { this.value = value; this.change(); },
    });
    const voice = select(languages);
    const captions = select(["off", ...languages]);
    const hints = languages.map(screen => ({ dataset: { screen } }));
    const track = {
        track: {}, remove() { this.attached = false; },
        removeAttribute(name) { delete this[name]; },
    };
    const video = {
        currentTime: 0, paused: true, duration: 50, loads: 0,
        querySelector: () => track, append(node) { node.attached = true; },
        set src(value) { this.loads++; this.url = value; this.currentTime = 0; this.readyState = 0; this.paused = true; },
        ready() { this.readyState = 1; this.loadedmetadata(); },
        play() { this.paused = false; return Promise.resolve(); },
        pause() { this.paused = true; }, removeAttribute() {}, load() {},
    };
    const dialog = {
        querySelector: selector => ({
            video, ".pbhv-voice": voice, ".pbhv-captions": captions,
            ".pbhv-error": {}, ".pbhv-close": { focus() {} }, h2: {},
        })[selector],
        querySelectorAll: selector => selector === "[data-screen]" ? hints : [],
        showModal() { this.open = true; },
    };
    const app = new Player();
    app.el = { querySelector: s => s === "dialog" ? dialog : null, querySelectorAll: () => [] };
    app.start();
    const open = (lang, choices = {}) => app.open({
        dataset: { src: "/clip/" + lang, lang, pageLang: lang, voices: "en,vi,id", captions: "en,vi,id", ...choices },
    });
    return { voice, captions, hints, track, video, open };
}

test("voice preserves the picture, position and paused or playing state, including fast switches", () => {
    const { voice, captions, hints, video, track, open } = player();
    open("en");
    assert.equal(video.url, "/clip/en.en.mp4");
    assert.equal(voice.value, "en");
    assert.equal(captions.value, "en");
    assert(hints.every(h => h.hidden));
    video.currentTime = 12.75;
    voice.pick("vi");
    voice.pick("id");
    video.ready();
    assert.equal(video.url, "/clip/en.id.mp4");
    assert.equal(video.currentTime, 12.75);
    assert.equal(video.paused, false);
    assert.deepEqual(hints.filter(h => !h.hidden).map(h => h.dataset.screen), ["en"]);
    video.pause();
    video.currentTime = 33;
    voice.pick("en");
    video.ready();
    assert.equal(video.currentTime, 33);
    assert.equal(video.paused, true);
    assert.equal(track.srclang, "en");
    assert(hints.every(h => h.hidden));
});

test("captions change without loading the picture and both choices survive reopening", () => {
    const storage = new Map();
    const { voice, captions, video, track, open } = player(storage);
    open("en");
    voice.pick("id");
    video.ready();
    const loads = video.loads;
    video.currentTime = 15;
    captions.pick("vi");
    assert.equal(video.url, "/clip/en.id.mp4");
    assert.equal(track.src, "/clip/en.vi.vtt?exact=1");
    assert.equal(track.srclang, "vi");
    assert.equal(track.track.mode, "showing");
    assert.equal(video.currentTime, 15);
    assert.equal(video.loads, loads);
    const next = player(storage);
    next.open("vi");
    assert.equal(next.video.url, "/clip/vi.id.mp4");
    assert.equal(next.track.srclang, "vi");
    captions.pick("off");
    assert.equal(track.attached, false);
    assert.equal(video.loads, loads);
    const last = player(storage);
    last.open("en");
    assert.equal(last.captions.value, "off");
    assert.equal(last.track.attached, false);
});

test("blocked storage and incomplete recordings keep usable defaults without overwriting choices", () => {
    const blocked = () => { throw new Error("Storage unavailable"); };
    const { open, voice, captions, video, track } = player({ get: blocked, set: blocked });
    open("vi");
    assert.equal(voice.value, "vi");
    assert.equal(captions.value, "vi");
    voice.pick("id");
    captions.pick("en");
    open("vi", { voices: "en,vi", captions: "" });
    assert.equal(video.url, "/clip/vi.vi.mp4");
    assert.equal(captions.value, "off");
    assert(voice.options.find(o => o.value === "id").disabled);
    open("vi", { voices: "en" });
    assert.equal(video.url, "/clip/vi.en.mp4");
    open("vi");
    assert.equal(video.url, "/clip/vi.id.mp4");
    assert.equal(track.srclang, "en");
    assert(track.attached);
});
