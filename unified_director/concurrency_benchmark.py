"""Benchmark explicitly authorized workloads without changing commissioning receipts."""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

def benchmark(jobs, execute, *, concurrency, authorize):
    jobs=list(jobs)
    if type(concurrency) is not int or concurrency not in (4,8,16,32,60):
        raise ValueError("Unsupported concurrency")
    if not 1<=len(jobs)<=60 or len(jobs)<concurrency:
        raise ValueError("Invalid benchmark size")
    if authorize(len(jobs),concurrency) is not True:
        raise PermissionError("Benchmark not authorized")
    def run(job):
        start=monotonic()
        try:
            result=execute(job)
            if not isinstance(result,dict) or result.get("state")!="PROPOSAL" or not isinstance(result.get("text"),str) or not result["text"].strip():
                raise ValueError("Invalid response")
            return {"ok":True,"seconds":monotonic()-start,"usage":result.get("usage",{})}
        except Exception as exc:
            return {"ok":False,"seconds":monotonic()-start,"error":type(exc).__name__}
    start=monotonic()
    rows=[]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for offset in range(0,len(jobs),concurrency):
            batch=list(pool.map(run,jobs[offset:offset+concurrency]))
            rows.extend(batch)
            if not all(r["ok"] for r in batch):
                break
    elapsed=monotonic()-start
    passed=sum(r["ok"] for r in rows)
    return {"concurrency":concurrency,"requested":len(jobs),"attempted":len(rows),
            "passed":passed,"elapsed":elapsed,"throughput":passed/max(elapsed,1e-9),
            "benchmark_passed":passed==len(jobs),"rows":rows}
