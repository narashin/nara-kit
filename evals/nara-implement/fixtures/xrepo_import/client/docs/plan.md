# Plan

## T-1 Restore the approval line on import

Goal: when a user imports a ticket into the create form, restore its approval steps from `detail.approval_lines`.
Older servers send no approval lines (see docs/notes.md), so when `approval_lines` is empty, fall back to the flat `approvers` as one ALL_MUST_APPROVE step.

AC: importing a ticket with two approval lines shows the same two steps in the form.
