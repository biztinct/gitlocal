# P5 run 5: what the orchestrator saw in the two PASSING English videos (frame sheets), 27 Dec 2026

1. Both videos open with a toast at the top: "Payobook was updated to release 2026.09.03-5. · See what's new" with a
   close X. It stays for the first seconds. Find the component, where its "seen" state lives, and preset it like the
   other first-visit prompts (a person in their second week has seen it). Add its class to the fail-on-overlay check.
2. approve-leave: at 1280 px wide, with the Filters panel open and the right-hand "Needs you" panel open, the leave
   card in the Approval queue is squeezed to about 120 px: the name wraps to two lines, the dates stack letter by
   letter, and "Waiting for approval" overlaps the Approve / Refuse buttons. It is unreadable in the video.
   - Report it as a product layout fault in P5_OFFICE_REPORT.md (screen, width, what overlaps, the likely CSS cause
     from the source).
   - For the video, do what a real person would do first, on camera or before the recording starts, whichever reads
     better: press "Hide filters" (the filter is not needed; one request is waiting) and, if the card is still
     narrow, fold the "Needs you" panel with its arrow. The request card must be fully readable when the caption
     talks about the dates, the balance and the Approve button. Add a silent check that the card is at least 420 px
     wide and that the status label does not overlap the action buttons at that moment.
3. close-the-time: reads well. The first frame shows week 52 with two flags before going to week 51: keep that only if
   a caption explains it ("Go back to last week"); otherwise fine.
4. In every wide case, keep the pointer away from the top-right area while a toast could be shown.

Never commit. "Odoo" never in visible text. Append to P5_OFFICE_REPORT.md under "Run 5".
