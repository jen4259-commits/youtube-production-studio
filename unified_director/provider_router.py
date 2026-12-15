"""Route proposals only through explicitly authorized providers."""
class ProviderRouter:
    def __init__(self, providers, authorize):
        self.providers = dict(providers)
        self.authorize = authorize

    def propose(self, provider, worker, task):
        if provider not in self.providers:
            raise ValueError("Unknown provider")
        if self.authorize(provider) is not True:
            raise PermissionError("Provider not authorized")
        result = self.providers[provider](worker, task)
        if result.get("state") != "PROPOSAL" or not isinstance(result.get("text"), str) or not result["text"].strip():
            raise ValueError("Invalid proposal")
        if result.get("provider") != provider:
            raise ValueError("Provider identity mismatch")
        return result
