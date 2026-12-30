# Stage 7 facts: the 10 claims and travel questions (EX-01 to EX-08, NS-09, NS-10)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s5`, HEAD `eb791e8a7`. Nothing was run. Behaviour is read from code, not observed. Section 7 lists what is not verified.

**File short names**

| Short | File |
|---|---|
| SA / PK / LPK / TPK / RV / QE / ACUR | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `leave_packs.py` / `time_packs.py` / `review.py` / `question_editor.py` / `approval_currency.py` |
| MQ / QX | `pb_client_setup/data/` `more_questions.xml` / `questions.xml` |
| ALW / ACHK | `pb_expense_allowance/models/` `allowance.py` / `checks.py` |
| PSET / PCLM / PSLIP | `pb_expense_payroll/models/` `pay_setup.py` / `expense_claim.py` / `hr_payslip.py` |
| MEX / CLAIM | `pb_me_expense/models/` `me_expense.py` / `expense_claim.py` |
| POL / TRIP / MTRIP | `pb_business_trip/models/pb_trip_policy.py` / `pb_business_trip/models/pb_business_trip.py` / `pb_me_trip/models/me_trip.py` |
| TEXP / TPAY | `pb_trip_expense_bridge/models/pb_trip_expense_bridge.py` / `pb_trip_payroll_bridge/models/hr_payslip.py` |
| INP / LISTJS / WSJS | `pb_settings/models/inplace_settings.py` / `pb_settings/static/src/js/settings_inplace.js` / `.../workspace_settings.js` |

**Words.** *Kind* = an expense category a claim can use (`product.product` with `can_be_expensed`). *Trip cost type* = `pb.trip.expense.category`. *Daily allowance row* = `pb.trip.policy`. *Claim* = `pb.expense.claim`, one or more receipts sent together.

## 0. Common facts
| | EX-03, EX-07 | The other eight |
|---|---|---|
| Adapter today | `ClaimPayment` SA:645, registered SA:831; EX-03 dropped if `allow_over` is missing SA:859 | None |
| Client sees | EX-07: two fixed choices QE:7. EX-03: plain Yes / No (the default choices) | Free-text cells from the hint lines; EX-08 the free path editor |
| Payload | `{choice, words}` | `{rows}` / path |
| Apply | `pb.settings.claims_pay_save` INP:349. No read-back, undo or ticks | None. Status `manual` with a link |
| Review | "Expenses › How claims are paid" | "Claims and travel" link (wrong, 4.2). EX-04 is always a to-do (RV:448) with "Ask the person checking claims to check the receipt amount by hand." (RV:431) |

**Other readers of these answers.** `cases.py:152-166` (EX-03 and EX-07 examples), `past.py:90-94` (EX-03 against past records), `ongoing.py:59-62`, `checks.py:61` (Expenses sign-off). They read the company fields, not the payload, so new packs do not break them. Keep the bank keys.

**`pb_client_setup` depends on none of the expense or trip modules** (`__manifest__.py`, `depends`). Every pack must check that its model exists. No setting here goes through an approval route, so the "waiting for approval" gap (S5 facts 0.4) does not matter.

## 1. The real settings
### 1.1 Two separate worlds: claims and trips
| | Claim | Trip |
|---|---|---|
| Employee picks from | Kinds (MEX:146) | Trip cost types (MTRIP:398) |
| Currency | Always the company currency (MEX:199, :274; CLAIM `currency_id`) | The daily allowance row's currency, else the company's (MTRIP:218) |
| Yearly limit | Yes | **No.** Trip expenses have no claim, and only receipts on a claim are counted (ALW:114-116) |
| Route | `expense` (AP-11) | `trip` (AP-62); advance settlement `tripadvance` (AP-63) |
| Receipt | **Always needed, any amount** (MEX:200; again at sending, CLAIM `_check_ready`). Can be tagged to an approved trip that ended in the last 60 days (MEX:39, :169) | Optional on a cost line. A line **with** a receipt becomes a draft expense for finance after approval; without one, nothing (TEXP:71-75) |

### 1.2 Kinds of expense (EX-01)
| Fact | Detail |
|---|---|
| Model | `product.product`: `name`, `can_be_expensed`, `company_id`, `standard_price`, `active` |
| Offered to staff | `can_be_expensed`, company empty or own, **and no cost price** (MEX:146-156). A priced kind, such as Mileage, is hidden from the employee page |
| Shipped | Meals, Travel & Accommodation, Mileage (cost 1.0, so hidden), Gifts, Communication, Expenses (`hr_expense/data/hr_expense_data.xml`); "Travel Expense" (`pb_trip_expense_bridge/data/product_data.xml`). All have no company, so they are **shared by every company** |
| "Who may claim", currency per kind | **No such settings.** Every employee sees every kind |
| Payobook screen | **None found.** Settings › Expenses has four cards and none lists kinds (WSJS:78-83). The yearly limit list only picks from them (LISTJS:780). The only screen is the original "Expense Categories" (`hr_expense.hr_expense_product`) |
| Save service | **None** |
| Danger | Deleting a kind deletes its yearly limits (`ondelete='cascade'` ALW:33). Switch off, never delete |

### 1.3 Yearly limit per kind (EX-02)
`pb.expense.allowance` ALW:22-49.

| Item | Fact |
|---|---|
| Fields | `year` 2000-2100, `product_id`, `employee_id` (empty = everybody), `amount` 0 or more, `currency_id` (default company's), `note` "Why this figure", `active`, `company_id` required |
| Meaning | One calendar year, by receipt date. A person's own row wins (ALW:91). 0 = nobody may claim it. No row = no check |
| **Year** | A limit is for **one year only**. There is no carry-over. On 1 January, with no row for the new year, claims stop being checked |
| No setting for | Per claim, per day or per month limits; a year that starts in another month; limits by grade or team |
| Unique | Company + year + kind + person (ALW:46). The everybody row is checked in Python (ALW:61), and that search skips switched-off rows, so a second row can be added beside one that is off |
| **Currency** | **Not converted and not checked.** `facts_for` adds receipt amounts (company currency) and compares them with `amount`, whatever currency the row says (ALW:119-127). A USD 200 row in a VND company compares 200 with dong |
| Checked | When a receipt is added and when the claim is sent (ACHK:49, :62). Claims already sent or approved are not re-checked, but they count as waiting or used |
| Service | **None.** The Settings list writes through the ORM with the reader's own rights (LISTJS:776; `ormList` LISTJS:361). A new row starts switched off with amount 0 |
| Rights | Write: expense manager or payroll manager (`security/ir.model.access.csv`). Company rule on the table |
| Screen | Expenses › Settings › "Yearly claim limits" (`pb_expense_allowance.action_pb_expense_allowance`) |

### 1.4 How claims are paid, and going over the limit (EX-03, EX-07)
| | EX-07 | EX-03 |
|---|---|---|
| Field on the company | `pb_claims_paid_by`: finance "By finance" (default) / payrun "In the next pay run" | `pb_expense_allow_over`, default off (ACHK:39) |
| Service | `pb.settings.claims_pay_save({'paid_by': …})` INP:349, read `claims_pay()` INP:316. It runs the pop-up's own `action_save` (PSET:82) | Same service, `{'allow_over': bool}`. The other value is kept |
| Scope | One company (`env.company`; must be one of the user's companies PSET:88) | Same |
| Rights | Expense manager, payroll manager or administrator (`_pb_can_setup` PSET:33). A platform administrator passes | Same |
| Effect | Applies to claims approved **after** the change. Each claim keeps the route it was approved with (PCLM:68). `waiting_words` counts them | Off: refused, with limit, used and left. On: sent, and approvers see it is over (ACHK:88) |

**Paid in the next pay run means** a separate line with no tax, on a **regular** run only. A claim is not taken when: the scheme is a mid-month advance; the scheme is paid from a pay data file (the pay team marks it by hand); the claim currency differs from the scheme currency; the claim was approved after the pay month; the trip advance is not settled (PSLIP:146-166, :183-226; `pb_trip_advance/models/expense_claim.py`). There is no cut-off day setting and no "urgent claims go separately" choice.

**Company card.** A tick on each receipt (`pb_me_expense/views/portal_templates.xml:182`). Those receipts are never paid to the person (PCLM:82). No card register and no setting.

**Route fact.** `over_yearly_limit` exists for the `expense` route (ACHK:82), but the stage 3 pack does not offer it (no match in `pb_client_setup`). "Over the limit goes to the department head" can only be built in Settings › Approvals.

### 1.5 Trip cost types (EX-05)
| Item | Fact |
|---|---|
| Model | `pb.trip.expense.category` POL:137: `name` (translated), `sequence`, `active`. **No company field: shared by every company** |
| Shipped | Lodging, Transport, Meals, Other |
| Extra field | `product_id` "Expense Product" (TEXP:10). No view shows it, so receipted trip costs use "Travel Expense" unless someone sets it another way |
| Not enforced | Unique names; at least one type switched on |
| Switching one off | A trip already saved keeps it. If the traveller edits a draft trip that uses it, the type is silently emptied (MTRIP:436) |
| Service | **None** (ORM list LISTJS:762). Write needs `hr.group_hr_manager` |
| Screen | Expenses › Settings › "Trip expense categories" (`pb_business_trip.action_pb_trip_expense_category`) |

### 1.6 Daily travel allowance (EX-06)
`pb.trip.policy` POL:7-47.

| Item | Fact |
|---|---|
| Fields | `name`, `country_id` destination (empty = any), `city_tier` tier1 "Tier 1 (major city)" / tier2 "Tier 2 (other)" / empty any, `per_diem_rate`, `currency_id`, `per_diem_channel` payroll "Payroll allowance" (default) / expense "Expense claim", `hotel_limit`, `work_country_id`, `trip_type` domestic / international, `valid_from`, `valid_to`, `company_id` (empty = shared), `sequence`, `active` |
| Shipped | Two **shared** Vietnam rows: 200,000 VND major city, 150,000 VND other |
| Arithmetic | Rate × calendar days, first and last day included (TRIP:116-129) |
| No setting for | **Half days, overnight only, length of stay, grade, meals deducted** |
| Hotel limit | "For planning only. This is not paid automatically." Never enforced |
| Who wins | Order: work country, trip type, destination, city, **then** company, then latest start date (POL:110-117) |
| Service | **None** (ORM list LISTJS:690). Write needs `hr.group_hr_manager`. **No company record rule**: the page filters by itself |
| Model checks | A negative rate is refused only when a hotel limit is also set (POL:49-54). The pack must check |
| Screen | Expenses › Settings › "Per-diem policies" (`pb_business_trip.action_pb_trip_policy`) |

**How it is paid**

| Channel | What really happens | Condition |
|---|---|---|
| payroll | Rate × days in the period goes to the `PERDIEM` input (TPAY:64-84) | Only if the pay scheme **has a `PERDIEM` input item**. No shipped scheme with it was found by search. Without it **nobody is paid and nothing says so**. Regular runs only |
| payroll, currency | **No conversion.** 40 (USD) becomes 40 in a VND scheme (TPAY:76) | The row's currency must equal the scheme's |
| expense | A draft expense for finance, made when the trip is approved (TEXP:98-115). It is **not** on a claim the employee can see, does not follow the claim route or limits, and is not paid by "In the next pay run" | Needs `pb_trip_expense_bridge` |

**Changing a row in use**

| Change | Effect |
|---|---|
| Rate or currency | Sent and approved trips keep theirs (stored on the trip). On the employee page a draft trip cannot be sent until it is opened and saved again (MTRIP:559) |
| **Channel** | Read **live** from the row: at approval by the expense side (TEXP:99), at payslip time by payroll (TPAY:74). expense → payroll after approval **pays twice**; payroll → expense after approval **never pays** |
| New currency | Money limits on trip and advance routes stop being offered, because all rows of all companies are read (ACUR:50-52). With the shipped VND rows, a company in another currency already has no money limit there |

### 1.7 Trip advances, and what was not found
| Topic | Fact |
|---|---|
| Cash advance | Typed by the traveller on the trip (`advance_amount`). **No rule**: no maximum, no percentage, no kinds. Finance records "given", then settles; the settlement needs approval (`pb_trip_advance/models/advance.py:172`). The unspent part comes "From the next pay" or "Paid back by the person", chosen each time |
| Expense approver | `expense_manager_id` on the employee, used first as "their manager" for claims (`workflow_contract.py:90`). Stage 3 owns approvals |
| Mileage, tax, exchange rate | Mileage is hidden from staff (MEX:154) with no rate screen. A claim line has no tax and no tax choice. No rate on a claim: staff type company currency |
| Claims by email, receipt reading, cards, journal, payment methods | `hr_expense/models/res_config_settings.py`. No Payobook screen: only the original application settings (`hr_expense.action_hr_expense_configuration`) |

**Claims by email.** The switch `hr_expense.use_mailgateway` is on by default, and is **set on again each time that module is upgraded** (`hr_expense_data.xml`, last block, not protected). An emailed receipt becomes an expense **without** a claim (only `_create_receipt` MEX:258 sets the claim), so it skips the claim route, the yearly limits and "In the next pay run".

## 2. All 10 questions
All in MQ. The line is the question's `<record>`.

| Key | Line | Question (short) | Shape; hint | Verdict | Setting, and what is honest |
|---|---|---|---|---|---|
| EX-03 | 778 | More than the limit? | choice | **A** | `claims_pay_save(allow_over)`. Yes / No only. Who decides the extra amount = AP-11 |
| EX-07 | 830 | How are claims paid back? | choice | **A** | `claims_pay_save(paid_by)`. One choice for all claims |
| EX-01 | 748 | What can a person claim? | list; Kind, Name, Currency, Who may claim | **B** | Kinds (1.2). No service, no Payobook screen. A pack could safely show the list, add a kind for this company, and switch off this company's own kinds. Drop "Currency" and "Who may claim" |
| EX-02 | 762 | Yearly limit per kind | list; Year, Kind, Person or everyone, Amount, Currency, Reason | **B** | Yearly limits (1.3), service to be added. Everybody rows only, company currency only |
| EX-05 | 802 | Trip cost types | list; Category, Order, In use | **B** | Trip cost types (1.5), service to be added. Fits well, but is shared by every company |
| EX-06 | 815 | Pay for a day of travel | list; Country, City group, Daily amount, Currency, How to pay | **B** | Daily allowance rows (1.6), service to be added. Whole days only. Largest money risk |
| EX-08 | 840 | Who approves trips, advances, claims | path | **C** | AP-11 (QX:1714), AP-62 (QX:2426), AP-63 (QX:2439). Giving the advance has no approval of its own: it is part of the trip approval |
| EX-04 | 788 | Receipt above what amount | rules; Amount, Currency, Kind, Exceptions | **D** | No setting. A receipt is always required |
| NS-09 | 1819 | Claims by email, company card | list; Claims email, Read receipts, Company card, Pay with salary | **D** | Original application settings. "Pay with salary" = EX-07. The card is a tick on each receipt |
| NS-10 | 1833 | Journal and payment methods | list; Journal, Payment methods | **D** | `expense_journal_id`, `company_expense_allowed_payment_method_line_ids`. Original settings, finance. The payment methods field is for costs the **company** paid, not staff paybacks |

**Count: A 2, B 4, C 1, D 3, E 0 = 10.**

## 3. Pack patterns
| | P1 Claim choices | P2 Named rows | P3 Daily allowance rows |
|---|---|---|---|
| Questions | EX-07, EX-03 | EX-05, EX-02, EX-01 | EX-06 |
| Base | `CompanyValues` TPK:524, one field each; two packs, one service | `Shifts` PK:635 for "undo removes only what it made", with the table of `LeaveKindPack` LPK:149 | Same as P2, own checks |
| Save | `claims_pay_save` with one key | New small service in the owning module (below) | New small service in `pb_business_trip` |
| Row key | None | EX-05 name; EX-02 year + kind; EX-01 name | Destination + city |
| Snapshot | The one value | Per touched row: id, old values, `active`; ids created | Same, plus the channel |
| Undo | Save the old value. Claims approved in between keep their route; say so | Old values back. Created rows: switch off, or delete only if nothing uses them | Same. **Refuse** if a trip approved since uses the row |
| Refuse or show fixed | No right | EX-05: another company exists: rename and switch off are fixed (as shared kinds of leave are, LPK:182). EX-02: person rows and rows in another currency shown, not editable. EX-01: shared kinds fixed when there is another company | Shared rows; rows using work country, trip type or dates; a row used by an approved trip (channel) |
| Asked later | EX-07, EX-03: module missing. EX-03: do not defer; say "This matters only when a kind has a yearly limit" | EX-02: module missing, or no kind on offer. EX-05: module missing | Module missing. "Paid with salary" is not offered until a scheme has the item |
| Company | `env.company` | EX-02 per company; EX-05 whole database; EX-01 new kinds get `company_id` | New rows always get `company_id` |

**Services to add** (each checks the caller's own model rights, validates, returns plain rows; same rule as `remove_month` in stage 5):

| Module | Service | Must do |
|---|---|---|
| `pb_business_trip` | Save and undo trip cost types | Refuse duplicate names, and refuse switching off the last one |
| `pb_expense_allowance` | Save and undo everybody limits for one year | Find a switched-off row first and use it again; force company currency |
| `pb_business_trip` | Save and undo daily allowance rows | Rate 0 or more; refuse a channel change on a row that approved trips use |
| `pb_me_expense` | Kinds: list, add, switch on or off | Never delete. Also needs a Settings list, because an administrator has no screen for it today |

**Ticks** (enforced on the server, keep the row out of "save all")

| Pack | Tick |
|---|---|
| EX-07 payrun | "Approved claims are added to the next regular pay with no tax. Finance no longer pays them." Second, with the real count, when a scheme uses a pay data file or another currency: "These claims are not added by themselves." |
| EX-07 any change | The service's own `waiting_words` ("N approved claims … stay that way") |
| EX-03 yes | "People can send claims above their limit. The approver decides." |
| EX-02 | "Staff see this limit at once." With real counts: people already above it. Amount 0: "Nobody can claim this." |
| EX-05, more than one company | "Every company here uses this list." |
| EX-06 | "New trips use this amount." When drafts exist: "N draft trips must be opened and saved again." When the new currency differs: "Money limits on trip approvals will no longer be available." |

**Currency rules**
- EX-02: the company currency is shown as fixed text and saved explicitly. An answer in another currency is refused with a plain sentence, never converted. "SGD 200" in a VND company is a question for the client.
- EX-06: the currency is part of each row, never added or compared across rows. For "with salary", offer only the currency of this company's active schemes; if they differ, do not offer it.
- As in stage 3 (`approval_route.py` `_currency_issue` :219), store the currency with the amount and refuse if the company currency changed before Confirm.

## 4. Traps
### 4.1 Wording that promises too much
| Key | Says | Truth |
|---|---|---|
| EX-01 | "groups, places or purchases that have different rules"; "meals on overnight trips" | Everyone sees every kind, with no link to overnight trips |
| EX-02 | "Say when the yearly limit starts again" | Always 1 January, and only if next year's limit is entered. "Work travel has its own limit" is true for claims only; trip costs are never counted |
| EX-03 | "needs the department head's written approval" | Yes or No. The approver comes from AP-11 |
| EX-04 | "A meal of exactly SGD 20 does not" need a receipt | Every claim needs a receipt. The detail text ("no amount-based receipt setting") does not say this |
| EX-05 | "any type that only applies to certain trips" | One list for all trips |
| EX-06 | "For a half day we pay 20", "overnight trip" | Whole calendar days only |
| EX-07 | "Urgent travel claims go by separate bank transfer" | One route for all claims |
| EX-08 | "Finance approves the advance" | The advance is approved with the trip; only the settlement has its own route |
| NS-09 | "Allow receipts by email" | Skips approval and limits (1.7) |
| NS-10 | "Pay staff by bank transfer" | The setting is for costs the company paid |

### 4.2 Wrong review links
| Keys | Goes to now | Should go to |
|---|---|---|
| All EX without an adapter (RV:131-133) and both `ClaimPayment` answers (SA:652) | Settings with `pb_lens: 'expenses'`. No Settings group or category has that key (`settings_hub.js:303`, `_arrivalGroup`), so it opens the last used page or At a glance | `pb_expenses_hub.action_pb_expenses_hub` with `{'pb_lens': 'workspace_settings'}` (lens added in WSJS:240). It opens the remembered step; no way to name a step was found |
| EX-08 | Same | Settings › Approvals (`pb_approval_config.action_pb_approval_matrix`) |
| NS-09, NS-10 | Settings home (no NS rule in RV:101-137) | Original application settings, finance |

Or link straight to the four actions in section 1; they open the plain lists. `_setting_names` (RV:81) has no EX name; add one per pack.

### 4.3 Highest risk
1. **Changing "how to pay" on a daily allowance in use** pays twice or never (1.6).
2. **Daily allowance "with salary" and no pay item**: nobody is paid and nothing warns.
3. **Currency ignored** in two places: yearly limits and the salary route of the daily allowance.
4. **Limits end on 31 December.** An answer saved now for 2026 stops working in a week.
5. **Shared rows.** Trip cost types, the shipped kinds and the shipped Vietnam rates belong to every company.
6. **City beats company.** The shipped shared "major city" Vietnam row wins over a company's own "any city" row when the traveller ticks the major city. A company row for Vietnam needs both city groups. In the same way, a row by trip type beats a row by destination.
7. **Kinds deleted** take their limits with them.

### 4.4 The same fact in two places
| Fact | Places |
|---|---|
| Cost names | Kinds (claims); trip cost types (trips) |
| Paid with pay | EX-07; NS-09 "Pay with salary"; the channel on each daily allowance row |
| Who approves | EX-08; AP-11, AP-62, AP-63; expense approver on the employee |
| Meals on a trip | Daily allowance and a meal claim. No check stops both |
| Yearly money limit | Expense limits; training allowance (`pb.training.allowance`, Learning area) |

### 4.5 Product name, customer names, fixed values
- Payobook expense and trip modules: no visible product-name problem in PY, XML or JS; in their `i18n` files the word appears only in file headers.
- The **original** expense settings page does show it: the company card help text (`hr_expense/views/res_config_settings_views.xml:41`), plus e-mails and a tip in `hr_expense/data`. Another reason not to send a client administrator there for NS-09 and NS-10.
- One customer name, in a manifest description (`pb_business_trip/__manifest__.py:6`). Not on a screen.
- The words "Per-diem", "Payroll allowance" and "Tier 1" are not easy English. Use "Daily travel allowance", "With salary", "Major city".
- **Existing bug (outside scope):** `_fact_claims_paid` (`pb_settings/models/step_facts.py:581`) searches the pop-up's temporary records, so the fact is normally empty. Read the company field instead.

## 5. Tests to copy
| Need | File |
|---|---|
| Company-value pack, ticks, undo | `pb_client_setup/tests/test_time_packs.py` `round_trip` :105 |
| Rows by name, undo removes only its own | `pb_client_setup/tests/test_packs.py` :147 |
| Table rows, shared rows, fixed cells | `pb_client_setup/tests/test_leave_packs.py` |
| Old EX-03 and EX-07 answers; EX-04 as a to-do; past records | `pb_client_setup/tests/test_review.py:346, 351`; `test_document.py:429` |
| Claims service: gate, bad keys, one company | `pb_settings/tests/test_settings_p7b.py:164, 226` |
| List rights, company scope, archive not delete | `pb_settings/tests/test_settings_lists.py:91, 172, 226, 239` |
| Limits: refusal numbers, over allowed, waiting | `pb_expense_allowance/tests/test_allowance.py` L1-L7 |
| Claim paid in pay, other currency, route kept | `pb_expense_payroll/tests/test_claims_pay.py` C10, C11, C15 |
| Which daily allowance wins | `pb_business_trip/tests/test_trip.py:113, 327` |
| Two ways to pay a daily allowance | `pb_trip_payroll_bridge/tests/test_trip_payroll_bridge.py:56-71`; `pb_trip_expense_bridge/tests/test_trip_expense_bridge.py:87` |

**Missing, to be written:** a limit in another currency; a daily allowance in another currency paid by salary; changing the channel after approval; a shared city row against a company row.

## 6. Recommended split
| Order | Task | Contents | Risk |
|---|---|---|---|
| 1 | Clean-up | Fix links (4.2); reword (4.1); retire EX-08 into AP-62 (its closest match; the notice should also name AP-11 and AP-63); EX-04 says "Payobook always asks for a receipt" and stays a to-do; hide NS-09 and NS-10 from the client, keep them for the implementer; question bank, check scripts (`check_question_bank.py:133` expects EX-04), translations, migration | Low |
| 2 | P1 | `claim_payment` (EX-07), `claim_over_limit` (EX-03); remove `ClaimPayment` | Low |
| 3 | P2a | EX-05 with its service | Low to medium |
| 4 | P2b | EX-01 cut down to names, with service and a Settings list; then EX-02 with its service | Medium |
| 5 | P3 | EX-06: destination, city, amount, currency, how to pay. Only new rows for this company, or the rate of its own rows | High |
| 6 | Screens, translations, browser and phone checks | Reuse the stage 2 to 5 table | Medium |

**Leave out**

| What | Why |
|---|---|
| EX-04 as a setting | None exists. Building one changes the claim form and is its own task |
| EX-02 limits for one person | Needs a list of staff; the Yearly claim limits screen does it well |
| EX-06 hotel limit, work country, trip type, dates | Rarely needed at set-up, and mixing row types makes it unclear which rate wins |
| Changing "how to pay" on an existing row | Pays twice or never |
| NS-09, NS-10; mileage; advance rules; limits per claim or month | Original settings only, or no setting. The e-mail way skips approval |

If time is short, stop after task 4 and keep EX-06 as a note with the right link.

### Owner decisions
| # | Question | Recommendation |
|---|---|---|
| Q1 | Yearly limits end every 31 December. Should set-up save this year, next year or both? | Ask for the year and suggest next year when set-up is in November or December. Later, add a "copy to next year" button |
| Q2 | Limits only work in the company's own currency. Refuse others, or convert? | Refuse, and say why |
| Q3 | Administrators have no Payobook screen for the kinds of expense. Build a small list in Expenses › Settings? | Yes. Without it a client cannot repeat the EX-01 answer alone |
| Q4 | A daily allowance "with salary" pays nothing if the pay scheme has no item for it. Hide the choice until it does, or show a warning? | Hide it, and show the reason to the administrator |
| Q5 | Clients often pay half for a half day. Payobook pays whole days only. Build it? | Not now. Remove the example and tell clients early |
| Q6 | Every claim needs a receipt, even a small one. Keep it? | Keep. Offer an amount limit later if a client asks |
| Q7 | The shipped Vietnam daily rates (200,000 and 150,000) apply to every company until changed. Keep them? | Show them in EX-06 as the current amounts. Decide separately whether new clients should start with none |
| Q8 | Receipts by e-mail skip approval and limits, and the switch is on by default. Turn it off for new clients? | Yes, after checking no client uses it. It needs a lasting fix, because a module upgrade turns it on again |

## 7. Not verified
- Nothing was run: no server, tests or screens. The `workspace_settings` link (4.2) is read from code only.
- Whether the e-mail address for claims exists on live sites, and whether anyone uses it.
- Which right is needed to add a kind (the base product module is not in this repository). A client administrator may lack it. The same goes for the HR manager and expense manager rights.
- "No scheme ships a `PERDIEM` item" and "no Payobook screen for kinds" rest on text searches. A client's live scheme may have the item.
- The repository's `hr_expense` is an older copy than the server's; its settings may differ there.
- Which expense and trip modules are installed on each live site. Only the English question text was read.
