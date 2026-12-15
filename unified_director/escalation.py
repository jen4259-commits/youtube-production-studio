"""Deterministic escalation rules; timestamps supplied by trusted runtime."""
def escalation(elapsed, acknowledged=False, adjacent_acknowledged=False):
    if elapsed < 0:
        raise ValueError("Negative elapsed time")
    if acknowledged or adjacent_acknowledged:
        return "ACKNOWLEDGED"
    if elapsed >= 20:
        return "JINX"
    if elapsed >= 10:
        return "ADJACENT_DEPARTMENT"
    return "DEPARTMENT_HEAD"

def suggestion_status(elapsed, forwarded=False, owner_responded=False):
    if elapsed < 0:
        raise ValueError("Negative elapsed time")
    if owner_responded:
        return "RESPONDED"
    if elapsed >= 172800:
        return "ESCALATE_OWNER_PENDING" if forwarded else "ESCALATE_FORWARDING_UNVERIFIED"
    return "OWNER_PENDING" if forwarded else "SUPERVISOR_PENDING"
