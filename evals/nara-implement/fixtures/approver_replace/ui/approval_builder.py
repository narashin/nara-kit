MAX_APPROVERS_PER_STEP = 5

class ApprovalBuilder:
    """Multi-step approval line: steps, approvers per step, all/any condition."""

    def search(self, keyword, assignee):
        return [e for e in employees(keyword) if e.name != assignee]

    def can_add(self, step):
        return len(step.approvers) < MAX_APPROVERS_PER_STEP
