# expense-hub QA Plan v2.0 (executed)

Tester: qa-user-1 · Environment: staging · Overall: Pass

| # | Case | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| 3.1 | Submit expense | Submitter fills all required fields and submits | Expense moves to PENDING_APPROVAL | Pass |
| 3.2 | Required field missing | Submit without amount | Validation error, nothing saved | Pass |
| 4.3 | Approver suggestion | In a team context, open the Approver picker | Team members flagged as approver are suggested; search outside the team still works | Pass |
| 5.4 | My Approvals detail | Any user listed in My Approvals opens one of its items | The approval detail opens; being listed is enough to open it | Pass |
| 6.2 | Calendar day by timezone | Note an expense's day, switch the header timezone, reopen Calendar | The expense moves to its day in the new timezone | Pass |
| 6.3 | Multi-day expense display | Open Calendar with an expense whose period spans 2+ days | Shown as a thin bar across each day of the period | Pass |
| 6.4 | Same-day expense display | Open Calendar with an expense that starts and ends on one day | Shown as a large box inside that day | Pass |
| 7.1 | Rejection email | Approver rejects an expense | Submitter receives an email linking to the rework draft | Pass (manual) |
| 7.2 | Approval email | Approver approves an expense | Submitter receives an approval email | Pass (manual) |
