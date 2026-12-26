# P1 — Policies page (`/my/policies`)
Read SHARED_NOTES.md in this folder first. Worktree: /Users/adity/Documents/GitHub/gitlocal-worktrees/portal3

## Facts (verified, do not work these out again)
- Policy files: `pb.policy.document` (pb_me_payai/models/policy_document.py:180): name, company_id, file (Binary attachment), filename, language, published, department_ids, section_ids, active. Upload types: .pdf .docx .txt .md (policy_desk.py `UPLOAD_OK`). HR uploads on Home > Policies (`pb.policy.desk`, static/src/js/policy_desk.js, static/src/xml/policy_desk.xml).
- `pb.policy.answer._documents(employee)` (policy_answer.py:113) returns published files of the employee's company that their department may see. It is the ONE visibility rule; reuse it. Do not duplicate it.
- The existing `/my/ask-policy` page (PayAI questions) is shown only when PayAI is switched on. The new page must NOT depend on PayAI being on, nor on the file having readable words.
- Closest page to copy: pb_me_tax_cert (list page, guarded download route, headers).

## Build, inside pb_me_payai
1. Tile "Policies" / "Company rules and guides", icon `file-text` or a better one ess_icon already draws (e.g. a book; add a Lucide path to ess_icon only if needed), tone chosen so neighbours differ. Always drawn for a person with an employee record.
2. `GET /my/policies`: hero "Policies" + one line; a responsive grid of premium cards: title, language when not "any", "Updated <date>", file type and size, short preview of the first readable section (2 lines, clamped; omit when none). Actions: "Read" (PDF opens in a new tab in the browser; hidden for types a browser cannot show) and "Download". Search box that filters by title when there are more than 6 files (works without reload; page usable with no script). Empty state: "No policies yet. When HR publishes a policy, it appears here." When PayAI is ready for the person (`_ready_for`), a quiet "Ask about a policy" link to /my/ask-policy.
3. `GET /my/policies/<int:id>/file?download=1`: the id is used only if it is in `_documents(session employee)`; otherwise not_found. Serve the bytes yourself (no public access token). inline only for a real PDF (check the first bytes), everything else attachment. Headers: correct type, content_disposition, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`.
4. HR screen wording: "published" now also means employees can open the file. Change the label/help on the HR desk and the field to say so plainly (e.g. "Employees can read it"), and keep the PayAI meaning where relevant. No change to the stored value.

## Out of scope
How PayAI answers; Settings; other modules, except the one pinned test list in pb_me_portal.

## Checks
1. Tests: other company's, unpublished, archived and other-department files are neither listed nor downloadable (404); published one is; PayAI off still lists; a scanned PDF with no words still lists; a text file renamed .pdf is not served inline; a person with no employee record is redirected.
2. Full test run of pb_me_payai, pb_me_tax_cert and pb_me_portal's home tests.
3. Chrome as an ordinary DEMO employee: tile sits right after Tax certificates; page with 0, 1 and 8 files; a very long bilingual title; Read and Download; 1440 and 390 px; Vietnamese. HR desk wording as an HR login. No console errors.
