import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

function load(path, exports, scope) {
    const src = readFileSync(new URL(path, import.meta.url), 'utf8')
        .replace(/^import .*;$/gm, '').replace(/^export /gm, '');
    return vm.runInNewContext(src + '\n({' + exports + '})', scope);
}

function hiring(groups) {
    const gates = new Map();
    // Hiring Insights is registered separately by hiring_palette.js.
    const insights = {key: 'numbers', groups: ['pb_hiring.group_hiring_user'],
        probe: {model: 'pb.hiring', method: 'can_open'}};
    const registry = {category: key => key === 'pb_hub_lens_gates' ? gates : {add() {}, getAll: () => [insights]}};
    // The registry's add() replaces Map.set() in the client.
    gates.add = gates.set;
    const user = {hasGroup: async name => groups.includes(name)};
    const resolver = load('../../static/src/js/hub_gates.js', 'resolveLensAccess,hubLensAccess,HUB_LENS_GATES',
        {registry, user, featureGate: () => ({shown: true}), console: {warn() {}}});
    const {PbHiringHub} = load('../../../pb_hiring/static/src/js/hiring_hub.js', 'PbHiringHub', {
        registry, HUB_LENS_GATES: resolver.HUB_LENS_GATES, LIFECYCLE_GATE: [], Component: class {},
        HubShell: {}, useService() {}, _t: s => s, PbHiringBoard: {}, HiringJobBoards: {}, PbHiringSetup: {},
    });
    const hub = new PbHiringHub();
    hub.props = {};
    hub.setup();
    return {...resolver, lenses: hub.config.lenses};
}

test('Hiring and Learn each ask once per distinct gate, after checking each tab’s groups', async () => {
    const {lenses, resolveLensAccess, hubLensAccess} = hiring(['base.group_user', 'pb_hiring.group_hiring_user']);
    const calls = [];
    const orm = {async call(model, method, args) {
        assert.equal(args.length, 0);
        calls.push(model + '.' + method);
        return method === 'can_open';
    }};
    for (const result of [await resolveLensAccess(lenses, orm), await hubLensAccess({}, orm, 'pb_hiring_hub')]) {
        for (const key of ['overview', 'roles', 'applicants', 'offers', 'interviews', 'bank', 'numbers']) assert.equal(result[key], true);
        assert.equal(result.setup, false);
        assert.equal(result.jobboards, false);
    }
    assert.deepEqual(calls, ['pb.hiring.can_open', 'pb.hiring.can_open_job_boards',
        'pb.hiring.can_open', 'pb.hiring.can_open_job_boards']);
});

test('No stale grants between checks, no probe for excluded tabs, and failures deny access', async () => {
    const {lenses, resolveLensAccess} = hiring(['base.group_user']);
    const tabs = [...lenses, {key: 'extra', probe: {model: 'another.model', method: 'can_open'}},
        {key: 'hidden', groups: ['missing'], probe: {model: 'excluded', method: 'can_open'}}];
    let count = 0;
    const orm = {call(model, method) {
        if (model === 'another.model') return true;
        if (model === 'pb.hiring' && method === 'can_open_job_boards') return false;
        count++;
        if (count === 2) throw new Error('unavailable');
        if (count === 3) return Promise.reject(new Error('unavailable'));
        return count !== 4;
    }};
    for (const expected of [true, false, false, false, true]) {
        const result = await resolveLensAccess(tabs, orm);
        assert.equal(result.roles, expected);
        assert.equal(result.applicants, expected);
        assert.equal(result.bank, false);
        assert.equal(result.numbers, false);
        assert.equal(result.hidden, false);
        assert.equal(result.extra, true);
    }
    assert.equal(count, 5);
});
