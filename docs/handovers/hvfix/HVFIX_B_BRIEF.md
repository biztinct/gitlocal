# HVFIX B: Workforce back office (Time Off, weekly Close) at computer width

Read `HVFIX_COMMON.md` in this folder first, then `OFFICE_FINDINGS.md` (the video builder's notes with file
references). Your modules: `pb_timeoff`, `pb_mission` (the close lens), `pb_workforce` / the Workforce shell and its
"Needs you" side panel, and their `i18n` files. Not payroll, not the employee pages.

| # | Fault (seen at 1280 x 720 as an HR officer) |
|---|---|
| B1 | Time Off > Approval queue: with the Filters panel open and the right-hand "Needs you" panel open, the request card is squeezed to about 120 px: the name wraps, the dates stack letter by letter, the status label overlaps Approve / Refuse. Fix the layout so the card is always readable at 1280 px (for example the filter panel overlays or the grid gives the list a sensible minimum width and lets the side panels yield). Check 1280, 1440 and 1024. |
| B2 | Leave cards print ISO dates ("2027-01-21 → 2027-01-21") and a bare "1 d" (Indonesian "1 h", which reads as one hour). Show friendly localised dates ("21 Jan 2027", one date when first and last day are the same) and the full word for days, with correct singular and plural per language. |
| B3 | Approve and Refuse on the card are icons only. Give them visible short labels (or at least a visible tooltip plus `aria-label`), translated. |
| B4 | The "Approved this month" tab label is cut off. |
| B5 | After one approval step the notice says "Leave approved." even when another step is still needed. Say "Approved. Now waiting for <next step>." in that case. |
| B6 | "Needs you" side panel shows "No reports… Approvals arrive here when someone reports to you." directly above a waiting approval. Show the empty text only when the panel really has nothing. |
| B7 | Weekly Close: when scrolling, the sticky summary bar covers the top of both columns. |
| B8 | Weekly Close: the "clean week" message is decided from the filtered list, so a filter can hide flags and the screen still says the week is clean. Decide it from the whole week. |
| B9 | Weekly Close and the Workforce rail, Vietnamese: wrong translations. "Missing punch" is rendered as a fist punch ("Cú đấm thiếu", "Thiếu cú đấm", "Cú đấm, sửa chữa…"): use the clock-time meaning ("Thiếu giờ chấm công"). "tolerance" is "khả năng chịu đựng": use "mức cho phép". Also "Sửa chữa tất cả đã được quyết định", "7 ngày đã được mở khóa" (means not locked yet), "Tuần này sạch sẽ", "Tuần bên ngoài dung sai", "Làm thêm giờ tất cả đã được quyết định", "Tuần bị khóa". The menu says "Chốt kỳ" while the heading says "Đóng tuần": use one word family. Review every vi entry of these screens while you are there. |
| B10 | Weekly Close, the Workforce rail and the Approval queue, Indonesian: almost every label is English. Add id translations for every string on these screens (the full list seen is in OFFICE_FINDINGS.md), and make hard-coded strings translatable ("open" / "locked" chip titles, "day(s)" forms: use proper plural handling instead of "(s)"). |
| B11 | "Approve as…" is clipped in the weekly close table at 1280 px. |

Letter for your report files: B.
