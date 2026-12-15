"""Run bounded batches of trusted media assignments using existing receipt validation."""
from .parallel_batch import BatchPolicy,run_batch
from .media_runner import run_media

def process_batch(queue,registry,root,policy=BatchPolicy(),lease=30,timeout=120):
    # Claim only immediately available slots, avoiding idle lease expiration.
    claims=queue.claim_batch(min(policy.batch_size,policy.max_workers),lease)
    return run_batch(claims,lambda claim:run_media(queue,claim,registry,root,lease=lease,timeout=timeout),policy)
