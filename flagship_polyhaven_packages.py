import urllib.request,json,subprocess,hashlib
from pathlib import PurePosixPath
root='gdrive5tb:JiNXd_Studio_5TB/Tools_And_Enhancements/Digital_Backlot/'
def get(u):
 if not u.startswith(('https://api.polyhaven.com/','https://dl.polyhaven.org/')): raise ValueError('unapproved host')
 return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'JiNXdStudio/1.0'}),timeout=90)
def ingest(asset):
 with get('https://api.polyhaven.com/files/'+asset) as f: m=json.load(f)
 obj=m['blend']['1k']['blend']
 files={obj['url'].rsplit('/',1)[-1]:obj,**obj.get('include',{})}
 if sum(x['size'] for x in files.values())>150000000: raise ValueError('package budget')
 receipts=[]
 for name,x in files.items():
  p=PurePosixPath(name)
  if p.is_absolute() or '..' in p.parts: raise ValueError('unsafe path')
  with get(x['url']) as f: data=f.read(x['size']+1)
  if len(data)!=x['size'] or hashlib.md5(data).hexdigest()!=x['md5']: raise ValueError('source mismatch')
  dest=root+asset+'/'+name
  subprocess.run(['rclone','rcat',dest],input=data,check=True)
  sha=hashlib.sha256(data).hexdigest()
  if hashlib.sha256(subprocess.check_output(['rclone','cat',dest])).hexdigest()!=sha: raise ValueError('remote mismatch')
  receipts.append(dict(path=name,sha256=sha,bytes=len(data),source=x['url']))
 receipt=dict(asset=asset,license='CC0',credit='Powered by Poly Haven',files=receipts,package_checksum_verified=True,engine_import_verified=False)
 subprocess.run(['rclone','rcat',root+asset+'/PACKAGE_RECEIPT.json'],input=json.dumps(receipt).encode(),check=True)
 print('VERIFIED PACKAGE',asset,len(receipts),flush=True)
if __name__=='__main__':
 import sys
 for asset in sys.argv[1:]:
  try: ingest(asset)
  except Exception as e: print('BLOCKED',asset,str(e),flush=True)
