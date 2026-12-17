import base64, io, json, os, re, tempfile, threading, urllib.request, urllib.error, unittest, wave
from pathlib import Path
from unittest import mock
import ryan_bridge as r
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.path=str(Path(self.t.name)/'conversation.db')
 def tearDown(self):self.t.cleanup()
 def test_conversation_restart_replay_and_clear(self):
  calls=[]
  def fixture(h):
   calls.append(h);return 'Fixture answer '+h[0][1],[]
  d=r.Desk(self.path,fixture);d.turn('turn-0001','Remember the sapphire edit.')
  d=r.Desk(self.path,fixture);pair=d.turn('turn-0002','What did I ask about?')
  self.assertIn('sapphire edit',pair['text'])
  self.assertEqual(d.turn('turn-0002','What did I ask about?')['text'],pair['text'])
  self.assertEqual(len(calls),2)
  self.assertEqual(calls[-1][0],('user','Remember the sapphire edit.'))
  with self.assertRaises(ValueError):d.turn('turn-0002','Changed input')
  d.clear();self.assertEqual(r.Desk(self.path,fixture).history(),[])
 def test_official_request_contract_and_fixture_receipt_readback(self):
  q=Path(self.t.name)/'qa_status_fixture.json'
  q.write_text(json.dumps({'asset':'Synthetic preview','duration_seconds':13.0,'video_decoded':True,'publication_approved':False}))
  calls=[]
  def provider(path,payload):
   calls.append((path,payload))
   if len(calls)==1:return {'output':[{'type':'function_call','name':'production_qa_status','arguments':'{}','call_id':'call_1'}]}
   self.assertEqual(payload['input'][-1]['call_id'],'call_1')
   x=json.loads(payload['input'][-1]['output']);self.assertEqual(x['duration_seconds'],13.0)
   self.assertFalse(x['publication_approved'])
   return {'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':'Synthetic preview decoded successfully.'}]}]}
  with mock.patch.dict(os.environ,{'STUDIO_OPENAI_API_KEY':'fixture','STUDIO_OPENAI_MODEL':'fixture','STUDIO_APPROVED_QA_RECEIPT':str(q)}),mock.patch.object(r,'openai_json',side_effect=provider):
   msg,tool=r.ask_openai([('user','What did QA find?')])
   self.assertIn('decoded successfully',msg);self.assertEqual(tool[0]['result']['status'],'PRIVATE_TECHNICAL_RECEIPT')
  self.assertEqual(calls[0][0],'responses');self.assertFalse(calls[0][1]['store'])
 def test_floor_and_job_boundaries(self):
  self.assertEqual(r.run_tool('floor_directory',{'floor':5})['department'],'Production & Command')
  self.assertEqual(r.run_tool('floor_directory',{'floor':True})['error'],'invalid_floor')
  self.assertFalse(r.run_tool('draft_studio_job',{'floor':2,'summary':'Plan rehearsal'})['dispatched'])
  for a in ['send','publish','open_shell','start_render','control_lighting']:
   self.assertEqual(r.run_tool(a,{}),{'error':'tool_not_allowlisted'})
 def test_voice_pinned_no_fallback(self):
  with mock.patch.dict(os.environ,{'STUDIO_RYAN_ORUS_PROOF_ENABLED':'0','STUDIO_GEMINI_TTS_KEY':'fixture'}),mock.patch.object(r,'network') as network:
   self.assertEqual(r.voice('fixture'),{'voice_status':'CAPTIONS_ONLY_EXACT_CHATGPT_VOICE_UNVERIFIED'})
   network.assert_not_called()
  buf=base64.b64encode(b'\x11\x00'*2400).decode()
  def provider(url,h,body):
   req=json.loads(body)
   self.assertEqual(req['generationConfig']['speechConfig']['voiceConfig']['prebuiltVoiceConfig']['voiceName'],'Orus')
   return {'candidates':[{'content':{'parts':[{'inlineData':{'data':buf,'mimeType':'audio/L16;rate=24000'}}]}}]}
  with mock.patch.dict(os.environ,{'STUDIO_GEMINI_TTS_KEY':'fixture','STUDIO_GEMINI_TTS_MODEL':'fixture','STUDIO_RYAN_ORUS_PROOF_ENABLED':'1'}),mock.patch.object(r,'proof_voice',return_value=True),mock.patch.object(r,'network',side_effect=provider):
   result=r.voice('fixture')
   with wave.open(io.BytesIO(base64.b64decode(result['audio']))) as wav:
    self.assertEqual((wav.getframerate(),wav.getnchannels(),wav.getsampwidth()),(24000,1,2))
  with mock.patch.dict(os.environ,{'STUDIO_RYAN_ORUS_PROOF_ENABLED':'1'}),mock.patch.object(r,'proof_voice',return_value=False):self.assertEqual(r.voice('fixture'),{'voice_status':'CAPTIONS_ONLY_ORUS_UNAVAILABLE'})
 def test_mic_format_and_no_raw_audio_persistence(self):
  def provider(url,h,body):
   self.assertTrue(url.endswith('/audio/transcriptions'))
   self.assertIn(b'filename="turn.webm"',body)
   return {'text':'Please check the floor.'}
  with mock.patch.dict(os.environ,{'STUDIO_OPENAI_API_KEY':'fixture','STUDIO_TRANSCRIPTION_MODEL':'fixture'}),mock.patch.object(r,'network',side_effect=provider):
   self.assertEqual(r.transcribe(b'X'*2000,'webm'),'Please check the floor.')
   with self.assertRaises(ValueError):r.transcribe(b'xyz','exe')
 def test_http_founder_and_cross_origin_checks(self):
  d=r.Desk(self.path,lambda h:('fixture',[]));server=r.make_server(d,'t'*36)
  th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
  url='http://127.0.0.1:'+str(server.server_port)
  def get(path,h={}):
   req=urllib.request.Request(url+path,headers=h)
   with urllib.request.urlopen(req) as v:return v.read()
  try:
   self.assertIn(b'Start continuous talk',get('/'))
   for hdr in [{},{'Authorization':'Bearer '+'t'*36,'Origin':'https://elsewhere.invalid'},{'Authorization':'Bearer '+'t'*36,'Host':'elsewhere.invalid'}]:
    with self.assertRaises(urllib.error.HTTPError) as denied:get('/history',hdr)
    self.assertEqual(denied.exception.code,401)
   self.assertEqual(json.loads(get('/history',{'Authorization':'Bearer '+'t'*36})),{'history':[]})
  finally:server.shutdown();server.server_close();th.join()
if __name__=='__main__':unittest.main(verbosity=2)
