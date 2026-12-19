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
        this.s.profileDirty = false;
        this.s.showNews = false;
        this.s.updateNote = "";
        this.open("profile");
        const result = await this.act("profile_get");
        if (result && this.s.sheet === "profile") this.s.form = {...result, skillDraft:""};
    }
    avatarUrl(member) {
        if (!member?.photo || this.s.offline) return "";
        return "/huddle/avatar/" + member.id + (member.avatar_key ? "?v=" + member.avatar_key : "");
    }
    get profilePhotoUrl() {
        const form = this.s.form;
        if (form.photoDraft === false) {
            return form.account_photo && !this.s.offline ? "/huddle/avatar/" + this.s.me.id + "?default=1" : "";
        }
        return form.photoDraft || this.avatarUrl(this.s.me);
    }
    async chooseProfilePhoto(event) {
        const form = this.s.form;
        const input = event.target;
        const file = input.files?.[0];
        input.value = "";
        if (!file) return;
        form.photoError = "";
        if (file.size > 8 * 1024 * 1024) {
            form.photoError = _t("Choose a photo smaller than 8 MB.");
            return;
        }
        form.photoLoading = true;
        try {
            const url = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(reader.result);
                reader.onerror = reject;
                reader.readAsDataURL(file);
            });
            const preview = new Image();
            preview.src = url;
            await preview.decode();
            form.photoDraft = url;
        } catch {
            form.photoError = _t("Choose a valid JPG, PNG or WebP image.");
        } finally {
            form.photoLoading = false;
        }
    }
    resetProfilePhoto() {
        this.s.form.photoDraft = false;
        this.s.form.photoError = "";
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
        this.s.profileDirty = true;
        const domains = this.s.form.domains;
        this.s.form.domains = domains.includes(code) ? domains.filter(item => item !== code) : [...domains, code];
    }
    async saveProfile() {
        if (this.s.busy || this.s.form.photoLoading) return;
        this.s.busy = true;
        try {
            this.addProfileSkill();
            const {first_name, last_name, skills, domains} = this.s.form;
            const values = {first_name, last_name, skills, domains};
            const draft = this.s.form.photoDraft;
            if (draft !== undefined) values.avatar = draft === false ? false : draft.split(",")[1];
            if (await this.act("profile_save", values)) {
                await this.sync();
                if (this.s.sheet === "profile") this.close();
            }
        } finally { this.s.busy = false; }
    }
}
