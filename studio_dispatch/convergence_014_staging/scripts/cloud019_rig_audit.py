import bpy, json, hashlib, math, sys
from pathlib import Path
args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
if len(args)!=2: raise SystemExit("Usage: blender --background --python cloud019_rig_audit.py -- ASSET.glb OUTPUT.json")
asset=Path(args[0]).resolve(); out=Path(args[1]).resolve()
if out.exists(): raise FileExistsError(out)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(asset))
scene=bpy.context.scene
arms=[o for o in scene.objects if o.type=="ARMATURE"]
meshes=[o for o in scene.objects if o.type=="MESH"]
armdata=[]
for a in arms:
    bones=list(a.data.bones)
    armdata.append({"name":a.name,"bones":len(bones),"roots":sum(b.parent is None for b in bones),"nonfinite_transforms":sum(not all(math.isfinite(v) for row in b.matrix_local for v in row) for b in bones)})
meshdata=[]
for m in meshes:
    modifiers=[x for x in m.modifiers if x.type=="ARMATURE" and x.object]
    joint_names=set(b.name for mod in modifiers for b in mod.object.data.bones)
    bound_indices={g.index for g in m.vertex_groups if g.name in joint_names}
    bound=0; unnormalized=0; no_weights=0; min_sum=1.0; max_sum=0.0
    for v in m.data.vertices:
        total=sum(g.weight for g in v.groups if g.group in bound_indices)
        if total>0:
            bound+=1; min_sum=min(min_sum,total); max_sum=max(max_sum,total)
            if abs(total-1)>0.001: unnormalized+=1
        else: no_weights+=1
    keys=[k.name for k in m.data.shape_keys.key_blocks if k.name!="Basis"] if m.data.shape_keys else []
    meshdata.append({"name":m.name,"vertices":len(m.data.vertices),"armature_modifiers":len(modifiers),"bound_vertices":bound,"unbound_vertices":no_weights,"unnormalized_bound_vertices":unnormalized,"minimum_weight_sum":min_sum if bound else None,"maximum_weight_sum":max_sum if bound else None,"morph_count":len(keys),"morph_names":keys})
actions=[{"name":a.name,"start":float(a.frame_range[0]),"end":float(a.frame_range[1])} for a in bpy.data.actions]
frame_samples=[]
for frame in sorted({int(scene.frame_start),int((scene.frame_start+scene.frame_end)/2),int(scene.frame_end)}):
    scene.frame_set(frame)
    depsgraph=bpy.context.evaluated_depsgraph_get()
    n=0; bad=0
    for m in meshes:
        ev=m.evaluated_get(depsgraph)
        temp=ev.to_mesh()
        try:
            for idx in range(0,len(temp.vertices),max(1,len(temp.vertices)//512)):
                v=temp.vertices[idx]
                n+=1
                if not all(math.isfinite(c) for c in v.co): bad+=1
        finally: ev.to_mesh_clear()
    frame_samples.append({"frame":frame,"sampled_vertices":n,"nonfinite_vertices":bad})
clip_samples=[]
for arm in arms:
    anim=arm.animation_data
    if not anim: continue
    for track in anim.nla_tracks: track.mute=True
    for action in bpy.data.actions:
        slots=[s for s in action.slots if s.target_id_type=="OBJECT" and s.identifier.endswith(arm.name)]
        if len(slots)!=1: continue
        anim.action=action
        anim.action_slot=slots[0]
        start,end=map(float,action.frame_range)
        frames=[start+(end-start)*p for p in (0,.25,.5,.75,1)]
        first_bones=None; first_mesh=None; max_bone_delta=0.; max_mesh_delta=0.; nonfinite=0; samples=0
        body=next((m for m in meshes if m.name=="Human"),None)
        for frame in frames:
            integer=math.floor(frame)
            scene.frame_set(integer,subframe=frame-integer)
            bpy.context.view_layer.update()
            bvals=[float(x) for b in arm.pose.bones for row in b.matrix for x in row]
            if first_bones is None: first_bones=bvals
            nonfinite+=sum(not math.isfinite(x) for x in bvals)
            max_bone_delta=max(max_bone_delta,max(abs(x-y) for x,y in zip(first_bones,bvals)))
            if body:
                ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get()); temp=ev.to_mesh()
                try:
                    data=[float(c) for i in range(0,len(temp.vertices),max(1,len(temp.vertices)//512)) for c in temp.vertices[i].co]
                    if first_mesh is None: first_mesh=data
                    samples+=len(data)//3
                    nonfinite+=sum(not math.isfinite(x) for x in data)
                    max_mesh_delta=max(max_mesh_delta,max(abs(x-y) for x,y in zip(first_mesh,data)))
                finally: ev.to_mesh_clear()
        clip_samples.append({"action":action.name,"frames":frames,"bone_matrix_max_delta":max_bone_delta,"body_coordinate_max_delta":max_mesh_delta,"sampled_vertices":samples,"nonfinite_values":nonfinite})

result={"status":"standin_technical_inspection_only","asset":asset.name,"sha256":hashlib.sha256(asset.read_bytes()).hexdigest(),"blender_version":bpy.app.version_string,"arms":armdata,"meshes":meshdata,"actions":actions,"scene_frame_samples":frame_samples,"clip_samples":clip_samples,"approved_ryan":False,"production_cast_certified":False,"not_verified":["approved cast visual identity","visual deformation quality against approved reference poses","retargeting across approved characters","IK/FK","lip-sync visual timing","clinical/cinematic render quality"]}
out.write_text(json.dumps(result,indent=2)+"\n")
print("CLOUD_RIG_AUDIT="+json.dumps({"asset":result["asset"],"sha256":result["sha256"],"blender_version":result["blender_version"],"arms":armdata,"meshes":[{k:v for k,v in m.items() if k!="morph_names"} for m in meshdata],"actions":actions,"scene_frame_samples":frame_samples,"clip_samples":clip_samples,"approved_ryan":False}))
