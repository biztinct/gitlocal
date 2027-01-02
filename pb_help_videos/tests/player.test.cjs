const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

const source = readFileSync(require.resolve("../static/src/videos.js"), "utf8")
    .replace(/^import .*;$/gm, "").replace("export class", "class");

function player(storage = new Map(), link, standalone = false) {
    const window = { location: { hash: link || "" } };
    const Player = vm.runInNewContext(source + "\nHelpVideos", {
        window,
        registry: { category: () => ({ add() {} }) },
        Interaction: class {
            addListener(el, event, handler) {
                if (event === "close") el.close = () => { el.open = false; handler(); };
                else el[event] = handler;
            }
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
    const focusable = () => ({ focus() { window.focused = this; } });
    const all = focusable(), back = focusable(), close = focusable();
    const search = { ...focusable(), value: "" }, empty = {}, media = { hidden: true };
    const heading = { textContent: "All help videos" };
    const linkedRow = { ...focusable(), dataset: { key: "leave.ask-for-days-off", src: "/clip/vi", lang: "vi",
        pageLang: "id", voices: "en,vi,id", captions: "en,vi,id", title: "Nghỉ phép", phrases: "xin nghỉ" } };
    const otherRow = { ...focusable(), dataset: { ...linkedRow.dataset, key: "pay.open-your-payslip",
        title: "Payslips", phrases: "pay day", src: "/payslip/en" } };
    const rows = [linkedRow, otherRow];
    const group = {
        querySelectorAll: () => rows,
        querySelector: () => rows.find(r => !r.hidden),
    };
    const directory = {
        querySelectorAll: s => s === ".pbhv-row" ? rows : [group],
        querySelector: s => s === "input" ? search : empty,
    };
    const holder = () => ({ querySelector: () => directory, append(node) { node.parentElement = this; } });
    const list = holder(), library = standalone ? holder() : null;
    (library || list).append(directory);
    const dialog = {
        querySelector: selector => ({
            video, ".pbhv-voice": voice, ".pbhv-captions": captions, ".pbhv-media": media,
            ".pbhv-error": {}, ".pbhv-close": close, "#pbhv-title": heading,
            ".pbhv-list": list, ".pbhv-back": back,
        })[selector],
        querySelectorAll: selector => selector === "[data-screen]" ? hints : [],
        showModal() { this.open = true; },
    };
    const app = new Player();
    const hint = { ...focusable(), matches: () => true, dataset: { ...otherRow.dataset, pbhvOpen: otherRow.dataset.key } };
    app.el = {
        ownerDocument: { querySelector: () => library, getElementById: key => key === "real-anchor" },
        querySelector: s => s === "dialog" ? dialog : all,
        querySelectorAll: () => [],
    };
    app.start();
    const open = (lang, choices = {}) => app.open({
        dataset: { src: "/clip/" + lang, lang, pageLang: lang, voices: "en,vi,id", captions: "en,vi,id", ...choices },
    });
    return { document: app.el.ownerDocument, voice, captions, hints, track, video, open, window, all, back, close, library,
        directory, dialog, linkedRow, otherRow, list, media, heading, search, empty, hint };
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

test("employee links open only a key from the current library", () => {
    const { video, window } = player(new Map(), "#office.close-the-time");
    assert.equal(video.loads, 0);
    window.location.hash = "#leave.ask-for-days-off";
    window.hashchange();
    assert.equal(video.url, "/clip/vi.id.mp4");
    assert.equal(player(new Map(), "#leave.ask-for-days-off").video.url, "/clip/vi.id.mp4");
});

test("the full sheet searches, plays, returns to the same result and restores focus", () => {
    const p = player();
    let prevented = false;
    p.all.click({ preventDefault() { prevented = true; } });
    assert.ok(prevented && p.dialog.open && !p.list.hidden && p.media.hidden);
    assert.equal(p.window.focused, p.search);
    p.search.value = "nothing";
    p.search.input();
    assert.ok(!p.empty.hidden && p.linkedRow.hidden && p.otherRow.hidden);
    p.search.value = "nghi phep";
    p.search.input();
    assert.ok(p.empty.hidden && !p.linkedRow.hidden && p.otherRow.hidden);
    p.linkedRow.click();
    assert.equal(p.heading.textContent, "Nghỉ phép");
    assert.ok(p.list.hidden && !p.media.hidden && !p.back.hidden);
    p.voice.pick("vi");
    p.captions.pick("en");
    p.back.click();
    assert.ok(p.video.paused && p.dialog.open && !p.list.hidden && p.back.hidden);
    assert.equal(p.search.value, "nghi phep");
    assert.equal(p.window.focused, p.linkedRow);
    p.linkedRow.click();
    assert.equal(p.voice.value, "vi");
    assert.equal(p.captions.value, "en");
    p.close.click();
    assert.ok(p.video.paused && !p.dialog.open);
    assert.equal(p.window.focused, p.all);
    p.document.click({ target: { closest: () => p.hint }, preventDefault() {} });
    assert.equal(p.video.url, "/payslip/en.vi.mp4");
    p.back.click();
    p.close.click();
    assert.equal(p.window.focused, p.hint);
});

test("unknown, short and office keys show the permitted list, without hijacking page anchors", () => {
    for (const hash of ["#office.close-the-time", "#ask-for-days-off", "#missing.key", "#bad%2Fkey"]) {
        const p = player(new Map(), hash);
        assert.ok(p.dialog.open && !p.list.hidden && p.media.hidden);
        assert.equal(p.video.loads, 0);
    }
    assert.ok(!player(new Map(), "#real-anchor").dialog.open);
    assert.ok(!player().dialog.open);
});

test("a shared link enables captions without changing Off for ordinary playback", () => {
    const storage = new Map([["pb.helpVideos.captions", "off"]]);
    const p = player(storage, "#leave.ask-for-days-off");
    assert.ok(p.track.attached);
    assert.equal(p.track.srclang, "id");
    assert.equal(storage.get("pb.helpVideos.captions"), "off");
    p.back.click();
    p.otherRow.click();
    assert.equal(p.captions.value, "off");
    assert.ok(!p.track.attached);
});

test("standalone library keeps one list and returns it on close", () => {
    const p = player(new Map(), "", true);
    assert.equal(p.directory.parentElement, p.library);
    p.linkedRow.click();
    assert.ok(p.dialog.open);
    p.back.click();
    assert.equal(p.directory.parentElement, p.list);
    p.close.click();
    assert.equal(p.directory.parentElement, p.library);
    assert.equal(p.window.focused, p.linkedRow);
    p.all.click({ ctrlKey: true, preventDefault() { assert.fail("link was intercepted"); } });
    assert.ok(!p.dialog.open);
});

test("answer buttons reopen the same directory video and restore focus without forcing captions", () => {
    for (const saved of [null, "off", "vi"]) {
        const { document, dialog, video, captions, window } = player(new Map([["pb.helpVideos.captions", saved]]));
        const button = { matches: () => false, dataset: { pbhvOpen: "unknown" }, focus() { window.focused = this; } };
        const press = () => document.click({ target: { closest: () => button }, preventDefault() {} });
        press();
        assert.equal(video.loads, 0);
        button.dataset.pbhvOpen = "pay.open-your-payslip";
        for (let n = 1; n <= 2; n++) {
            press();
            assert.equal(video.loads, n);
            assert.equal(video.url, "/payslip/en.id.mp4");
            assert.equal(captions.value, saved || "off");
            dialog.close();
            assert.equal(window.focused, button);
            assert.equal(video.paused, true);
        }
    }
});
