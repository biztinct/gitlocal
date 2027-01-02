# -*- coding: utf-8 -*-
# `pb.fx` first: `pb.group` names its policies and the facade calls it.
from . import pb_fx
from . import pb_group
from . import pb_division
from . import res_company
# `pb.group.visibility` before the facade: the facade's own reads go through it.
from . import pb_group_visibility
from . import pb_group_room
# GROUPINGS P1 — ways to split people into units, and the screen's half.
from . import pb_grouping
from . import pb_group_room_groupings
# Approval Matrix P7 — a rate, a policy and a budget are decisions.
from . import fx_approval
