# Payobook Help desk

## Start here

- Open **Tickets** on the employee portal to check progress. Select **New ticket** to describe a problem. People can add a message to their own open tickets from the same form.
- In the back office, open **Helpdesk → Add Ticket** on the screen where the issue occurred. The form fills in the module, screen, company and name. The server adds the time when the ticket is sent.
- A new ticket takes up to four pictures. Choose **Take screenshot** to capture the visible page, or upload or paste a picture. **Edit → Black out an area** covers private information. **Crop** keeps only the area you select. **Save changes** replaces the original in the draft. Retake or remove a picture before sending if needed. A page drawn by the browser can look different from the screen. If local capture fails, compatible browsers can verify the current tab before taking a single frame.
- **Raise a ticket** in PayAI Desk opens the same form with the question, the record and PayAI's answer filled in. The person can remove the PayAI block and put it back. Nothing is sent until they press **Create ticket**. The suggested set-up fix goes only to the support inbox.
- For a solved request, select **Yes** or **No** to rate the answer. Replying to a resolved ticket reopens it.

## Company administration

Use **Ticket access** on the portal or **Helpdesk → Ticket access** in the back office. This screen follows the [guided studio standard](../../design/GUIDED_STUDIO_STANDARD.md).

| Role | Raise tickets | View all tickets | Manage access |
| --- | --- | --- | --- |
| HR lead | Yes | Yes | No |
| Administrator | No | Yes | Yes |
| Employee | No | No | No |

HR lead uses the HR Manager permission. Administrators have Access Manager or system settings access. The administrator row takes precedence for people with both roles. External portal users need an active employee record in that company.

Choose a role or select a person under **Check a person**. Use **Set an exception** for one person, including to take away a permission. Check the result and choose **Save access**. Clear the exception to follow the role again. **Use default settings** resets the role choices, keeping individual exceptions. Refresh open pages after access changes. The server checks each action and file request again.

Raising tickets gives access to personal requests and replies. Company access includes public messages and files on all company tickets, including resolved tickets. It cannot be used to speak for another person. Removing both permissions hides earlier tickets and leaves the records intact.

## Support inbox

Platform system administrators open **Helpdesk → Support inbox** on the main Payobook site. The inbox includes local companies and the live and trial clients listed in Tenant Mission Control. A client administrator cannot open it. Check the company alongside the ticket number because numbers are local to each site.

Choose **Import → WhatsApp** to paste and review a conversation. For **Import → Excel**, copy columns for subject, details and priority for one requester, up to 100 rows. Review duplicates and untick any rows to skip. These are manual imports. The app does not connect to an external inbox or send email alerts.

Use the list or board to change an owner or status. Make bulk updates within one company. **Waiting on client** and **Resolved** require a public explanation. **Private note** keeps a message and any attachment inside the support team. Export the ticket register from **Reports**.

## Implementation and verification

- Module `pb_helpdesk` 19.0.1.0.0. Tickets, conversations and file contents stay in the originating database. The platform uses the existing tenant registry to open a scoped transaction. The browser sends a tenant record ID. Only the server selects the database. There are no direct model grants for ticket, policy or file records.
- The private tests used two neutralised copies and synthetic people at North Studio. The isolated platform test mapped the main database name to the private copy and restricted the registry to the private client copy. No scheduled jobs, external mail deliveries or live customer tickets were used.
- Chrome, 1440 × 1000 and 390 × 844. Checked empty and populated lists, new ticket and detail panels, saved individual access, removal of prior access, filters by requester, public replies, private notes, screenshots and screen context, bulk import review, status changes and reopening. On the support list the lowest measured text contrast was 4.93 to 1. New ticket measured 6.84 to 1 at rest and 9.12 to 1 on hover. Keyboard focus showed a 3 px outline. Both widths fit the viewport.
- Test records included **Incorrect overtime this Friday**, **Wall updates** and **Approval inbox review**. The back-office capture opened in the consolidated inbox with its screen details. The follow-up dropdown for an HR lead excluded the other requester's **Access missing** ticket.
- The three transaction tests in `pb_helpdesk/tests/test_desk.py` passed on the isolated clone. They cover independent permissions, request ownership, stale updates, client and company separation, hidden notes and protected files. Run with `--test-tags /pb_helpdesk` on an isolated test database.
