/** @odoo-module **/
import { mount, whenReady } from "@odoo/owl";
import { getTemplate } from "@web/core/templates";
import { translatedTerms, translationLoaded, translationIsReady } from "@web/core/l10n/translation";
import { DocEditor } from "@pb_doc_studio/js/doc_editor";

whenReady(async () => {
    const root = document.querySelector("#cs-editor");
    if (!root) return;
    // Standalone restricted page. No backend services or menu requests.
    translatedTerms[translationLoaded] = true;
    translationIsReady.resolve(true);
    await mount(DocEditor, root, {
        getTemplate,
        props: {
            html: root.dataset.html,
            fields: {},
            hint: root.getAttribute("aria-label"),
            onChange: html => root.dispatchEvent(new CustomEvent("page-change", { detail: html })),
            onReady: editor => { root.editor = editor; },
            onUpload: file => root.upload(file),
        },
    });
});
