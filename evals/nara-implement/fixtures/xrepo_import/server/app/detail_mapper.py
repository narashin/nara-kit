def to_detail(change_request, approval):
    return {
        "subject": change_request.subject,
        "approvers": change_request.approvers,
        "approval_lines": [line.to_dict() for line in approval.approval_lines] if approval else [],
    }
