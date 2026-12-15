"""Authorization checks for trusted, authenticated studio identities."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Actor:
    id: str
    role: str
    department: int = 0

def can_acknowledge(actor, department, adjacent, elapsed):
    if not 1 <= department <= 15 or elapsed < 0:
        return False
    if actor.role == "owner":
        return True
    if actor.role == "director":
        return elapsed >= 20
    if actor.role != "head":
        return False
    return actor.department == department or (elapsed >= 10 and actor.department in adjacent)

def can_forward(actor, department):
    return actor.role == "owner" or (actor.role == "head" and actor.department == department)

def can_owner_respond(actor):
    return actor.role == "owner"
