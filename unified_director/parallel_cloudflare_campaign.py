"""Parallel campaign with explicit externally verified quota authorization."""
from pathlib import Path
from .parallel_commission import run
from .shared_commission import import_cloudflare
from .provider_router import ProviderRouter
from .inference_budget import InferenceBudget
from .cloudflare_reasoning import propose

def campaign(configurations, receipts, *, free_plan_confirmed=False,
             verified_request_allowance=0, concurrency=4):
    if free_plan_confirmed is not True:
        raise PermissionError("Free plan confirmation required")
    if type(verified_request_allowance) is not int or not 1<=verified_request_allowance<=60:
        raise PermissionError("Verified daily request allowance required")
    root=Path(receipts)
    shared=root/"shared_staff.db"
    budget=InferenceBudget(root/"cloudflare_budget.db",limit=verified_request_allowance)
    import_cloudflare(shared,root/"cloudflare_staff.db",configurations)
    router=ProviderRouter(
        {"cloudflare":lambda worker,task:propose(worker,task,reserve=budget.reserve)},
        lambda provider:provider=="cloudflare" and free_plan_confirmed)
    return run(shared,configurations,router,"cloudflare",limit=60,concurrency=concurrency)
