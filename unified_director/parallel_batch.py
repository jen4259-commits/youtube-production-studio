"""Bounded parallel execution for already-authorized, independent assignments."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
@dataclass(frozen=True)
class BatchPolicy:
    batch_size:int=8
    max_workers:int=4
    def __post_init__(self):
        if not 1<=self.max_workers<=self.batch_size<=64:
            raise ValueError("Invalid concurrency limits")
def run_batch(assignments, execute, policy=BatchPolicy()):
    jobs=list(assignments)
    if len(jobs)>policy.batch_size:
        raise ValueError("Batch exceeds limit")
    results={}
    with ThreadPoolExecutor(max_workers=policy.max_workers) as pool:
        pending={pool.submit(execute,job):i for i,job in enumerate(jobs)}
        for future in as_completed(pending):
            i=pending[future]
            try: results[i]={"state":"RETURNED","result":future.result()}
            except Exception as exc: results[i]={"state":"FAILED","error":type(exc).__name__}
    return [results[i] for i in range(len(jobs))]
