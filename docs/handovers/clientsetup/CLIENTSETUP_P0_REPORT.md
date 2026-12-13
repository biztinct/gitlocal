# P0 · Question bank

## Plan

Trace the main Settings catalogue, menu-owned cards, shortcuts, optional cards, platform controls and the decisions inside their studios. Map each client decision to a plain question, answer shape, responsible person and existing destination. Reconcile the register against the settings and approval processes in the source, list gaps explicitly, then send it for owner review before creating question data.

## Built

The review copy contains 352 questions, including a separate approval-path question for each of the 65 shipped request kinds. The bank maps the 71 named Settings entries and the additional overtime card, and expands decisions within their studios. It records the usual owner, the shape of the answer, the destination and manual handoffs. Questions may be assigned independently. Source models identify destinations, including ones with no onboarding adapter yet.

## Checks

Ran `python3 docs/handovers/clientsetup/check_question_bank.py` against the checkout. All five tests passed. P0.1 checks unique IDs, row shape and question wording. P0.2 reconciles the named Settings rows, shortcuts, overtime card and cited question ranges. P0.3 compares the approval questions to the process keys in the shipped XML. P0.4 checks the four design cases against the owner’s rulings. P0.5 compares the original settings controls in the product-owned settings views to the field crosswalk. The installed server inventory was checked separately against all 258 module/field pairs in 38 modules, including inherited views that insert fields outside a settings card. These checks establish catalogue coverage. They do not independently prove that every sub-option in every optional studio has been identified. Baseline module tests are outside this read-only phase.

Read installed module names across all five databases and inspected the installed modules' original settings view definitions on the server. No tenant answers or customer files were read for the bank.

## Browser walk

Walked the local prototype in Chrome, including both Plan views, all five Answers topics, editing a proposed line, skipping and restoring a topic, all six collection sources, adding material, reading, document source tags, source and status filters, edits, question actions, settings update, both check modes in all six areas and both Settings stages. Buttons that only simulate an upload, download or send in the prototype were treated as simulations. P0 has no product screen to compare. It generated no screenshots.

## Deviations and ledger

The owner approved proposing the existing full-block overtime setting for administrator review and restricted client accounts with a separate handover at launch. WF-15 and WS-03 reflect those decisions. See CS12–CS15. Review of the full question bank remains open.

## Release and design checklist

Documentation only. No module version or database migration. No restart or release command required. The owner reviews the bank before P3 question data. Guided Studio checklist 1–12 is inapplicable to a Markdown inventory. Screen-level checks start in P1.
