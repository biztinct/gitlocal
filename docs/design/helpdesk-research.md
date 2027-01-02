# Payobook Help desk | Product study and prototype guide

19 December 2026 · [Standalone HTML prototype](helpdesk-poc.html)

## Recommendation

Give each issue one number, one conversation and a clear next action. Let clients keep using familiar channels during rollout. The support team should record each issue once, send the client its number and use the same conversation to report progress and the fix.

The most important design decision is **where to put the next message**. A payroll administrator might send a spreadsheet on Monday, a screenshot on Tuesday and a WhatsApp reminder on Wednesday. Treating those as three independent jobs wastes time. Automatically combining them risks mixing different employees or pay periods. The prototype asks the team to choose the client, shows their open tickets and lets them attach the new message to the right one. It keeps the source of that follow-up alongside the original report.

## What the market suggests

This is a comparison of published product documentation. It covers the moments that matter for this workflow. It does not rank vendors by price, performance or usability in a live installation.

| Product and evidence | Useful design choice | Decision for this prototype |
| --- | --- | --- |
| Freshdesk · [WhatsApp Business](https://support.freshdesk.com/support/solutions/articles/238137-whatsapp-for-business-integration) and [ticket actions](https://support.freshdesk.com/support/solutions/articles/231527) | Preserve the source and conversation as the agent moves between channels. Merging ticket histories is a deliberate action. | Show the channel beside the number and retain the pasted original. Let the user add a follow-up to an open ticket for that contact before creating a duplicate. Keep importing manual for the demo. |
| Zendesk · [client portal](https://support.zendesk.com/hc/en-us/articles/4408846805530-Submitting-and-tracking-requests-in-the-help-center-Customer-Portal) and [ticket lifecycle](https://support.zendesk.com/hc/en-us/articles/8263915942938-About-the-ticket-lifecycle-and-ticket-statuses) | Clients can find existing requests, add comments, see outcomes and provide feedback. A solution can still need follow-up. | Make the reference searchable. Ask the agent to explain the fix. Keep resolved requests accessible for feedback or reopening. An irreversible closed state can wait. |
| Intercom · [ticket states](https://www.intercom.com/help/en/articles/9730130-how-ticket-states-work) and [customer tickets](https://www.intercom.com/help/en/articles/8300304-how-to-manage-customer-tickets) | A small number of states can tell both parties what is happening. Multiple customers can report the same issue. | “Waiting on client” becomes “Your reply needed” for the requester. A reply returns the issue to the team. A future shared incident should link separate client tickets and preserve independent conversations. |
| Jira Service Management · [queues](https://support.atlassian.com/jira-service-management-cloud/docs/what-are-queues/) | Organise agent work around approaching service targets. | Separate a ticket’s business impact from time pressure. An urgent issue may already have a reply. A normal issue may be overdue. Use Due soon, Overdue and Due first to make each easy to find. |
| Front · [internal comments](https://help.front.com/en/articles/2256) | A team can discuss a request beside the conversation. | Separate reply and private note drafts, use a warm background and lock icon, and change the action to Save note. Hide private messages from the client timeline and search results. |
| Help Scout · [saved replies](https://docs.helpscout.com/article/18-saved-replies) | Reuse common responses inside the reply editor. | Use the lightning button to insert an editable response. Require a person to send it. A routine answer about pay should still be checked against the actual request. |
| Linear · [triage](https://linear.app/docs/triage) and [customer requests](https://linear.app/docs/customer-requests) | Review incoming work, handle duplicates and keep the original customer context linked to the work. | Preview Excel rows before creating tickets. Initially skip matching open subjects for the chosen contact and repeated titles within the batch. The reviewer can override the suggestion when two similar subjects concern different periods. |

### Where a payroll help desk needs additional care

- **A deadline is different from priority.** The demo uses elapsed hours until the next public update. Urgent gets one hour, high four, normal eight and low 24. Waiting and resolved tickets stay out of deadline queues. These are illustrative targets. For rollout, ask for the pay-run cutoff on blocking issues and use agreed working calendars and escalation owners. A status change alone should never count as an agent reply.
- **A company may have several requesters.** The demo has four users per company. Opening a new ticket and reading all company tickets are separate permissions. Only the requester can add to a client conversation. Show the agent the intended recipient before sending.
- **A spreadsheet is an intake channel.** An administrator should be able to review 20 existing issues without completing 20 forms. Keep each row separate until someone explicitly links it. During implementation add a field-mapping preview, row errors, a stable import reference, replay protection and a downloadable reconciliation of source row to ticket number.
- **One defect may affect many clients.** Keep the diagnosis in an internal incident. Review the wording of each outward update separately. An agent should never have to copy one client’s payroll details to a different client.
- **Use automation where the user can verify it.** [Intercom's inbox tools](https://www.intercom.com/help/en/articles/6955446-ai-features-available-in-the-inbox) illustrate the value of conversation summaries and grounded suggestions. Start with a reviewable subject from a pasted message, exact duplicate checks and saved replies. The prototype uses local rules. Any later AI summary should link to supporting messages and require human review before sending.

## Who can do what

Each company starts with the following defaults. In **Client view**, choose **Demo roles** to switch users. Choose **Jordan Ellis** at Orbit Labs, then **Help → Ticket access**. Review an example user, select the permissions and choose **Save access**. The settings apply to this company only. **Use default settings** previews the original choices before saving. The screen follows the [Guided Studio standard](GUIDED_STUDIO_STANDARD.md).

| Role | Raise a ticket | Read all company tickets | Change company ticket permissions |
| --- | --- | --- | --- |
| HR lead | Yes | Yes | No |
| Administrator | No | Yes | Yes |
| Employee | No | No | No |

The permissions work independently in both the portal and the back office.

- **Raise tickets** lets people create, follow and reply to their own tickets. The follow-up list only offers their own open tickets, even when they can see the whole company.
- **View all tickets** shows every ticket for the signed-in company, including resolved tickets, public replies and attachments. With this permission alone the entire list is read-only. With both permissions people can reply to their own tickets. Internal support notes stay private.
- With neither permission, people see no Tickets tab, ticket history, new ticket action or reporting shortcut. Removing both permissions also hides past requests. It leaves the records available to authorised staff.

Try **Mia Chen** and **Ella Brooks**, two HR leads at Orbit Labs. Both can see both tickets under **Company tickets**. In **New ticket**, Mia’s list includes #1048 and Ella’s includes #1033. Switch to an administrator to give an employee permission to raise tickets while keeping company visibility off. Check that another company retains its original settings.

## Reporting from the current screen

People with **Raise tickets** can choose **Tickets → New ticket** in the portal. In Attendance, Payroll or Time off, **New ticket** and **Help → Report a problem** open a shorter form with the current screen already filled in.

The form shows the module, screen, company and reporter. The ticket records the time of submission and uses the first line of the description as the subject. It starts at normal priority.

Choose **Take screenshot** on either form to hide the form and capture the visible Payobook page. The address bar, bookmarks and other tabs are outside the image. Check the preview. Choose **Edit** to crop the image or cover private details, then **Save changes**. Only the edited image goes on the ticket. You can also retake or remove it.

The demo draws its own page locally. If that fails, compatible browsers offer **Try browser capture**. Choose the current tab when prompted. The demo checks the tab, takes one frame and stops sharing. You can also upload or paste a PNG, JPG or WebP image up to 2 MB.

Choose **Back to screen** to continue working or **View ticket** to review the saved context. In Payroll, try adding a reply to the same open ticket. The payroll context stays with that reply and the original Attendance details remain intact.

## Try the complete workflow

1. Open the HTML in Chrome. It starts on **Attendance → Timesheet exceptions** as Mia Chen at Orbit Labs. Choose **Help → Report a problem**. Enter “Missing Friday shift”, attach a sample screenshot if useful and choose **Create ticket**. Save the number.
2. Switch to **Demo roles → Team view**, find the number and assign the ticket. Add a **Private note**. In **Status**, choose **Waiting on client** and send a specific question.
3. In **Client view → Tickets**, look for **Your reply needed**. Check that the private note is absent. Reply with a date. In **Demo roles → Team view**, open **Needs reply**.
4. Choose **Resolve**, explain the fix and send it. In **Client view**, rate the answer or reply if the issue remains. The same ticket reopens.
5. In **Team view**, try **Import → WhatsApp → Try a sample message**. Review the proposed subject. Select the person who raised the issue. Expand the open-ticket section and choose their ticket to add a reply, or leave the selection blank to create a ticket.
6. Choose **Import → Excel → Try sample rows**. Two different requests start selected. The repeated title starts unticked. Copying your own sample rows works with Subject, Details and Priority in adjacent columns, up to 100 rows at once. The importer reads pasted cells only.
7. Drag a ticket on the board or use the status field. In list view, select several tickets to change the owner together. Use **Reports → Export CSV** for a register without conversation text. **Demo guide → Reset demo data** restores the original examples.

## How to evaluate a pilot

[Zendesk’s reporting definitions](https://support.zendesk.com/hc/en-us/articles/4408827693594-Metrics-and-attributes-for-Zendesk-Support) distinguish the first public reply from the time to resolve. Track both and include unanswered work so a fast average cannot hide a growing backlog.

| Question | Measure | How to use it |
| --- | --- | --- |
| Are requests going missing? | Sample messages and spreadsheet rows each week. Count how many distinct issues have a ticket number. | Reconcile missing entries by source. |
| Can clients find an update without chasing? | Count status-only follow-ups per 100 open tickets and test whether a client can find the next action unaided on a phone. | Review unclear status messages and overdue promises. |
| Is work owned? | Number and age of unassigned or overdue open tickets at each payroll cutoff. | Review the oldest items and assign an escalation owner. |
| Are replies useful? | Median and 90th percentile time to first public reply, time to resolution, seven-day reopen rate and feedback response rate. | Read reopened conversations alongside satisfaction scores to identify premature resolutions. |

The demo report computes the current distribution, average first public reply time and helpful ratings. The other measures above are proposed pilot measures. Compare them with a baseline from the existing process before setting targets.

## What a production release would require

Use the HTML with sample data only. It stores records locally in one browser when storage is available. The role switch simulates the views. There is no sign-in, server-side authorisation, shared database, background delivery, WhatsApp connection, inbox synchronisation or outbound notification.

For a pilot, first implement authenticated client and team access, server-enforced record and attachment permissions, a durable event history, backups, upload checks and an agreed retention policy. Next connect a single incoming channel, match a verified sender, retain provider message IDs and reconcile delivery failures. Keep manual intake available for unmatched contacts. Test a duplicate delivery, a reply after resolution, a private note, a failed upload and an attempt by one client to open another client’s ticket before expanding access.
