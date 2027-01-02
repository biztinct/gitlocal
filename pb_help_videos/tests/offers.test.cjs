const { test } = require("node:test");
const assert = require("node:assert/strict");
const content = require("../../pb_learn/static/content/learn_content.json");
const rows = require("../data/catalog.json").filter(row => row.role === "office");
const tick = () => new Promise(resolve => setImmediate(resolve));

test("the lesson links point to real lessons and only office recordings", () => {
    assert.deepEqual(Object.fromEntries(rows.map(r => [r.key, r.learn])), {
        "office.run-a-pay-run": ["runpayroll", "payruns"],
        "office.add-an-employee": ["employees"],
        "office.approve-leave": ["wftime"],
        "office.close-the-time": ["wfclose"],
        "office.approve-overtime": ["wftime", "wftoday"],
        "office.fix-a-clock-time": ["wftime"],
        "office.plan-shifts": [],
        "office.send-payslips": ["afterrun"],
        "office.change-pay": ["payreview"],
        "office.record-a-leaver": ["exits"],
        "office.load-pay-data": ["import"],
        "office.check-a-payslip": ["payslips"],
        "office.compare-with-last-month": ["afterrun"],
        "office.send-run-for-approval": ["payruns", "approvals"],
        "office.download-the-bank-file": ["afterrun"],
        "office.check-final-pay": ["fullfinal"],
        "office.hold-someones-pay": ["payslips"],
        "office.back-pay-and-part-months": ["adjust"],
        "office.pay-a-bonus": ["afterrun"],
        "office.give-a-loan": [],
        "office.see-who-is-late-today": ["wftoday"],
        "office.check-hours-and-download": ["wftime"],
        "office.approve-several-requests": ["approvals"],
        "office.copy-last-weeks-shifts": [],
        "office.ask-overtime-for-someone": ["wftime"],
        "office.make-a-shift-pattern": [],
        "office.reopen-a-locked-week": ["wfclose"],
        "office.upload-a-punch-file": ["wftime"],
        "office.time-clock-stopped": ["wftime"],
        "office.match-a-clock-number": ["wftime"],
        "office.open-a-role": ["hiring"],
        "office.add-a-candidate": ["hiringrole"],
        "office.move-a-candidate-on": ["hiringrole"],
        "office.arrange-an-interview": ["hiringrole"],
        "office.chase-interview-feedback": ["hiringrole"],
        "office.send-an-offer": ["hiringrole"],
        "office.turn-a-candidate-down": ["hiringrole"],
        "office.publish-a-role": ["hiring"],
        "office.confirm-someone-joined": ["hiringrole"],
        "office.ask-for-a-hiring-request": ["hiring"],
        "office.apply-leave-for-someone": ["wftime"],
        "office.check-a-leave-balance": ["wftime"],
        "office.cancel-approved-leave": ["wftime"],
        "office.give-someone-access": ["access"],
        "office.hand-over-access-while-away": ["access"],
        "office.change-a-sign-in": ["access"],
        "office.change-who-approves-something": ["matrix"],
        "office.update-company-details-and-logo": [],
        "office.set-up-shifts-and-working-weeks": [],
        "office.set-up-a-pay-scheme": ["formula"],
        "office.update-an-insurance-rate": ["statutory"],
        "office.change-a-letters-wording": ["docstudio"],
        "office.set-up-the-bank-file": [],
        "office.approve-from-the-inbox": ["approvals"],
        "office.approve-several-from-the-inbox": ["approvals"],
        "office.prepare-a-government-report": ["govreports"],
        "office.download-the-payroll-report": ["afterrun"],
        "office.build-your-own-report": ["reportbuilder"],
        "office.ask-payai-for-a-report": [],
        "office.answer-an-hr-question": [],
        "office.send-an-announcement": [],
        "office.check-an-expense-claim": ["approvals"],
        "office.see-who-changed-something": ["compliancemore"],
        "office.see-who-is-off": ["wftime"],
        "office.add-leave-days": ["wftime"],
        "office.refuse-a-leave-request": ["approvals"],
        "office.download-leave-records": ["wftime"],
        "office.add-public-holidays": [],
        "office.change-who-approves-leave": [],
        "office.add-a-kind-of-leave": [],
        "office.set-leave-rules-for-a-group": [],
        "office.find-someone": ["employees"],
        "office.renew-or-end-a-contract": ["contractends"],
        "office.decide-a-probation": ["probation"],
        "office.promote-or-move-someone": [],
        "office.change-a-manager": ["orgchart"],
        "office.update-people-from-a-file": ["records"],
        "office.ask-a-new-starter-for-details": ["joiners"],
        "office.prepare-for-a-joiner": ["joiners"],
        "office.see-who-reports-to-whom": ["orgchart"],
        "office.keep-a-document-on-file": ["employees"],
    });
    for (const key of rows.flatMap(r => r.learn)) {
        assert.equal(content.stations.find(s => s.key === key)?.kind, "lesson");
    }
});

test("the real drawer, embedded dispatch, guide-only dispatch and Learn buttons", async (t) => {
    const { load, summary } = await import("../../pb_learn/tests/js/harness.mjs");
    t.after(summary);
    const pb = globalThis.__pb;
    const stub = pb.stub;
    // Preserve the previous implementation for each super call.
    pb.stub = spec => spec !== "@web/core/utils/patch" ? stub(spec) : {
        patch(target, methods) {
            const base = Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target));
            Object.setPrototypeOf(methods, base);
            Object.assign(target, methods);
        },
    };
    globalThis.window = { matchMedia: () => ({ matches: false }) };
    globalThis.document = { querySelector: () => null };
    const runtime = "@pb_learn/engine/runtime";
    const coach = "@pb_learn/coach/coach";
    const journey = "@pb_learn/journey/journey";
    const library = "@pb_learn/journey/library";
    const { RT } = await load(runtime);
    RT.chrome = content.chrome;
    RT.lang = "en";
    const { CoachHost } = await load(coach, [runtime, "@pb_learn/engine/glossary"]);
    const { LearnJourney } = await load(journey, [runtime, library]);
    const { rowHTML, statusOf } = await load(library);
    await load("@pb_help_videos/offers", [runtime, coach, journey, library, "@pb_help_videos/office_logic"]);
    const video = { ...rows[2], seconds: 101, pictures: { vi: { seconds: 107 } }, titles: { en: "Approve <leave>", vi: "Duyệt nghỉ phép" } };
    const opened = [];
    const env = { services: {
        pb_help_videos: { open: (...args) => opened.push(args) },
        orm: { call: async () => [video] },
    } };
    const noop = () => {};
    const host = Object.assign(Object.create(CoachHost.prototype), {
        env, state: { turns: [], open: true }, _localRequests: new WeakMap(), _scrollFallback: noop, _onGuideAnswer: noop, _offers: () => false,
    });
    assert.equal(host._chatEntry(), null); // optional chat loads later
    const { AiInsightChatEmbedded } = await load("@pb_payroll_ai_insights/components/ai_insight_chat/ai_insight_chat");
    assert.equal(host._chatEntry().Component, AiInsightChatEmbedded);
    host._chatEntry(); // no duplicate hook
    const chat = Object.assign(Object.create(AiInsightChatEmbedded.prototype), {
        env, state: { messages: [] }, _scrollToBottom: noop, _readHelper: noop, _marker: noop, _markGuide: noop,
        props: { helper: { onGuideAnswer: noop, explain: () => ({ matched: false }) } },
        sendMessage(args) {
            assert.equal(args.extraChips, null);
            this._pushMessage({ role: "assistant", content: "Answer", extra: [{ route: "guide" }] });
        },
    });
    const note = { en: "Help", vi: "Trợ giúp" };
    const ask = (text, reply) => host._fallbackDispatch(text, reply, host._localChatWork());
    const approval = { matched: true, label: note, source_kind: "screen", key: "screen:wftimeoff",
        lesson_station: "wftime", blocks: [] };
    host.bundle = { stations: content.stations };
    host.state.screen = "payruns";
    const fromRuns = host._answerHTML(approval);
    assert.match(fromRuns, /From the guide/);
    assert.match(fromRuns, /data-act="c-lesson" data-station="wftime"/);
    host.state.screen = "wftimeoff";
    assert.match(host._answerHTML(approval), /About this screen/);
    host.bundle = { stations: [] };
    assert.doesNotMatch(host._answerHTML(approval), /data-act="c-lesson"/);
    const answer = { matched: false };
    host._explainInto = () => host._pushTurn({ kind: "guide", answer });
    for (const embedded of [false, true]) {
        for (const route of ["miss", "guide", "note", "choose", "practice", "explain", "payai"]) {
            const turns = embedded ? chat.state.messages : host.state.turns;
            turns.push({ role: "user", id: "q" + turns.length });
            const reply = { route, note, choices: [], practice: {} };
            if (route === "guide") reply.answer = answer;
            if (route === "miss") delete reply.note;
            if (embedded) await chat._dispatch("approve leave", reply, { spoken: false, work: { visible: () => true } });
            else await ask("approve leave", reply);
            await tick();
            const turn = turns.at(-1);
            const chip = turn.extra.at(-1);
            assert.equal(chip.label.en, "Watch: Approve <leave> · 1 min 41 s");
            assert.equal(chip.label.vi, "Xem: Duyệt nghỉ phép · 1 phút 47 giây");
            assert.equal(turn.extra.filter(c => c.route === "video").length, 1);
            if (turn.kind) {
                const html = host._turnHTML(turn, {});
                assert.match(html, /lrn-i-play/);
                assert.match(html, /Approve &lt;leave&gt;/);
                assert.match(html, /data-act="c-extra"/);
            } else {
                assert.equal(turn.extra[0].route, "guide");
            }
        }
    }
    const opener = {};
    const turn = host.state.turns.at(-1);
    host.state.lang = "vi";
    await host._extraChip(turn.id, 0, opener);
    assert.deepEqual(opened.pop(), [video.key, opener, "vi"]);

    let finish;
    env.services.orm.call = () => new Promise(resolve => { finish = resolve; });
    await ask("slow", { route: "note", note });
    const original = host.state.turns.at(-1);
    host.state.turns.push({ kind: "person" });
    finish([{ ...video, seconds: 45 }]);
    await tick();
    assert.match(original.extra[0].label.en, / · 45 s$/);
    assert.equal(host.state.turns.at(-1).extra, undefined);
    env.services.orm.call = async () => { throw Error("offline"); };
    await ask("offline", { route: "note", note });
    await tick();
    assert.equal(host.state.turns.at(-1).extra, undefined);

    const lesson = Object.assign(Object.create(LearnJourney.prototype), {
        lessonVideos: { guides: [] }, videoPlayer: env.services.pb_help_videos,
        state: { stationKey: "wftime", view: "outline" }, bundle: { stations: content.stations, screens: [] },
    });
    assert.doesNotMatch(lesson._outlineBody(), /data-pbhv-lesson/);
    lesson.lessonVideos.guides = [video];
    assert.match(lesson._outlineBody(), /start-lesson[\s\S]+Watch the video · 1 min 41 s/);
    assert.equal(lesson._stationActions({ key: "other" }, true), "");
    assert.match(lesson._stationActions(lesson.current, true), />Video · 1 min 41 s</);
    lesson.state.lang = RT.lang = "vi";
    assert.match(lesson._outlineBody(), /Xem video · 1 phút 47 giây/);
    const ui = { stationActions: s => lesson._stationActions(s, true) };
    assert.match(rowHTML({ station: lesson.current, doors: {}, ring: "none" }, ui), />Video · 1 phút 47 giây</);
    for (const key of ["exits", "payreview"]) {
        const station = { ...content.stations.find(s => s.key === key), visible: true };
        const guide = rows.find(r => r.learn.includes(key));
        lesson.lessonVideos.guides = [{ ...video, key: guide.key, learn: guide.learn }];
        const render = s => rowHTML({ station: s, status: statusOf(s, new Set()),
            doors: { watch: "demo", try: "demo" }, ring: "none" }, ui);
        assert.match(render(station), /lib-guide[\s\S]+data-mode="watch"[\s\S]+data-mode="try"[\s\S]+>Video · 1 phút 47 giây</);
        assert.ok(render(station).includes('data-pbhv-lesson="' + guide.key + '"'));
        for (const unavailable of [{ visible: false }, { gated: true }, { missing: true }]) {
            const hidden = { ...station, ...unavailable };
            assert.match(render(hidden), /lrn-lib-tag menu/);
            assert.doesNotMatch(render(hidden), /data-pbhv-lesson/);
            assert.equal(lesson._stationActions(hidden, false), "");
        }
    }
    lesson.lessonVideos.guides = [video, { ...video, key: "office.approve-overtime" }];
    assert.match(lesson._outlineBody(), /data-pbhv-lesson="office.approve-leave,office.approve-overtime".*Video · 2/);
    const button = { dataset: { pbhvLesson: video.key } };
    lesson.onClick({ target: { closest: () => button } });
    assert.deepEqual(opened.pop(), [video.key, button, "vi"]);
});
