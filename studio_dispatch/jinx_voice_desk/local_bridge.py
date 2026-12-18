import ryan_bridge as b
import optional_orus as orus_provider
import subprocess, os, io, base64, json, secrets, re
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
R=Path(__file__).resolve().parent.parent
m=WhisperModel('tiny.en',device='cpu',compute_type='int8',download_root=str(R/'whisper-models'),local_files_only=True)
def quick_context(history, previous_turn):
 # Grow a short window for six turns before sliding it, keeping a stable
 # prompt prefix for Ollama. At least ten prior exchanges are retained.
 return history[-(21+2*(previous_turn%6)):]
def ask(history):
 messages=[{'role':'system','content':b.PLAN+' Campus motto: Dream big, and then you are home. PIC means Partners in CrUsH. You are a separate local AI. This runtime has no calendar, contacts, browsing, or live studio controls. Never claim that you checked a schedule or know a personal acquaintance. Say plainly when you cannot verify something. In creative back-and-forth, lead with one concrete idea in two short sentences unless asked for more detail.'}]+[{'role':r,'content':t} for r,t in history]
 x=b.network('http://127.0.0.1:11434/api/chat',{'Content-Type':'application/json'},json.dumps({'model':'qwen2.5:1.5b','messages':messages,'stream':False,'keep_alive':'10m','options':{'num_predict':180}}).encode(),timeout=120)
 return x['message']['content'],[]
def speak(t):
 env=dict(os.environ,PYTHONPATH=str(R/'piper'))
 import tempfile
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'voice.wav'
  subprocess.run(['/usr/bin/python3.12','-m','piper','-m',str(R/'voices/en_US-lessac-medium.onnx'),'-f',str(p),'--',t[:2500]],env=env,check=True,timeout=60,capture_output=True)
  return {'voice_status':'LOCAL_PIPER_LESSAC','audio':base64.b64encode(p.read_bytes()).decode()}
def transcribe(data,fmt):
 if fmt not in ('webm','mp4','wav','ogg') or not 1000<=len(data)<=8000000: raise ValueError('invalid_audio')
 raw=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-t','90','-f','f32le','-ac','1','-ar','16000','pipe:1'],input=data,capture_output=True,check=True,timeout=30).stdout
 return ' '.join(s.text.strip() for s in m.transcribe(np.frombuffer(raw,dtype=np.float32))[0])
def remembered_phrase(text):
 match=re.fullmatch(r"remember[\s,]+(?:the (?:studio )?(?:word|phrase)[\s,:]+)?[\"“']?([a-zA-Z][a-zA-Z0-9 -]{0,63}?)[\"”']?[.!?]?",text.strip(),re.I)
 return match.group(1).strip() if match and len(match.group(1).split())<=6 else None

def recall_requested(text):
 return bool(re.search(r"\b(?:what (?:was|is) (?:the|that) (?:studio )?(?:word|phrase)(?: i (?:just )?asked you to remember)?|what (?:word|phrase) did i (?:just )?(?:ask you to remember|give you|say|tell you to remember)|what did i (?:just )?(?:ask|tell) you to remember|recall (?:the|my) (?:studio )?(?:word|phrase))\b",text,re.I))

def original_chat_url(path=None):
 try:
  raw=(path or (R/'private'/'original-chat.url')).read_text().strip()
 except OSError:
  return None
 return raw if re.fullmatch(r'https://chatgpt\.com/c/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',raw) else None

class LocalDesk(b.Desk):
 original_chat_url=staticmethod(original_chat_url)
 optional_orus=staticmethod(orus_provider.render)
 optional_orus_ready=staticmethod(orus_provider.ready)
 def __init__(self,db,model=ask,speaker=speak):
  self.local_model=model
  super().__init__(db,self.answer,speaker)
 def answer(self,history):
  text=history[-1][1]
  item=remembered_phrase(text)
  if item: return f"I'll remember {item}.",[]
  if recall_requested(text):
   from contextlib import closing
   with closing(self.conn()) as c:
    for (q,) in c.execute("SELECT question FROM turns WHERE lower(ltrim(question)) LIKE 'remember %' ORDER BY rowid DESC"):
     if word:=remembered_phrase(q): return f"The word you asked me to remember was {word}.",[]
   return "I don't have a saved word from you yet.",[]
  if self.local_model is ask:
   from contextlib import closing
   with closing(self.conn()) as c:
    previous_turn=c.execute('SELECT coalesce(max(rowid),0) FROM turns').fetchone()[0]
   return self.local_model(quick_context(history,previous_turn))
  return self.local_model(history)

b.transcribe=transcribe
os.environ['STUDIO_JINX_LOCAL_READY']='1'
if __name__=='__main__':
 os.umask(0o077)
 folder=R/'private';folder.mkdir(mode=0o700,exist_ok=True)
 f=folder/'founder.token'
 if not f.exists(): f.write_text(secrets.token_urlsafe(36))
 os.chmod(f,0o600)
 server=b.make_server(LocalDesk(str(folder/'conversation.sqlite3')),f.read_text().strip(),18367)
 print('LOCAL DESK READY',flush=True);server.serve_forever()
