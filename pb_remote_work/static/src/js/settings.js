/** @odoo-module **/
/**
 * PORTAL3 P4 — the Settings card "Remote work rules" (Settings › HR), shown
 * in place inside Settings (the screen itself: `pb_remote_rules`). The card's
 * `groups` only hides it; every method of the screen checks the group again
 * on the server (`pb.remote.hr`).
 */
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { SETTINGS_CATEGORIES } from "@pb_settings/js/settings_hub";
import { INPLACE } from "@pb_settings/js/settings_inplace";

registry.category(SETTINGS_CATEGORIES).add("remote_work", {
    key: "remote_work", group: "hr", icon: "mapPin",
    label: _t("Remote work rules"),
    blurb: _t("Limits, places, who approves and office days, for each country."),
    groups: ["hr.group_hr_manager"],
    cards: [{ id: "remote_rules", tag: "pb_remote_rules", icon: "mapPin",
              label: _t("Remote work rules"),
              sub: _t("Limits, places, who approves and office days, for each country.") }],
}, { sequence: 42 });
// The step is keyed by the category (the Settings list), the card key covers its card.
INPLACE.remote_work = { kind: "builder", embed: "remote_rules", more: false };
INPLACE["remote_work/remote_rules"] = { kind: "builder", embed: "remote_rules", more: false };
