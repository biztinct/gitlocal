import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

// Exercise the actual board and its register patch without mounting the app.
function load(file, scope) {
    const code = readFileSync(new URL('../../static/src/js/' + file, import.meta.url), 'utf8')
        .replace(/^import .*;$/gm, '').replace(/^export /gm, '');
    return vm.runInNewContext(code, {
        registry: {category: () => ({add() {}})}, _t: (line, name) => line.replace('%s', name),
        setTimeout() {}, clearTimeout() {}, ...scope,
    });
}
let Board;
load('hiring_board.js', {
    Component: class {}, PbFilterLayout: {}, CandidateApplications: {},
    registry: {category: () => ({add(key, cls) { Board = cls; }})},
});
class Register extends Board {}
load('hiring_registers_p9.js', {
    PbHiringBoard: Register,
    patch(proto, methods) {
        Object.setPrototypeOf(methods, Board.prototype);
        Object.defineProperties(proto, Object.getOwnPropertyDescriptors(methods));
    },
});

function drawer(tab, view = 'list') {
    const board = new Register();
    const cand = {id: 8, name: 'An Bui', stage_key: 'screening', can_move: true};
    const stages = label => [
        {id: 1, key: 'screening', family: 'open', count: 1},
        {id: 2, key: 'cv_reject', family: 'closed', name: label, meaning: 'First review', count: 0},
        {id: 3, key: 'on_hold', family: 'closed', name: 'On hold', count: 0},
        {id: 4, key: 'joined', family: 'done'},
    ];
    board.state = {
        view: tab === 'role' ? 'role' : 'home', tab, cand, appsF: {view},
        drawer: tab === 'role' ? {board: {stages: stages('Role choice')}, candidates_list: [cand]} : null,
        apps: {columns: stages('Register choice'), cards: [cand]}, journey: {stages: stages('Shared choice')},
    };
    board.notThisTime(board.candCard());
    return board;
}

for (const [tab, view, name] of [
    ['applicants', 'list', 'Register choice'], ['applicants', 'board', 'Register choice'],
    ['role', 'board', 'Role choice'], ['offers', 'list', 'Shared choice'],
]) {
    test(tab + ' ' + view + ' shows zero-count outcomes and saves the selected one', async () => {
        const board = drawer(tab, view);
        assert.deepEqual(Array.from(board.railRows, row => row.key), ['cv_reject', 'on_hold']);
        assert.equal(board.outcomeTitle, 'Close An Bui as…');
        const selected = board.railRows.find(row => row.key === board.state.outcome.key);
        assert.equal(selected.name, name);
        assert.equal(selected.meaning, 'First review');
        assert.equal(board.closeAsLabel, 'Close as ' + name);
        if (tab === 'offers') assert.equal(board.stageByKey('screening'), undefined);
        const calls = [];
        board.orm = {async call(model, method, [verb, data]) {
            calls.push([model, method, verb, ...data.applicant_ids, data.key, data.send_email, !!data.register]);
            return {moved: []};
        }};
        board.showToast = board.reloadRole = board.openCand = () => {};
        board.state.outcome.key = board.railRows[1].key;
        assert.equal(board.closeAsLabel, 'Close as On hold');
        await board.saveOutcome();
        assert.deepEqual(calls, [['pb.hiring', 'act', 'journey_stage', 8, 'on_hold', false, tab === 'applicants']]);
    });
}

test('A register without closed columns uses the translated journey outcomes for both controls', () => {
    const board = drawer('applicants');
    board.state.apps.columns = board.state.apps.columns.filter(s => s.family !== 'closed');
    board.state.journey.stages[1].name = 'Tolak CV';
    assert.equal(board.railRows[0].name, 'Tolak CV');
    assert.equal(board.closeAsLabel, 'Close as Tolak CV');
});

test('Interviews clears stale rows for a request-only head and resets the notice on an allowed page', async () => {
    const board = new Register();
    board.kit = {ctx: {kind: 'interviews'}, query: {seq: 1}, isCurrent: seq => seq === 1};
    board.state = {ivRows: [{id: 5}], ivTotal: 2};
    const replies = [
        {allowed: true, restricted: true, rows: [], total: 0},
        {allowed: true, rows: [{id: 7}], total: 1},
    ];
    board.orm = {async call(model, method) {
        assert.equal(model, 'pb.hiring');
        assert.equal(method, 'get_interviews_page');
        return replies.shift();
    }};
    board._kitFail = error => assert.fail(error);
    await board.loadIvPage({more: true});
    assert.equal(board.state.ivLoaded, true);
    assert.equal(board.state.ivRestricted, true);
    assert.deepEqual(board.state.ivRows, []);
    assert.equal(board.state.tabTotals.interviews, 0);
    await board.loadIvPage();
    assert.equal(board.state.ivRestricted, false);
    assert.deepEqual(board.state.ivRows, [{id: 7}]);
});
