"""Engine-independent interactive scene state; no renderer claims."""
import copy,json
from pathlib import Path
class Studio:
 def __init__(self):
  self.state={"room":"directors_office","actors":{},"props":{}}
  self.history=[]; self.future=[]
 def apply(self,action,**p):
  s=copy.deepcopy(self.state)
  if action=="enter":
   if p["room"] not in {"dressing_room","casting","digital_backlot","prop_warehouse","sound_studio","camera_lighting","animation","editing_theater","directors_office"}: raise ValueError("unknown room")
   s["room"]=p["room"]
  elif action=="register_actor":
   if p["id"] in s["actors"]: raise ValueError("identity already registered")
   s["actors"][p["id"]]={"identity":p["identity"],"voice":p["approved_voice"],"wardrobe":{}}
  elif action=="wardrobe":
   if p.get("asset_verified") is not True: raise ValueError("unverified wardrobe")
   s["actors"][p["id"]]["wardrobe"][p["slot"]]=p["asset"]
  elif action=="place_prop":
   if p.get("asset_verified") is not True: raise ValueError("unverified prop")
   s["props"][p["id"]]={"asset":p["asset"],"position":p["position"]}
  else: raise ValueError("unsupported action")
  self.history.append(self.state); self.state=s; self.future.clear()
 def undo(self):
  if self.history: self.future.append(self.state); self.state=self.history.pop()
 def redo(self):
  if self.future: self.history.append(self.state); self.state=self.future.pop()
 def save(self,path):
  p=Path(path); tmp=p.with_suffix(p.suffix+".tmp"); tmp.write_text(json.dumps(self.state,indent=2)); tmp.replace(p)
