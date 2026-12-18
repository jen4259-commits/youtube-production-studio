import tempfile, pathlib
from local_bridge import LocalDesk
with tempfile.TemporaryDirectory() as tmp:
 p=str(pathlib.Path(tmp)/'test.sqlite3')
 def model(_):return 'normal local reply',[]
 d=LocalDesk(p,model,lambda _: {})
 q='What was that word I asked you to remember?'
 assert "don't have" in d.turn('test-0000',q)['text']
 assert "Bluebird" in d.turn('test-0001','Remember Bluebird.')['text']
 for i in range(45): assert d.turn(f'ordinary-{i}','Hello')['text']=='normal local reply'
 d=LocalDesk(p,model,lambda _: {})
 assert 'Bluebird' in d.turn('test-0002',q)['text']
 assert "Silver comet" in d.turn('test-0003','Remember the phrase Silver comet.')['text']
 assert 'Silver comet' in d.turn('test-0004','What word did I give you?')['text']
 d.clear()
 assert "don't have" in d.turn('test-0005',q)['text']
 print('PERSISTENT_RECALL_PASS (Bluebird, restart, 45 intervening turns, replacement, clear)')
