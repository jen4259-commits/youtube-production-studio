import base64,io,json,tempfile,threading,urllib.request,urllib.error,wave
from pathlib import Path
import local_bridge as l
from ryan_bridge import Desk,make_server
def serve(path):
 s=make_server(Desk(path,l.ask,l.speak),'private-verification-test-only-42',0)
 threading.Thread(target=s.serve_forever,daemon=True).start()
 return s
def fetch(s,url,body=None,auth=True):
 h={'Authorization':'Bearer private-verification-test-only-42'} if auth else {}
 d=None if body is None else json.dumps(body).encode()
 return urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{s.server_port}'+url,data=d,headers=h),timeout=175).read()
with tempfile.TemporaryDirectory() as d:
 db=str(Path(d)/'probe.sqlite3')
 s=serve(db)
 assert json.loads(fetch(s,'/status'))['local_configured']
 try:
  fetch(s,'/history',auth=False); raise AssertionError('authorization missing')
 except urllib.error.HTTPError as e: assert e.code==401
 print('PRIVATE_AUTH_AND_LOCAL_READY_PASS',flush=True)
 fx=l.speak('Remember the studio word sapphire for the next turn.')
 tr=json.loads(fetch(s,'/transcribe',{'audio':fx['audio'],'format':'wav'}))['text']
 assert 'sapphire' in tr.lower(),tr
 print('WHISPER_HTTP_PASS',tr,flush=True)
 t=json.loads(fetch(s,'/turn',{'id':'fixture-001','text':tr,'listen':True}))
 assert t['text'] and t['voice_status']=='LOCAL_PIPER_LESSAC'
 with wave.open(io.BytesIO(base64.b64decode(t['audio']))) as w: assert w.getnframes()>0
 print('QWEN_TO_PIPER_HTTP_PASS',flush=True)
 s.shutdown();s.server_close()
 s=serve(db)
 h=json.loads(fetch(s,'/history'))['history']
 assert len(h)==2 and h[0][1]==tr
 t=json.loads(fetch(s,'/turn',{'id':'fixture-002','text':'What was the studio word I just asked you to remember? Reply with just that word.','listen':False}))
 assert 'sapphire' in t['text'].lower(),t['text']
 print('RESTART_AND_CONTEXT_PASS',flush=True)
 s.shutdown();s.server_close()
