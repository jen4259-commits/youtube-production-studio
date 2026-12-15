"""Qualify concurrency tiers with fresh authorization at each stage."""
from .concurrency_benchmark import benchmark

TIERS = (4, 8, 16, 32, 60)

def qualify(jobs, execute, *, authorize, persist):
    jobs = list(jobs)
    if len(jobs) != 60:
        raise ValueError("Expected 60 specialist assignments")
    reports = []
    for tier in TIERS:
        if authorize(tier, tier) is not True:
            return {"qualified": reports[-1]["concurrency"] if reports else 0,
                    "state": "AUTHORIZATION_BLOCKED", "reports": reports}
        report = benchmark(jobs[:tier], execute, concurrency=tier,
                           authorize=lambda n,c: n == c == tier)
        if persist(report) is not True:
            raise RuntimeError("Benchmark receipt not confirmed")
        if not report["benchmark_passed"]:
            return {"qualified": reports[-1]["concurrency"] if reports else 0,
                    "state": "BENCHMARK_FAILED", "reports": reports+[report]}
        reports.append(report)
    return {"qualified": 60, "state": "BENCHMARK_PASSED", "reports": reports}
