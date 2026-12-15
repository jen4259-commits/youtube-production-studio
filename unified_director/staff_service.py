"""Authenticated staff service; never accept caller-supplied Actor objects."""
class StaffService:
    def __init__(self,provisioner,memory,gateway):
        self.provisioner=provisioner
        self.memory=memory
        self.gateway=gateway
    def remember(self,token,content):
        actor=self.provisioner.authorize(token,"memory.write")
        if self.gateway.authenticate(token)!=actor: raise PermissionError("Identity mismatch")
        self.memory.append(actor,content)
    def recall(self,token):
        actor=self.provisioner.authorize(token,"memory.read")
        if self.gateway.authenticate(token)!=actor: raise PermissionError("Identity mismatch")
        return self.memory.read(actor)
    def heartbeat(self,token):
        actor=self.provisioner.authorize(token,"telemetry.heartbeat")
        if self.gateway.authenticate(token)!=actor: raise PermissionError("Identity mismatch")
        return self.gateway.submit(token,"heartbeat",{})
