"""Resume shared commissioning using the explicitly confirmed free provider."""
from .provider_router import ProviderRouter
from .shared_commission import run_shared, import_cloudflare
from .inference_budget import InferenceBudget
from .cloudflare_reasoning import propose

def run(configurations, receipts, *, free_plan_confirmed=False, limit=8):
    from pathlib import Path
    if free_plan_confirmed is not True:
        raise PermissionError("Free plan confirmation required")
    if type(limit) is not int or not 1<=limit<=8:
        raise ValueError("Batch must contain 1 to 8 employees")
    root=Path(receipts)
    shared=root/"shared_staff.db"
    budget=InferenceBudget(root/"cloudflare_budget.db",limit=8)
    import_cloudflare(shared,root/"cloudflare_staff.db",configurations)
    router=ProviderRouter(
        {"cloudflare":lambda worker,task:propose(worker,task,reserve=budget.reserve)},
        lambda provider:provider=="cloudflare" and free_plan_confirmed)
    return run_shared(shared,configurations,router,"cloudflare",limit=limit)
