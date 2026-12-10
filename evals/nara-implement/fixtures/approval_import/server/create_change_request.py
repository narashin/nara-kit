def normalize_approval_data(cmd):
    if not cmd.approval_required:
        approvers = distinct(a for line in (cmd.approval_lines or []) for a in line.approvers) or cmd.approvers
        return ApprovalData(approval_type=None, approvers=approvers, approval_lines=[])
    lines = cmd.approval_lines if cmd.approval_lines is not None else [ApprovalLine(0, cmd.approval_type, cmd.approvers)]
    approvers = distinct(a for line in lines for a in line.approvers)
    return ApprovalData(approval_type=lines[0].approval_type, approvers=approvers, approval_lines=lines)
