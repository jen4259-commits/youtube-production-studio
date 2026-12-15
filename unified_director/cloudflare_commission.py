"""Explicit Cloudflare commissioning; no automatic paid or local fallback."""
from .commissioning import Commissioning
from .inference_budget import InferenceBudget
from .cloudflare_reasoning import propose, MODEL

def commission(configurations, checkpoint_path, budget_path, *, free_plan_confirmed=False, limit=8):
    if free_plan_confirmed is not True:
        raise PermissionError("Confirm free plan before inference")
    budget=InferenceBudget(budget_path,limit=8)
    checkpoints=Commissioning(checkpoint_path)
    def ask(worker):
        return propose(configurations[worker],
            "State your assigned studio responsibility and one verification step. Do not claim completed work.",
            reserve=budget.reserve)
    return checkpoints.run(configurations,ask,"cloudflare:"+MODEL+":identity-v1",limit=limit)
