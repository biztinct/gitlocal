# Hiring translations in Vietnamese and Indonesian

P8 was released on all five databases on 13 December 2026 (run `pbrel-20261213-022453-35986`). The translation release completed in `pbrel-20261213-140022-98941`.

## Translation inventory

The table counts unique source strings whose translation is absent, empty or identical to English. It includes brand names, abbreviations and punctuation for review. It uses the union of the released catalogues, source scan and the Odoo export from an isolated copy of p0clone. Both time points use the same set of reviewed keys, including the newly extracted conditional screen labels. The Pay menu, pay scales and embedded pay builder are included. The tenant careers website was reviewed from source. Its row covers 80 job-search controls, recruitment-process descriptions, vacancy-alert messages and navigation labels. Company marketing copy is outside this count.

| Module | Vietnamese before | Indonesian before | Vietnamese after | Indonesian after |
|---|---:|---:|---:|---:|
| `pb_doc_studio_hiring` | 1 | 1 | 1 | 1 |
| `pb_hiring` | 2458 | 5318 | 98 | 115 |
| `pb_hiring_ai` | 9 | 10 | 1 | 2 |
| `pb_hiring_internal` | 1 | 1 | 1 | 1 |
| `pb_joining` | 4 | 7 | 4 | 6 |
| `pb_new_hire` | 114 | 117 | 28 | 31 |
| `pb_org_structure` | 10 | 13 | 4 | 6 |
| `pb_pay` | 20 | 965 | 18 | 21 |
| `pb_pay_builder` | 6 | 6 | 2 | 2 |
| `pb_pay_builder_change` | 0 | 0 | 0 | 0 |
| `pb_pay_package` | 4 | 5 | 1 | 2 |
| `pb_pay_scales` | 66 | 67 | 5 | 6 |
| `pb_plan_hiring` | 5 | 5 | 1 | 1 |
| `rize_website` | 80 | 80 | 0 | 0 |

The [before-change inventory](OPENROLE_TRANSLATION_INVENTORY.md) lists source strings by module and language. It excludes record values that could only be traced to the database.

Validation covered 9,094 changed translations. The placeholder and white-label checks passed, and all 26 Vietnamese and Indonesian catalogues for the 13 release modules compiled.

## Shared terminology

| English | Vietnamese | Indonesian |
|---|---|---|
| Role | vị trí | Posisi |
| Hiring request | Yêu cầu tuyển dụng | Permintaan rekrutmen |
| Sign-off | Ý kiến duyệt | Persetujuan |
| Hiring manager | Quản lý tuyển dụng | Manajer perekrutan |
| Recruiter | Chuyên viên tuyển dụng | Perekrut |
| Talent lead | Trưởng nhóm tuyển dụng | Ketua tim rekrutmen |
| Stage | Giai đoạn | Tahapan |
| Template | Mẫu chung | Templat |
| Advert | Tin tuyển dụng | Iklan lowongan |
| Application form | Mẫu đơn ứng tuyển | Formulir lamaran |
| Offer | Lời mời nhận việc | Penawaran |
| Interview | Phỏng vấn | Wawancara |
| Scorecard | Phiếu đánh giá | Kartu penilaian |
| Careers page | Trang tuyển dụng | Halaman karier |
| Referral | Giới thiệu | Rujukan |

## Selection labels

Locations below are from the P8 source. Key-only checks validate stored choices independently of language. The job-board validation now reads the described field selection as well.

| File and original line | Change |
|---|---|
| pb_hiring/controllers/joining_pages.py:219 | translated field selection |
| pb_hiring/models/agency_p7.py:127 | read pb.hiring.agency.submission.state |
| pb_hiring/models/agency_p7.py:131 | read pb.hiring.agency.submission.state |
| pb_hiring/models/agency_p7.py:123 | read pb.hiring.agency.submission.coarse_stage |
| pb_hiring/models/analytics_p6.py:206 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/board_catalogue.py:164 | translated field selection |
| pb_hiring/models/board_catalogue.py:244 | key validation only |
| pb_hiring/models/board_catalogue.py:168 | read pb.hiring.channel.onboarding_stage |
| pb_hiring/models/board_p1.py:1026 | translated field selection |
| pb_hiring/models/board_p1.py:1028 | translated field selection |
| pb_hiring/models/board_p1.py:770 | read hr.applicant.pb_screen |
| pb_hiring/models/board_p1.py:990 | read hr.applicant.pb_screen |
| pb_hiring/models/board_p1.py:1166 | read hr.applicant.pb_screen |
| pb_hiring/models/channels_p7.py:242 | read pb.hiring.channel.kind |
| pb_hiring/models/channels_p7.py:248 | read pb.hiring.channel.connector |
| pb_hiring/models/channels_p7.py:365 | read pb.hiring.role.channel.state |
| pb_hiring/models/connections.py:141 | read pb.hiring.connection.provider |
| pb_hiring/models/cover.py:176 | translated field selection |
| pb_hiring/models/facade_p3.py:140 | read pb.hiring.requisition.request_state |
| pb_hiring/models/facade_p5.py:353 | read pb.hiring.scorecard.family |
| pb_hiring/models/facade_p5.py:377 | read pb.hiring.scorecard.family |
| pb_hiring/models/facade_p5.py:378 | read pb.hiring.scorecard.applies_to |
| pb_hiring/models/facade_p5.py:395 | read pb.hiring.requisition.scorecard_family |
| pb_hiring/models/facade_p5.py:682 | read pb.hiring.interview.kind |
| pb_hiring/models/facade_p6.py:188 | translated field selection |
| pb_hiring/models/facade_p6.py:169 | read pb.hiring.offer.join_status |
| pb_hiring/models/facade_p6.py:336 | read pb.hiring.offer.join_status |
| pb_hiring/models/facade_p6.py:178 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/facade_p6.py:317 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/facade_p6.py:337 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/facade_p7.py:194 | read pb.hiring.channel.kind |
| pb_hiring/models/facade_p7.py:200 | read pb.hiring.role.channel.state |
| pb_hiring/models/interview.py:637 | read pb.hiring.interview.kind |
| pb_hiring/models/interview.py:1049 | read pb.hiring.interview.kind |
| pb_hiring/models/interview.py:831 | read pb.hiring.interview.state |
| pb_hiring/models/interview.py:971 | read pb.hiring.interview.no_show_by |
| pb_hiring/models/interview.py:1067 | read pb.hiring.interview.decision |
| pb_hiring/models/joining_p6.py:1074 | translated field selection |
| pb_hiring/models/joining_p6.py:1114 | translated field selection |
| pb_hiring/models/joining_p6.py:161 | read pb.hiring.offer.document.kind |
| pb_hiring/models/joining_p6.py:890 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/joining_p6.py:1123 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/joining_p6.py:1129 | read pb.hiring.offer.drop_reason |
| pb_hiring/models/offer.py:749 | read pb.hiring.offer.candidate_decision |
| pb_hiring/models/offer.py:649 | read pb.hiring.offer.state |
| pb_hiring/models/offer.py:818 | read pb.hiring.offer.state |
| pb_hiring/models/offer.py:456 | read pb.hiring.offer.line.period |
| pb_hiring/models/offer.py:744 | read pb.hiring.offer.line.period |
| pb_hiring/models/offer_approval.py:136 | read pb.hiring.offer.line.period |
| pb_hiring/models/offer_closure.py:87 | translated field selection |
| pb_hiring/models/panel_feedback.py:539 | read pb.hiring.feedback.recommendation |
| pb_hiring/models/panel_feedback.py:511 | read pb.hiring.feedback.decision |
| pb_hiring/models/panel_feedback.py:538 | read pb.hiring.feedback.decision |
| pb_hiring/models/pb_hiring.py:473 | translated field selection |
| pb_hiring/models/pb_hiring.py:491 | translated field selection |
| pb_hiring/models/pb_hiring.py:533 | translated field selection |
| pb_hiring/models/pb_hiring.py:395 | read pb.hiring.interview.kind |
| pb_hiring/models/pb_hiring.py:399 | read pb.hiring.interview.mode |
| pb_hiring/models/pb_hiring.py:408 | read pb.hiring.interview.state |
| pb_hiring/models/pb_hiring.py:417 | read pb.hiring.interview.decision |
| pb_hiring/models/pb_hiring.py:568 | read hr.applicant.pb_screen |
| pb_hiring/models/pb_hiring.py:749 | read hr.applicant.pb_screen |
| pb_hiring/models/pb_hiring.py:905 | read pb.hiring.feedback.recommendation |
| pb_hiring/models/pb_hiring.py:260 | read pb.hiring.requisition.role_type |
| pb_hiring/models/pb_hiring.py:272 | read pb.hiring.requisition.budget_status |
| pb_hiring/models/pb_hiring.py:268 | read pb.hiring.requisition.state |
| pb_hiring/models/pb_hiring_a3.py:316 | read pb.hiring.offer.candidate_decision |
| pb_hiring/models/pb_hiring_a3.py:427 | read pb.hiring.offer.candidate_decision |
| pb_hiring/models/pb_hiring_a3.py:308 | read pb.hiring.offer.state |
| pb_hiring/models/pb_hiring_a3.py:421 | read pb.hiring.offer.state |
| pb_hiring/models/pb_hiring_a3.py:454 | read pb.hiring.offer.line.kind |
| pb_hiring/models/pb_hiring_a3.py:457 | read pb.hiring.offer.line.period |
| pb_hiring/models/pb_hiring_a3.py:292 | read pb.hiring.bgv.state |
| pb_hiring/models/pb_hiring_a3.py:368 | read pb.hiring.bgv.state |
| pb_hiring/models/pb_hiring_a3.py:381 | read pb.hiring.bgv.item.result |
| pb_hiring/models/pb_hiring_a3.py:488 | read pb.hiring.bgv.item.result |
| pb_hiring/models/pb_hiring_a3.py:393 | read pb.hiring.docreq.state |
| pb_hiring/models/posting.py:88 | translated field selection |
| pb_hiring/models/referral.py:94 | read pb.hiring.referral.state |
| pb_hiring/models/requests_p3.py:445 | translated field selection |
| pb_hiring/models/requisition.py:447 | read pb.hiring.requisition.budget_status |
| pb_hiring/models/requisition_approval.py:139 | translated field selection |
| pb_hiring/models/role_studio.py:2799 | read pb.hiring.channel.kind |
| pb_hiring/models/scorecards_p5.py:228 | read pb.hiring.scorecard.family |
| pb_hiring/models/scorecards_p5.py:230 | read pb.hiring.scorecard.applies_to |
| pb_hiring/models/scorecards_p5.py:265 | read pb.hiring.scorecard.part.kind |
| pb_hiring_internal/models/offer.py:187 | translated field selection |
| pb_org_structure/models/org_board.py:244 | translated field selection |
| pb_plan_hiring/models/plan_hiring.py:149 | translated field selection |
| pb_pay/controllers/portal.py:184 | Read the pay change kind in the employee’s portal language when the reason is empty. |
| pb_pay/models/pb_pay_apply.py:184 | Read the review state for the apply error. |
| pb_pay/models/pb_pay_apply.py:415 | Read the pay change kind in the letter recipient’s language when the reason is empty. |
| pb_pay/models/pb_pay_reviews.py:201 | Read the review state for the review card. |
| pb_pay_scales/models/review_dated.py:211 | Read the review state for the schedule error. |

The multiline Pay audit also found display reads in `pb_pay/models/pb_pay_change.py`, `pb_pay/models/pb_pay_reviews.py`, `pb_pay/models/pb_pay_apply.py`, `pb_pay/controllers/portal.py` and `pb_pay_scales/models/review_dated.py`. Pay change cards, review cards, apply and schedule messages, employee portal and pay letter use the field description in the reader’s language. The letter uses its existing employee contact or login language. The remaining Pay letter-type lookup validates a technical key.

## Product seed text

The migration covers 65 distinct texts across five scorecards, their prompts and help, four pre-joining tasks, six background checks and six document requests. The migration checks the English value and each existing translation. It skips archived rows. The XML IDs identify the product check and document lines. Company markers preserve deleted starter rows on upgrade.

## What still matches English

Country and brand names, currency and file codes, addresses used as examples, numeric badges, punctuation and strings composed entirely of substitutions keep their original spelling. Indonesian also uses *status*, *video* and *agenda*. The inventory includes technical field names captured by extraction. Product-owned document and background-check seed values are counted in the raw catalogue inventory and translated on the stored row. Historical mail or company-edited text with no exact match in the shipping XML is preserved. Stored notes keep the language in which they were written.

The contract drawer’s Change pay dialog already translated all 21 of its source strings in both languages. The first-visit Learn coach on the Pay screen can still show its English lesson introduction in Indonesian. The coach loads Learn content, which the owner excluded. The shared Pay review covered 956 visible keys in Pay, 157 in Pay Builder, 103 in Pay Packages and 532 in Pay Scales. The Indonesian Pay catalogue initially lacked translations for all 956 visible keys. Twelve now legitimately match English. In Vietnamese, nine of those 956 match English. The module table also includes technical keys.

The browser registration audit checked 2,643 distinct frontend strings in Hiring. It found two Indonesian labels that previously appeared only as Python or model translations and corrected eight missing source references in each language.

## Release targets

The risky upgrade includes stored field conversions and fills product-owned rows. The release script upgrades a module on a database only when it is already installed. The tenant careers module follows that same rule. A read-only pre-release inventory found twelve shared addons installed on each of the five databases. The tenant careers addon was installed only on `rize`.

## Browser verification

On the final clone at `9032bc1f1`, Chrome opened the board, five role tabs, two recruiter set-up modes, the team head’s four-step request, Hiring set-up, Forms, Job boards, numbers and ten anonymous pages in both languages. All 88 checks passed at 1,440 px and 390 px. A separate team-head account completed four additional request-mode render checks. Public-page checks asserted HTTP 200, a specific visible translated phrase and no horizontal overflow on every page. Browser and page console error count across the authenticated and public walkthrough was zero. The ten public pages covered the application, interview booking, feedback, hiring request, offer, document request, buddy, laptop preferences, joining confirmation and advert comments. No public form was submitted.

The webclient responses contained 2,761 Vietnamese and 2,746 Indonesian Hiring messages. All 2,744 Vietnamese and 2,737 Indonesian browser-flagged entries with a distinct translation matched the corresponding returned string. Both languages also returned the expected 327 Pay, 74 Pay Builder, 50 Pay Package and 193 Pay Scales messages.

The expanded Hiring walkthrough exercised 26 checks for each language and width, then repeated them in English. All 156 completed, including the question editor, consent settings, CV review, job-board adverts and connections, counts and mail setup. These checks used 1,440 × 950 and 390 × 844 viewports. There were no runtime page exceptions or page-level overflow. Forms requested two Google Fonts stylesheets that the isolated environment blocked in all three languages. Feature assets loaded.

The final Forms and Hiring-setup check at `9032bc1f1` verified the reader’s localized form title while the editor switched between English and the local questions. The 24 final checks across Vietnamese, Indonesian and English at two widths passed. All four Vietnamese and Indonesian language/width combinations displayed the seeded email names in the viewer’s language and preserved a company-edited name. The CV extractor returned the correct missing-file error before an external request. At 390 px, the Indonesian interviewer header had 24 px clearance and preserved the accessible name “Pewawancara”. The Vietnamese header had 33 px clearance.

On the separately installed tenant careers fixture, 16 of 16 Chrome checks passed. The list and recruitment narrative, a role with no department, the application and an empty search result all rendered in Vietnamese and Indonesian at 1,440 and 390 px. There was no horizontal page overflow or application console error. Four checks verified that loading the tenant catalogue preserves site-edited wording. The isolated browser blocked Google Fonts. The test browser, private service and tunnel were closed. No screenshots were saved.

All 68 shared Pay checks passed on the private walkthrough. Seventeen screens or states were exercised at both widths in both languages, including Pay Bands, Fairness, Review, Changes, Pay Scales, offers, New Hire, the contract drawer, Formula Studio, the employee portal and the printable statement. Both document titles and the language declared by the printable page matched the reader. Primary-action contrast measured 6.84:1 at rest, 8.47:1 on hover and 6.95:1 at keyboard focus, with a visible outline.

## Visual findings

Eight existing text/background pairs fell below the 4.5:1 normal-text target in all three languages. The lowest was the amber setup badge (2.86:1). The unnamed approver warning measured 3.19:1 and the selected CV tab measured 3.15:1. Secondary copy and badges on retention, mail, scorecards and job boards measured 4.02:1–4.41:1. Stage, board and CV grids scrolled within their containers at phone width in English and both translations.

The interactive Pay pages fit at 390 px. The standalone print table required scrolling in all three languages, measuring 509 px in English, 506 px in Vietnamese and 603 px in Indonesian. The offer dialog title abbreviates on phone while the opening control and accessible title retain the full name. One mobile scale check initially encountered the PostgreSQL lock-table limit during a concurrent private database operation. It passed again after the upgrade, including a fresh session with a clean console. The dedicated browsers were closed and the nine temporary check images were removed.

## Regression comparisons

On the isolated p0clone copy, released P8 passed 778 of 784 Hiring tests (five failures and one error). The P8 handover recorded 771 of 784 on its fixture. The candidate migration filled 39 rows on the p0clone copy. All four active stage presets, four seeded adverts and six active application forms there had names in both languages after upgrade.

Released P8 on the original fixture under the current server runtime passed 774 of 784. The ten failing methods are all in the published P8 list. Two published failures depend on the difference between the Sydney database session and the current server’s UTC session. The third exercises a talent-pool copy restriction in the earlier framework checkout. The supplemental run reproduced the original 771 of 784 on P8 and 799 of 812 on the candidate, with precisely the same eleven failures and two errors by name. All 28 added Hiring tests passed. The private comparison used matching copies of the original fixture, the historical framework revision `c50a4e0513`, Sydney database timezone and the original P8 addon tree. Only the product modules under test differed between the old code and candidate.

The first combined run on that server fixture exposed a test harness issue in the new public joining-page check. It affected all three language subcases. The corrected request fixture passed the method independently (1 of 1). An unqualified test-class selector also exercised an unrelated Approvals Vietnamese catalogue test. Both P8 and the candidate lacked the exact same 70 Approvals terms, with no change to that module. The final run scopes the Pay Vietnamese test class to its own module.

On 13 December 2026 the owner approved the release criterion of identical old/new failure names on the same server copy, with any difference from the published handover documented. This approval concerns the test comparison. The combined release window still applies.

### Final private p0clone test results

The candidate passed 829 of 835 tests across the combined selection. The whole Hiring suite passed 806 of 812. The same five failures and one error occurred by name on released P8. All 28 new core tests passed, as did every selected dependent-module case.

| Test tag | Released P8, core suite | Candidate, installed shared modules |
|---|---:|---:|
| `/pb_hiring` | 778 of 784 | 806 of 812 |
| `hiring_translations` | — | 29 of 29 |
| `openrole_p1` | 29 of 29 | 29 of 29 |
| `openrole_p2` | 23 of 23 | 23 of 23 |
| `openrole_p3` | 22 of 22 | 22 of 22 |
| `openrole_p4` | 22 of 22 | 22 of 22 |
| `openrole_p5` | 23 of 23 | 23 of 23 |
| `openrole_p6` | 17 of 17 | 17 of 17 |
| `openrole_p6b` | 18 of 18 | 18 of 18 |
| `openrole_p7` | 11 of 11 | 11 of 11 |
| `openrole_p8` | 11 of 11 | 11 of 11 |
| `recruit_p1` | 19 of 19 | 19 of 19 |
| `recruit_p2` | 23 of 23 | 24 of 24 |
| `recruit_p3` | 35 of 35 | 35 of 35 |
| `recruit_p4` | 12 of 15 | 12 of 15 |
| `recruit_p5` | 12 of 12 | 12 of 12 |
| `recruit_p6` | 19 of 19 | 19 of 19 |
| `recruit_p7` | 13 of 13 | 13 of 13 |
| `recruit_p8` | 16 of 16 | 17 of 17 |
| `rfit_f1` | 30 of 30 | 30 of 30 |
| `rfit_f2` | 18 of 18 | 18 of 18 |
| `rfit_f3` | 14 of 14 | 24 of 24 |
| `rfit_f4` | 5 of 5 | 5 of 5 |

Tags overlap. The baseline column covers the released core Hiring suite. The candidate also includes installed dependent addons and their tests. The repository defines no `recruit_p9` tag. Its Register P9 tests ran in the whole Hiring suite under `nav_p3a`.

### P8 failure names

| Test | Published historical runtime | Current runtime, original fixture | Current runtime, p0clone copy |
|---|---|---|---|
| `TestA3SourceGates.test_t1_two_offer_letters_ship_and_both_have_a_body` | fail | fail | pass |
| `TestClientReview.test_hiring_only_cannot_read_access_directory` | fail | fail | fail |
| `TestRecruitInterviewsP5.test_07b_without_google_nothing_changes` | fail | pass | pass |
| `TestRecruitJoining.test_11_the_numbers_filters_funnel_ageing_leadership_and_exports` | fail | pass | pass |
| `TestRecruitPrivacy.test_02_the_manager_sees_the_card_and_a_sentence_until_shared` | fail | fail | fail |
| `TestRecruitPrivacy.test_02b_unsharing_regenerates_the_file_tokens` | error | error | error |
| `TestRecruitPrivacy.test_08_the_resume_bank` | error | pass | pass |
| `TestRecruitPrivacyFiles.test_02_tokenised_cv_link` | fail | fail | fail |
| `TestRegistersP9.test_06_the_overview_tiles_equal_the_register_counts` | fail | fail | pass |
| `TestRegistersP9.test_08_the_hub_names_the_two_registers_between_overview_and_interviews` | fail | fail | fail |
| `TestTheCover.test_t7_who_is_asked_to_agree_it_is_said_out_loud` | fail | fail | fail |
| `TestTheOffer.test_t4_a_country_template_beats_the_generic_one` | fail | fail | pass |
| `TestTheOffer.test_t4_the_letter_leaves_no_placeholder_behind` | fail | fail | pass |

## Production release

Combined risky release `pbrel-20261213-140022-98941` deployed commit `54c5632c5649` on all five active databases. The standard release reported OK. The following versions and changed-row counts were read back in read-only transactions.

| Module | payobook | payobook_template | p0clone | rize | sudima |
|---|---|---|---|---|---|
| `pb_doc_studio_hiring` | 19.0.1.2.2 | 19.0.1.2.2 | 19.0.1.2.2 | 19.0.1.2.2 | 19.0.1.2.2 |
| `pb_hiring` | 19.0.2.41.0 | 19.0.2.41.0 | 19.0.2.41.0 | 19.0.2.41.0 | 19.0.2.41.0 |
| `pb_hiring_ai` | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 |
| `pb_hiring_internal` | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 |
| `pb_joining` | 19.0.1.1.3 | 19.0.1.1.3 | 19.0.1.1.3 | 19.0.1.1.3 | 19.0.1.1.3 |
| `pb_new_hire` | 19.0.1.10.6 | 19.0.1.10.6 | 19.0.1.10.6 | 19.0.1.10.6 | 19.0.1.10.6 |
| `pb_org_structure` | 19.0.1.1.2 | 19.0.1.1.2 | 19.0.1.1.2 | 19.0.1.1.2 | 19.0.1.1.2 |
| `pb_pay` | 19.0.3.10.5 | 19.0.3.10.5 | 19.0.3.10.5 | 19.0.3.10.5 | 19.0.3.10.5 |
| `pb_pay_builder` | 19.0.1.2.3 | 19.0.1.2.3 | 19.0.1.2.3 | 19.0.1.2.3 | 19.0.1.2.3 |
| `pb_pay_package` | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 |
| `pb_pay_scales` | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 | 19.0.1.2.1 |
| `pb_plan_hiring` | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 | 19.0.1.0.1 |
| `rize_website` | uninstalled | uninstalled | uninstalled | 19.0.1.4.3 | uninstalled |
| **Seed rows filled** | 120 | 39 | 39 | 68 | 39 |

The sign-in pages for payobook.com, p0clone.payobook.com, rize.payobook.com, sudima.payobook.com all returned HTTP 200 after restart. The template database returned 200 on its internal check. All five database upgrades logged zero errors.

The public webclient translation endpoint on payobook.com returned the same Hiring and Pay catalogue counts as the clone in both languages. Every distinct browser translation checked against the five module catalogues matched, including all 2,744 Vietnamese and 2,737 Indonesian Hiring entries.

## Owner questions

The five stock scorecards and other product starter names now follow the reader’s language when the saved English still matches the seed (question 3). The Indonesian pass covers Hiring setup, forms, CV, privacy, job boards, numbers, candidate pages and mail (question 21). The board, Details, Offers and publishing payloads now read translated field choices (question 22).

The existing low-contrast colors and mobile print widths are outside the translation change. Should those be addressed in a separate accessibility update?
