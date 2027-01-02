// Run with node --test pb_huddle/tests/phone_update.test.cjs. No network.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const vm = require("node:vm");
const {join} = require("node:path");

const script = readFileSync(join(__dirname,"../static/src/worker/huddle_sw.js"),"utf8")
    .replace("__HUDDLE_BUILD__","new");
const origin = "https://demo.invalid";
const bundle = origin+"/web/assets/a12/pb_huddle.assets_app.min.";
const js = bundle+"js", css = bundle+"css";
const page = (version, user="10") => new Response(
    '<link href="'+css+'"><script src="'+js+'"></script>',
    {headers:{"X-Huddle-User":user,"X-Huddle-Version":version}});

async function browser() {
    const store = new Map();
    const caches = {
        keys:async()=>[...store.keys()],
        delete:async key=>store.delete(key),
        async open(name) {
            if (!store.has(name)) store.set(name,new Map());
            const entries=store.get(name);
            return {
                match:async key=>entries.get(key.url||key)?.clone(),
                put:async (key,value)=>entries.set(key,value),
                delete:async key=>entries.delete(key),
                add:async key=>entries.set(key,new Response("icon")),
            };
        }
    };
    const meta = await caches.open("pb-huddle-startup");
    await meta.put("/huddle",page("old"));
    await meta.put("/huddle/reconnect",new Response("Try again"));
    await (await caches.open("pb-huddle-old")).put("last",new Response("ok"));
    const self={location:{origin},navigator:{onLine:true},addEventListener(){}};
    const context={self,caches,URL,Response,AbortController,setTimeout,clearTimeout,
        fetch:async path=>path==="/huddle" ? page("new") :
            new Response("asset",{headers:{"content-type":path===js?"application/javascript":"text/css"}})};
    vm.runInNewContext(script,context);
    return Object.assign(context,{meta,store,
        open:async (query="")=>context.navigate({url:origin+"/huddle"+query},new URL(origin+"/huddle"+query))});
}

test("download is separate from activation and a new window must confirm the same bundle",async()=>{
    const b=await browser();
    await b.prepare(10,null);
    assert.equal((await b.meta.match("/huddle")).headers.get("X-Huddle-Version"),"old");
    await assert.rejects(b.prepare(10,[css]));
    assert.ok(b.store.has("pb-huddle-old"));
    await b.prepare(10,[js,css]);
    assert.equal((await b.meta.match("/huddle")).headers.get("X-Huddle-Version"),"new");
    assert.ok(!b.store.has("pb-huddle-old"));
});

test("broken downloads cannot replace the last working copy",async()=>{
    for (const problem of [new Response("login",{headers:{"content-type":"text/html"}}),
        new Response("",{headers:{"content-type":"application/javascript"}}),new Response(null,{status:503}),null]) {
        const b=await browser();
        const normal=b.fetch;
        b.fetch=async path=>{
            if (path!==js) return normal(path);
            if (!problem) throw new Error("interrupted");
            return problem;
        };
        await assert.rejects(b.prepare(10,[js,css]));
        assert.equal((await b.meta.match("/huddle")).headers.get("X-Huddle-Version"),"old");
        assert.ok(b.store.has("pb-huddle-old"));
    }
});

test("a service restart serves a self-contained recovery page, offline opens the saved shell",async()=>{
    const b=await browser();
    b.fetch=async()=>new Response(null,{status:503});
    assert.equal(await (await b.open()).text(),"Try again");
    b.self.navigator.onLine=false;
    b.fetch=async()=>{throw new Error("offline");};
    assert.equal((await b.open()).headers.get("X-Huddle-Version"),"old");
});

test("recovery never crosses users and denied access clears saved pages",async()=>{
    const b=await browser();
    b.fetch=async()=>page("new");
    assert.equal((await b.open("?recover=1")).headers.get("X-Huddle-Version"),"old");
    b.fetch=async()=>page("new","20");
    assert.equal((await b.open("?recover=1")).headers.get("X-Huddle-User"),"20");
    assert.equal(await b.meta.match("/huddle"),undefined);
    await b.meta.put("/huddle",page("new","20"));
    b.fetch=async()=>new Response(null,{status:403});
    assert.equal((await b.open()).status,403);
    assert.equal(await b.meta.match("/huddle"),undefined);
});

test("only the application shell and static assets enter the offline cache",async()=>{
    const b=await browser();
    for (const path of ["/huddle/api","/huddle/file/12","/huddle/avatar/3","/huddle/version","/web/content/12"])
        assert.equal(vm.runInNewContext("staticPath('"+path+"')",b),false);
});
