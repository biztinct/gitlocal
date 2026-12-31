# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import test_timeoff
from . import test_leave_approval
from . import test_holidays
from . import test_leave_rules
from . import test_carry_watch
from . import test_holiday_journey
# TIERS T3b: tokened papers links
from . import test_t3b_papers_token

from . import test_rize_policy

from . import test_policy_year_opening
from . import test_wf2p2b_timeoff
from . import test_wf2p5a_timeoff
# WDGAP QF3: withdraw cancels the leave; part-day + document facts
from . import test_wdgap_qf3_withdraw
# WF2 P6c (D36): time off "Sent back" and "Ask again"
from . import test_wf2p6c_sent_back
# LEAVEFIX B: request checks follow the policy's own numbers
from . import test_leavefix_checks
from . import test_timeoff2_p1
from . import test_timeoff2_p2
# TIMEOFF2 P3: the Leave calendar, approve several in batches, a plain sentence
from . import test_timeoff2_p3
from . import test_timeoff2_p4
# TIMEOFF2 P5: Leave records, Change a balance, Reports
from . import test_timeoff2_p5
# TIMEOFF2 P7: By person first; the guided fix for a blocked holiday
from . import test_timeoff2_p7
# PORTAL3 P2: the employee's Leave calendar
from . import test_portal3_leave_calendar
from . import test_leave_change
