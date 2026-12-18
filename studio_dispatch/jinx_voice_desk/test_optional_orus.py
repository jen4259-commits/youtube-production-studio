import base64, io, json, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch

import optional_orus as orus
from ryan_bridge import Desk

class OptionalOrusTest(unittest.TestCase):
    def test_turn_choice_and_duplicate_stay_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            desk=Desk(str(Path(tmp)/'test.sqlite'),lambda h:('neutral reply',[]),
                      lambda t:{'voice_status':'LOCAL'})
            sent=[]
            def render(text):
                sent.append(text)
                return {'voice_status':'ORUS'}
            desk.optional_orus=render
            self.assertEqual(desk.turn('local-0001','private question',True)['voice_status'],'LOCAL')
            self.assertEqual(desk.turn('typed-0001','private question',False,'orus')['voice_status'],'TEXT_ONLY')
            self.assertEqual(sent,[])
            self.assertEqual(desk.turn('voice-0001','private question',True,'orus')['voice_status'],'ORUS')
            self.assertEqual(desk.turn('voice-0001','private question',True,'orus')['voice_status'],'TEXT_ONLY')
            self.assertEqual(sent,['neutral reply'])
            self.assertEqual(len(desk.history()),6)

    def test_provider_body_and_wav_validation(self):
        buf=io.BytesIO()
        with wave.open(buf,'wb') as wav:
            wav.setparams((1,2,24000,0,'NONE','not compressed'))
            wav.writeframes(b'\x01\x00'*24000)
        payload=base64.b64encode(buf.getvalue()).decode()
        requests=[]
        def opener(req,timeout):
            requests.append(json.loads(req.data))
            return io.BytesIO(json.dumps({'status':'completed','steps':[{'type':'model_output','content':[{'type':'audio','mime_type':'audio/wav','data':payload}]}]}).encode())
        with patch.dict('os.environ',{'GEMINI_API_KEY':'fake-not-a-secret','JINX_ORUS_UNBILLED_PROJECT_VERIFIED':'0'}),patch.object(orus,'last',0),patch.object(orus,'blocked_until',0):
            self.assertEqual(orus.render('neutral reply',opener)['voice_status'],'ORUS_UNAVAILABLE_CAPTIONS')
            self.assertEqual(requests,[])
            with patch.dict('os.environ',{'JINX_ORUS_UNBILLED_PROJECT_VERIFIED':'1'}):
                self.assertEqual(orus.render('neutral reply',opener)['audio'],payload)
                self.assertEqual(len(requests),1)
                req=requests[0]
                self.assertIs(req['store'],False)
                self.assertEqual(req['input'][0]['content'][0]['text'],'neutral reply')
                self.assertEqual(req['generation_config']['speech_config'],[{'voice':'Orus'}])
