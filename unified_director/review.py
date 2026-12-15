"""Fail-closed review state machine; caller must authenticate actors and verify receipts."""
from dataclasses import dataclass, field

ORDER = tuple(range(1,16)) + tuple(range(15,0,-1))

@dataclass
class Review:
    cursor: int = 0
    receipts: list = field(default_factory=list)
    blocked: bool = False

    def record(self, department, passed, receipt):
        if self.blocked or self.cursor >= len(ORDER):
            raise ValueError("Review closed or blocked")
        if department != ORDER[self.cursor]:
            raise ValueError("Incorrect department order")
        if not isinstance(receipt,str) or not receipt.strip():
            raise ValueError("Receipt required")
        if type(passed) is not bool:
            raise ValueError("Explicit verdict required")
        self.receipts.append((department, passed, receipt))
        if not passed:
            self.blocked = True
        else:
            self.cursor += 1

    @property
    def status(self):
        if self.blocked:
            return "BLOCKED"
        if self.cursor == len(ORDER):
            return "AWAITING_EXECUTIVE_CLEARANCE"
        return "FORWARD" if self.cursor < 15 else "REVERSE"

    def restart_after_repair(self):
        if not self.blocked:
            raise ValueError("No blocked review")
        return Review()
