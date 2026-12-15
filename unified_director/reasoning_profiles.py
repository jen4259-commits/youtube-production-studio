"""Proposed workload profiles; not authorization to spend or execute."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Profile:
    max_tokens: int
    concurrency: int
    pool: str

PROFILES = {
    "commissioning": Profile(96,4,"production"),
    "routine": Profile(512,4,"production"),
    "complex": Profile(1024,4,"production"),
    "research": Profile(1024,4,"research"),
    "executive": Profile(1024,2,"executive"),
}
DAILY_NEURON_TARGETS = {"production":6000,"research":2000,"executive":2000}

def profile(name):
    return PROFILES[name]

def next_concurrency(current, *, benchmark_passed, quota_verified):
    if current not in (4,8,16):
        raise ValueError("Unsupported concurrency tier")
    if benchmark_passed is True and quota_verified is True:
        return min(current*2,16)
    return current
