import { mount, whenReady } from "@odoo/owl";
import { appTranslateFn, translatedTerms, translationIsReady, translationLoaded } from "@web/core/l10n/translation";
import { getTemplate } from "@web/core/templates";
import { makeEnv, startServices } from "@web/env";
import { HuddleRoot } from "@pb_huddle/app/huddle_root";

async function start() {
    const target = document.getElementById("huddle-root");
    if (!target) return;
    const env = makeEnv();
    if (navigator.onLine) {
        await startServices(env);
    } else {
        // The offline shell ships English source terms in its own bundle.
        translatedTerms[translationLoaded] = true;
        translationIsReady.resolve(true);
    }
    await mount(HuddleRoot, target, {
        env,
        getTemplate,
        props: { shell: "page", pageUserId: Number(target.dataset.memberUid) },
        translateFn: appTranslateFn,
    });
}
whenReady(() => start().catch(() => window.huddleStart?.failed("mount")));
