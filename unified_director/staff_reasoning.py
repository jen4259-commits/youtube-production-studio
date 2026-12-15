"""Bind employee context to authenticated identity, not caller-selected profiles."""
class StaffReasoning:
    def __init__(self,service,reasoning,profiles):
        self.service=service
        self.reasoning=reasoning
        self.profiles=profiles
    def ask(self,token,question):
        actor=self.service.provisioner.authorize(token,"reasoning.ask")
        if self.service.gateway.authenticate(token)!=actor:
            raise PermissionError("Identity mismatch")
        profile=self.profiles[actor.id]
        if profile["id"]!=actor.id or profile["department"]!=actor.department:
            raise PermissionError("Profile mismatch")
        memories=self.service.recall(token)
        return self.reasoning.respond(profile,question,memories)
