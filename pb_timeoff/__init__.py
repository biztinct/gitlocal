# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import controllers
from . import models


# ---------------------------------------------------------------- approvals
# A fresh install runs no migration, and the approval catalogue may be
# installed either side of this module — so each end asks the other. This is
# our half: lay the default route for every company that already exists. The
# configuration module's own `end-` relay is the other half, for a database
# where this module went in first. Both are idempotent (ledger AM70/AM75).
def post_init_hook(env):
    from .models.hr_leave_approval import seed_all
    seed_all(env)
    # TIMEOFF2 P4: a fresh install gives every calendar, holiday row and
    # import batch its country of work, by SQL (no holiday row written).
    env['pb.holidays']._pb_backfill_countries()
