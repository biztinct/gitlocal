# P6 · PayAI reads the collection

## Plan

Use the existing PayAI connection for the selected company. Prefer a connection for Client set-up and fall back to that company's existing chat provider. Read text from supported documents locally, remove personal details before a request and count the calls and characters. Keep private referrals out of the collection.

Require an exact quote for each proposed statement and each additional source. Keep both quotes on disagreements, preserve edits and dropped lines and never let a read apply a setting. Reuse the existing review and approval routes for supported proposals. Show a clear reason when a connection or a readable source is missing.

Test with an isolated provider double and invented examples. Cover T7–T12, T17, T18, T20, changed sources, unsupported files, daily limits, failed reads, client scope and approval. Walk the connected and disconnected cases in background Chrome. No live provider calls or external messages from the test copy.

## What was built

Client set-up 19.0.5.0.0 uses the active provider for the plan's company, preferring Client set-up, then Insights, then a shared non-OCR provider. The insights module is already installed at 19.0.3.14.11 on all five databases. The document helper is loaded on demand without registering the Huddle app or its controllers. The helper is read from the shared product code. No other module changed.

Use **Requirements → Collect → Read everything**. The reader takes the signed-in person's visible messages, notes, files and general own-words answer. **Work out my rules** on a single answer sends only its words and its files. The service masks known names and contact details with the existing helper. It sends extracted text instead of attachment bytes. This reduces exposure. It does not guarantee removal of every identifier in arbitrary prose. Daily reads default to 20 per plan. A read has room for 50,000 source characters. It records the user, revisions, sizes, elapsed time and outcome. The four private models deliberately have no general access. The loader reports the missing access lists.

Press a source tag to inspect the original words, source and date. Each excerpt must match both the text passed to the reader and the original after restoring names. A disagreement keeps both excerpts. Human edits, drops and accepted proposals survive another read. If an operator changes a statement, the old machine proposal can no longer be applied from it. A receipt threshold stays on the to-do list. A supported answer shows its interpretation before **Right**. An accepted proposal goes into the form for administrator review. The read itself never changes a setting.

## Tests

No prior failing module tests were observed. A connected walkthrough caught a missing import in the draft preview. A regression now loads this preview before accepting the draft. An earlier simulated result proposed ten minutes for a source that only said late. Unsupported numeric row values and numbered choices now lose their proposed payload.

```sh
ssh Payobook19v2 'if systemctl is-active --quiet cs-zr-ui; then sudo systemctl stop cs-zr-ui; fi' && COPYFILE_DISABLE=1 tar --no-xattrs --exclude '.DS_Store' --exclude __pycache__ -czf - pb_client_setup pb_settings | ssh Payobook19v2 'sudo -u odoo tar xzf - -C /tmp/cs-zr-onboard/addons' && ssh Payobook19v2 'sudo systemd-run --quiet --collect --wait --unit=cs-zr-p6-suite -p PrivateNetwork=yes -p User=odoo -p MemoryMax=1350M -p CPUQuota=75% /usr/bin/python3 /odoo/odoo-server/odoo-bin -c /etc/odoo-server.conf -d cs_onboard_zr "--db-filter=^cs_onboard_zr$" --addons-path=/tmp/cs-zr-onboard/addons,/odoo/odoo-server/addons --data-dir=/tmp/cs-zr-onboard/data --workers=0 --max-cron-threads=0 --no-database-list --http-interface=127.0.0.1 --http-port=8491 --gevent-port=8492 --smtp-port=1 -u pb_client_setup --test-enable --test-tags /pb_client_setup --stop-after-init --logfile=/tmp/cs-zr-onboard/p6final2.log'
```

Earlier runs used the same command with log names p6one, p6preview and selector /pb_client_setup:TestDocument (13 passed each), p6all1 (50 passed), p6all2 (54 passed) and p6final (55 passed). The final run above passed 55 of 55 with zero errors. Both catalogues have 1,315 unique entries and zero empty translations. The last two runs include a separate regression for answering a referred free-text question.

| Case | Evidence |
|---|---|
| T7, T18 | A read creates no form answer or setting. Acceptance requires the right user and produces a draft. Receipt amounts cannot be routed to pay day. Live companies cannot start a read. The overtime calculation and activation checks remain in P4. |
| T8 | Reject altered quotes, unknown sources, missing statements and examples that never appeared in a source. Mask names and email. Verify a Word document can be read locally. |
| T9 | Preserve the number, edit and dropped status even when the provider changes the topic key. |
| T10–T12 | Merge equivalent statements, retain both sources and show different statements as one question. Test sending, source counts, comments, export and 600 lines. |
| T17 | English, Vietnamese and Indonesian. Check both translation catalogues for empty entries, duplicate keys and prohibited brand text. |
| T20 | A handoff hides the previous statement and evidence. The recipient's own words can be processed without opening the surrounding topic. A single-question read does not mark the whole document read. |
| Additional | Check missing service, failed response, daily cap and words with an unsupported number. |

## Background Chrome

Mint Leaf Training and Cherry Leaf Training, restricted contact and administrator, 1440 × 900 and 390 px wide. The isolated test used invented replies in a temporary copy of the reader. The contact saw the progress state, the document, a Zalo and Notepad disagreement with two highlighted quotations, a receipt to-do and a last-working-day draft. A fabricated quotation never appeared. **Edit**, **Save**, **Read everything again** kept R-02. **Right** on R-03 retained the source and number and made a draft. **Work out my rules** split a late arrival and a badge request. **Edit**, **Save**, **Not quite** removed the badge result. **Right** moved the late rule into the form. The administrator saw both drafts and R-02 with its status options. The document width matched the viewport at both sizes. Minimum measured document text contrast was 4.76 to 1. Contact console clean. The administrator shell reported its existing manifest icon size warning and no script error.

## Deviations and side-by-side review

- Compared both views in Chrome beside the prototype. The prototype navigation bar is replaced by the signed-in header, language and sign-out controls. The client cannot open administrator settings or send as an administrator. The product uses a wider header, product type sizes, lighter background, different button outlines and real counts, dates, company and enabled areas. Empty areas remain accessible from the rail. The phone view wraps the top bar, rail and row actions.
- In the document the test has three requirements, different sources, two sections, a two-tag question with both dates and a visible add link per section. The sample has 19 lines and canned source links. Comments are available. The send actions and setting links depend on role. Document help appears below the last real section. Source names and dates can wrap. The document shows a draft for a possible setting until the person accepts it.
- Own words uses the bank question and the actual topic list in place of the five sample topics. It keeps the editable text and the read button above the result cards. It adds a plain preview of the value to be accepted. The quote is highlighted as a whole. Identical wording appears once. Fit labels use the studio accent and the decision buttons use text instead of icons. The right card uses the current answer summary. The prototype shows a static explanation of the three piles. Source text and the statements use the reader's actual reply.
- The service uses exact quotes, topic keys and agreement on wording. It cannot guarantee semantic equivalence or reliably discern every omission. Qualitative claims still need a person to check. A failed match does not authorize a setting. PDF text is limited to 40 pages. Scanned PDFs without text, incomplete extractions and unsupported legacy files need a pasted copy. Local image recognition depends on the installed languages. No external provider or real mail delivery was exercised on the isolated copy.

## Guided Studio section 10

| Items | Assessment |
|---|---|
| 1–5 | Shared header, stage, contents and decision cards. Actual assignments replace sample navigation. |
| 6 | Existing autosave and revision checks. Explicit acceptance for proposed answers. |
| 7 | Partial. Review works for mapped destinations. Other cases require a person or a to-do. |
| 8 | Server checks for plan, user, current evidence, delegated answers and live state. |
| 9–10 | Shared parts and tokens, loading, unavailable, budget, conflict and narrow states. |
| 11 | Both additional language catalogues checked. Source excerpts remain verbatim. |
| 12 | Private tests and browser comparison. External provider quality remains unverified. |

## Release

CS29–CS30. Commit `c92a1b0a2`. Nine temporary screenshots removed. The private reader file was restored and its hash matched the committed file. Pending the next scheduled combined release on all five active databases. No shared service changes.
