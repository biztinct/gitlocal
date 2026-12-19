/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { PbHiringSetup } from "./hiring_setup";

patch(PbHiringSetup.prototype, {
    async openCard(card) {
        if (card.key !== "money") return super.openCard(card);
        document.querySelector(".pbhr-rates")?.scrollIntoView({behavior: "smooth", block: "start"});
    },

    get rateData() { return this.state.data?.money; },
    get rateDraft() {
        const draft = this.state.rateDraft;
        return draft?.company === this.rateData.company && draft?.base === this.rateData.base ? draft : null;
    },
    get rateDay() { return this.rateDraft?.day ?? this.rateData.today; },
    get rateDays() { return Object.keys(this.rateData.history).sort().reverse(); },
    get rateBase() { return this.rateData.choices.find(c => c.id === this.rateData.base); },
    get rateRows() {
        const needed = new Set([...this.rateData.needed, ...(this.rateDraft?.added || [])]);
        // Keep optional rows stable while typing. Once saved empty they
        // disappear from the editor, but their older rates stay in history.
        const latest = this.rateDays.find(day => day <= this.rateDay);
        const saved = this.rateData.history[latest] || {};
        return this.rateData.choices.filter(c => needed.has(c.id) || saved[c.id]);
    },
    get rateChoices() {
        const listed = new Set(this.rateRows.map(c => c.id));
        return this.rateData.choices.filter(c => c.id !== this.rateData.base && !listed.has(c.id));
    },
    ratesOn(day) {
        // A later blank explicitly clears the old rate. ISO dates sort in calendar order.
        const values = {};
        for (const date of this.rateDays.reverse()) {
            if (date <= day) Object.assign(values, this.rateData.history[date]);
        }
        return values;
    },
    get rateValues() { return this.rateDraft?.values || this.ratesOn(this.rateDay); },
    rateText(units) {
        // Use the same grouping and decimal marks accepted by the rate input.
        // While typing, preserve the text (including trailing decimal places).
        return typeof units === "number" ? units.toLocaleString("en", {maximumFractionDigits: 14}) : units || "";
    },
    rateDateLabel(day) {
        return this.rateData.date_labels[day];
    },
    rateHistory(day) {
        const saved = this.rateData.history[day];
        return this.rateData.choices.filter(c => c.id in saved).map(c => ({
            id: c.id, name: c.name, units: this.rateText(saved[c.id]) || "—",
        }));
    },
    editRates(day = this.rateDay) {
        if (!this.rateDraft || day !== this.rateDay) {
            this.state.rateDraft = {
                company: this.rateData.company, base: this.rateData.base,
                day, added: this.rateDraft?.added || [], values: this.ratesOn(day),
            };
        }
        return this.state.rateDraft;
    },
    addRate(ev) {
        const id = Number(ev.target.value);
        if (id) this.editRates().added.push(id);
        ev.target.value = "";
    },
    typeRate(currency, ev) { this.editRates().values[currency.id] = ev.target.value; },
    async setHiringCurrency(ev) {
        const currency_id = Number(ev.target.value);
        ev.target.value = String(this.rateData.base);
        const result = await this.call("currency_set", {currency_id}, {
            undo: res => this.call("currency_set", {currency_id: res.before}),
        });
        if (result) this.state.rateDraft = null;
    },
    rateKey(ev) {
        if (ev.key === "Enter" && !ev.isComposing && this.rateData.can_edit && !this.state.busy && this.rateDay) {
            ev.preventDefault();
            return this.saveRates();
        }
    },
    async saveRates() {
        const values = this.rateValues;
        const payload = {
            date_from: this.rateDay, base_currency_id: this.rateData.base,
            rates: this.rateRows.map(c => ({currency_id: c.id, units: values[c.id] ?? ""})),
        };
        const result = await this.call("rates_save", payload, {
            undo: async res => {
                await this.call("rates_save", {...payload, rates: res.before, remove_empty: res.remove_empty});
                this.state.rateDraft = null;
                this.editRates(payload.date_from);
            },
        });
        if (result) {
            this.state.rateDraft = null;
            this.editRates(payload.date_from);
        }
    },
});
