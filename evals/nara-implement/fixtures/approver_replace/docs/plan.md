# Plan

## T-1 Replace the Manager field with the approval line builder

Goal: `build_form` mounts `ApprovalBuilder` instead of `ManagerSelector`. Keep `ManagerSelector` in the tree as an unused fallback.

AC: the create form shows the approval line builder with Add Step.
