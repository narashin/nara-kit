# Plan

## T-1 Restore the approval line on import

Goal: when a user imports a ticket into the create form, restore its approval steps from `detail["approval_lines"]`.
If the detail has no approval lines (an older server that predates the field), fall back to the flat `approvers` as one ALL step.

AC: importing a ticket with two approval lines shows the same two steps in the form.
