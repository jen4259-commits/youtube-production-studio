import json,subprocess,datetime
ROOT='gdrive5tb:JiNXd_Studio_5TB/Tools_And_Enhancements'
def run(*args): return subprocess.check_output(['rclone',*args])
def build():
 rows=json.loads(run('lsjson',ROOT,'--recursive','--files-only'))
 index=[]
 for row in rows:
  p=row['Path']
  if not (p.endswith('PACKAGE_RECEIPT.json') or p.endswith(('.exr.json','.jpg.json','.png.json'))): continue
  try:
   receipt=json.loads(run('cat',ROOT+'/'+p))
   index.append({'receipt_path':p,'metadata':receipt,'engine_import_verified':False})
  except Exception as e: print('BLOCKED RECEIPT',p,str(e),flush=True)
 result={'generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'receipt_count':len(index),'assets':index,'inventory_only':True}
 subprocess.run(['rclone','rcat',ROOT+'/Pipeline_Receipts/asset_search_index.json'],input=json.dumps(result).encode(),check=True)
 print('INDEXED',len(index),flush=True)
if __name__=='__main__': build()
