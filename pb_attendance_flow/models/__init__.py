# Part of Payobook. See LICENSE file for full copyright and licensing details.
# hr_attendance FIRST — it defines the module-level correction sentinel that
# attendance_correction imports, and the pb_entry_source selection_add.
from . import hr_attendance
from . import attendance_rule
from . import shift_planning
from . import attendance_exception
from . import leave_late
from . import attendance_correction
from . import attendance_cockpit
from . import attendance_correction_approval
from . import attendance_fix
# TIMESHEETS stage 2: convert to leave, mark as day off, mark as absent
from . import attendance_day_mark
from . import attendance_day_actions
# TIMESHEETS stage 5: every import keeps a record of what it did; undo
from . import attendance_import_batch
