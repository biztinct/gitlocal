import { _t } from "@web/core/l10n/translation";
import { AlertsView } from "@pb_huddle/app/alerts";

export class ProfileView extends AlertsView {
    get profileDomains() {
        return [
            ["technical", _t("Technical")], ["hr", _t("HR")], ["sales", _t("Sales")],
            ["marketing", _t("Marketing")], ["accounting", _t("Accounting")],
            ["event_management", _t("Event management")], ["other", _t("Other")],
        ];
    }
    async openProfile() {
        this.open("profile");
        const result = await this.act("profile_get");
        if (result && this.s.sheet === "profile") this.s.form = {...result, skillDraft:""};
    }
    addProfileSkill() {
        const form = this.s.form;
        const tag = form.skillDraft.trim().replace(/\s+/g, " ");
        if (!tag) return;
        if (!form.skills.some(skill => skill.toLocaleLowerCase() === tag.toLocaleLowerCase())) {
            form.skills.push(tag);
        }
        form.skillDraft = "";
    }
    profileSkillKey(event) {
        if ((event.key === "Enter" || event.key === ",") && !event.isComposing) {
            event.preventDefault();
            this.addProfileSkill();
        }
    }
    toggleProfileDomain(code) {
        const domains = this.s.form.domains;
        this.s.form.domains = domains.includes(code) ? domains.filter(item => item !== code) : [...domains, code];
    }
    async saveProfile() {
        if (this.s.busy) return;
        this.s.busy = true;
        try {
            this.addProfileSkill();
            const {first_name, last_name, skills, domains} = this.s.form;
            if (await this.act("profile_save", {first_name, last_name, skills, domains})) {
                await this.sync();
                if (this.s.sheet === "profile") this.close();
            }
        } finally { this.s.busy = false; }
    }
}
