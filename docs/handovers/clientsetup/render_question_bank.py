"""Render the approved Markdown bank as a self-contained client reading copy."""
import json
import re
from html import escape, unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUIDE = HERE / "CLIENTSETUP_QUESTIONS.html"
PROTOTYPE = HERE.parents[1] / "design/client-onboarding-poc.html"
# Keep historical answers in the catalogue only.
HISTORY_ONLY = {"AR-01", "AR-02", "AP-06", "AP-10", "AP-20", "AP-21", "AP-26", "AP-47", "AP-49", "AP-57"}
STAGE_EIGHT_HIDDEN = {
    "HI-12", "HI-18", "IN-13", "IN-14", "NS-11", "NS-13", "NS-14",
    "NS-15", "NS-16", "NS-17", "NS-18", "NS-21", "NS-22", "NS-23",
    "NS-24", "NS-26", "NS-27", "NS-28", "NS-29", "NS-31", "WS-14",
    "WS-15", "WS-18", "WS-20", "WS-23", "WS-25"
}
STAGE_EIGHT_MERGED = {
    "CM-07": "CM-06", "CM-08": "CM-06", "HI-19": "AP-23", "IN-05": "PY-13",
    "IN-10": "PY-12", "IN-15": "PY-17", "OP-04": "HI-14", "OP-10": "LE-10"
}
CLAIM_HISTORY = {"EX-08", "NS-09", "NS-10"}
COMPANY_HISTORY = {"NS-19", "NS-30"}
PAY_HISTORY = {"PY-23", "NS-12", "NS-20", "OP-17", "OP-19", "OP-23"}
ROSTER_HISTORY = {"WF-25", "NS-01", "NS-04", "NS-05", "NS-06", "NS-07", "NS-08", "NS-25"}
OVERTIME_HISTORY = {"WF-14", "WF-15", "WF-16", "WF-17", "AT-01", "AT-02", "AT-03", "AT-04"}
HELP = re.compile(r"([^<]+)\?<br><details><summary>Example</summary>([^<]+)</details>"
                  r"<details><summary>Details</summary>([^<]+)</details>")


def questions(markdown):
    topic = None
    for line in markdown.splitlines():
        if line.startswith("## "):
            topic = line[3:]
        if re.match(r"^\| [A-Z]{2}-\d+ \|", line):
            key, cell = (cell.strip() for cell in line.split("|")[1:3])
            match = HELP.fullmatch(cell)
            if not match or not topic:
                raise ValueError(f"Incomplete question help for {key}")
            words, example, detail = map(unescape, match.groups())
            yield topic, key, words + "?", example, detail


def render(markdown):
    sections = {}
    nav = []
    options = []
    for topic, key, question, example, detail in questions(markdown):
        if key in STAGE_EIGHT_HIDDEN or key in STAGE_EIGHT_MERGED:
            continue
        if key in CLAIM_HISTORY or key in COMPANY_HISTORY or key in HISTORY_ONLY or key in OVERTIME_HISTORY or key in PAY_HISTORY or key in ROSTER_HISTORY or key == "OP-14":
            continue
        slug = "topic-" + key.split("-")[0].lower()
        if topic not in sections:
            nav.append(f'<a href="#{slug}">{escape(topic)}</a>')
            options.append(f'<option value="{slug}">{escape(topic)}</option>')
            sections[topic] = [f'<h2 id="{slug}">{escape(topic)}</h2>']
        parts = [f'<article id="{key}"><h3 id="q-{key}">{escape(question)}</h3>']
        for kind, label, value in (("example", "Example", example), ("detail", "Details", detail)):
            parts.append(f'<details data-kind="{kind}"><summary aria-describedby="q-{key}">{label}</summary>'
                         f'<p>{escape(value)}</p></details>')
        parts.append('</article>')
        sections[topic].append("\n".join(parts))
    body = "\n".join("<section>" + "\n".join(rows) + "</section>" for rows in sections.values())
    return TEMPLATE.replace("<!--links-->", "\n".join(nav)).replace("<!--options-->", "\n".join(options)).replace("<!--questions-->", body)


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Client set-up questions · Payobook</title>
<style>
:root{color-scheme:light;font:100%/1.5 Inter,system-ui,sans-serif;color:#201d37;background:#f7f7fb;--primary:#54429f;--line:#dad9e6}
[hidden]{display:none!important}*{box-sizing:border-box}body{margin:0}header{background:#fff;border-bottom:1px solid var(--line)}
.wrap{max-width:1160px;margin:auto;padding:20px clamp(16px,4vw,44px)}
h1,h2,h3,p{margin:0}h1{font-size:clamp(1.65rem,3vw,2.6rem);line-height:1.18;letter-spacing:-.035em}
.brand{color:var(--primary);font-weight:750;margin:0 0 6px}.intro{margin:8px 0;color:#514d65}
fieldset{margin:14px 0 0;padding:0;border:0;display:flex;flex-wrap:wrap;gap:8px}
legend{font-weight:600;margin-bottom:4px}fieldset label{display:inline-flex;align-items:center;gap:7px;cursor:pointer;padding:6px 12px;border:1px solid var(--line);border-radius:9px}
input{accent-color:var(--primary);width:1rem;height:1rem;margin:0}
.layout{display:grid;grid-template-columns:minmax(170px,245px) minmax(0,1fr);gap:clamp(16px,4vw,48px)}
nav{align-self:start;position:sticky;top:12px;max-height:calc(100vh - 24px);overflow:auto}nav strong{display:block;margin-bottom:8px}
nav a{display:block;color:#47405c;text-decoration:none;padding:5px 8px;border-radius:6px}nav a:hover,summary:hover{background:#edeaf8;color:#342570}
h2{font-size:1.4rem;line-height:1.3;scroll-margin-top:14px}section+section{margin-top:34px}
article{margin-top:12px;padding:16px 20px;background:#fff;border:1px solid var(--line);border-radius:12px}
h3{font-size:1.04rem;font-weight:650;line-height:1.45}details{margin-top:5px}
summary{width:fit-content;cursor:pointer;color:var(--primary);padding:3px 6px;border-radius:5px;font-weight:600;font-size:.94rem}
details p{margin:4px 0 9px 6px;border-left:3px solid #cfc7ec;padding:4px 12px;max-width:72ch}
:focus-visible{outline:3px solid var(--primary);outline-offset:2px}.mobile-topics{display:none}
@media(max-width:700px){.layout{display:block}nav{display:none}.mobile-topics{display:grid;gap:4px;margin-bottom:18px}select{font:inherit;max-width:100%;padding:7px;border:1px solid var(--line);border-radius:7px;background:white;color:inherit}article{padding:14px}}
</style></head><body><header><div class="wrap"><p class="brand">Payobook</p><h1>Client set-up questions</h1>
<p class="intro">An example shows a sample answer. Details explain what to include in yours.</p>
<fieldset id="bulk" hidden><legend>Show for all questions</legend><label><input id="examples" type="checkbox">Examples</label><label><input id="details" type="checkbox">Details</label></fieldset>
</div></header><main class="wrap layout"><nav aria-label="Topics"><strong>Topics</strong><!--links--></nav>
<div><label class="mobile-topics">Go to a topic<select id="topics"><option value="">Choose a topic</option><!--options--></select></label>
<!--questions--></div></main>
<script>
const bulk = document.querySelector("#bulk");
for (const [id, kind] of [["examples", "example"], ["details", "detail"]]) {
    const control = document.getElementById(id);
    const panels = Array.from(document.querySelectorAll('details[data-kind="' + kind + '"]'));
    function sync() {
        const count = panels.reduce((sum, panel) => sum + Number(panel.open), 0);
        control.checked = count === panels.length;
        control.indeterminate = count > 0 && count < panels.length;
    }
    // Native disclosure changes (including keyboard actions) are batched into one count.
    const changes = new MutationObserver(sync);
    for (const panel of panels) changes.observe(panel, { attributes: true, attributeFilter: ["open"] });
    control.addEventListener("change", () => {
        for (const panel of panels) panel.open = control.checked;
        sync();
    });
    sync();
}
bulk.hidden = false;
document.querySelector("#topics").addEventListener("change", event => {
    if (event.target.value) location.hash = event.target.value;
});
</script></body></html>
"""


def update_prototype(markdown, prototype):
    """Keep the five Answers examples and Plan's example rows in step with the full bank."""
    def mapping(name):
        return json.loads(re.search(r"^const " + name + r" = (.*);$", prototype, re.M)[1])

    keys = {key for group in mapping("planQuestionIds").values() for key in group}
    keys.update(mapping("answerQuestionIds").values())
    copy = {key: {"example": example, "detail": detail}
            for _, key, _, example, detail in questions(markdown) if key in keys}
    if keys != copy.keys():
        raise ValueError(f"Unknown prototype questions: {keys - copy.keys()}")
    start = prototype.index("const helpCopy = ") + len("const helpCopy = ")
    end = prototype.index(";\nfunction makeHelp(", start)
    return prototype[:start] + json.dumps(copy, indent=2, ensure_ascii=False) + prototype[end:]


if __name__ == "__main__":
    bank = (HERE / "CLIENTSETUP_QUESTION_BANK.md").read_text()
    GUIDE.write_text(render(bank))
    PROTOTYPE.write_text(update_prototype(bank, PROTOTYPE.read_text()))
