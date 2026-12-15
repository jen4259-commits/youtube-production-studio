"""Search provenance inventory; results are candidates, not engine approvals."""
import json,re
def search(index,query,limit=20):
 terms=set(re.findall(r'[a-z0-9]+',query.lower()))
 results=[]
 for item in index.get("assets",[]):
  meta=item.get("metadata",{})
  words=set(re.findall(r'[a-z0-9]+',(str(meta.get("asset",""))+" "+item.get("receipt_path","")).lower()))
  score=len(terms & words)
  if score: results.append((score,item))
 return [{"score":score,"receipt":item,"requires_engine_validation":True} for score,item in sorted(results,key=lambda x:(-x[0],x[1].get("receipt_path","")))[:max(0,limit)]]
if __name__=="__main__":
 import sys
 print(json.dumps(search(json.load(sys.stdin)," ".join(sys.argv[1:])),indent=2))
