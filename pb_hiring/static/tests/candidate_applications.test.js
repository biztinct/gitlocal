/** @odoo-module **/
import { expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import { contains, mountWithCleanup, onRpc } from "@web/../tests/web_test_helpers";
import { Component, useState, xml } from "@odoo/owl";
import { CandidateApplications } from "@pb_hiring/js/candidate_applications";
import { PbHiringBoard } from "@pb_hiring/js/hiring_board";

function candidate() {
    const rows = [1, 2, 3].map((id) => ({
        id, name: "DEMO Alex", role: "DEMO Editor", role_id: 1, values: {},
        stage: "First look", source: "Manual entry / import", date: "Applied 17 Dec",
        notes: 1, files: 2, tags: [1, id], pools: [4, 5], direct_pools: [4], waiting: 1,
    }));
    return { id: 1, applications: { rows, suggested: 1, claims: [], agencies: [], possible: [], undo: true } };
}

// Exercise the board's close, reload and reopen sequence without loading a full role.
class Drawer extends Component {
    static components = { CandidateApplications };
    static props = {};
    static template = xml`
        <CandidateApplications t-if="state.cand" t-key="state.cand.focusApplications or 0"
            candidate="state.cand" open.bind="openApplication" changed.bind="applicationsChanged"/>`;
    setup() {
        this.state = useState({ cand: candidate() });
        this.orm = { call: async () => candidate() };
        this.notif = { add() {} };
    }
    closeCand = PbHiringBoard.prototype.closeCand;
    openCand = PbHiringBoard.prototype.openCand;
    openApplication = PbHiringBoard.prototype.openApplication;
    applicationsChanged = PbHiringBoard.prototype.applicationsChanged;
    p6Watch() {}
    clearSel() {}
    reloadRole() {}
    refreshKitList() {}
}

for (const [button, verb] of [["Merge into one", "merge_applications"], ["Take apart", "take_apart"]]) {
    test(button + " restores keyboard focus after cancel and save", async () => {
        onRpc("pb.hiring", "act", ({ args }) => {
            expect.step(args[0]);
            return { id: 1, note: "Saved" };
        });
        await mountWithCleanup(Drawer);
        const opener = `.pbhr-apps-head button:contains('${button}')`;
        await contains(opener).click();
        expect(".pbhr-apps h3").toBeFocused();
        if (verb === "merge_applications") {
            expect(".pbhr-apps [role=status]").toHaveText(/notes \(2\).*files \(4\).*tags \(2\).*pools \(1\).*2 emails/is);
        }
        await contains(".pbhr-apps button:contains('Cancel')").click();
        expect(opener).toBeFocused();
        await contains(opener).press("Enter");
        await contains(".pbhr-apps button.primary").press("Enter");
        await animationFrame();
        expect.verifySteps([verb]);
        expect(".pbhr-apps h3").toBeFocused();
        expect(opener).toHaveCount(1);
    });
}
