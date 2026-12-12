"""Build the source inventory for the plain help programme."""
import argparse
import ast
import json
import re
import runpy
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
REPORT = Path(__file__).resolve().parents[1] / "SCREEN_INVENTORY.md"
ACTION = re.compile(r"""category\(\s*['"]actions['"]\s*\)\s*\.add\(\s*['"]([^'"]+)['"]\s*,\s*(\w+)""")
CLASS = re.compile(r"""class\s+(\w+)[^{]*\{\s*static\s+template\s*=\s*['"]([^'"]+)""")
OVERLAY = re.compile(r"(?:^|[-_ ])(?:drawer|modal|sheet)(?:$| )")
HUB_REGISTRIES = {
    "HOME_LENSES": "pb_home_hub", "PEOPLE_LENSES": "pb_people_hub",
    "HIRING_LENSES": "pb_hiring_hub", "LEARNING_LENSES": "pb_learning_hub",
    "PAY_LENSES": "pb_pay_hub", "MISSION_LENSES": "pb_workforce",
    "INSIGHTS_LENSES": "pb_insights_hub", "TALENT_LENSES": "pb_talent_hub",
    "EXPENSES_LENSES": "pb_expenses_hub", "LIFECYCLE_LENSES": "pb_lifecycle_hub",
    "LEARN_LENSES": "learn_hub",
}
TAB_REGISTRATION = re.compile(
    r"""category\(\s*(['"]?[\w]+['"]?)\s*\)\s*\.add\(\s*['"]([^'"]+)['"]\s*,(.*?)(?=\);)""", re.S
)
PRIORITY = {
    "pb_employee_vault.Employee360Drawer": "People · Employee side panel",
    "pb_joining.Board": "Joining",
    "pb_payruns.PayrunScreen": "Pay run · Run details",
}


def labels(element):
    return sum(node.tag in {"label", "button", "th", "h1", "h2", "h3", "h4", "field", "input", "select"}
               or bool(node.get("aria-label")) for node in element.iter())


def inventory():
    screens = json.loads((ROOT / "pb_learn/static/content/learn_content.json").read_text())["screens"]
    help_by_key = {}
    profile_tiles = 0
    joining_board = joining_panel = 0
    for manifest in ROOT.glob("*/learn_manifest.py"):
        for key, entry in runpy.run_path(str(manifest))["MANIFESTS"].items():
            if key == 'employees':
                profile_tiles = sum(f['key'].startswith('profile_') for f in entry['fields'])
            if key == 'joining':
                joining_board = sum(f['key'] in {'soon', 'waiting', 'risk', 'pass', 'week', 'invited', 'filling', 'check', 'added'} for f in entry['fields'])
                joining_panel = len(entry['fields']) - joining_board
            help_by_key[key] = (manifest.parent.name, len(entry["fields"]))
    keys_by_tag = {"pb_govt_reports": "govreports"}
    keys_by_place = {}
    keys_by_action = {}
    for screen in screens:
        for tag in re.findall(r"[\w.]+", screen["action_tags"]):
            keys_by_tag.setdefault(tag, screen["key"])
        for place in screen["places"]:
            keys_by_place.setdefault(place, screen["key"])
        for action in screen["navs"]:
            keys_by_action[action] = screen["key"]

    rows = []
    described_tabs = {}
    tab_owners = {}
    hub_names = {}
    for screen in screens:
        key = screen["key"]
        hub = screen.get("hub") or {}
        module = help_by_key.get(key, ("",))[0] or hub.get("xmlid", "").partition(".")[0]
        rows.append(("Guide screen", screen["name"]["en"], module, key, None))
        if hub:
            hub_names[hub["tag"]] = screen["name"]["en"]
        for tab, data in hub.get("tabs", {}).items():
            place = hub["tag"] + ":" + tab
            described_tabs[place] = len(rows)
            rows.append(("Hub tab", screen["name"]["en"] + " · " + data["name"]["en"],
                         module, keys_by_place.get(place, ""), None))

    for module_path in sorted(ROOT.iterdir()):
        if not module_path.name.startswith(("pb_", "biz_", "om_", "payroll_")) or not (module_path / "__manifest__.py").exists():
            continue
        module = module_path.name
        names = {}
        templates = {}
        actions = {}
        counts = {}
        pages = set()
        for controller in (module_path / "controllers").glob("*.py"):
            for call in ast.walk(ast.parse(controller.read_text())):
                if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                        and call.func.attr == "render" and call.args
                        and isinstance(call.args[0], ast.Constant)):
                    pages.add(call.args[0].value)
        for path in sorted(module_path.rglob("*.xml")):
            if "tests" in path.parts or "demo" in path.parts:
                continue
            root = ET.parse(path).getroot()
            for page in root.iter("template"):
                if module + "." + page.get("id", "") in pages:
                    rows.append(("Web page", page.get("name") or page.get("id"), module, "", labels(page)))
            for record in root.iter("record"):
                fields = {f.get("name"): (f.text or "").strip() for f in record.findall("field")}
                if record.get("model") == "ir.actions.client" and fields.get("tag"):
                    tag = fields["tag"]
                    names[tag] = fields.get("name") or tag
                    xmlid = record.get("id", "")
                    keys_by_tag.setdefault(tag, keys_by_action.get(xmlid if "." in xmlid else module + "." + xmlid, ""))
                if record.get("model") == "ir.actions.act_window" and fields.get("target") == "new":
                    rows.append(("Window", fields.get("name") or record.get("id"), module, "", None))
            for template in root.iter("t"):
                name = template.get("t-name")
                if not name:
                    continue
                counts[name] = labels(template)
                if name in PRIORITY:
                    rows.append(("Priority screen", PRIORITY[name], module,
                                 "employees" if "Employee360" in name else "joining" if name == "pb_joining.Board" else "payrun_detail" if name == "pb_payruns.PayrunScreen" else "", counts[name]))
                for panel in template.iter():
                    if panel.get("role") == "dialog" or OVERLAY.search(panel.get("class", "")):
                        if name == "pb_joining.Board" and panel.get("class") == "jnb-drawer":
                            rows.append(("Priority screen", "Joining · Joiner side panel", module, "joining", labels(panel)))
                        title = panel.get("aria-label") or panel.get("class") or panel.tag
                        key = "contracts" if name == "pb_contracts.Contract360Drawer" else ""
                        rows.append(("Panel or dialog", name + " · " + title, module, key, labels(panel)))
        for path in sorted((module_path / "static/src").rglob("*.js")):
            source = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
            for registry, tab, body in TAB_REGISTRATION.findall(source):
                registry = registry.strip("\"'")
                hub = HUB_REGISTRIES.get(registry)
                if not hub and registry.endswith("_lens"):
                    hub = registry.removesuffix("_lens")
                    hub = {"pb_payhub": "pb_pay_hub", "pb_mission": "pb_workforce", "pb_learn": "learn_hub"}.get(hub, hub)
                if not hub:
                    continue
                place = hub + ":" + tab
                tab_owners[place] = module
                if place in described_tabs:
                    continue
                title = re.search(r"""\blabel:\s*_t\(\s*["']([^"']+)""", body)
                tab_name = title.group(1) if title else tab
                if place in ("pb_people_hub:joining", "pb_hiring_hub:joining"):
                    tab_name = "Joining"
                described_tabs[place] = len(rows)
                rows.append(("Hub tab", hub_names.get(hub, hub) + " · " + tab_name,
                             module, keys_by_place.get(place, ""), None))
            templates.update(CLASS.findall(source))
            actions.update(ACTION.findall(source))
        for tag in sorted(set(names) | set(actions)):
            template = templates.get(actions.get(tag))
            rows.append(("Client action", names.get(tag) or tag, module, keys_by_tag.get(tag, ""), counts.get(template)))
    for place, index in described_tabs.items():
        if place in tab_owners:
            kind, name, _, key, n = rows[index]
            rows[index] = (kind, name, tab_owners[place], key, n)
    return rows, help_by_key, profile_tiles, joining_board, joining_panel


def render():
    rows, cards, profile_tiles, joining_board, joining_panel = inventory()
    lines = ["# Screen inventory", "",
             "Starting inventory from the product source. The Guide recognises %d screens. %d have field cards (%d cards in total)." %
             (sum(row[0] == "Guide screen" for row in rows), len(cards), sum(value[1] for value in cards.values())),
             "", "The same screen can have several ways in. Rows should not be added together as a count of distinct screens.",
             "The approximate count covers controls and headings written directly in a template. Repeated and data-driven labels need a browser check.",
             "A dash means the source scan could not establish the value. Cards on a parent screen do not establish help inside its panels.",
             "Inline tabs, panels without a dialog role or a recognisable class, and employee portal pages still need a manual walk.", ""]
    groups = defaultdict(list)
    for row in rows:
        groups[row[0]].append(row)
    for group in ("Priority screen", "Guide screen", "Hub tab", "Client action", "Panel or dialog", "Window", "Web page"):
        lines.extend(["## " + group, "", "| Screen | Module | Guide screen | Field help | Approx. labels |",
                      "|---|---|---|---|---:|"])
        for _, name, module, key, count in sorted(groups[group], key=lambda row: (row[1].casefold(), row[2])):
            help_status = f"{cards[key][1]} cards" if key in cards else "No manifest" if key else "Unverified"
            if key == "newhire" and key in cards:
                help_status = f"{cards[key][1]} cards on Who is joining · later steps awaiting help"
            if key == "results" and key in cards:
                help_status = f"{cards[key][1]} cards in the grid and run picker"
            if key == "govreports" and group == "Client action" and name == "Government Reports":
                help_status = f"{cards[key][1]} cards · standalone board checked in both languages"
            if key == "contracts" and key in cards:
                help_status = ("4 contract panel tabs · individual terms awaiting help" if group == "Panel or dialog"
                               else "6 board figures and 4 contract panel tabs · individual terms awaiting help")
            if key == "paybands" and key in cards:
                help_status = f"{cards[key][1]} Worth knowing cards · band picture, controls and Fairness awaiting help"
            if key == "wftoday" and key in cards:
                help_status = f"{cards[key][1]} board, attendance count and rating cards · person panel and map controls awaiting help"
            if key == "wfclose" and key in cards:
                help_status = f"{cards[key][1]} handoff and lock cards · flags table awaiting help"
            if key == "wfovertime" and key in cards:
                help_status = f"{cards[key][1]} cards across the board and Bonus Hours review"
            if key == "wfclocks" and key in cards:
                help_status = f"{cards[key][1]} cards for alerts, unmatched numbers, held punches, missing check-outs, machines, recent punches and settings · individual controls awaiting help"
            if key == "wftimeoff" and key in cards:
                help_status = f"{cards[key][1]} cards for Apply for · other areas awaiting help"
            if group == "Priority screen":
                help_status = "No dedicated cards at first audit · recheck on screen"
                if name == PRIORITY["pb_employee_vault.Employee360Drawer"]:
                    help_status = f"{profile_tiles} employee panel cards across Profile, Personal, Job, Documents and Timeline · other fields and tabs awaiting help"
                elif key == "payrun_detail" and key in cards:
                    help_status = f"{cards[key][1]} cards · browser coverage in batch report"
                elif key == "joining":
                    n = joining_panel if "side panel" in name else joining_board
                    help_status = f"{n} cards · browser coverage in batch report"
            values = (name, module, key, help_status, str(count) if count is not None else "")
            lines.append("| " + " | ".join(str(v or "—").replace("|", "\\|") for v in values) + " |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = render()
    if args.check:
        if not REPORT.exists() or REPORT.read_text() != result:
            raise SystemExit("Screen inventory needs updating")
    else:
        REPORT.write_text(result)
