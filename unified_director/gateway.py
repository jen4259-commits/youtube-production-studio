"""Internal authenticated event gateway. Tokens are provisioned by the operator."""
import hashlib, hmac
from .authority import can_acknowledge, can_forward, can_owner_respond

class Gateway:
    def __init__(self, ledger, identities, departments):
        self.ledger=ledger
        self.identities=dict(identities)
        self.departments=dict(departments)
    def authenticate(self, token):
        digest=hashlib.sha256(token.encode()).hexdigest()
        for key, actor in self.identities.items():
            if hmac.compare_digest(key,digest):
                return actor
        raise PermissionError("Invalid credentials")
    def submit(self,token,kind,payload):
        import time
        actor=self.authenticate(token)
        if kind in {"started","heartbeat","finished","failed","issue","suggestion"}:
            if actor.role not in {"worker","head"} or not 1<=actor.department<=15:
                raise PermissionError("Worker identity required")
        elif kind in {"acknowledged","forwarded","owner_response"}:
            target=next((e for e in self.ledger.since() if e["id"]==payload.get("issue")),None)
            if target is None: raise ValueError("Unknown target")
            dept=self.departments.get(target["worker"],0)
            if kind=="acknowledged":
                allowed=target["kind"]=="issue" and can_acknowledge(actor,dept,{d for d in (dept-1,dept+1) if 1<=d<=15},time.time()-target["created"])
            elif kind=="forwarded":
                allowed=target["kind"]=="suggestion" and can_forward(actor,dept)
            else:
                allowed=target["kind"]=="suggestion" and can_owner_respond(actor)
            if not allowed: raise PermissionError("Action not authorized")
        else: raise ValueError("Unknown action")
        return self.ledger.append(actor.id,kind,payload)
