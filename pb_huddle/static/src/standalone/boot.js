import { mount, whenReady } from "@odoo/owl";
import { appTranslateFn, translatedTerms, translationIsReady, translationLoaded } from "@web/core/l10n/translation";
import { getTemplate } from "@web/core/templates";
import { makeEnv, startServices } from "@web/env";
import { HuddleRoot } from "@pb_huddle/app/huddle_root";

whenReady(async () => {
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
    if ("serviceWorker" in navigator) {
        try {
            await navigator.serviceWorker.register("/huddle/service-worker.js", { scope: "/huddle" });
            const registration = await navigator.serviceWorker.ready;
            const assets = [...document.querySelectorAll("script[src],link[rel=stylesheet]")].map(
                (el) => el.src || el.href,
            );
            registration.active?.postMessage({ kind: "assets", assets });
            navigator.serviceWorker.addEventListener("message", (event) => {
                if (event.data?.kind === "open" && event.data.url?.startsWith("/huddle#"))
                    location.hash = event.data.url.split("#")[1];
            });
        } catch {
            /* Private browsing can disable home-screen installation. */
        }
    }
});
