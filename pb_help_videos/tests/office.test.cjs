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
const { choices, preferencesFor, matchesScreen, Playback, startingGuide, duration } = vm.runInNewContext(
    source + "\n({ choices, preferencesFor, matchesScreen, Playback, startingGuide, duration })", {
        localStorage: { getItem: k => data.get(k), setItem: (k, value) => data.set(k, value) },
        document: { createElement: () => ({ track: {}, remove() { this.removed = true; } }) },
    });

test("catalogue has only public guide information and supported screen languages", () => {
    assert.equal(office.length, 81);
    assert.equal(rows.filter((r) => r.role === "employee").length, 20);
    assert.equal(new Set(rows.map(r => r.key)).size, rows.length);
    assert.doesNotMatch(JSON.stringify(rows), /odoo|@|recordedAt|password|login|\.mp4|run\.json/i);
    for (const row of office) {
        assert.equal(row.shape, "wide");
        const { meta } = require("../../tools/help-video/scenarios").loadCase(row.key);
        for (const [code, text] of Object.entries(row.langs)) {
            assert.equal(text.title, meta.title[code]);
            assert.deepEqual(text.phrases, meta.ask[code]);
            if (text.seconds === null) {
                assert.equal(meta.set, row.order > 91 ? 13 : row.order > 81 ? 12 : row.order > 70 ? 11 : row.order > 60 ? 10 : row.order > 50 ? 9 : row.order > 40 ? 8 : row.order > 30 ? 7 : 6);
                assert.deepEqual([text.voices, text.captions], [[], []]);
                continue;
            }
            assert.ok(text.seconds > 0);
            for (const kind of ["voices", "captions"]) {
                assert.deepEqual(text[kind], code === "id" && meta.set !== 10 ? [] : ["en", "vi", "id"]);
            }
        }
    }
});

test("the real Workforce tabs and the catalogue permissions agree", () => {
    const mission = read("pb_mission/static/src/js/pb_mission.js");
    for (const lens of ["timeoff", "close", "overtime", "schedule", "time", "today", "approvals"]) {
        const tab = mission.split('key: "' + lens + '", icon:')[1].split("features:")[0];
        const groups = JSON.parse(tab.match(/groups:\s*(\[[^\]]*\])/)[1]);
        const guides = office.filter(g => g.screen.tag === "pb_workforce" && g.screen.lens === lens);
        assert.ok(guides.length);
        for (const row of guides) assert.deepEqual(row.access.groups.toSorted(), groups.toSorted());
    }
});

test("screen matching distinguishes the two Workforce tabs, the queue and other pay views", () => {
    const match = (...args) => office.filter((g) => matchesScreen(g.screen, ...args)).map(g => g.key);
    assert.deepEqual(match("pb_workforce", "timeoff", "overview"), ["office.approve-leave", "office.apply-leave-for-someone"]);
    assert.deepEqual(match("pb_workforce", "timeoff", "reports"), []);
    assert.deepEqual(match("pb_workforce", "timeoff", "balances"), ["office.check-a-leave-balance", "office.cancel-approved-leave"]);
    assert.deepEqual(match("pb_workforce", "timeoff", "records"), ["office.add-leave-days", "office.download-leave-records"]);
    assert.deepEqual(match("pb_workforce", "timeoff", "calendar"), ["office.see-who-is-off"]);
    assert.deepEqual(match("pb_leave_set_up"), ["office.add-public-holidays", "office.change-who-approves-leave", "office.add-a-kind-of-leave"]);
    assert.deepEqual(match("pb_leave_policies"), ["office.set-leave-rules-for-a-group"]);
    assert.deepEqual(match("pb_workforce", "close"), ["office.close-the-time", "office.reopen-a-locked-week"]);
    assert.deepEqual(match("pb_pay_hub", "runs"), ["office.run-a-pay-run", "office.send-run-for-approval"]);
    assert.deepEqual(match("pb_pay_hub", "run"), []);
    assert.deepEqual(match("pb_new_hire_studio"), ["office.add-an-employee"]);
    assert.deepEqual(match("pb_people_hub", "employees"), ["office.find-someone", "office.promote-or-move-someone", "office.keep-a-document-on-file"]);
    assert.deepEqual(match("pb_people_hub", "exits"), ["office.record-a-leaver"]);
    assert.deepEqual(match("pb_people_hub", "contracts"), ["office.change-pay", "office.renew-or-end-a-contract"]);
    assert.deepEqual(match("pb_workforce", "contracts"), []);
    assert.deepEqual(match("pb_contracts"), ["office.change-pay"]);
    assert.deepEqual(match("pb_pay_hub", "deliver"), ["office.send-payslips", "office.download-the-bank-file"]);
    assert.deepEqual(match("pb_workforce", "time", "exceptions"), ["office.fix-a-clock-time"]);
    assert.deepEqual(match("pb_workforce", "time", "week"), []);
    assert.deepEqual(match("pb_workforce", "time", "grid"), ["office.check-hours-and-download"]);
    assert.deepEqual(match("pb_workforce", "time", "import"), ["office.upload-a-punch-file"]);
    assert.deepEqual(match("pb_workforce", "time", "clocks"), ["office.time-clock-stopped", "office.match-a-clock-number"]);
    assert.deepEqual(match("pb_workforce", "patterns"), ["office.make-a-shift-pattern"]);
    assert.deepEqual(match("pb_workforce", "today"), ["office.see-who-is-late-today"]);
    assert.deepEqual(match("pb_workforce", "approvals"), ["office.approve-several-requests", "office.refuse-a-leave-request"]);
    assert.deepEqual(match("pb_workforce", "schedule"), ["office.plan-shifts", "office.copy-last-weeks-shifts"]);
    assert.deepEqual(match("pb_workforce", "overtime"), ["office.approve-overtime", "office.ask-overtime-for-someone"]);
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

test("the player names the picture language when the voice or page language differs", () => {
    const xml = read("pb_help_videos/static/src/office.xml");
    const status = xml.match(/<div role="status" t-if="([^"]+)">([\s\S]*?)<\/div>/);
    const choices = [...status[2].matchAll(/<span t-(?:if|elif)="([^"]+)" t-esc="([^"]+)"/g)];
    const names = { en: ["English", "Anh", "Inggris"], vi: ["Vietnamese", "Việt", "Vietnam"],
        id: ["Indonesian", "Indonesia", "Indonesia"] };
    for (const [lang, [en, vi, id]] of Object.entries(names)) {
        const source = "The screens in this video are in " + en + ".";
        const expected = { en: source, vi: "Các màn hình trong video này dùng tiếng " + vi + ".",
            id: "Tampilan di video ini menggunakan bahasa " + id + "." };
        for (const page_lang of ["vi", "id"]) {
            const entries = read("pb_help_videos/i18n/" + (page_lang === "id" ? "id_ID" : "vi_VN") + ".po")
                .split("\n\n").filter(entry => entry.includes('msgid "' + source + '"'));
            assert.equal(entries.length, 1);
            for (const line of ["#. module: pb_help_videos", "#. odoo-javascript",
                "#: code:addons/pb_help_videos/static/src/office.xml:0", 'msgstr "' + expected[page_lang] + '"']) {
                assert.ok(entries[0].split("\n").includes(line), line);
            }
        }
        for (const page_lang of Object.keys(names)) for (const voice of Object.keys(names)) {
            const context = { state: { voice }, props: { guide: { lang, page_lang } },
                label: (english, vietnamese, translated) => ({ en: english, vi: vietnamese, id: translated })[page_lang],
                _t: message => { assert.equal(message, source); return expected[page_lang]; } };
            const visible = vm.runInNewContext(status[1].replace(" or ", " || "), context);
            assert.equal(visible, voice !== lang || page_lang !== lang);
            const matching = choices.filter(([, condition]) => vm.runInNewContext(condition, context));
            assert.equal(matching.length, 1);
            assert.equal(vm.runInNewContext(matching[0][2], context), expected[page_lang]);
        }
    }
});

test("the drawer and Learn use the selected picture and its length without losing saved choices", () => {
    const guide = { page_lang: "en", lang: "en", seconds: 90, src: "/video/en", title: "Close",
        voices: ["en", "vi"], captions: ["en", "vi"],
        pictures: { vi: { lang: "vi", seconds: 101, src: "/video/vi", title: "Chốt",
            voices: ["en", "vi"], captions: ["en", "vi"] } } };
    assert.equal(startingGuide(guide, "id"), guide);
    const hiring = { ...guide, pictures: { ...guide.pictures, id: { lang: "id", seconds: 97,
        src: "/video/id", title: "Buka posisi", voices: ["en", "vi", "id"], captions: ["en", "vi", "id"] } } };
    const id = startingGuide(hiring, "id");
    assert.equal(id.src, "/video/id");
    assert.equal(id.title, "Buka posisi");
    assert.equal(duration(id), "1 mnt 37 dtk");
    assert.equal(choices(id, {}).voice, "id");
    assert.equal(choices(id, { captions: "vi" }).captions, "vi");
    const vi = startingGuide(guide, "vi");
    assert.equal(vi.src, "/video/vi");
    assert.equal(vi.title, "Chốt");
    assert.equal(choices(vi, {}).voice, "vi");
    assert.equal(choices(vi, {}).captions, "vi");
    assert.equal(choices(vi, { voice: "en" }).voice, "en");
    assert.equal(choices(vi, { captions: "off" }).captions, "off");
    assert.equal(guide.page_lang, "en");
    assert.equal(guide.src, "/video/en");
    assert.equal(duration(guide), "1 min 30 s");
    assert.equal(duration(guide, "vi"), "1 phút 41 giây");
    assert.equal(duration(guide, "id"), "1 mnt 30 dtk");
    assert.equal(duration({ seconds: 32 }, "en"), "32 s");
    assert.equal(duration({ seconds: 32 }, "vi"), "32 giây");
    assert.equal(duration({ seconds: 32 }, "id"), "32 dtk");
    const fallback = startingGuide({ ...guide, pictures: {} }, "vi");
    assert.equal(fallback.src, "/video/en");
    assert.equal(choices(fallback, {}).voice, "vi");
    assert.equal(duration(fallback), "1 phút 30 giây");
    assert.equal(startingGuide(guide), guide);
});

test("Pay guides follow the hub, including the two optional lenses", () => {
    const hub = read("pb_payhub/static/src/js/pay_hub.js");
    const header = read("pb_help_videos/static/src/office.js");
    const batch = office.filter(g => g.order > 30 && g.order <= 40);
    assert.equal(batch.length, 10);
    for (const row of batch) {
        const { meta } = require("../../tools/help-video/scenarios").loadCase(row.key);
        const { lens } = row.screen;
        assert.equal(row.group, "Back office");
        assert.equal(row.access.menu, "pb_payhub.item_pay_run");
        assert.deepEqual(row.screen, { tag: "pb_pay_hub", lens: meta.hub.lens });
        assert.ok(header.includes(lens + ": "));
        const palette = {
            awards: ["pb_comp_ben", "comp_ben", "COMP_GATE"],
            loans: ["pb_loans", "loans", "LOANS_GATE"],
        }[lens];
        if (palette) {
            const [module, file, gate] = palette;
            const source = read(module + "/static/src/js/" + file + "_palette.js");
            const groups = source.split("const " + gate + " = [")[1].split("]")[0];
            assert.deepEqual(row.access.groups, [...groups.matchAll(/"([^"]+)"/g)].map(m => m[1]));
            assert.ok(source.includes('key: "' + lens + '"') && source.includes("groups: " + gate));
        } else {
            assert.ok(hub.includes('key: "' + lens + '"'));
        }
    }
    assert.deepEqual(batch.filter(r => matchesScreen(r.screen, "pb_pay_hub", "payslips")).map(r => r.key),
        ["office.check-a-payslip", "office.hold-someones-pay"]);
    for (const tab of ["retro", "proration"]) {
        assert.ok(matchesScreen(batch.find(r => r.access.rule === "adjust").screen, "pb_pay_hub", "adjust", tab));
    }
});

test("Pay, Time, People and Hiring guides share the compact hint, translated tooltip and correct header", async () => {
    const template = read("pb_help_videos/static/src/office.xml");
    assert.match(template, /<button [^>]*class="[^"]*pbhvo-hint pbhvo-compact"/);
    const source = read("pb_help_videos/static/src/office.js");
    const hint = source.slice(source.indexOf("const payHeader"), source.lastIndexOf("registry.category"));
    const library = office.filter(row => ["pb_pay_hub", "pb_workforce"].includes(row.screen.tag) || (row.order > 50 && row.order <= 81) || (row.order > 91 && row.screen.tag !== "payai_chat_full"));
    for (const row of library) {
        const { tag, lens = "", tab = "" } = row.screen;
        // Exercise both a single authorised guide and the shared chooser.
        for (const rows of [[row], library]) {
            const expected = rows.filter(g => matchesScreen(g.screen, tag, lens, tab));
            const services = {
                action: { currentController: { action: { tag } } },
                pb_help_videos: { list: async () => rows, show: guides => { shown = guides; } },
            };
            let selector, shown, cleanup, click;
            const button = {
                querySelector: () => ({ textContent: "Xem hướng dẫn" }),
                addEventListener: (_, callback) => { click = callback; },
                remove() { this.removed = true; },
            };
            const root = { querySelector: slot => ({ append: el => {
                assert.equal(el, button);
                selector = slot;
            } }) };
            vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
                Component: class { env = {}; }, xml: () => {}, ic: () => {}, matchesScreen,
                hubPlace: { ready: true, tag, lens, subs: { [tag + ":" + lens]: tab } },
                useService: name => services[name], useState: x => x, useBus() {},
                useEffect: (fn, deps) => { cleanup = fn(...deps()); },
                document: { querySelector: () => root }, renderToElement: () => button,
                MutationObserver: class { observe() {} disconnect() {} },
            });
            await new Promise(resolve => setImmediate(resolve));
            const sendOnly = lens === "deliver" && !expected.some(g => g.key === "office.download-the-bank-file");
            const workforce = { schedule: ".pbsc .pbsc-tools", close: '[data-coach="wf-close"]',
                overtime: '[data-coach="wf-ot-queue"] .panel-h', timeoff: tab === "overview" ? '[data-coach="wf-leave-queue"] .panel-h' : null,
                time: tab === "exceptions" ? '[data-coach="wf-exceptions"] .pbaf-panel.exceptions .panel-h' : null };
            assert.equal(selector, tag === "pb_workforce" ? (workforce[lens] || ".pbim.pbms > .pbms-top") :
                tag === "pb_leave_set_up" ? ".pblsu .pbgs-crumb" :
                tag === "pb_leave_policies" ? ".pblp-board .pbgs-crumb" :
                lens === "contracts" ? ".ctl--embedded .ctl-head-actions" :
                lens === "runs" ? ".pbr--embedded .pbr-head" :
                sendOnly ? '.pbpd-picker-head, [data-coach="dl-slips"] .lane-h' :
                    ".pbhub:not(.pbhub-off) > .pbhub-location", row.key);
            assert.equal(button.title, "Xem hướng dẫn");
            click();
            assert.deepEqual(shown, expected);
            cleanup();
            assert.ok(button.removed);
        }
    }
});

test("Awards opens on the first of next month and reports the saved decision", async () => {
    const code = read("pb_comp_ben/static/src/js/incentives_board.js");
    const body = code.slice(code.indexOf("export class"), code.lastIndexOf("registry.category"));
    const Board = vm.runInNewContext(body.replace("export class", "class") + "\nPbIncentivesBoard", {
        Component: class {}, PbFilterLayout: class {}, _t: text => text,
        Date: class extends Date {
            constructor(...args) {
                super(...(args.length ? args : [2026, 11, 30, 10]));
            }
        },
    });
    const board = new Board();
    board.state = {};
    board.openCreate();
    assert.equal(board.state.draft.period_month, "2027-01-01");
    const notices = [];
    board.notif = { add: text => notices.push(text) };
    board.orm = { call: async () => true };
    for (const state of ["approved", "submitted"]) {
        board.refresh = async () => { board.state.rows = [{ id: 1, state }, { id: 2, state: "approved" }]; };
        await board.submitRow({ id: 1 });
    }
    assert.deepEqual(notices, ["Approved", "Sent for approval."]);
});

test("the comparison control and its lesson use the same payslip label", () => {
    for (const file of ["pb_payrun_results/static/src/xml/payrun_results.xml", "pb_payrun_results/learn_manifest.py",
        "pb_learn/static/src/engine/screens.js", "pb_learn/static/content/learn_content.json",
        "docs/tutorial_poc/author/data.js", "pb_learn/static/src/anchors.json"]) {
        assert.match(read(file), /Compare payslips/);
        assert.doesNotMatch(read(file), /vs previous run/);
    }
});

function importWizard() {
    const code = read("pb_import_wizard/static/src/js/import_wizard.js");
    const body = code.slice(code.indexOf("export class ImportWizard"), code.lastIndexOf("registry.category"));
    return vm.runInNewContext(body.replace("export class", "class") + "\nImportWizard", {
        Component: class {}, _t: text => text,
    });
}

test("Load pay data keeps a translated permission error on step one until the next attempt", async () => {
    const Wizard = importWizard();
    const wizard = new Wizard();
    const form = { formula_config_id: "7", source_type: "excel", file_b64: "abc" };
    wizard.state = { step: 1, form };
    const notices = [];
    wizard.notif = { add: text => notices.push(text) };
    const calls = [];
    wizard.orm = { call: async (model, method, args) => {
        calls.push([model, method, args[0]]);
        if (calls.length === 1) throw { data: { name: "exceptions.AccessError" }, message: "Server error" };
        if (calls.length === 2) throw { data: { name: "exceptions.ValidationError" }, message: "Check the date" };
        return { batch_id: 12 };
    } };
    await wizard.toReview();
    assert.equal(wizard.state.step, 1);
    assert.equal(wizard.state.loadDenied, true);
    assert.equal(wizard.state.loading, false);
    assert.equal(wizard.state.form, form);
    assert.deepEqual(notices, []);
    const message = "You do not have permission to load pay data. Ask your payroll manager.";
    const xml = read("pb_import_wizard/static/src/xml/import_wizard.xml");
    assert.ok(xml.includes('t-if="state.step === 1 and state.loadDenied" class="iw-errhead" role="alert">' + message));
    for (const lang of ["vi_VN", "id_ID"]) {
        const po = read("pb_import_wizard/i18n/" + lang + ".po");
        assert.match(po.split('msgid "' + message + '"')[1], /^\nmsgstr "[^"]+"/);
    }
    await wizard.toReview();
    assert.equal(wizard.state.loadDenied, false);
    assert.deepEqual(notices, ["Check the date"]);
    await wizard.toReview();
    assert.equal(wizard.state.step, 2);
    assert.deepEqual(calls, Array(3).fill(["pb.import.wizard", "create_and_load", form]));
});

test("Inputs allows retry after a refusal but blocks a duplicate after a lost response", async () => {
    const Wizard = importWizard();
    for (const result of [{ batch_id: 5, error: "Check this file" }, { pending: true }, { processed: 3 }, null]) {
        const wizard = new Wizard();
        wizard.state = { step: 3, commitFailed: false, summary: { batch_id: 5 }, form: { file_name: "pay.csv", file_b64: "a" } };
        const messages = [];
        wizard.notif = { add: text => messages.push(text) };
        const calls = [];
        const retry = { batch_id: 5, processed: 3 };
        wizard.orm = { call: async (model, method, [id]) => {
            calls.push([model, method, id]);
            if (!result) throw new Error("Lost response");
            return calls.length === 1 ? result : retry;
        } };
        await wizard.commit();
        const submit = ["pb.import.wizard", "do_process", 5];
        assert.deepEqual(calls, [submit]);
        assert.equal(wizard.state.busyMsg, "Saving pay data…");
        assert.equal(wizard.state.loading, false);
        assert.equal(wizard.state.step, !result || result.error ? 3 : 4);
        assert.deepEqual(messages, result?.error ? [result.error] : []);
        if (result) {
            assert.equal(wizard.state.summary, result);
            assert.equal(wizard.state.commitFailed, false);
            if (result.error) {
                await wizard.commit();
                assert.deepEqual(calls, [submit, submit]);
                assert.equal(wizard.state.summary, retry);
                assert.equal(wizard.state.step, 4);
            }
            continue;
        }
        assert.ok(wizard.state.commitFailed);
        await wizard.commit();
        assert.deepEqual(calls, [submit]);
        let opened;
        wizard.action = { doAction: action => { opened = action; } };
        wizard.openBatch();
        assert.equal(opened.res_id, 5);
        assert.equal(opened.res_model, "hr.payroll.import.batch");
        wizard.startAgain();
        assert.equal(wizard.state.step, 1);
        assert.equal(wizard.state.summary, null);
        assert.equal(wizard.state.commitFailed, false);
        assert.equal(wizard.state.form.file_name + wizard.state.form.file_b64, "");
    }
});

test("Today keeps the tiles below the controls and separates names from times in a narrow list", () => {
    const scss = read("pb_today/static/src/scss/pb_today.scss");
    assert.match(scss, /\.pbtd-head\s*\{[^}]*display:\s*block/);
    assert.match(scss, /\.pbtd-list\s*\{[^}]*container-type:\s*inline-size/);
    assert.match(scss, /&__txt\s*\{[^}]*\.n\s*\{[^}]*display:\s*block/);
    const narrow = scss.match(/@container \(max-width: (\d+)px\) \{([\s\S]*?)\n    \}/);
    assert.ok(narrow && Number(narrow[1]) >= 472, "The list beside the map at recording width needs two lines");
    assert.match(narrow[2], /\.pbtd-prow\s*\{[^}]*flex-wrap:\s*wrap/);
    assert.match(narrow[2], /\.pbtd-story\s*\{[^}]*order:\s*1;[^}]*flex:\s*0 0 100%;[^}]*white-space:\s*normal/);
});

test("Today on phones wraps the filters, keeps full labels and scrolls the board separately from the drawer", () => {
    const shell = read("pb_mission/static/src/scss/pb_mission.scss").split("@media (max-width: 480px)")[1];
    assert.match(shell, /:has\(> .pbms-low .pbtd--embedded\)/);
    assert.match(shell, /\.pbms-top\s*\{[^}]*flex-wrap: wrap/);
    assert.match(shell, /\.pbms-ctx\s*\{[^}]*flex-wrap: wrap/);
    assert.match(shell, /\.wfctx-daylabel\s*\{[^}]*flex: none/);
    assert.match(shell, /\.pbhub-rail__work\.is-scrollable\s*\{ display: contents/);
    assert.match(shell, /\.pbms-rail__b\s*\{[^}]*flex: none; width: auto/);
    assert.match(shell, /\.pbms-dock__strip\s*\{[^}]*flex-direction: row/);
    const today = read("pb_today/static/src/scss/pb_today.scss").split("@media (max-width: 480px)")[1];
    assert.match(today, /\.pbtd-content--board\s*\{[^}]*overflow-y: auto/);
    assert.match(today, /\.pbtd-rows\s*\{[^}]*max-height: none/);
    assert.match(today, /\.pbtd-who__txt .s, .pbtd-story\s*\{[^}]*white-space: normal;\s*overflow: visible/);
});

test("Vietnamese attendance uses clock times and the Workforce menu agrees with the Patterns lesson", () => {
    const attendance = read("pb_attendance_flow/i18n/vi_VN.po");
    assert.doesNotMatch(attendance, /nhận phòng|trả phòng|huy hiệu/iu);
    assert.ok(attendance.includes("Nhân viên (mã thẻ hoặc tên), Ngày, Giờ vào và Giờ ra (không bắt buộc)."));
    assert.ok(read("pb_mission/static/src/js/pb_mission.js").includes('patterns: _t("Patterns")'));
    assert.match(read("pb_mission/static/src/xml/pb_mission.xml"), /class="pbms-rail"[^>]*t-ref="lensRail"/);
    assert.match(read("pb_mission/static/src/js/pb_mission.js"), /rail\.el\?\.querySelector\('\[aria-current="page"\]'\)\?\.scrollIntoView\(\{\s*block: "nearest", inline: "nearest"/);
    assert.ok(read("pb_mission/i18n/vi_VN.po").includes('msgid "Patterns"\nmsgstr "Xoay ca"'));
    assert.ok(read("tools/help-video/cases/office.make-a-shift-pattern.js").includes("Trong Xoay ca"));
});

test("Vietnamese Today describes clock times, late minutes and the filter accurately", () => {
    const today = read("pb_today/i18n/vi_VN.po");
    for (const [en, vi] of [["in %(a)s · out %(b)s", "vào %(a)s · ra %(b)s"],
        ["min late", "phút trễ"], ["not in", "chưa chấm công vào"], ["Clear", "Xóa bộ lọc"]]) {
        assert.ok(today.includes('msgid "' + en + '"\nmsgstr "' + vi + '"'), en);
    }
    assert.match(read("pb_today/static/src/xml/pb_today.xml"), /r.minutes_late"\/> min late/);
});

test("Vietnamese Schedule copies drafts to the same day of the next period", () => {
    const po = read("pb_schedule/i18n/vi_VN.po");
    assert.ok(po.includes('msgid "Repeat this roster forward"\nmsgstr "Sao chép lịch ca sang kỳ tiếp theo"'));
    const copy = po.split("Every shift in the current span")[1].split("\n\n")[0];
    assert.match(copy, /bản nháp sang ngày tương ứng của kỳ tiếp theo/);
    assert.match(copy, /bỏ qua và liệt kê/);
    assert.doesNotMatch(copy, /ngày tiếp theo/);
});

test("Vietnamese punch upload asks for the attendance file", () => {
    const po = read("pb_attendance_flow/i18n/vi_VN.po");
    assert.ok(po.includes('msgid "Drop a punch file"\nmsgstr "Thả tệp chấm công vào đây"'));
    assert.ok(po.includes('msgid "Add %s punches"\nmsgstr "Thêm %s lượt chấm"'));
});

test("The Workforce help button stays round on focus and shares the header row", () => {
    const header = read("pb_help_videos/static/src/office.scss").split(".pbim.pbms > .pbms-top:has")[1].split("@media (pointer")[0];
    assert.match(header, /flex-wrap: nowrap/);
    assert.match(header, /max-width: 1000px[\s\S]*&:focus, &:focus-visible \{\s*border-radius: 50%;\s*width: 44px;\s*height: 44px;/);
    const palette = read("pb_shift_patterns/static/src/js/patterns_palette.js");
    const readers = JSON.parse(palette.match(/PATTERN_READERS = (\[.*?\])/)[1]);
    assert.deepEqual(office.find(r => r.screen.lens === "patterns").access.groups, readers);
});

test("the library uses screen areas and always gives unknown screens a heading", async () => {
    const page = read("pb_help_videos/static/src/office.js");
    const component = page.slice(page.indexOf("class Library extends"), page.indexOf("registry.category(LEARN_LENSES)"));
    const Library = vm.runInNewContext(source + "\n" + component + "\nLibrary", {
        Component: class {}, GuideRows: class {}, _t: text => text,
    });
    const library = new Library();
    const future = { screen: { tag: "future" }, group: "" };
    library.videos = { list: async () => [...office, future] };
    library.state = {};
    await library.load();
    assert.equal(library.state.error, false);
    const groups = library.state.groups;
    assert.ok(groups.every(group => group.title.trim()));
    assert.equal(groups.flatMap(group => group.guides).length, office.length + 1);
    for (const guide of office) {
        const expected = guide.screen.tag === "pb_pay_hub" ? "Payroll" : guide.order > 91 ? "Across areas" : guide.order > 81 ? "Set-up" :
            ["pb_workforce", "pb_leave_set_up", "pb_leave_policies"].includes(guide.screen.tag) ? "Workforce" : guide.screen.tag === "pb_hiring_hub" ? "Hiring" : "People";
        assert.equal(groups.find(group => group.guides.includes(guide)).title, expected, guide.key);
    }
    assert.equal(groups.find(group => group.guides.includes(future)).title, "Help videos");
});

test("the Results tip clears both the hub heading and the sticky bar", () => {
    const file = read("pb_learn/static/src/coach/field_info.js");
    const place = file.slice(file.indexOf("function placeHint()"), file.indexOf("/** Show the hint when"));
    for (const width of [1280, 1440, 1920]) {
        for (const bottom of [105, 148]) {
            const hintEl = { style: {}, offsetHeight: 64 };
            const heading = { getBoundingClientRect: () => ({ bottom }) };
            const bar = { getBoundingClientRect: () => ({ bottom: 110 }) };
            vm.runInNewContext(place + "\nplaceHint()", {
                hintEl, fieldHint: () => hintEl, EDGE: 8, HINT_TOP_MIN: 56,
                hintAt: { isConnected: true, getBoundingClientRect: () => ({ left: width - 210, top: 160, bottom: 186 }) },
                window: { innerWidth: width },
                document: { querySelector: s => s.includes(".pbhub-location") ? heading : bar },
            });
            assert.ok(parseInt(hintEl.style.top) >= Math.max(bottom, 110) + 8);
            assert.ok(parseInt(hintEl.style.left) + parseInt(hintEl.style.width) <= width - 8);
        }
    }
});

test("failed imports offer both exits in English and Vietnamese", () => {
    const xml = read("pb_import_wizard/static/src/xml/import_wizard.xml");
    const vi = read("pb_import_wizard/i18n/vi_VN.po");
    for (const label of ["Open batch", "Start again", "We could not finish this import.",
        "Open the batch to check its status before you start again."]) {
        assert.ok(xml.includes(label));
        assert.match(vi.split('msgid "' + label + '"')[1], /^\nmsgstr "[^"]+"/);
    }
    assert.match(xml, /state\.commitFailed"[^>]*t-on-click="startAgain"/);
    assert.match(xml, /t-elif="state\.step === 3"[^>]*t-on-click="commit"/);
});

test("Joining distinguishes a link to pass on from a link already emailed", () => {
    const source = read("pb_joining/static/src/js/joining_board.js");
    const methods = ["steps", "linkText"].map(key => {
        const start = source.indexOf("    get " + key + "()");
        return source.slice(start, source.indexOf("\n    }", start) + 6);
    });
    const board = vm.runInNewContext("new (class {" + methods.join("\n") + "})()", {
        _t: (line, ...values) => line.replace(/%s/g, () => values.shift()),
    });
    board.kit = { isOn: () => false };
    board.state = { drawer: { name: "Linh Vu", link: { mode: "pass_on" } } };
    assert.equal(board.steps[0].sub, "Waiting for them to start.");
    assert.equal(board.linkText, "Send the link to Linh yourself. Send the code separately.");
    board.state.drawer.link = { mode: "email", masked: "l•••@example.invalid", sent_at: "09:30" };
    assert.equal(board.linkText, "Link emailed to l•••@example.invalid on 09:30.");
    for (const lang of ["vi_VN", "id_ID"]) {
        const po = read("pb_joining/i18n/" + lang + ".po");
        assert.match(po, /msgid "Waiting for them to start\."\nmsgstr "[^"]+"/);
        assert.match(po, /msgid "Send the link to %s yourself\. Send the code separately\."\nmsgstr "[^"]+%s[^"]+"/);
    }
});

test("office captions wrap above the controls and keep intentional top cues", () => {
    const video = { append(track) { this.track = track; } };
    const player = new Playback(video, "/help-videos/media/office.find-someone/vi");
    const long = "Check the employee’s name and job title first. Check the bank details next.";
    for (const lang of ["en", "vi", "id"]) {
        player.captions(lang, lang);
        const cues = [88, 10, 88].map(line => ({ line, snapToLines: false, size: 90, text: long }));
        video.track.track.cues = cues;
        video.track.onload();
        assert.deepEqual(cues.map(c => c.line), [-3, 1, -3]);
        assert.ok(cues.every(c => c.snapToLines && c.size === 90 && c.text === long));
    }
    player.captions("off");
    video.track.track.cues = [{ line: 88 }];
    video.track.onload();
    assert.equal(video.track.track.cues[0].line, 88, "ignore late loads after switching off");
    const style = read("pb_help_videos/static/src/office.scss");
    const [, width, height, cap] = style.match(
        /video::cue\s*\{[^}]*min\(([.\d]+)cqw, ([.\d]+)vh, (\d+)px\)[^}]*line-height: 1\.3/).map(Number);
    assert.match(style, /\.modal-body\s*\{[^}]*container-type: inline-size/);
    // The widest half of the 2,561 recorded lines took 27.91 em in bold
    // Arial. Allow another em for padding, inside the 90% caption box.
    for (let viewport = 320; viewport <= 2560; viewport++) {
        for (const h of [320, 720, 900, 1440]) {
            const body = Math.min(viewport - 58, 754);
            const picture = Math.min(body, h * 0.58 * 16 / 9);
            const font = Math.min(body * width / 100, h * height / 100, cap);
            assert.ok(29 * font <= picture * 0.9, String(viewport));
        }
    }
});

test("Vietnamese Joining and Patterns fit above pinned settings, and View opens a document", () => {
    const scss = read("pb_hub/static/src/scss/hub_shell.scss");
    const compact = scss.slice(scss.indexOf("@media (min-width: 768px) and (max-height: 800px)"));
    assert.match(compact, /:has\(> \[data-lens="joining"\]\)/);
    assert.match(compact, /\.pbms-rail > \.pbhub-rail__work\.is-scrollable/);
    const [, gap, min, pad, inside] = compact.match(
        /gap: (\d+)px;[^}]+min-height: (\d+)px;\s*padding-block: (\d+)px;\s*gap: (\d+)px;/).map(Number);
    // The 720px recording has a 140px People or 96px Workforce header.
    // Reserve the original padding, divider, gaps and two pinned buttons.
    for (const [header, buttons, wrapped] of [[140, 8, 1], [96, 9, 1]]) {
        const space = 720 - header - 28 - 9 - 8 - 51 - 63;
        const height = lines => Math.max(min, 20 + inside + 12 * lines + 2 * pad);
        assert.ok(min >= 44 && (buttons - wrapped) * height(1) + wrapped * height(2) + (buttons - 1) * gap <= space);
    }
    for (const [module, label, vi] of [["pb_joining", "Joining", "Gia nhập"],
        ["pb_shift_patterns", "Patterns", "Xoay ca"], ["pb_employee_vault", "View", "Xem"]]) {
        assert.ok(read(module + "/i18n/vi_VN.po").includes('msgid "' + label + '"\nmsgstr "' + vi + '"'));
    }
    assert.match(read("pb_employee_vault/static/src/xml/employee_360.xml"), /href="doc.view_url"[^\n]+ View<\/a>/);
});

test("Joining refreshes the filtered total on invite and describes reminder delivery", async () => {
    const source = read("pb_joining/static/src/js/joining_board.js");
    const methods = ["get steps", "get reminderCount", "async refresh", "async page", "submitForm"].map(key => {
        const start = source.indexOf("    " + key + "(");
        return source.slice(start, source.indexOf("\n    }", start) + 6);
    });
    const board = vm.runInNewContext("new (class {" + methods.join("\n") + "})()", {
        _t: (s, n) => s.replace("%s", n),
    });
    const link = { mode: "pass_on", remind_count: 1 };
    const row = { id: 27, link };
    board.state = { mode: "invite", form: {}, rows: [] };
    board.kit = { matched: 0, query: { seq: 1, search: "Linh" }, isOn: () => false,
        isCurrent: seq => seq === 1,
        async refresh() { this.matched = 1; await board.page(); } };
    board.call = async (method, args, kw) => {
        if (method === "get_page") assert.equal(kw.search, "Linh");
        return { invite: { id: 27, mode: link.mode }, get_one: row, get_board: { allowed: true, steps: {} },
            get_page: { total: 1, rows: [row] } }[method];
    };
    board.run = action => { board.done = action(); };
    board.submitForm();
    await board.done;
    assert.equal(board.kit.matched, 1);
    assert.equal(board.state.rows[0].id, 27);
    assert.equal(board.state.total, board.kit.matched);
    assert.equal(board.steps[1].sub, "No email? Remind them yourself.");
    assert.equal(board.reminderCount, "Reminded 1 time");
    link.remind_count++;
    assert.equal(board.reminderCount, "Reminded 2 times");
    const xml = read("pb_joining/static/src/xml/joining_board.xml");
    assert.match(xml, /t-if="d.link.can_email">Send a reminder now<\/t><t t-else="">Copy a reminder/);
    assert.match(xml, /t-if="d.link.remind_count".*t-esc="reminderCount"/);
    for (const [locale, one, many] of [["vi_VN", "Đã nhắc 1 lần", "Đã nhắc %s lần"],
        ["id_ID", "Sudah diingatkan 1 kali", "Sudah diingatkan %s kali"]]) {
        const po = read("pb_joining/i18n/" + locale + ".po");
        assert.ok(po.includes('msgid "Reminded 1 time"\nmsgstr "' + one + '"'));
        assert.ok(po.includes('msgid "Reminded %s times"\nmsgstr "' + many + '"'));
        assert.match(po, /msgid "Copy a reminder"\nmsgstr "[^"]+"/);
    }
});

test("Learning links to the Help videos tab only for an available office guide", async () => {
    const src = read("pb_help_videos/static/src/office.js");
    const hint = src.slice(src.indexOf("const payHeader"), src.lastIndexOf("registry.category"));
    for (const result of [[], [rows[0]], null, [office[0]]]) {
        const tag = "pb_learning_hub";
        const actions = { currentController: { action: { tag } } };
        const services = { action: actions, pb_help_videos: { list: async () => {
            if (!result) throw Error("offline");
            return result;
        } } };
        let button, click, destination, cleanup, removed;
        vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
            Component: class { env = {}; }, xml() {}, ic() {}, matchesScreen,
            hubPlace: { ready: true, tag, lens: "courses", subs: {} },
            useService: name => services[name], useState: x => x, useBus() {},
            useEffect: (fn, deps) => { cleanup = fn(...deps()); },
            document: { querySelector: () => ({ querySelector: () => ({ append: el => { button = el; } }) }) },
            renderToElement: template => ({ template, querySelector: () => ({ textContent: "Help videos" }),
                addEventListener: (_, fn) => { click = fn; }, remove() { removed = true; } }),
            openHub: (service, opts) => { assert.equal(service, actions); destination = { ...opts }; },
            MutationObserver: class { observe() {} disconnect() {} },
        });
        await new Promise(resolve => setImmediate(resolve));
        assert.equal(Boolean(button), result?.[0]?.role === "office");
        if (button) {
            assert.equal(button.template, "pb_help_videos.LearningLink");
            click();
            assert.deepEqual(destination, { xmlid: "pb_learn.action_learn_hub", lens: "help_videos" });
            cleanup();
            assert.ok(removed);
        }
    }
    assert.doesNotMatch(read("pb_help_videos/__manifest__.py"), /pb_training|pb_learning_hub/);
    for (const [lang, label] of [["vi_VN", "Video hướng dẫn"], ["id_ID", "Video panduan"]]) {
        assert.ok(read("pb_help_videos/i18n/" + lang + ".po").includes('msgid "Help videos"\nmsgstr "' + label + '"'));
    }
    assert.match(read("pb_help_videos/static/src/office.scss"), /\.pbhvo-learning[\s\S]*?&:focus-visible \{ outline: 3px solid/);
});

test("Learning uses a wrapping header, a named keyboard button and readable shared colours", () => {
    const shell = read("pb_hub/static/src/xml/hub_shell.xml");
    const nav = read("pb_hub/static/src/scss/navigation.scss");
    const xml = read("pb_help_videos/static/src/office.xml").split('t-name="pb_help_videos.LearningLink"')[1].split("</t>")[0];
    const css = read("pb_help_videos/static/src/office.scss").split(".pbhub-location:has(> .pbhvo-hint)")[0];
    assert.match(shell, /class="pbim pbhub"[\s\S]*?class="pbhub-location"/);
    assert.match(nav, /\.pbhub-location \{[^}]*flex-wrap: wrap/);
    assert.match(xml, /button type="button" class="pbim-btn ghost pbhvo-learning"/);
    assert.match(xml, /ic\('play', 16\)[\s\S]*?>Help videos</);
    assert.match(css, /min-height: 44px;[\s\S]*white-space: normal/);
    assert.match(css, /color: \$pbim-primary-hover;\s*background: \$pbim-surface;\s*&:hover \{ background: \$pbim-soft;/);
    const tokens = read("pb_import_kit/static/src/scss/import_tokens.scss");
    function luminance(token) {
        const hex = tokens.split("$pbim-" + token + ":")[1].split(";")[0].trim();
        const rgb = hex.slice(1).match(/../g).map(v => parseInt(v, 16) / 255)
            .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
        return rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
    }
    for (const background of ["surface", "soft"]) {
        assert.ok((luminance(background) + 0.05) / (luminance("primary-hover") + 0.05) >= 4.5);
        assert.ok((luminance(background) + 0.05) / (luminance("primary-dark") + 0.05) >= 3);
    }
});

test("Show me how follows Leave set-up inside Settings without putting guides on Settings home", async () => {
    const src = read("pb_help_videos/static/src/office.js");
    const hint = src.slice(src.indexOf("const payHeader"), src.lastIndexOf("registry.category"));
    const tag = "pb_settings_hub";
    let attach, cleanup, mounted = false, button, opened;
    const builder = { append(el) { button = el; el.isConnected = true; } };
    const root = { querySelector(selector) {
        if (selector === ".pbsf-embed--holidays .pbhd-wrap .hd-actions") return null;
        return mounted && selector === ".pblsu .pbgs-stage .pbgs-q" ? builder : null;
    } };
    const services = { action: { currentController: { action: { tag } } },
        pb_help_videos: { list: async () => office, show: guides => { opened = guides; } } };
    vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
        Component: class { env = {}; }, xml() {}, ic() {}, matchesScreen,
        hubPlace: { ready: false, subs: {} },
        useService: name => services[name], useState: x => x, useBus() {},
        useEffect: (fn, deps) => { cleanup = fn(...deps()); },
        document: { querySelector: () => root },
        renderToElement: template => ({ template, querySelector: () => ({ textContent: "Show me how" }),
            addEventListener(_, fn) { this.click = fn; }, remove() { this.isConnected = false; } }),
        MutationObserver: class { constructor(fn) { attach = fn; } observe() {} disconnect() {} },
    });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(button, undefined);
    mounted = true;
    attach();
    assert.equal(button.template, "pb_help_videos.Hint");
    button.click();
    assert.deepEqual(opened.map(g => g.key), ["office.add-public-holidays", "office.change-who-approves-leave", "office.add-a-kind-of-leave"]);
    cleanup();
    assert.equal(button.isConnected, false);
});

test("Holiday help follows the calendar, with only authorised guides on standalone Time Off and Settings", async () => {
    const src = read("pb_help_videos/static/src/office.js");
    const hint = src.slice(src.indexOf("const payHeader"), src.lastIndexOf("registry.category"));
    const holiday = ["office.add-public-holidays"];
    for (const [tag, lens, tab, expected] of [
        ["pb_workforce", "holidays", "", holiday],
        ["pb_workforce", "timeoff", "holidays", holiday],
        ["pb_holidays", "", "", holiday],
        ["pb_timeoff", "timeoff", "holidays", holiday],
        ["pb_settings_hub", "", "", holiday],
        ["pb_timeoff", "timeoff", "calendar", ["office.see-who-is-off"]],
        ["pb_timeoff", "timeoff", "balances", ["office.check-a-leave-balance", "office.cancel-approved-leave"]],
    ]) {
        for (const allowed of [true, false]) {
            let button, opened, cleanup;
            const services = { action: { currentController: { action: { tag } } },
                pb_help_videos: { list: async () => office.filter(g => allowed || !expected.includes(g.key)),
                    show: guides => { opened = guides.map(g => g.key); } } };
            const slot = { pb_workforce: ".pbim.pbms > .pbms-top", pb_timeoff: ".pbto-hero .hero-tools",
                pb_holidays: ".pbhd-wrap .hd-actions", pb_settings_hub: ".pbsf-embed--holidays .pbhd-wrap .hd-actions" }[tag];
            const root = { querySelector: selector => selector === slot ? { append(el) { button = el; } } : null };
            vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
                Component: class { env = {}; }, xml() {}, ic() {}, matchesScreen,
                hubPlace: { ready: tag === "pb_workforce", tag, lens, subs: { [tag + ":" + lens]: tab } },
                useService: name => services[name], useState: x => x, useBus() {},
                useEffect: (fn, deps) => { cleanup = fn(...deps()); }, document: { querySelector: () => root },
                renderToElement: () => ({ querySelector: () => ({ textContent: "Show me how" }),
                    addEventListener(_, fn) { this.click = fn; }, remove() {} }),
                MutationObserver: class { observe() {} disconnect() {} },
            });
            await new Promise(resolve => setImmediate(resolve));
            button?.click();
            assert.deepEqual(opened, allowed ? expected : undefined, [tag, lens, tab, allowed].join(" "));
            cleanup();
        }
    }
});

test("Set-up hints follow the actual editor, including embedded views and a restricted Access list", async () => {
    const src = read("pb_help_videos/static/src/office.js");
    const hint = src.slice(src.indexOf("const payHeader"), src.lastIndexOf("registry.category"));
    const targets = {
        pb_access_board: ".pbva-access .pbva-head-actions",
        pb_approval_matrix: '[data-coach="am-hero"] .pbam-hero-actions, .pbam-wrap .pbam-bhead',
        pb_company_profile: ".pbco-top", pb_workforce_setup_studio: ".pbws > .pbgs-top, .pbws .pbws-q-t",
        pb_formula_studio: ".pbfs-cfgsw .cs-head", pb_statutory: ".sta-board .ppl-head-actions",
        pb_doc_studio: ".pbds-hero, .pbds-dz-top", pb_bank_layouts: ".pbbl-hero",
    };
    const guides = office.filter(row => row.order > 81 && row.order <= 91);
    for (const [key, target] of Object.entries(targets)) {
        const hosts = [[key, ""], ["pb_settings_hub", ""], ["pb_pay_hub", "workspace_settings"]];
        if (key === "pb_access_board") hosts.push(["pb_people_hub", "access"]);
        for (const [tag, lens] of hosts) {
            const rows = lens === "access" ? guides.filter(g => g.access.rule === "access_cover") : office;
            const expected = rows.filter(g => g.screen.tag === key);
            assert.ok(expected.length);
            let button, opened, attach, cleanup, mounted = false;
            const header = { append(el) { button = el; button.isConnected = true; } };
            const root = { querySelector: s => mounted && s === target ? header : null };
            const services = { action: { currentController: { action: { tag } } },
                pb_help_videos: { list: async () => rows, show: g => { opened = g; } } };
            vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
                Component: class { env = {}; }, xml() {}, ic() {}, matchesScreen,
                hubPlace: { ready: true, tag, lens, subs: {} },
                useService: name => services[name], useState: x => x, useBus() {},
                useEffect: (fn, deps) => { cleanup = fn(...deps()); }, document: { querySelector: () => root },
                renderToElement: () => ({ querySelector: () => ({ textContent: "Show me how" }),
                    addEventListener(_, fn) { this.click = fn; }, remove() { this.isConnected = false; } }),
                MutationObserver: class { constructor(fn) { attach = fn; } observe() {} disconnect() {} },
            });
            await new Promise(resolve => setImmediate(resolve));
            assert.equal(button, undefined);
            mounted = true;
            attach();
            button.click();
            assert.deepEqual(opened, expected);
            cleanup();
            assert.equal(button.isConnected, false);
        }
    }
});

test("full PayAI chat mounts one compact hint and removes its wrapper when the screen changes", async () => {
    const js = read("pb_help_videos/static/src/office.js");
    const hint = js.slice(js.indexOf("const payHeader"), js.lastIndexOf("registry.category"));
    const expected = office.filter(row => row.access.rule === "payai_report");
    assert.equal(expected.length, 1);
    const tag = "payai_chat_full";
    let cleanup, refresh, shown, attached, count = 0;
    const header = { append(el) { attached = el; el.isConnected = true; count++; } };
    const root = { querySelector: s => s === ".payai-full-header" ? header : null };
    const services = { action: { currentController: { action: { tag } } },
        pb_help_videos: { list: async () => office, show: guides => { shown = guides; } } };
    vm.runInNewContext(hint + "\nnew ScreenHint().setup()", {
        Component: class { env = {}; }, xml() {}, ic() {}, matchesScreen,
        hubPlace: { ready: false, subs: {} },
        useService: name => services[name], useState: x => x, useBus() {},
        useEffect: (fn, deps) => { cleanup = fn(...deps()); },
        document: { querySelector: () => root,
            createElement: () => ({ append(child) { this.child = child; }, remove() { this.isConnected = false; } }) },
        renderToElement: () => ({ querySelector: () => ({ textContent: "Xem hướng dẫn" }),
            addEventListener(_, fn) { this.click = fn; } }),
        MutationObserver: class { constructor(fn) { refresh = fn; } observe() {} disconnect() {} },
    });
    await new Promise(resolve => setImmediate(resolve));
    refresh();
    assert.equal(count, 1);
    assert.equal(attached.className, "pbim pbhvo-chat");
    assert.equal(attached.child.title, "Xem hướng dẫn");
    attached.child.click();
    assert.deepEqual(shown, expected);
    cleanup();
    assert.equal(attached.isConnected, false);
    const css = read("pb_help_videos/static/src/office.scss");
    assert.match(css, /\.payai-full-header:has\(> \.pbhvo-chat\)[^}]*minmax\(0, 1fr\) auto/);
    assert.match(css, /\.pbim \.pbim-btn\.pbhvo-compact \{[^}]*width: 44px;[^}]*height: 44px;/);
});

test("the Across areas label has a web reference in the template and both languages", () => {
    for (const [file, title] of [["pb_help_videos.pot", ""], ["vi_VN.po", "Nhiều mục"], ["id_ID.po", "Lintas bagian"]]) {
        const entries = read("pb_help_videos/i18n/" + file).split(/\n\s*\n/).filter(b => b.includes('msgid "Across areas"'));
        assert.equal(entries.length, 1);
        assert.ok(entries[0].includes("#. odoo-javascript"));
        assert.ok(entries[0].includes("#: code:addons/pb_help_videos/static/src/office.js:"));
        assert.ok(entries[0].includes("msgstr " + JSON.stringify(title)));
    }
});
