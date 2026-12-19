from crushd_operations_queue import Queue

def test_cloud_queue_path(monkeypatch,tmp_path):
    path=tmp_path/'private'/'queue.sqlite3'
    monkeypatch.setenv('CRUSH3D_OPERATIONS_QUEUE',str(path))
    q=Queue()
    try:
        job=q.enqueue('fresh_assignment',{'episode':'test'})
        assert q.claim()['id']==job
        assert path.is_file()
    finally:q.close()
