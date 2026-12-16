# -*- coding: utf-8 -*-
from . import (
    hiring_common,
    country_rule,
    requisition,
    requisition_approval,
    jd,
    jd_approval,
    referral,
    posting,
    stage_log,
    interview,
    panel_feedback,
    # A3. The order matters in one place only: `offer` declares the model that
    # `bgv`, `docreq`, `offer_approval` and `offer_closure` extend or point at,
    # and `requisition_a3` names them all.
    bgv,
    offer,
    offer_approval,
    offer_closure,
    docreq,
    cover,
    cover_approval,
    requisition_a3,
    vendor_ext,
    analytics,
    hr_applicant_ext,
    hr_job_ext,
    pb_hiring,
    pb_hiring_a3,
    hiring_automation,
)

from . import journey
from . import board_p1   # RECRUIT P1 — after journey, whose verbs it extends
from . import forms_p2   # RECRUIT P2 — after board_p1, whose drawer and set-up it extends
from . import requests_p3  # RECRUIT P3 — the request facet, budget, the offer rule
from . import facade_p3    # RECRUIT P3 — the screens' payloads and verbs
from . import privacy_p4   # RECRUIT P4 — shares, private notes, retention, money groups
from . import facade_p4    # RECRUIT P4 — the last layer of every payload; the bank
from . import scorecards_p5  # RECRUIT P5 — scorecards per role family and round
from . import google_p5      # RECRUIT P5 — Google Calendar + Meet, the scheduling link
from . import facade_p5      # RECRUIT P5 — proxy entry, Calendly rule, finalists
from . import joining_p6     # RECRUIT P6 — signed is not joined; Before they join
from . import facade_p6      # RECRUIT P6 — the drawer, the card, set-up, the verbs
from . import analytics_p6   # RECRUIT P6 — filters, funnel, ageing, leadership, exports
from . import channels_p7    # RECRUIT P7 — channels, tracked links, the connector seam
from . import agency_p7      # RECRUIT P7 — agency submissions, the 6-month rule, agency mails
from . import facade_p7      # RECRUIT P7 — the Publish panel, set-up Channels and Agencies
from . import analytics_p7   # RECRUIT P7 — each agency's own figures on Hiring numbers
from . import comms_p8       # RECRUIT P8 — one door for candidate email, three languages, the Emails screen
from . import automation_p8  # RECRUIT P8 — the automations the talent lead owns, the run log, the clocks
from . import hooks_p8       # RECRUIT P8 — the event hooks, G-44, the share email, check-started to-do
from . import sidebar_door   # 2026-10-03 — the Lifecycle left-menu door for everybody Hiring admits
from . import registers_p9   # NAV P3a — Applicants and Offers across every role
from . import review_fixes
from . import connections, booking, cv_extraction, esign, offer_cost
from . import visibility_policy, cover_routing, whatsapp
from . import calendar_sync
from . import docusign

from . import job_boards
from . import job_board_platform
from . import job_board_workspace
from . import board_catalogue
from . import shared_calendar
from . import calendar_notifications
from . import google_calendar_scopes
from . import calendar_connection
from . import filters_w3   # FILTER W3 — the four Hiring lists on the shared filter panel; LAST: it adds the mixin
# WF2 P2: what Hiring tells Workflow Studio (declarations and two existing doors).
from . import workflow_contract
# WF2 P3b (D10): a talent lead adds a stage of their own (add-only).
from . import stage_add
# RFIT F1 (RF-D2): sign-offs that never hold an offer.
from . import signoff_advisory
# RFIT F1: what the changed rules add to the screens' payloads.
from . import rules_rfit
# RFIT F2 (RF-D12): one line per country, Who sees what, the F1 leftovers.
from . import countries_f2
from . import facade_f2
from . import hiring_money
# RFIT F3 (REC-032): staff emails in the reader's language, beside the candidate ones.
from . import staff_i18n_f3
from . import staff_mail_f3
# OPENROLE P1: the guided "Open a role" screen — after every earlier override
# of the role (countries_f2, signoff_advisory, requests_p3) it calls.
from . import role_studio
# RFIT F1 (RF-D1): the one lock. LAST, so its `hr.applicant.write` runs first.
from . import interview_lock
from . import role_reach
from . import email_log
from . import same_person, application_merge
from . import careers_look
