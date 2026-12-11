"""Recover only exact, current-master voice cache matches. Preserve all old jobs."""
import hashlib,json,shutil,tempfile
from pathlib import Path
from crushd_director_bridge import ROOT,FIELDS,MASTERS,validate
from crushd_animation_handoff import digest,atomic_json
from crushd_voice_identity import load_role
from crushd_wardrobe import load_registry,verify_set
MODEL='mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16'
def recover():
    q=ROOT/'Director_Queue'; w=Path.home()/'JiNXd_Diamond_Diagnostics/Launcher/reports/workspaces'
    rows=[]
    sets=[verify_set(s) for s in load_registry()]
    for p in sorted(q.glob('*/job.json')):
        j=json.loads(p.read_text());old=p.parent
        if j.get('voice_identity') or (old/'result.json').exists():continue
        role=j['speaker']; ref,_,ident=load_role(role)
        key=hashlib.sha256((role+j['script_sha256']+ident+MODEL).encode()).hexdigest()[:24]
        candidates=[f for f in w.rglob(key+'.mp3') if f.parent.name=='auto_voice_cache' and digest(f)==j['audio_sha256']]
        if not candidates or digest(ref)!=MASTERS[role] or not any(s['assets'][role]['sha256']==j['image_sha256'] for s in sets):
            rows.append({'old':old.name,'status':'requires_regeneration'});continue
        identity={k:j[k] for k in FIELDS if k!='voice_identity'};identity['voice_identity']=ident
        new=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24];dest=q/new
        if not dest.exists():
            with tempfile.TemporaryDirectory(prefix='.recovery-',dir=q) as t:
                stage=Path(t)
                for k in ('image','audio'):
                    n=j[k];src=old/n
                    if Path(n).name!=n or src.is_symlink() or digest(src)!=j[k+'_sha256']:raise ValueError('Legacy input changed')
                    shutil.copyfile(src,stage/n)
                atomic_json(stage/'job.json',{**j,'voice_identity':ident,'job_id':new})
                atomic_json(stage/'provenance.json',{'old_job':old.name,'cache_key':key,'cache_path':str(candidates[0]),'audio_sha256':j['audio_sha256'],'voice_identity':ident,'master_sha256':MASTERS[role]})
                stage.rename(dest)
        validate(dest);rows.append({'old':old.name,'new':new,'status':'verified_requeued'})
    return rows
if __name__=='__main__':print(json.dumps(recover(),indent=2))
