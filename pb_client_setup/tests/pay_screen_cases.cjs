// Offline component check. Run with Node and jsdom, no server or pay data.
const { JSDOM } = require("jsdom");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const read = name => fs.readFileSync(path.join(__dirname, name), "utf8");
const { window: w } = new JSDOM("<!doctype html><html><body></body></html>",
    {runScripts: "outside-only", pretendToBeVisual: true});
w.eval(read("../../web/static/lib/owl/owl.js"));
const calls = [];
const data = {
    company: "Orchid Works", files: [{month:"May", name:"Pay.xlsx", checked:true, id:1}], item:1, revision:2,
    reading: {state:"read", sheet:"Pay", confirmed:"Reviewer", choiceCount:3, corrections:{key_column:"A"},
        columns:[{column:"A",label:"Staff number", use:"detail"}], candidates:[], problems:[], warnings:["Check row 5."],
        people:[], rowNotes:{}, columnNotes:{}, first:[], last:[], excluded:[], conflicts:[], pairs:[], unmatched:[
            {row:7,staff:"P7",name:"Example"}], omitted:[], missing:[], totals:{}},
    draft: {ready:true, active:2, drafts:[{id:1,edited:true,date:"May"},{id:2,date:"June"}],
        items:[{label:"Tax", key:"2", words:"10% of Gross pay", formula:"=A*10%", code:"TAX", state:"converted",
            pay:true,role:"deduction",changed:[],bands:[],evidence:{people:14,matched_people:14,months:2}}],
        counts:{converted:1}},
    replay: {id:1, done:true, checklist:{ready:true,matched:14,people:14}, errors:[],
        months:[{month:"2026-05",matched:14,total:14,checked:14,totals:[]}],
        causes:[{id:3,column:"Tax",kind:"round",months:["2026-05"],people:5,fix:"Rounded"}]},
};
w.useService = () => ({call: async (_m,_a,_b,args) => { calls.push(args); return data; }});
w._t = (msg, ...args) => msg.replace(/%s/g, () => args.shift());
w.gsIcon = () => "";
w.user = {lang:"en_US"};
w.eval("const { Component, onMounted, onWillDestroy, onWillStart, useRef, useState } = owl;\n" +
    read("../static/src/pay_review.js").replace(/^import .*$/gm,"").replace("export class","class")
        .replace(/^registry.*$/m,"window.PayReview = PayReview;"));
const templates = read("../static/src/pay_review.xml");
const el = s => w.document.querySelector(s);
const tick = () => new Promise(resolve => w.setTimeout(resolve, 60));
(async () => {
    const wizard = read("../../pb_import_wizard/static/src/js/import_wizard.js");
    const picker = wizard.slice(wizard.indexOf("const pick ="),wizard.indexOf("const cfg = pick("));
    const pick = w.eval("(() => {" + picker + " return pick; })()");
    const configs = [{id:1,state:"active"}, {id:2,state:"draft"}, {id:3,company:2,state:"testing"}];
    assert.equal(pick(configs,2),2);
    assert.equal(pick(configs,3),3);
    assert.equal(pick(configs,0),1);
    const app = new w.owl.App(w.PayReview,{templates});
    const page = await app.mount(w.document.body);
    assert.equal(el("h1").textContent, "Pay from your files");
    assert.match(el(".cs-current-file").textContent,/Checked/);
    page.state.data.payai = {left:0,history:[{id:1,who:"Review team",file:"Test.xlsx",mode:"formulas",
        when:"Today",size:256,ok:false}, {id:2,who:"Review team",file:"Test.xlsx",mode:"formulas",
        when:"Today",size:128,ok:false,unreachable:true}]};
    await tick();
    assert.match(el("details.cs-payai").textContent,/256 bytes · No usable reply/);
    assert.match(el("details.cs-payai").textContent,/128 bytes · PayAI could not be reached/);
    assert.doesNotMatch(w.document.body.textContent,/Ask PayAI about these columns/);
    page.state.data.payai = null;
    assert.match(w.document.body.textContent,/Notes · Done/);
    assert.match(w.document.body.textContent,/Tax = 10% of Gross pay/);
    assert.match(w.document.body.textContent,/Not in this file/);
    assert.match(w.document.body.textContent,/Check against your files/);
    assert.match(w.document.body.textContent,/Draft 1/);
    assert.match(w.document.body.textContent,/How numbers are written/);
    assert.match(w.document.body.textContent,/Open Rows we read as people/);
    assert.equal(el("code").closest("details").open,false);
    let warnings = [];
    w.ConfirmationDialog = {};
    page.dialog = {add: (_dialog, props) => {warnings.push(props.body); props.cancel();}};
    assert.equal(el("[role=tab]").getAttribute("aria-selected"),"true");
    assert.equal(w.document.querySelectorAll("nav .pbgs-step").length,5);
    assert.match(w.document.body.textContent,/Sign off this pay scheme/);
    await page.read();
    await page.load("read", {corrections:{}});
    await page.load("sheet", {sheet:"Other"});
    assert.equal(warnings.length,3);
    assert.match(warnings[0],/match or leave out \(3\).*\nYou will need to confirm/);
    assert.match(warnings[1],/saved choices/);
    page.column(data.reading.columns[0], "label", "Staff code");
    await page.read();
    assert.match(warnings[3],/changes to rows and columns will be saved/);
    assert.doesNotMatch(warnings[3],/clears your saved choices/);
    page.state.data.reading = {...data.reading, confirmed:false, choiceCount:0};
    assert.equal(page.willClear("read", {corrections:page.state.edit}), "");
    page.state.data.reading = {...data.reading, omitted:[{reason:"Duplicate row"}]};
    assert.match(page.willClear("read", {corrections:page.state.edit}), /clears your reasons/);
    page.state.data.reading = data.reading;
    page.reset();
    assert.equal(calls.length,1);
    page.pick(data.reading.unmatched[0]);
    await tick();
    assert.match(el(".cs-pick-heading").textContent,/Row 7 · P7 · Example/);
    await page.confirmReading();
    await tick();
    assert.match(page.state.notice,/Checked. You can build/);
    let pieces = 0;
    const summary = data.replay;
    page.orm = { call: async (_m,_a,_b,args) => {
        const replay = {...summary};
        if (args.action === "replay") replay.done = ++pieces === 2;
        if (args.action === "cause") {
            replay.opened = 3;
            replay.details = [{id:9, name:"Example Worker", month:"2026-05", file:1582, rebuilt:1580}];
        }
        if (args.action === "try_fix") {
            replay.trial = {matched:7, next:args.offset+7, total:14};
        }
        return {draft:data.draft, replay};
    }};
    await page.replay("replay");
    assert.equal(pieces,2);
    assert.doesNotMatch(w.document.body.textContent,/Example Worker/);
    await page.replay("cause",{cause:3});
    await tick();
    assert.match(w.document.body.textContent,/Example Worker/);
    [...w.document.querySelectorAll("button")].find(b => b.textContent === "Hide people and amounts").click();
    await tick();
    assert.doesNotMatch(w.document.body.textContent,/Example Worker/);
    await page.replay("try_fix",{cause:3});
    await tick();
    assert.match(w.document.body.textContent,/With this change 14 of 14 pay lines match/);
    assert.doesNotMatch(w.document.body.textContent,/Example Worker/);
    const replay = page.state.data.replay;
    replay.months = [{month:"2026-10",matched:13,total:13,checked:13,totals:[]},
        {month:"2026-12",matched:11,total:13,checked:13,totals:[],notes:0,left:2}];
    replay.checklist = {ready:false, left:2, leftPeople:2, leftMonths:1, months:2, exceptions:0};
    await tick();
    assert.match(w.document.body.textContent,/2 people in 1 month/);
    replay.checklist.leftPeople = 1;
    await tick();
    assert.match(w.document.body.textContent,/1 person in 1 month/);
    replay.causes = [{id:7,kind:"typed",column:"Tax",months:["2026-12"],people:1,remaining:0,
        saved:[{key:"saved",text:"Agreed amount",who:"Reviewer",when:"Today",count:1}]}];
    await tick();
    assert.match(w.document.body.textContent,/Agreed amount.*Reviewer.*Today · 1 person/);
    replay.months[0].typedMatches = ["Tax"];
    replay.months[1].notes = 1;
    replay.checklist.months = 1;
    replay.dropped = 1;
    await tick();
    assert.match(w.document.body.textContent,/October 2026 had typed amounts in Tax. They match the rule/);
    assert.match(w.document.body.textContent,/12 of 13 people match or have a note · 1 note\b/);
    assert.match(w.document.body.textContent,/1 month checked/);
    assert.match(w.document.body.textContent,/The difference changed after a rule change/);
    assert.doesNotMatch(w.document.body.textContent,/\b1 (notes|months|people)\b/);
    assert.equal(page.monthResult({total:1,matched:1}),"1 person matches");
    assert.equal(page.checked(0,1),"1 pay line to check");
    assert.equal(page.checked(24,24),"24 of 24 pay lines checked");
    assert.equal(page.fixPeriod({kind:"round",untilMonth:"2026-10"},false),"Rounded until October 2026");
    assert.equal(page.fixPeriod({kind:"round",fromMonth:"2026-12"},true),"Rounded from December 2026");
    assert.doesNotMatch(w.document.body.textContent,/Keep these as exceptions/);
    const button = text => [...w.document.querySelectorAll("button")].find(b => b.textContent === text);
    assert.ok(button("Remove the exception"));
    button("Change the note").click();
    await tick();
    assert.equal(page.state.noteText,"Agreed amount");
    assert.ok(button("Save the note"));
    for (let n=0;n<5;n++) el("#pay-step-"+n).getBoundingClientRect = () => ({top:(n-3)*200});
    w.document.dispatchEvent(new w.Event("scroll"));
    await tick();
    assert.equal(page.state.step,3);
    let target;
    el("#pay-step-2").scrollIntoView = () => {target=2;};
    w.document.querySelectorAll("nav button")[2].click();
    assert.equal(target,2);
    assert.doesNotMatch(w.document.body.textContent,/All checks passed|Sign off this pay scheme/);
    replay.months[1].notes = 2;
    replay.months[1].left = 0;
    replay.checklist = {ready:true, left:0, months:2, exceptions:2, totals_ok:true};
    await tick();
    assert.match(w.document.body.textContent,/13 of 13 people match or have a note · 2 notes/);
    assert.match(w.document.body.textContent,/Exceptions with a reason · 2/);
    assert.doesNotMatch(w.document.body.textContent,/Please check the note again/);
    replay.causes = [{id:8,kind:"pasted",column:"Tax",months:["2026-10"],people:2,remaining:2,bulkAllowed:true}];
    await tick();
    assert.ok(button("Keep these as exceptions"));
    replay.causes[0].bulkAllowed = false;
    await tick();
    assert.ok(!button("Keep these as exceptions"));
    await page.sign();
    assert.match(warnings.at(-1),/one new draft pay scheme/);
    assert.match(warnings.at(-1),/December 2026/);
    replay.months[1].excluded = "Old rates";
    await page.sign();
    assert.match(warnings.at(-1),/October 2026/);
    page.state.data.draft.signed = {name:"Sample scheme",id:false,who:"Reviewer",when:"Today"};
    await tick();
    assert.doesNotMatch(w.document.body.textContent,/Open the pay scheme/);
    assert.match(w.document.body.textContent,/Your payroll formula team can open it/);
    page.state.data.reused = true;
    page.state.data.draft.signed.id = 7;
    await tick();
    assert.ok(button("Open the pay scheme"));
    assert.match(w.document.body.textContent,/Signed off again. The pay scheme did not need to change/);
    page.leave(7);
    await tick();
    assert.match(w.document.body.textContent,/A total or note row/);
    assert.equal(page.rule({constant:800000}),"800,000 for everyone");
    assert.doesNotMatch(read("../static/src/pay_review.js"),/window[.](alert|confirm|prompt)/);
    app.destroy();
    // Mount the actual action wrapper with the framework's lazy component.
    // Only bundle delivery is replaced. The view still receives the action props.
    const registered = {};
    w.registry = {category: name => ({
        add: (key, value) => { registered[name + key] = value; },
        get: key => registered[name + key],
    })};
    w.loadBundle = async bundle => {
        assert.equal(bundle, "pb_client_setup.assets_pay_review");
        registered["lazy_componentspb_client_setup.pay_review"] = w.PayReview;
    };
    const lazy = read("../../web/static/src/core/assets.js").match(/export class LazyComponent[\s\S]*?\n}/)[0];
    w.eval("const {Component,xml,onWillStart} = owl;\n" + lazy.replace("export class","class") +
        read("../static/src/plan.js").slice(read("../static/src/plan.js").indexOf("class PayReviewAction")));
    const wrapper = new w.owl.App(registered["actionspb_client_setup.pay_review"],
        {templates,props:{action:{context:{pay_upload:1}}}});
    await wrapper.mount(w.document.body);
    assert.equal(calls.at(-1).item,1);
    assert.equal(el("h1").textContent,"Pay from your files");
    wrapper.destroy();
    w.close();
    console.log("Pay review component checks passed");
})().catch(e => {console.error(e); w.close(); process.exitCode=1;});
