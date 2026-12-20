# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import test_attendance_flow
from . import test_person_filter
from . import test_close_tolerance
# WDGAP QF3: a half day off is not a day off
from . import test_wdgap_qf3_half_day
# TIMESHEETS stage 1: fix a missing clock time on the row
from . import test_fix_on_row
# TIMESHEETS stage 1, fix round: the default route (manager, or HR)
from . import test_fix_route
# TIMESHEETS stage 2: Convert to leave, Mark as day off, Mark as absent
from . import test_day_actions
# TIMESHEETS stage 5: undo the last import
from . import test_import_undo
