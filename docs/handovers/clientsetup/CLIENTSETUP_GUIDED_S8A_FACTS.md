# Stage 8a facts: Hiring (28), Learning (22), Reviews and goals (10) = 60 questions

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s5`, HEAD `b499d4520` (started on `ab7392965`; only two S6 documents changed in between). Nothing was run. Behaviour is read from code, not observed. Section 7 lists what is not verified.

**File short names**

| Short | File |
|---|---|
| SA / PK / TPK / LPK / AP / RV / QE | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `time_packs.py` / `leave_packs.py` / `approval_people.py` / `review.py` / `question_editor.py` |
| MQ / QX | `pb_client_setup/data/` `more_questions.xml` / `questions.xml` |
| F2 / F3 / F4 / F5 / F6 / F7 | `pb_hiring/models/` `facade_f2.py` / `facade_p3.py` / `facade_p4.py` / `facade_p5.py` / `facade_p6.py` / `facade_p7.py` |
| BP1 / AUT / PRIV / HC / PBH / JRN / RST | `pb_hiring/models/` `board_p1.py` / `automation_p8.py` / `privacy_p4.py` / `hiring_common.py` / `pb_hiring.py` / `journey.py` / `role_studio.py` |
| OV6 / REQR / REQM / ALWT / TC | `pb_training/models/` `overview_l6.py` / `pb_training_required.py` / `requirement.py` / `allowance.py` / `training_common.py` |
| CYC / GREV / RFF / REN | `pb_goals/models/cycle.py` / `pb_goals/models/review.py` / `pb_review_forms/models/facade.py` / `pb_review_forms/models/review_entry.py` |
| WALLC / WALLM | `pb_me_portal_comm/controllers/wall.py` / `pb_me_portal_comm/models/wall.py` |
| LISTJS / WSJS / HOMES / HUBJS | `pb_settings/static/src/js/` `settings_inplace.js` / `workspace_settings.js` / `settings_homes.js` / `settings_hub.js` |

**Words.** *Whole site* = the setting is one value for the whole database, so every company on it shares it. *Talent lead* = `pb_hiring.group_hiring_manager`; *head of hiring* = `pb_hiring.group_hiring_admin`.

## 0. Common facts
### 0.1 Old adapters in use today
| | HI-01 `HiringPeople` SA:722 | TA-05 `ReviewWeights` SA:772 | LE-11, LE-12, LE-13 `Learning` SA:804 |
|---|---|---|---|
| Writes | `country_add` F2:290, then `country_save` F2:327 for recruiter, lead, standin, away | `pb.review.forms.studio_save` RFF:236 | `pb.training.settings_set` OV6:303 |
| Reads the answer as | Five text cells. People by exact name or login. Dates as `2027-04-01 / 2027-04-10` | Three rows named Goals, Skills, Questions (en, vi, id) that add to 100 | LE-11 a bare whole number. LE-12 yes, yes, number. LE-13 yes, Weekly or Monthly, email |
| Who may save | Talent lead or head of hiring PBH:136 | HR lead for goals `pb_goals.group_goals_manager` | Head of training, or any administrator (`_is_admin`) OV6:206 |
| Wrong today | No read-back, undo or ticks. New country and people saved before anybody confirms the match. Refuses a switched-off country instead of bringing it back | Needs exactly one goal year that is not closed. **Creates a review form if none exists, and nothing can delete it.** Refuses a published form although the real rule is "locked after the first review is sent in" | **Changes the whole site and does not say so.** LE-11 accepts only a bare number, so "Up to 50" is refused |

The other 55 have no adapter (`MORE` SA:830). They show "Check by hand" and a link (`_review_kind` returns `manual` RV:451). TA-06 offers three choices (QE:8) that do not match the real setting (1.3).

### 0.2 Facts that affect every pack here
1. **`pb_client_setup` depends on none of these modules** (`__manifest__.py` `depends`). Every pack must check that its model exists.
2. **A platform administrator alone cannot save hiring settings.** `_can_write` PBH:96 deliberately has no administrator fallback. The same is true for reviews (`_require_lead`) and country course packs (`_can_manage` REQR:72). Only the two built-in administrator accounts hold these rights (`pb_hiring_security.xml:66`, `pb_goals_security.xml:67`, `pb_training_security.xml:62`). The pack's `save_access` must say which role is missing, before the person fills anything in.
3. **Many hiring and all learning switches are whole site** (`ir.config_parameter`). Show "Every company here uses this" and use the shared-row hold as in stage 2.
4. **No approval route is needed to save any setting here.** The "waiting for approval" gap (S5 facts 0.4) does not matter.
5. The three areas are off by default (`areas.xml:58, 66, 74`) and none is in the sign-off list (`checks.py`).
6. AP-20 is already retired into HI-01, and AP-21 into AP-23. Approval questions belong to stage 3: AP-03, AP-18, AP-19, AP-22, AP-23, AP-36, AP-43, AP-59, AP-60, AP-61, AP-65.

## 1. The real settings
### 1.1 Hiring
All facade services are called as `pb.hiring.act(verb, payload)` PBH:614 and check `_require_write` (talent lead or head). **None of them sends mail or publishes at the moment of saving, unless the table says so.** Most change what is sent later.

| Setting | Model, fields, limits | Service | Scope | Later effect |
|---|---|---|---|---|
| **Country line** | `pb.hiring.country.rule`: recruiter (required), talent lead, stand-in, away dates, "Told when a request is over budget", "Signs offers for the company", stage set, time zone. One per country, one "All other countries" | `country_add` F2:290, `country_save` F2:327 (returns `before`), `country_remove` F2:419 (switches off), `country_restore` F2:427. Read `get_countries` F2:195 | Company | New roles and cover route to these people. Existing roles keep their recruiter. An archived line comes back with its earlier people |
| **Standard steps** | `pb.hiring.stage.preset`, Standard set per company. Only "open" stages can be ticked | `preset_save` BP1:1399 with the Standard's id and `stage_ids` | Company. **The steps themselves (names, order, meaning) are whole site** (BP1:1352-1375) | New roles only |
| **Told over budget** | `res.company.pb_budget_flag_user_ids` | `set_budget_people` F3:555. Drops people without a full login silently; does not check they belong to the company | Company | Tells people; blocks nothing. The hiring manager's own manager is **always** added (`requests_p3.py:1163`), and so is the country line's list (`countries_f2.py:191`). Nobody named: the head of hiring gets a to-do |
| **Extra request approver** | `res.company.pb_mr_approver_id` | `set_mr_approver` F3:571 | Company | Second step after the Head of HR. **On any route step called "their manager" this person replaces the manager** (JRN:557) |
| **Hiring switches** | `candidate_mail` on, `line_managers_move` off, `interview_lock` on, `signoff_advisory` off, `note_sharing` on (BP1:97) | `set_switch` BP1:1477 | Whole site | `candidate_mail` stops candidate mail. **`signoff_advisory` on means approvals are recorded but never hold an offer**, which cancels AP-22 |
| **Automatic messages** | 16 built-ins AUT:121. Can be switched: received, reminders, opinions, papers_remind, check, offer, finalists, week_before, joined, assigned, referral, announce, shared. Always on: invite, papers_in, agency | `builtin_switch` AUT:975 | Whole site | All on except `announce`. **`announce` on emails every colleague with a login whenever a role opens to referrals** |
| **Own rules** | `pb.hiring.automation.rule` | `rule_save` AUT:929. A new rule is **on at once** | Company | May email candidates. Leave to the implementer |
| **When papers are asked for** | "When the offer is drafted" / "When the background check is clear" (default) / "When the candidate accepts the offer" HC:205 | `set_docreq_trigger` F3:584. **Returns no old value**; the pack must read it first | Whole site | Emails candidates at that moment |
| **First day** | Place, what to bring (500 characters each); send the joining invitation by itself (on) | `pb.joining.board.settings(vals)` `pb_joining/models/board_review.py:378`. HR right, not hiring right | Text per company; the switch whole site | The switch decides whether a joiner is emailed as soon as the offer is signed |
| **Before they join list** | `pb.hiring.prejoin.template`: title 200, kind (Buddy, Laptop, Meet the team, To-do), who (Recruiter, Hiring manager, The new joiner, HR), days −120 to 30 | `prejoin_tpl_add` F6:628, `_save` F6:609 (returns `before`), `_remove` F6:643 (switches off), `_restore` F6:648, `_reorder` F6:653 | Company, but `_tpl` F6:600 **does not check the company** | New signed offers only. A line owned by the new joiner may message them |
| **Channels** | `pb.hiring.channel`: name 80, note 300, on or off, every country or some, contact email (boards and networks only) | `p7_channel_save` F7:438, `p7_channel_country` F7:460 (with `restore`), `p7_channel_add` F7:492 (**cannot be removed, only switched off**) | Company | Nothing is posted. Posting is per role |
| **Email adverts to boards** | Switch, off | `p7_platform_mail` F7:513 | Whole site | Off: never emailed. Leave out |
| **Agency waiting time** | 1 to 36 months | `p7_cooling` F7:520 (returns `before`) | Whole site | Refuses agencies only |
| **Keeping applicant details** | Per country `pb.hiring.retention.rule`: months 1 to 120, "Anonymise" (default) or "Delete", note. Company figure for other countries, 12 | `retention_rule_save` F4:1281 (update by id has **no company check**), `_delete` F4:1309, `retention_fallback` F4:1320 | Company | **Every applicant's date is worked out again at once** (PRIV:289). The nightly clean-up (`retention_switch` F4:1333) is whole site and ships off. On, it removes everybody past the date **for good**; people with an open, live or signed offer are kept |
| **Who sees what** | `pb.hiring.visibility.policy`: step × manager, panel or group × 8 parts | Only `visibility_recommended` F2:471 and `visibility_undo` F2:481. Rows are edited in the list | Company | A rule replaces what recruiters shared by hand |
| **Background checks, joiner papers, scoring lines** | `pb.hiring.bgv.template`, `pb.hiring.doc.template`, `pb.hiring.criterion` | **None** (lists LISTJS:105-107). Write: head of hiring or administrator | Shipped rows have no company, so every company shares them. **No country field** | A required check stops an offer being drafted; a required paper stops it being sent |
| **Score sheets, forms, emails, careers page** | F5:531-650; `forms_p2.py:1109-1340`; `comms_p8.py:498` (`email_test` :601 **sends**) | Exist | Company | Content, not a setup value. A form is **live on the careers page as soon as it is saved** |
| **Pause hiring** | Company, team or role, with a reason | `pb.org.structure.set_pause` `org_board.py:735` | As chosen | Acts **now**: stops new requests, publishing and applications. Who may do it is fixed: talent lead, HR manager, administrator (`org_common.py:58`) |
| **Outside services** | `pb.hiring.connection`: DocuSign, Documenso, CV reading, Google, Microsoft, WhatsApp, email | `connection_save`, `connection_check`, `connection_enable` (`connections.py:185-233`) | Company | Holds secret keys. Never ask a client for these |
| **Offer cost** | `pb.hiring.cost.profile` (`offer_cost.py:14`): pay scheme, pay item and other values stored as code text | Form only | Company | Needs a built pay scheme |

**Numbers with no screen and no service** (HC:28-130, `data/hiring_params.xml`, `pb_joining/models/joining.py:79`): job description reminder 3 days, recruiter reminder 3, request passed on after 3, role standing still 14, feedback due 24 working hours, chase every 24 hours for 14 days, urgent after 0 hours, interview length 45 and phone 30 minutes, papers due in 2 working days and reminded daily, "still joining?" 7 days before, joining reminders every 3 days up to 4, applicant data in the joining link erased after 30 days. These are OP-01, OP-03, OP-06 and most of OP-05.

Screens: Hiring › Settings "Countries" (`hiring/hiring_rules`), "Hiring set-up" (`hiring/hiring_setup`; cards Who does what, Stages, Before they join, Channels, Consent & retention, Automation), and three lists (WSJS:30).

### 1.2 Learning
| Setting | Detail |
|---|---|
| **Learning switches** | `pb.training.settings_get()` / `settings_set(values)` OV6:284, :303. Keys and limits OV6:51-65: `report_pack` off; `report_pack_period` weekly or monthly; `report_pack_email` (up to the mail limit); `reminders` on; `manager_days` 0-60 (2); `hr_days` 0-90 (5); `cert_reminders` on; `renew_before` 0-365 (60); `enforce_cap` 0-10000 (500); `feedback_on` on; `followup_on` on; `followup_days` 1-365 (30); `day1` off. Checks everything before it writes anything, and part of the list may be sent. **Whole site.** Saving sends nothing; the switches decide what goes out later |
| **Fixed timings** | Learner reminders: 3, 1 and 0 days before, then every 3 days. Certificates: 60, 30, 7 and 0 days before; manager from 14 days before. **Certificate reminders stop when `reminders` is off** |
| **Second save path** | `save_required_settings` REQR:946 writes `renew_before`, `enforce_cap` and `day1` too, with a different right, and silently trims the numbers |
| **Country course packs** | Vietnam safety groups, India harassment-awareness, Indonesia licences and K3 induction, Singapore training hours (REQM:71). `switch_pack(cc, on)` REQR:961. Per company. On: rules are copied and **assign nothing by themselves**; rules marked as not verified arrive switched off. Off: rules are put away and come back exactly. No mail. Right: training manager |
| **Training rules** | `save_requirement` REQR:525 needs a course that exists. **No "extra time" and no headcount in the drawer.** The headcount fields (REQM:220) only report a shortage; they do not check a shift |
| **Training allowance** | `pb.training.allowance` ALWT:32: year, everybody or one person, amount, currency, note. **No service.** By payment date; ends 31 December. Going over is refused; the switch that allows it (`P_CLAIM_OVER`, TC:47) has **no screen** |
| **No screen, no service** | Usual due days 14 (TC:41), manager warning 14 (TC:63), completion email off (TC:31), remove from course after a failed test off (TC:32), course web pages for staff only, on (TC:30) |
| **Help inside Payobook** | `learn.settings.set_switch('guide', on)` `pb_learn/models/learn_settings.py:142`. Shows the Guide panel and field help. Whole site, administrator. **The same service also switches things that send words or voice outside the server** (`compose`, `voice`) and one that keeps people's questions (`collect`). Never touch those here |

Screen: Learning › Settings (cards "Country packs", "Day one", "Reminders", "Feedback", "Report pack", WSJS:41).

### 1.3 Reviews, goals, recognition
| Setting | Detail |
|---|---|
| **Goal year** | `pb.goal.cycle` CYC:35: name, from, to (after from), half-way (inside; "Nothing happens on it yet"), days to write goals (1 or more, 14), status. **No service** (list LISTJS:816). Only one open per company (CYC:137). `open_for_everyone` CYC:238 **makes goal sheets and emails everybody**. There is no deadline for the manager to agree |
| **Goal templates** | `pb.goal.template`: a starting point people may copy. **Not put on new sheets.** List only |
| **Score names** | `pb.goal.band` GREV:432: name, from, up to, meaning, colour, goal year, company. Shipped and **shared by every company**: Outstanding 4.5, Strong 3.5, Solid 2.5, Needs attention 0. Scale is fixed at 0 to 5. Only "from" counts. No service, and **no Payobook button opens the list** (`action_pb_goal_band` has no reference in any screen) |
| **How bands are chosen** | A goal year's own bands replace all others. Without them, the shared and the company's bands are **mixed together** (GREV:243). So company rows added next to the shipped ones give two sets of names. Only bands tied to one goal year are safe |
| **Review form** | `pb.review.forms.studio_save(cycle_id, vals)` RFF:236. Shares are whole numbers 0 to 100 (70, 30, 0); **100 in total is only checked when publishing**. `skills` or `questions` in the payload **delete the lines left out**, so a pack must send only the shares. After the first review is sent in, only the "when shown" choice can change |
| **When a review is shown** | Two choices only: "As soon as the manager finishes" (default) and "From a date HR chooses" with a date (required to publish). **HR finishing is not a choice.** A date of today or earlier shares every finished review at the next daily run: note, PDF in the person's documents, no email (REN:246, :272). Never call `studio_show_now` RFF:378 |
| **Company values** | `pb.company.value`: name, short sentence, more, icon (a code name), colour, order, on, company. **No service** (list opened from the Praise board, `rnr_board.js:603`). Recognition rights |
| **Recognition quarter** | `pb.rnr.cycle`: name, from, to, status. Made by `ensure_current_cycle`. Not a setting |
| **Recognition emails** | Birthday and anniversary, monthly board, manager's week, thanks: all off, **no screen and no service**. On, some email the whole company |
| **Birthdays on the wall** | `res.company.wall_birthdays` and `wall_anniversaries` WALLM:382, both on. **Each person must also agree** on their own page (both off for everyone; WALLC:158). The only save is a web route, `/my/wall/preferences` with `hr` WALLC:192; it needs `pb_hr_comm.group_comm_user`. No year of birth is shown |
| **Growth plans** | `pb.pip.template`: name, 1 to 26 weeks (6), how often to meet, coaching note, focus areas. No service (list from the Growth plans board). A length outside 1 to 26 gives a **crash message**, not a sentence (`pip_template.py:54` raises `ValueError`) |
| **Survey questions** | `pb.voice.library`, list in Talent › Settings. Sending a survey is done elsewhere |
| **Pay review link** | Pay reviews read the review result (`test_review_forms.py:491, 545`). Changing shares changes the score used for pay |

## 2. All 60 questions
Line = the `<record>` line. A maps cleanly to a setting with a save service. B maps, but has no service or belongs to a guided screen. C overlaps another question. D has no simple setting. E is content.

### 2.1 Hiring (28)
| Key | Line | Question (short) | Shape; hint | V | Setting, and what is honest |
|---|---|---|---|---|---|
| HI-01 | QX:1832 | Who looks after hiring per country | list; Country, Recruiter, Lead, Stand-in, Dates | **A** | Country line. Add signer and people told over budget only if wanted |
| HI-13 | MQ:1002 | Who is told over budget | path | **A** | `set_budget_people`. Telling only. "Wait for the decision" is AP-22 or AP-23 |
| HI-16 | MQ:1040 | Steps between offer and start | list; Task, Person responsible, Days | **A** | Before they join list. Best fit in this stage |
| HI-17 | MQ:1053 | How long to keep applicants | rules; Country, Months, How to remove, Approved notice | **A** | Retention months, way to remove, note. Highest risk (4.3) |
| OP-02 | MQ:1998 | Who may move, share notes, finish without scores | rules; Role, Move, Share notes, Missing scores, Who signs off | **A** | Three switches: managers may move people on their own roles; private notes may be shared; a candidate cannot move forward until somebody says how the last interview went. "Who signs off" = AP-22 |
| OP-07 | MQ:2071 | When an agency may send someone again | rules; Months, Channel, Who | **A** | Months only |
| HI-07 | MQ:920 | Where to advertise | list; Channel, Countries, Contact, Posting rules | **A** | Channels on or off, and countries. Contact and rules per role stay a note |
| HI-02 | MQ:850 | Steps a candidate goes through | list; Job, Steps, People | **A** (part) | Tick which steps the Standard uses. New names, order and people per job: no |
| HI-15 | MQ:1022 | What happens automatically | rules; eight cells | **A** (part) | On or off for the listed messages. Own rules and timings: no |
| OP-05 | MQ:2044 | When to ask for papers | rules; five cells | **A** (part) | Moment, first-day place and what to bring, send the invitation by itself. Days: D |
| HI-08 | MQ:934 | Which details each person sees | rules; Role, Stage, Visible, Hidden | **B** | Only "Use the recommended set" is safe, and it can be undone. Rows by hand: the implementer |
| HI-09 | MQ:948 | Checks before an offer | list; Country, Check, Required, Proof | **B** | Shared list, no country, no service |
| HI-10 | MQ:962 | Papers from joiners | list; Document, Required, Instructions, Order | **B** | Same as HI-09 |
| HI-19 | MQ:1082 | Who approves a new role | path | **C** | AP-23. The extra approver changes the same decision |
| OP-04 | MQ:2029 | Which messages go to whom | rules; five cells | **C** | HI-14 (wording) and HI-15 (switches) |
| HI-12 | MQ:986 | Estimating offer cost | rules; six cells | **D** | Cost profile form; needs a built pay scheme |
| HI-18 | MQ:1067 | Calendar, signing and job board services | list; five cells | **D** | Connections; secret keys |
| NS-11 | MQ:1845 | Careers page, surveys, reading résumés | list; three cells | **D** | Installs modules (`hr_recruitment/models/res_config_settings.py:9-11`). Careers page already exists; reading résumés is a connection |
| OP-01 | MQ:1984 | When to chase | rules; four cells | **D** | Fixed numbers, no screen |
| OP-03 | MQ:2013 | Interview reminders and chasing | rules; six cells | **D** | Fixed numbers. On or off is HI-15 |
| OP-06 | MQ:2059 | Joining question not answered | rules; Time, Person | **D** | Nothing passes a question on. Not found anywhere |
| OP-08 | MQ:2084 | Pausing hiring | rules; Where, Who, Reason | **D** | Who may pause is fixed. The button pauses now; not a setup value |
| HI-03 | MQ:863 | Interviews per role | list; five cells | **E** | Interview plan in a role template (`_write_preset_plan` RST:1923, no direct service). Needs score sheets first |
| HI-04 | MQ:878 | What interviewers score | list; five cells | **E** | Score sheets. **No weight and no pass score** |
| HI-05 | MQ:893 | What applicants tell you | list; seven cells | **E** | Application form; live at once |
| HI-06 | MQ:910 | Company and job words | file | **E** | Careers page editor; public |
| HI-11 | MQ:976 | Offer words and signer | file | **E** | Letter template. Signer = HI-01 "Signs offers for the company" |
| HI-14 | MQ:1012 | Emails to candidates and interviewers | file | **E** | Hiring › Settings › Emails |

**Count: A 10, B 3, C 2, D 7, E 6 = 28.**

### 2.2 Learning (22)
| Key | Line | Question (short) | Shape; hint | V | Setting, and what is honest |
|---|---|---|---|---|---|
| LE-09 | MQ:1354 | Reminders for unfinished courses | rules; On, Learner, Manager, HR | **A** | `reminders`, `manager_days`, `hr_days`. Learner days are fixed |
| LE-10 | MQ:1368 | Warning before a certificate ends | rules; four cells | **A** | `cert_reminders`, `renew_before`. Days for the notice are fixed |
| LE-11 | MQ:1382 | Most courses assigned in a morning | words | **A** | `enforce_cap`, 0 to 10,000 |
| LE-12 | MQ:1392 | Feedback from learner and manager | rules; three cells | **A** | `feedback_on`, `followup_on`, `followup_days` |
| LE-13 | MQ:1405 | Training report | rules; Send, How often, Who | **A** | `report_pack`, `report_pack_period`, `report_pack_email` |
| LE-01 | MQ:1235 | Country course packs | list; six cells | **A** (part) | Pack on or off. Who takes each course is set per rule afterwards |
| LE-16 | MQ:1447 | Help inside Payobook | list; Team, Guide, When | **A** (part) | Guide on or off, for everyone |
| LE-05 | MQ:1295 | Courses on day one | list; four cells | **B** | `day1` switch has a service; the course rows need courses that exist |
| LE-14 | MQ:1418 | Limit for outside training | list; five cells | **B** | Allowance. Needs a small service, same as EX-02 (S7 facts 1.3) |
| OP-10 | MQ:2109 | Usual deadline and manager warning | rules; two cells | **C** | LE-03 and LE-10. Both numbers have no screen |
| LE-02 | MQ:1251 | What counts as proof | rules | **D** | Per training rule |
| LE-03 | MQ:1266 | Due and renewal | rules | **D** | Per training rule. No "extra time" on the screen |
| LE-04 | MQ:1281 | Minimum trained people on duty | rules | **D** | Reports a shortage per site; never checks a shift |
| LE-07 | MQ:1324 | Repeating courses | rules | **D** | Schedule form; needs a course |
| LE-08 | MQ:1339 | Who may assign and record | list | **D** | Settings › Roles |
| NS-18 | MQ:1902 | Features on the public site | list | **D** | Original site settings |
| NS-29 | MQ:1971 | Payments for courses | list | **D** | Payment provider; keys and finance |
| OP-09 | MQ:2097 | Completion email, failed test | list | **D** | No screen |
| OP-11 | MQ:2121 | Claim more than the allowance | choice | **D** | Switch exists, no screen. Who approves = AP-59 |
| OP-12 | MQ:2131 | Course pages for staff only | choice | **D** | Switch exists, no screen. Off **shows course pages to the public** |
| LE-06 | MQ:1309 | Courses that belong together | list | **E** | Learning path (`save_path`); needs courses |
| LE-15 | MQ:1433 | Tests and questions | list | **E** | Test content |

**Count: A 7, B 2, C 1, D 10, E 2 = 22.**

### 2.3 Reviews and goals (10)
| Key | Line | Question (short) | Shape; hint | V | Setting, and what is honest |
|---|---|---|---|---|---|
| TA-05 | MQ:1155 | Share of goals, skills and questions | rules; Part, Percentage | **A** | Three numbers, 100 in total. Team feedback is not a part |
| TA-06 | MQ:1167 | When a person sees the review | choice | **A** | Two choices, not three |
| TA-01 | MQ:1092 | Goal year and days to write goals | list; five cells | **B** | Goal year. Needs a small service; must never open or email |
| TA-10 | MQ:1222 | Birthdays on the staff wall | list; three cells | **B** | Two switches. Move the web route's save into a method |
| TA-03 | MQ:1123 | Score names | rules; five cells | **B** | Bands for one goal year only. Scale fixed at 0 to 5 |
| TA-09 | MQ:1206 | Values and recognition periods | list; six cells | **B** | Values list. Periods are quarters made by the product |
| TA-02 | MQ:1107 | Goals to start with | list; six cells | **B** | Templates people may copy |
| TA-07 | MQ:1177 | Improvement plan contents | list; four cells | **B** | Growth plan templates |
| TA-04 | MQ:1138 | Review questions | list; seven cells | **E** | Review form studio; replaces all lines |
| TA-08 | MQ:1191 | Survey questions | list; five cells | **E** | Question library |

**Count: A 2, B 6, C 0, D 0, E 2 = 10.** Total: **A 19, B 11, C 3, D 17, E 10 = 60.**

## 3. Pack patterns
| | P1 Values | P2 Country people | P3 Named rows | P4 On or off rows |
|---|---|---|---|---|
| Questions | LE-09 to LE-13, LE-16, OP-02, OP-07, OP-05, TA-05, TA-06, HI-13 (people), TA-10 | HI-01, HI-17 | HI-16; TA-01, LE-14 if the services are added | LE-01, HI-15, HI-07, HI-02 |
| Base | `CompanyValues` TPK:524, with a save hook for each service | `LeaveKindPack` LPK:149 table + `ApprovalPeople` AP:15 people picker | `Shifts` PK:635 | `CompanyValues` with one field per row, or the `LeaveKindPack` table |
| Snapshot | Every value the service writes, read first (`set_docreq_trigger` and the switches return none) | Line id, whether new, each old field; retention row id or "none" | Id, old values, order, ids made | State per row; for channels, `{every, ids}` |
| Undo | Save the old value again | Old values back. New country: `country_remove` (it stays put away). Retention rule made by us: `retention_rule_delete` | Old values back; rows we made are put away | Old state back; `p7_channel_country` with `restore` |
| Refuse undo | Someone changed the value since | A role took a recruiter from the line since; the clean-up has run since | An offer signed since uses the list: say it keeps its copy | Pack rules changed since |
| Fixed cells | Learner reminder days; "HR finishing" | Switched-off country: offer "Bring it back" | Four shipped lines keep their kind | Always-on messages; steps shared by other companies cannot be renamed |

**Asked later**

| When | Which |
|---|---|
| Area off | All |
| Module missing | Each pack; say "Hiring is not switched on here" |
| No hiring country yet | HI-17 per country, HI-07 per country. The company figure and HI-13 do not need one |
| No goal year that is not closed | TA-05, TA-06, TA-03. Several: ask which one (today it refuses) |
| No review form yet | TA-05, TA-06. Saving creates a draft form; the undo cannot delete it. Better: say "Start the review form in Talent first", or accept that an empty draft stays and say so |
| Company country has no pack | LE-01: show only packs for countries where the company has staff, and offer the rest as "Other" |
| No staff with a full login | HI-01, HI-13: "First give this person a login" |

**Ticks** (enforced on the server; keep the row out of "save all")

| Pack | Tick |
|---|---|
| Any whole-site value, more than one company | "Every company here uses this." |
| HI-01 | "New roles in this country go to this recruiter. Roles that are open now stay where they are." |
| HI-13 | "These people are told. Nothing waits for them." |
| HI-17 | With real counts from `get_retention_preview` F4:1219: "N applicants are past the new date." If the clean-up is on: "Their details are removed tonight and cannot be brought back." "Delete" needs its own tick |
| HI-16 | "People who sign an offer from now on get this list. The new joiner may get a message for their lines." |
| HI-15, OP-05 | One tick for each message that starts being sent: "Candidates will get this email." Colleague referral email: "Every colleague with a login gets an email each time." |
| OP-02 | "Managers can move people on their own roles." Do not offer `signoff_advisory` |
| HI-02 | "New roles use these steps. Roles that are open now keep theirs." |
| LE-09 to LE-13 | "People get these emails from tomorrow." Report: show each address. Raising LE-11: "Up to N courses may be assigned in one morning" |
| LE-01 | "Rules are added and assign nobody yet. Check each rule before you switch on Assign it by itself." |
| TA-05 | "This changes the score that pay reviews read." |
| TA-06 | Date today or earlier: "N finished reviews are shown to people tonight." |
| TA-10 | "Only people who agreed are shown." |

**Does saving send or publish?** No pack above emails or publishes when it is saved. These must never be called from a pack: `open_for_everyone` CYC:238, `studio_show_now` RFF:378, `studio_publish` RFF:315, `retention_run` F4:1342, `retention_switch` F4:1333, `email_test`, `rules_run_waiting` AUT:986, `p7_platform_mail`, the report "send test", `set_pause`, any form or careers page save.

**Services to add** (each checks the caller's own rights, validates, returns plain rows)

| Module | Service | Must do |
|---|---|---|
| `pb_me_portal_comm` | Read and save the two wall switches | Move the body of WALLC:192 into a method; the route calls it. Smallest and safest |
| `pb_goals` | Save and undo one goal year in draft | Name, dates, half-way, days. Never change status. Refuse a year with goal sheets. Undo: put a year we made away, or delete it only with no sheets |
| `pb_training` | Save and undo the everybody allowance for one year | Copy the S7 yearly limit service: find a switched-off row first, company currency only |
| `pb_goals` (optional) | Bands for one goal year | Replace all bands of that year together; start at 0; no gaps or repeats |

`F6._tpl`, `retention_rule_save` and `preset_save` do not check the company when given an id. The pack must check it, or better, fix the three services (small).

## 4. Traps
### 4.1 Wording that promises too much
| Key | Says | Truth |
|---|---|---|
| HI-01 | "The regional hiring lead covers" | Cover lasts between two dates, by one named person |
| HI-02 | "roles with a different path", "People involved" | Steps only; different paths are templates by team or country |
| HI-04 | "Weight", "score needed to continue" | Neither exists |
| HI-07 | "who publishes or removes each advert" | No such setting |
| HI-09 | "checks for each type of job", "Country" | One list for all jobs, shared |
| HI-13 | "wait for the hiring director's decision" | Telling never waits |
| HI-15 | "after two workdays … after four" | Times are fixed |
| HI-17 | "12 months after the final decision", "who approves exceptions" | Counted from the day the person agreed to the notice, or applied. No approval of exceptions |
| HI-19 | "Finance checks the cost" | Finance is not on the default route |
| OP-02 | "all scores are due before the final decision" | The lock (`interview_lock.py:2-13`) asks only for the interview's outcome (attended or not), not for scores. A rejection is never held |
| OP-06 | Whole question | No such feature |
| OP-08 | "Site managers can ask for a pause" | No request step |
| LE-01 | "Office staff take the general induction course" | Packs hold country rules, not office courses |
| LE-04 | "Each evening shift" | Per site, not per shift |
| LE-09 | "two days before the deadline" | 3, 1 and 0 days, fixed |
| LE-10 | "Email 60 days before" | Correct only because 60 is one of the fixed days |
| LE-14 | "with manager approval" | Over the allowance is refused; approval is AP-59 |
| LE-16 | "Give new payroll staff a short guide" | One switch for everyone |
| TA-01 | "managers agree them by 15 May" | No such deadline |
| TA-02 | "All shift leads start with a safety goal" | People choose to copy a template |
| TA-05 | "10% team feedback" | Goals, skills and values, rated questions |
| TA-06 | "after the manager and HR finish"; choices in QE:8 | Two choices only. Old `complete` → manager_done, `release` → ask again, `date` → date needed |
| TA-09 | "Nominations close on the last Friday" | Quarters only; no closing day |

### 4.2 Wrong review links
| Keys | Goes to now (RV:131-133) | Should go to |
|---|---|---|
| All HI | Settings with `pb_lens: 'hiring'`. While the Hiring menu is installed, main Settings leaves its cards out (HOMES:41, HUBJS `_arrivalGroup` :537), so it opens the last page used | `pb_hiring.action_pb_hiring_hub`, `{'pb_lens': 'workspace_settings'}`. HI-01: `pb_hiring.action_pb_hiring_countries` |
| All TA | Same, `reviews` | `pb_talent_hub.action_pb_talent_hub`, same context. TA-01: `pb_goals.action_pb_goal_cycle`; TA-02: `pb_goals.action_pb_goal_template`; TA-07: `pb_pip.action_pb_pip_template`; TA-09: `pb_rnr.action_pb_company_value`; TA-08: `pb_voice.action_pb_voice_library`; TA-03: `pb_goals.action_pb_goal_band` |
| All LE | Same, `learning` | `pb_learning_hub.action_pb_learning_hub`, same context. LE-08: `biz_access.action_pb_access_board` |
| OP-01 to OP-08, OP-09 to OP-12, NS-11, NS-18, NS-29 | Settings home; no rule | The hiring or learning hub above |
| HI-19, OP-11 | Settings home | Settings › Approvals |

`_setting_names` (RV:81) has no HI, TA or LE names. Add one for each pack.

### 4.3 Highest risk
1. **HI-17 can remove applicant details for good.** Shorter months plus the clean-up switched on means the next night. No undo for people already removed.
2. **Whole-site switches.** LE-11 to LE-13 already change every company without saying so.
3. **OP-02 `signoff_advisory`** quietly cancels the offer approval set in stage 3.
4. **Extra request approver** replaces "their manager" on the route (JRN:557). Do not offer it here; HI-19 goes to AP-23.
5. **Goal year "open for everyone"** emails the whole company. TA-01 stops at draft.
6. **TA-05 creates a form that cannot be removed**, and changes scores used for pay.
7. **TA-03 company bands** mix with the shipped ones.
8. **Rights.** A client administrator without the talent lead role cannot save any hiring answer.

### 4.4 The same fact in two places
| Fact | Places |
|---|---|
| Months to keep applicants | HI-17; the country line's "months" field (writes the same rule); the company figure |
| Told over budget | HI-13 company list; the country line's list; the manager's manager, always |
| Who approves a new role | HI-19; AP-23; the extra approver |
| Offer signer | HI-11; the country line; the cost profile's signer (this one wins, `test_rfit_f2.py:264`) |
| Certificates and first assignment cap | LE-10, LE-11; the second save path REQR:946 |
| Certificate warning to managers | LE-10; OP-10 |
| Yearly training money | LE-14; EX-02 expense limits (Travel and claims) |
| Birthdays | TA-10 wall; the recognition emails, which have no screen |
| Hiring messages | HI-14, HI-15, OP-04, OP-03 |

### 4.5 Names and personal data
- **Product name:** no user-visible use of the original product name found in PY, XML or JS of the modules read here; in `i18n` only in file headers and comments. NS-11 and NS-18 lead to original settings pages, which are not for a client administrator.
- **Customer name:** `pb_hiring/data/journey_content.json` ships one customer's careers page text and `journey.py:826` uses it for one database by name. Not shown to other clients. Two hiring updates also hold one customer's sign-in address (`migrations/19.0.2.25.0`). Not changed here; raise separately, because the repository is public.
- **Personal data:** HI-01, HI-13 and LE-13 answers hold staff names and work emails. Pick people from the staff list, store ids, and keep them out of the AI reading of answers, as `test_approval_people.py:651` does. HI-17 and TA-10 are about personal data, so say so in the help.
- **Hard words** to avoid on screen: preset, retention, anonymise, scorecard, K3, POSH, band.

## 5. Tests to copy
| Need | File |
|---|---|
| Value pack, ticks, undo, mismatch | `pb_client_setup/tests/test_time_packs.py:105` `round_trip` |
| Rows by name, undo removes only its own | `pb_client_setup/tests/test_packs.py:136` |
| Table rows, shared rows, stale undo | `pb_client_setup/tests/test_leave_packs.py:72, 126` |
| People picker, rights, HI-01 creates the first country | `pb_client_setup/tests/test_approval_people.py:134, 305, 588, 699` |
| Old TA-05, LE-11 to LE-13 answers | `pb_client_setup/tests/test_review.py:351` |
| Country lines: save, undo, other company, one per country, remove and bring back | `pb_hiring/tests/test_rfit_f2.py:96-190`; budget people :217; months on the same rule :300; recommended set :368 |
| Retention | `pb_hiring/tests/test_privacy_p4.py:361` |
| Before they join list | `pb_hiring/tests/test_joining_p6.py:551` |
| Channels by country | `pb_hiring/tests/test_channels_p7.py:413`; agency months :299 |
| Automatic messages on and off, always on | `pb_hiring/tests/test_comms_p8.py:346` |
| Papers moment, budget people, extra approver | `pb_hiring/tests/test_requests_p3.py:529, 582, 740` |
| Role templates | `pb_hiring/tests/test_role_studio_p2.py:113` |
| Learning switches: rights, round trip, bad number changes nothing, job obeys the switch | `pb_training/tests/test_l6.py:442, 456, 480, 495` |
| Country packs on, off and on again | `pb_training/tests/test_packs.py:33, 63` |
| Allowance | `pb_training/tests/test_claims.py:218-255` |
| Review form save, lock, date, straight away | `pb_review_forms/tests/test_review_forms.py:169, 187, 281, 308, 332, 395` |
| Bands | `pb_goals/tests/test_goals_year.py:627, 1129, 1140` |
| Pause (only if ever built) | `pb_org_structure/tests/test_org_structure.py:301` |

**Missing, to be written:** wall switches (no test today); a whole-site switch with two companies; `line_managers_move` through a pack; retention months shortened with the clean-up on; two goal years that are not closed.

## 6. Recommended split
| Order | Task | Contents | Risk |
|---|---|---|---|
| 1 | Clean-up | Links (4.2); wording (4.1); retire HI-19 into AP-23, OP-04 into HI-14 and HI-15, OP-10 into LE-10; OP-06 says Payobook does not do this yet; keep HI-12, HI-18, NS-11, NS-18, NS-29 for the implementer only; question bank, check scripts, translations, migration | Low |
| 2 | Learning values | LE-09 to LE-13 and LE-16 on `CompanyValues`, whole-site tick, one shared snapshot; remove `Learning` | Low |
| 3 | Hiring people | HI-01 (people picker, dates as two boxes, bring back a country) and HI-13; remove `HiringPeople` | Medium |
| 4 | Joining list | HI-16; OP-05 (moment, place, what to bring, invitation) | Low to medium |
| 5 | Review form | TA-05 (choose the goal year, whole numbers, 100 in total) and TA-06 (two choices); remove `ReviewWeights` | Medium |
| 6 | Small switches | OP-07, OP-02 without `signoff_advisory`, LE-01, TA-10 with its service | Low to medium |
| 7 | HI-17 | Months and way to remove, with real counts. Never the clean-up switch | High |
| 8 | If time allows | HI-15, HI-07, HI-02; then TA-01 and LE-14 with their services | Medium |
| 9 | Screens, translations, browser and phone checks | As stages 2 to 7 | Medium |

If time is short, stop after task 5 or 6. The other answers stay as notes with the right link.

**Leave out**

| What | Why |
|---|---|
| HI-08 rows, HI-09, HI-10 | Shared lists with no service, no country, and required lines that can block every offer |
| HI-03, HI-04, HI-05, HI-06, HI-11, HI-14, LE-06, LE-15, TA-04, TA-08 | Content. The studios do it well, and some go public at once |
| Own automation rules, all timing numbers (OP-01, OP-03, OP-06) | No screen, so an administrator could not check or change them later |
| OP-08 | Pausing is an action on a day, not a setup answer |
| OP-09, OP-11, OP-12 | No screen. OP-12 off shows course pages to the public |
| LE-02 to LE-05 rows, LE-07 | Need courses first |
| TA-02, TA-03, TA-07, TA-09 | Lists with no service; TA-07 also crashes on a wrong length |
| `signoff_advisory`, the extra request approver, the clean-up switch, emailing adverts, birthday emails | Dangerous or cancel another answer |

### Owner decisions
| # | Question | Recommendation |
|---|---|---|
| Q1 | Client administrators cannot save hiring answers unless they are also the talent lead. Give the role to whoever sets up, or let administrators save? | Give the role. Show "Ask for the talent lead role in Settings › Roles" at the top of the page |
| Q2 | Learning settings and some hiring switches are shared by every company on a site. Change them from one company's set-up? | Yes, with a tick that names the other companies |
| Q3 | Shorter keeping times can remove old applicants for good. Allow it in set-up? | Yes for the months, with the real count. The nightly clean-up stays a separate choice in Hiring settings |
| Q4 | Review dates: today a client can say "after HR finishes", which Payobook cannot do. Add it, or offer two choices? | Two choices now. Build "after HR" only if a client needs it |
| Q5 | Many hiring times are fixed, for example remind after 3 days. Add a small "Times" card in Hiring settings? | Yes, as its own later task. Then OP-01, OP-03 and OP-05 can be answered |
| Q6 | Should set-up create the goal year? | Yes, as a draft. HR opens it, because opening emails everybody |
| Q7 | Offer "approvals are recorded but do not hold an offer" in set-up? | No. It cancels the offer approval the client chose earlier |
| Q8 | Staff wall birthdays: on by default for the company, and each person must agree. Keep? | Keep, and say it clearly in TA-10 |

## 7. Not verified
- Nothing was run: no server, tests or screens.
- The `workspace_settings` link in 4.2 is read from code only, as in stage 7. It may not open one exact card.
- Which of the hiring, training, goals, review, recognition, growth plan, voice and wall modules are installed on each live site.
- Live values. Some sites may already have changed switches that this study calls "default".
- Whether changing TA-06 from a date to "as soon as the manager finishes" shows reviews that are already finished. The daily job only looks at the date choice.
- Whether over-budget telling is by email, to-do or both, for each person type.
- That no screen exists for the numbers in 1.1 and 1.2, for bands and for OP-06, rests on text searches.
- Only the English question text was read.
