"""Explicit operator grants; character profiles cannot confer authority."""
import secrets,hashlib
from .authority import Actor
class Provisioner:
    def __init__(self,roster,approved_tools):
        self.roster={r["id"]:r for r in roster}
        self.approved_tools={k:frozenset(v) for k,v in approved_tools.items()}
        self.identities={}
        self.grants={}
    def provision(self,worker,tools):
        r=self.roster[worker]
        if r["status"]!="IDENTITY_REGISTERED": raise ValueError("Identity not registered")
        requested=frozenset(tools)
        if not requested or not requested<=self.approved_tools.get(r["role"],frozenset()): raise PermissionError("Unapproved tool")
        if worker in self.grants: raise ValueError("Already provisioned")
        token=secrets.token_urlsafe(32)
        digest=hashlib.sha256(token.encode()).hexdigest()
        self.identities[digest]=Actor(worker,"worker",r["department"])
        self.grants[worker]=requested
        return token
    def authorize(self,token,tool):
        actor=self.identities.get(hashlib.sha256(token.encode()).hexdigest())
        if actor is None or tool not in self.grants.get(actor.id,()): raise PermissionError("Denied")
        return actor
