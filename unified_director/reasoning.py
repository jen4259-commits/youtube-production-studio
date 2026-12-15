"""Shared loopback inference client with bounded employee context."""
import json
from threading import BoundedSemaphore
from urllib.request import Request,urlopen
class Reasoning:
    def __init__(self,port=8089,timeout=180):
        self.url=f"http://127.0.0.1:{int(port)}/v1/chat/completions"
        self.timeout=timeout
        self.slots=BoundedSemaphore(1)
    def respond(self,profile,question,memories=()):
        system=json.dumps({"name":profile["name"],"role":profile["role"],"personality":profile["personality"],"responsibility":profile["responsibility"],"rules":["Do not claim unverified work. Responses are proposals, not executed actions."]})
        body={"messages":[{"role":"system","content":system},{"role":"user","content":json.dumps({"memory":list(memories)[-8:],"request":question})}],"max_tokens":256,"temperature":0.4,"stream":False}
        data=json.dumps(body).encode()
        if len(data)>24000:raise ValueError("Context exceeds budget")
        with self.slots:
            with urlopen(Request(self.url,data=data,headers={"Content-Type":"application/json"}),timeout=self.timeout) as response:
                result=json.load(response)
        answer=result["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip():raise ValueError("Empty inference")
        return {"state":"PROPOSAL","text":answer}
