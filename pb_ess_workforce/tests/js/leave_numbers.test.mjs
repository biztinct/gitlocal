import { readFileSync } from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";
import test from "node:test";

const source = readFileSync(new URL("../../static/src/interactions/leave_form.js", import.meta.url), "utf8")
    .replace(/^import [^;]+;/gm, "").replaceAll("export class ", "class ");

test("the leave preview formats whole, half and quarter days for the page", () => {
    for (const [lang, decimal] of [["vi-VN", ","], ["id_ID", ","], ["en-US", "."],
        ["fr-FR", ","], ["de_DE", ","], ["sr@latin", "."], ["", "."]]) {
        const form = vm.runInNewContext(source + "\nnew PbEwLeaveForm()", {
            Interaction: class {}, registry: { category: () => ({ add() {} }) },
            document: { documentElement: { lang } },
        });
        assert.equal(form.num(9), "9");
        assert.equal(form.num(29.5), "29" + decimal + "5");
        assert.equal(form.num(0.25), "0" + decimal + "25");
        // The server setting is authoritative, even for a non-standard language tag.
        form.el = { dataset: { pbewDecimal: "," } };
        assert.equal(form.num(29.5), "29,5");
        assert.equal(form.num(1000), "1000");
        form.el.dataset.pbewDecimal = ".";
        assert.equal(form.num(0.25), "0.25");
    }
});
