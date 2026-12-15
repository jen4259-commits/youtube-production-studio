class AuthenticatedTools:
    def __init__(self, provisioner, gateway, capabilities):
        self.provisioner=provisioner
        self.gateway=gateway
        self.tools={}
        for capability in capabilities:
            if capability.name in self.tools or not callable(capability.handler):
                raise ValueError("Invalid capability")
            self.tools[capability.name]=capability

    def execute(self, token, name, payload):
        actor=self.provisioner.authorize(token,name)
        if self.gateway.authenticate(token)!=actor:
            raise PermissionError("Identity mismatch")
        record=self.provisioner.roster[actor.id]
        capability=self.tools.get(name)
        if (capability is None or actor.role!="worker" or
            record["role"]!=capability.role or record["department"]!=actor.department):
            raise PermissionError("Role binding denied")
        return capability.handler(payload)
