# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import pb_timeoff
from . import hr_leave_approval
# AFTER the approval adapter on purpose. Both classes override `hr.leave
# .create`; the last one loaded sits FIRST in the MRO, so the backdating
# refusal is asked before the route is asked to carry anything. It would be
# safe either way — the refusal raises before `super()` is reached in one
# order and from inside it in the other, and neither reaches the submit — but
# "safe either way" is a thing to write down rather than a thing to rely on.
from . import leave_rules
from . import pb_holidays
from . import carry_watch

from . import holiday_journey

from . import rize_policy

from . import policy_year_opening

# WF2 P2: what Time off tells Workflow Studio (read-only declarations).
from . import workflow_contract

# WF2 P5a (D28): time off says when a request was sent back.
from . import leave_messages

# WF2 P6a: a request's days, for "Repeat for each…".
from . import workflow_lines

# WF2 P6c (D36): the "Sent back" mark and "Ask again". LAST on purpose: its
# `create` checks the request being asked again before every other create
# override runs (the last class loaded sits first in the MRO).
from . import leave_sent_back

# TIMEOFF2 P1: the tabs (stored country of work, the one ledger method,
# Balances, the person panel, the download). Reads only.
from . import timeoff_tabs

# TIMEOFF2 P2: one request builder and day counter (shared with the
# employee's own form), the officer preview, approve several at once and the
# queue cards' context.
from . import timeoff_request

# TIMEOFF2 P3: the Leave calendar tab (Month, By person, By department) and
# the Month view the Calendar area opens. Reads only.
from . import timeoff_calendar

# TIMEOFF2 P4: holidays by country of work — the country of a calendar, a
# holiday row and an import batch (SQL backfill, no holiday row written), the
# catch-up review, and the Holiday calendar tab's reads.
from . import holiday_country
from . import holiday_catchup
from . import timeoff_holidays

# TIMEOFF2 P5: balance changes by HR (the one new table, and the stock
# override that makes a correction count everywhere), the Leave records tab
# and the Reports tab. AFTER `rize_policy` on purpose: the correction charges
# on top of stock's answer as the exit settlement leaves it.
from . import leave_correction
from . import timeoff_records
from . import timeoff_reports

# TIMEOFF2 P6: each person's own public holidays (for overtime pay, the
# overtime week grid and the timesheet flag) and the read-only "who is
# affected" table. Reads only.
from . import holiday_people

# TIMEOFF2 P7 (owner ruling O13): the guided fix for a holiday that "Cannot be
# added yet" — what blocks it, in plain words, and the exact days that would
# let it through (read-only probes); the writers say stock's refusal plainly.
from . import holiday_blockers

# PORTAL3 P2: the employee's own Leave calendar (`/my/leave-calendar`) — name
# and dates of approved leave among people of the same country of work. Reads
# only; reuses the day rule of the Leave calendar above.
from . import leave_calendar_mine

# TIMESHEETS S2 fix round (owner A2): a line manager files leave for a direct
# report from the Timesheets Exceptions row. Private; no RPC.
from . import report_request

from . import advance_booking
from . import year_close
from . import leave_change
