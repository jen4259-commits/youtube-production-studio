"""Explicit registry of department capabilities. No arbitrary shell execution."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Capability:
    name: str
    role: str
    handler: object

class ToolRegistry:
    def __init__(self, capabilities):
        self._tools={}
        for c in capabilities:
            if c.name in self._tools or not callable(c.handler):
                raise ValueError("Invalid capability")
            self._tools[c.name]=c
    def available(self, role):
        return sorted(c.name for c in self._tools.values() if c.role==role)
    def execute(self, actor, name, payload):
        c=self._tools.get(name)
        if c is None or actor.role!="worker" or actor.department<1:
            raise PermissionError("Unavailable capability")
        raise PermissionError("Execution requires a verified role binding")
