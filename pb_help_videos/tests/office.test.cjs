const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const rows = require("../data/catalog.json");
const office = rows.filter((r) => r.role === "office");
const repo = path.resolve(__dirname, "../..");
const read = (file) => fs.readFileSync(path.join(repo, file), "utf8");
const source = read("pb_help_videos/static/src/office_logic.js").replace(/^export /gm, "");
const data = new Map();
const { choices, preferencesFor, matchesScreen, Playback } = vm.runInNewContext(
    source + "\n({ choices, preferencesFor, matchesScreen, Playback })", {
        localStorage: { getItem: k => data.get(k), setItem: (k, value) => data.set(k, value) },
        document: { createElement: () => ({ track: {}, remove() { this.removed = true; } }) },
    });

test("catalogue has only public guide information and supported screen languages", () => {
    assert.equal(office.length, 4);
    assert.equal(rows.filter((r) => r.role === "employee").length, 20);
    assert.equal(new Set(rows.map(r => r.key)).size, rows.length);
    assert.doesNotMatch(JSON.stringify(rows), /odoo|@|recordedAt|password|login|\.mp4|run\.json/i);
    for (const row of office) {
        assert.equal(row.shape, "wide");
        const { meta } = require("../../tools/help-video/scenarios").loadCase(row.key);
        for (const [code, text] of Object.entries(row.langs)) {
            assert.equal(text.title, meta.title[code]);
            assert.deepEqual(text.phrases, meta.ask[code]);
            assert.ok(text.seconds > 0);
            for (const kind of ["voices", "captions"]) {
                assert.deepEqual(text[kind], code === "id" ? [] : ["en", "vi", "id"]);
            }
        }
    }
});

test("the real Workforce tabs and the two catalogue permissions agree", () => {
    const mission = read("pb_mission/static/src/js/pb_mission.js");
    for (const lens of ["timeoff", "close"]) {
        const tab = mission.split('key: "' + lens + '", icon:')[1].split("features:")[0];
        const groups = JSON.parse(tab.match(/groups:\s*(\[[^\]]+\])/)[1]);
        const row = office.find((g) => g.screen.lens === lens);
        assert.deepEqual(row.access.groups.toSorted(), groups.toSorted());
    }
});

test("screen matching distinguishes the two Workforce tabs, the queue and other pay views", () => {
    const match = (...args) => office.filter((g) => matchesScreen(g.screen, ...args)).map(g => g.key);
    assert.deepEqual(match("pb_workforce", "timeoff", "overview"), ["office.approve-leave"]);
    assert.deepEqual(match("pb_workforce", "timeoff", "reports"), []);
    assert.deepEqual(match("pb_workforce", "close"), ["office.close-the-time"]);
    assert.deepEqual(match("pb_pay_hub", "runs"), ["office.run-a-pay-run"]);
    assert.deepEqual(match("pb_pay_hub", "run"), []);
    assert.deepEqual(match("pb_new_hire_studio"), ["office.add-an-employee"]);
    assert.deepEqual(match("pb_people_hub", "employees"), []);
});

test("Indonesian defaults and remembered choices are separate for each user and database", () => {
    const guide = { lang: "en", page_lang: "id", voices: ["en", "vi", "id"], captions: ["en", "id"] };
    const prefs = preferencesFor("one", 1);
    assert.equal(choices(guide, prefs.saved).voice, "id");
    assert.equal(choices(guide, prefs.saved).captions, "id");
    prefs.set("voice", "vi");
    prefs.set("captions", "off");
    const saved = preferencesFor("one", 1).saved;
    assert.equal(choices(guide, saved).voice, "vi");
    assert.equal(choices(guide, saved).captions, "off");
    assert.equal(choices(guide, preferencesFor("one", 2).saved).voice, "id");
    assert.equal(choices(guide, preferencesFor("two", 1).saved).captions, "id");
    assert.equal(choices({ ...guide, voices: ["en"] }, saved).voice, "en");
    assert.equal(choices({ ...guide, captions: [] }, {}).captions, "off");
});

test("changing voice keeps time, captions do not restart the video and close stops it", () => {
    const video = {
        paused: true, duration: 80, readyState: 1, currentTime: 0,
        play() { this.paused = false; return Promise.resolve(); },
        pause() { this.paused = true; }, load() { this.loaded = true; },
        removeAttribute(name) { delete this[name]; }, append(t) { this.track = t; },
    };
    const player = new Playback(video, "/help-videos/media/office.close-the-time/vi");
    player.voice("id");
    assert.equal(video.paused, false);
    video.currentTime = 12;
    player.voice("en", true);
    video.currentTime = 0;
    player.voice("id", true);
    player.ready();
    assert.equal(video.currentTime, 12);
    assert.match(video.src, /vi\.id\.mp4$/);
    player.captions("en", "English");
    assert.match(video.track.src, /vi\.en\.vtt$/);
    assert.equal(video.track.track.mode, "showing");
    player.captions("off");
    assert.ok(video.track.removed);
    assert.equal(video.currentTime, 12);
    video.pause();
    player.voice("vi", true);
    assert.ok(video.paused);
    player.voice("id");
    player.stop();
    assert.ok(video.paused && video.loaded && !video.src);
});
