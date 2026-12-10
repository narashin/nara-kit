from dataclasses import dataclass, field

@dataclass
class ApprovalLine:
    sequence: int
    approval_type: str  # "ALL_MUST_APPROVE" | "ONE_MUST_APPROVE"
    approvers: list

@dataclass
class TicketDetail:
    subject: str
    approvers: list
    approval_lines: list = field(default_factory=list)  # may be missing on old servers
