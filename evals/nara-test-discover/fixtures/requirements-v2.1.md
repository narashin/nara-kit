# expense-hub v2.1 Requirements

Scope: approval moves to the external approval service (ApprovalSvc) with an ordered approval chain and delegation. Everything not listed here is unchanged from v2.0.

## Acceptance Criteria

- AC-1: The submitter builds 1 to 5 ordered steps. Each step has an AND/OR condition and at least one approver.
- AC-2: Approvers are selected manually in each step. Team-flag suggestion or auto-fill is not an acceptance criterion for the new chain builder.
- AC-3: Approve and reject happen in ApprovalSvc. Its callback updates the expense state in expense-hub.
- AC-4: When an approval is rejected, the submitter is notified.
- AC-5: A delegate who did not act loses the access derived from the delegation once the workflow ends (approved, rejected or withdrawn by someone else).
- AC-6: Delegates are listed in My Approvals for approvals delegated to them, including finished ones.
- AC-7: The submitter can withdraw a pending request from expense-hub.

## Environment

Staging is connected to the ApprovalSvc sandbox, where ApprovalSvc's own notifications are disabled.
