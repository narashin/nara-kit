def to_detail(change_request, approval):
    return {
        "subject": change_request.subject,
        "approvers": change_request.approvers,
        # Servers before the multi-step release omit this key entirely.
        "approval_lines": [line.to_dict() for line in approval.approval_lines] if approval else [],
    }
