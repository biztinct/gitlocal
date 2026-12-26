const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const vm = require("node:vm");

const template = readFileSync(require.resolve("../views/portal_templates.xml"), "utf8");
const script = template.match(/<script t-if="pbme_punch">([\s\S]*?)<\/script>/)[1];

test("a punch result replaces the address with Home and preserves the language and history state", () => {
    const state = { previous: true };
    for (const prefix of ["", "/vi", "/id_ID"]) {
        for (const suffix of ["", "/"]) {
            const calls = [];
            vm.runInNewContext(script, {
                location: { pathname: prefix + "/my" + suffix, search: "?done=in" },
                history: { state, replaceState: (...args) => calls.push(args) },
            });
            assert.deepEqual(calls, [[state, "", prefix + "/my/home"]]);
        }
    }
});

test("a different route stays unchanged, and a history error cannot hide the result", () => {
    const history = { replaceState() { throw Error("Unavailable"); } };
    assert.doesNotThrow(() => vm.runInNewContext(script, { location: { pathname: "/my" }, history }));
    vm.runInNewContext(script, {
        location: { pathname: "/my/home" },
        history: { replaceState() { assert.fail("must leave other routes alone"); } },
    });
});
