from . import test_policy
from . import test_clock_payroll
from . import test_work_rules

from . import test_work_recalculation
# TIMESHEETS stage 2: the three away actions and pay
from . import test_day_actions_pay
from . import test_zone_rule
# ATTREVIEW V3-D: part-day leave in pay and lateness
from . import test_part_day_leave
# ATTREVIEW V4-A: whole days on a half-day kind; one lateness on every screen
from . import test_whole_day_half_kind
from . import test_close_after_leave
# ATTREVIEW V5-B: leave after the start of the shift is never late time
from . import test_leave_after_start
from . import test_late_on_leave_day
