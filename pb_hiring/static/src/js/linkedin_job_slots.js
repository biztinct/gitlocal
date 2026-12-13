/** @odoo-module **/
import { Component, onWillStart, useState } from '@odoo/owl';
import { router } from '@web/core/browser/router';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { GuidedStudio, useGuidedStudio } from '@pb_guided_studio/js/guided_studio';
import { GsBigNumber, GsExample } from '@pb_guided_studio/js/parts';

class LinkedInJobSlots extends Component {
    static template = 'pb_hiring.LinkedInJobSlots';
    static components = { GuidedStudio, GsBigNumber, GsExample };
    static props = ['*'];

    get labels() {
        return {
            linkedinJobSlots: _t("LinkedIn Job Slots"),
            notSet: _t("Not set"),
        };
    }
    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        this.state = useState({guide: null, slots: '', sample: 1, error: '', busy: false});
        const steps = [
            ['slots', _t('Job Slots'), _t('How many Job Slots are on your contract?'), _t('Use the number on your LinkedIn Recruiter contract.')],
            ['feed', _t('Careers feed'), _t('Where will LinkedIn find your vacancies?'), _t('Prepare one feed link for your company’s selected roles.')],
            ['source', _t('Register source'), _t('Have you added the source in Recruiter?'), _t('A LinkedIn contract administrator completes this step once.')],
            ['activation', _t('Confirm activation'), _t('Has LinkedIn activated the source?'), _t('Record the status you see in LinkedIn Recruiter.')],
            ['roles', _t('Choose vacancies'), _t('Which roles should LinkedIn receive?'), _t('Include published roles from the Job boards workspace.')],
        ].map(([key, title, heading, lead]) => ({key, title, heading, lead, group: key === 'roles' ? 'finish' : 'required'}));
        const route = router.current;
        const action = this.props.action || {};
        const sameAction = [action.id, action.xml_id, action.path].some(id => id && String(id) === String(route.action));
        const requested = this.props.state?.step || (sameAction && route.step);
        const requestedStep = steps.find(step => step.key === requested);
        this.studio = useGuidedStudio({
            steps, backXmlid: 'pb_hiring.action_job_boards',
            status: key => this.status(key),
            onLeaveStep: () => this.storeSlots(),
            beforeLeave: () => this.storeSlots(),
            primary: () => this.studio.index === steps.length - 1 ? this.openRoles() : this.studio.next(),
        });
        onWillStart(async () => {
            try {
                this.accept(await this.orm.call('pb.hiring', 'job_board_guide', ['linkedin']));
                this.studio.select(requestedStep?.key || steps.find(s => this.status(s.key).state !== 'done')?.key || 'roles');
            } catch (e) { this.state.error = e.data?.message || e.message; }
        });
    }
    accept(guide) {
        this.state.guide = guide;
        this.state.slots = guide.slots || '';
    }
    get guide() { return this.state.guide || {}; }
    get count() { return (this.guide.feeds || []).reduce((sum, f) => sum + f.count, 0); }
    get example() {
        const vacancies = Math.max(0, Math.floor(Number(this.state.sample) || 0));
        return Math.min(vacancies, Math.max(0, Number(this.state.slots) || 0));
    }
    status(key) {
        const g = this.guide;
        const active = g.source_stage === 'active';
        const requested = active || g.source_stage === 'requested';
        const facts = {
            slots: [g.slots, g.slots ? _t('%s contracted', g.slots) : _t('Enter capacity')],
            feed: [g.feed_enabled, g.feed_enabled ? _t('Feed prepared') : _t('Prepare a link')],
            source: [requested, requested ? _t('Request recorded') : _t('Awaiting request')],
            activation: [active, active ? _t('Confirmed by your team') : _t('Awaiting confirmation')],
            roles: [this.count, this.guide.can_setup ? _t('%s included', this.count) : _t('Choose in Job boards')],
        };
        const [done, text] = facts[key];
        return {state: done ? 'done' : 'todo', text};
    }
    async save(values) {
        if (this.state.busy || !this.guide.can_setup) return false;
        this.state.busy = true;
        this.state.error = '';
        try {
            this.accept(await this.orm.call('pb.hiring', 'linkedin_slot_setup', [values]));
            return true;
        } catch (e) {
            this.state.error = e.data?.message || e.message;
            return false;
        } finally { this.state.busy = false; }
    }
    async storeSlots() {
        if (!this.guide.can_setup || Number(this.state.slots) === this.guide.slots) return true;
        return this.save({slots: Number(this.state.slots)});
    }
    async pause() {
        if (await this.studio.confirm(_t('Pause the feed?'), _t('The current URL will stop working. Share the new URL with LinkedIn when you resume.'), _t('Pause feed'))) {
            await this.save({feed_enabled: false, source_stage: 'draft'});
        }
    }
    async copy(url) {
        try {
            await navigator.clipboard.writeText(url);
            this.studio.toast(_t('Feed URL copied'), {kind: 'ok'});
        } catch {
            this.state.error = _t('Select the feed URL and copy it using your keyboard.');
        }
    }
    async openRoles() {
        if (await this.storeSlots()) return this.action.doAction('pb_hiring.action_job_boards', {
            additionalContext: {pb_linkedin_roles: true},
        });
    }
}
registry.category('actions').add('pb_hiring_linkedin_slots', LinkedInJobSlots);
