import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { session } from "@web/session";

registry.category("user_menuitems").add("huddle_profile", () => ({
    type: "item",
    id: "huddle_profile",
    description: _t("My Huddle profile"),
    show: () => Boolean(session.huddle_profile_available),
    callback: () => window.location.assign("/huddle?profile=1"),
    sequence: 51,
}));
