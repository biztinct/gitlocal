# Part of Payobook. See LICENSE file for full copyright and licensing details.
from . import test_p8_portal
from . import test_p8_adversarial
from . import test_p8_ack
from . import test_p8_badges
from . import test_p8_pulse
from . import test_p8_demo
# TIERS T3b: clock in / out from My Payobook
from . import test_t3b_clock
# WDGAP QF3: leave on My Payobook
from . import test_wdgap_qf3
from . import test_wdgap_qf3_http
# WF2 P6c (D36): My Leave — "Sent back" and "Ask again"
from . import test_wf2p6c_ask_again
# TIMEOFF2 P2: the shared builder (parity) and the request panel's additions
from . import test_timeoff2_p2_ess
# TIMEOFF2 P3: the panel follows the page language (ruling A16)
from . import test_timeoff2_p3_ess
# TIMEOFF2 P5: a balance correction on the employee pages
from . import test_timeoff2_p5_ess
# TIMESHEETS S4 fix round 1 (D): night-shift fix, nothing saved on refusal
from . import test_s4_fix1_portal
from . import test_offline_clock
# ATTREVIEW V6: leave paid for with extra hours worked
from . import test_extra_hours_leave
from . import test_screen_terms
