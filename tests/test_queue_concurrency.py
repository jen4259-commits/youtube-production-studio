from crushd_operations_queue import Queue

def test_independent_workers_share_capacity(tmp_path,monkeypatch):
    monkeypatch.setenv('CRUSH3D_QUEUE_CONCURRENCY','3')
    a=Queue(tmp_path/'queue.db'); b=Queue(tmp_path/'queue.db')
    try:
        ids={a.enqueue(kind,{'case':kind}) for kind in ('fresh_assignment','animation_return','private_finishing','source_recheck')}
        jobs=[a.claim(),b.claim(),a.claim()]
        assert len({j['id'] for j in jobs})==3
        assert b.claim() is None
        a.finish(jobs[0]['id'],jobs[0]['lease'],{},complete=True)
        assert b.claim()['id'] in ids-{j['id'] for j in jobs}
    finally:a.close();b.close()
