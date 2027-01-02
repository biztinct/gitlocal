P3 walk (Sonnet, 23 Dec) — for the next Codex round:
L1 MUST: bottom "Leave" tab (pb_me_portal/models/pb_me_home.py:261-263) and the manifest "Ask for leave" shortcut (pb_me_portal_website/controllers/app.py:90-91) open /my/holidays = the PUBLIC HOLIDAYS page (pb_timeoff), gated on 'pb.holidays'. They must open the employee's leave page /my/work/leave (pb_ess_workforce/controllers/portal.py:181), gated the same way the Home leave tile is; active on /my/work/leave*, /my/leave-calendar. Tests updated.
L2 Alerts row for a shift with no date must not print "False" (alerts.py _sentence): fall back to "Your shift changed".
L3 Phone top bar on /my/alerts: company name cut to "DEMO F…" — give the title room or hide the company name at phone width as on other /my pages.
L4 One wording: "Alerts on this phone" vs "Get alerts on this computer" — pick by device consistently in both places.
L5 Desktop /my/alerts: use the same header card as My requests.
L6 First sign-in in Chrome twice showed "That request didn't come through" (invalid security token), retry works. Find out whether the worker or the app-start/alive ping touches the session before the sign-in form posts (e.g. the alive ping or bell state call rotating the session/token on the sign-in page). Those calls must not run on signed-out pages.
