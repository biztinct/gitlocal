# P1 · Settings on one page

## Plan

Retain the existing Settings editors, menu ownership, live checks and permission checks. Replace the mode selector with one searchable rail, status filters and a readiness strip. Add company-scoped storage for setting provenance, and show the available source without inventing the history of existing records. Compare both states against the prototype and run the full Settings suite against the isolated baseline.

## Built

Settings now uses one searchable index on the main page and in each menu. The readiness strip links to the next outstanding decision or the existing finish check. The existing editors, their permission checks, unsaved-work guards, confirmation and go-live actions remain in use. Each setting can show the origin of the current value. The source reader enforces both company and reader-group access and suppresses an older visible entry when a newer change has private provenance.

## Tests

The isolated server clone was pinned to its own database, private addons overlay, filestore and loopback listener. Ran the full module suite before the change and after it. The final application command was:

```sh
/usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr '--db-filter=^cs_onboard_zr$' --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_settings --test-enable --test-tags /pb_settings --stop-after-init --logfile=/tmp/cs-zr-onboard/p1-final.log
```

Baseline 199 passed, 8 failed, 0 errors (207 total). Final 201 passed, the same 8 failed, 0 errors (209 total). The baseline failures were:

| Existing test | Baseline observation |
|---|---|
| TestSettingsHomes.test_t1_every_ref_names_a_registered_category_or_card, TestStepWords.test_t4_every_ref_has_words_and_every_word_has_a_ref | These source-tree scans expect all installed sibling modules in one directory. The isolated overlay has Settings in its own directory. |
| TestInlineEmail.test_t5_no_server_no_address_refused_and_sent, TestInlineEmail.test_t6_failures_warn_unless_the_site_is_quiet, TestStepFacts.test_t3_outgoing_email_follows_the_readers_rights | Email assertions conflict with the existing clone mail configuration. The clone keeps outgoing delivery disabled. |
| TestP8bStatic.test_t3_tab_steps_slim_the_list_and_workbenches_get_a_frame | Older stylesheet assertion rejects a selector already present at baseline. |
| TestP8cStatic.test_t1_t5_workflow_studio_inside_settings | Older source assertion expects an exact script version in the workflow editor. |
| TestTidy3Vietnamese.test_t1_every_entry_readable (approval configuration) | Three pre-existing translation entries in another module have no readable occurrence. |

T16 passed for company and group restrictions, superseded private history, manual, standard and form provenance. T17 passed for the new English interface strings through the server’s actual Vietnamese and Indonesian translation readers, including placeholder preservation. The executable Chrome check is `pb_settings/tests/settings_index_browser.js`. It exercised the actual People page with an English-language test user, the six real steps and sources written to the clone as fixtures. The end-to-end test that writes provenance from the onboarding Update button belongs to P4.

## Browser walk and comparison

Compared the prototype and People Settings tabs at a 1440 px desktop width. The six entries and two groups are in the same order. Entered from the main Settings page. Tried each filter, every step, a search with no matches, Escape, next needed step, Finish, Cancel and Finish again. Added the invented job Orchid Shift Lead in the existing editor. Readiness changed from one outstanding item to zero. Completing the page removed the strip. Before completion the six rows split 1/3/2 across Needs an answer, Standard and Set. After completion the counts were 3/3 for Standard and Set. Each count matched the corresponding rail. The source under Documents named Orchid Reviewer. Also checked the standard and manual source lines. A page with legacy data showed the unknown source text.

At an actual 390 × 844 CSS pixels the document width was 390 px. All six steps and all filters remained usable in the horizontal rail. The shell reserves space for its product navigation. Measured normal text contrast on the live page was 12.73:1 for the selected chip, 17.26:1 for the remaining chips and 15.14:1 for the source line. Keyboard focus was visible. Normal phone navigation had no console errors or warnings. Simulated an unavailable read in the browser, saw the retry message, then recovered the original counts through Try again. The failed-read warnings were expected during that test. Initial asset generation on the clone returned a transient 422 during concurrent compilation. A reload after the bundle finished succeeded. Screenshots were inspected in memory.

## Deviations

- The product keeps its outer navigation, breadcrumb, back button, find box, live fact labels, editing controls, guidance panels and optional learning prompt. The prototype shows a short demonstration in a framed page with a simulated stage selector. The clone also shows its neutralisation banner.
- Actual job, journey and document counts and the initially selected step follow the current database and navigation. The smaller viewport scrolls the step rail. A wide embedded editor can collapse the rail using the existing Settings control.
- Where old values have no recorded history or reliable default, the index uses a hollow dot, a Source unknown filter and “No source recorded yet.” For an empty optional setup table it says “Uses the standard choice.” A recorded standard uses the exact standard provenance sentence. Existing records do not identify who originally chose a value.
- Stage 4 is the future writer for form provenance. P1 installs the model and renders sources when present.

## Guided Studio review

Items 1, 4, 5, 6 and 8 use the existing Settings index variant, which permits menu-specific step counts, searchable groups, inline editors and editing after go-live. Items 2, 3, 7 and 10 use the existing live facts, questions, finish summary and shared shell. Item 9 covered empty, loading, read failure, retry and phone layout. Item 11 covered the new phrases in both translation catalogues. Item 12 covered the changed module on the clone. Deployment is verified. The follow-up Chrome check on the deployed test database passed.

## Version and release

The Settings change was committed in `5cc3838f4`. The combined release shipped `pb_settings` 19.0.1.21.1 to payobook, payobook_template, p0clone, rize and sudima. Release `pbrel-20261213-022453-35986` returned OK on 13 December. The deployed version and content were checked on all five. The desktop and phone results above are from the server clone.

On 13 December a dedicated administrator test sign-in opened Settings on p0clone.payobook.com, then People. Chrome opened all six steps at 1440 px and 390 px. At both widths the counts were All 6, Standard 2, Set 1 and Source unknown 3. Filtering, empty search, clearing the search and reading each source line passed. The phone document width was 390 px. Chrome reported no errors or warnings during the final phone walk. No settings were changed. The test session signed out.
