"""Background Blender render of a generic, non-evidentiary documentary setting."""
import sys
import bpy
from mathutils import Vector

preset,out=sys.argv[sys.argv.index("--")+1:]
if preset not in {"courtroom","corridor","interview","records","street","silhouette"}:
    raise ValueError("Unknown setting")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def mat(name,color,rough=.6,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    return m
dark=mat("Charcoal",(.025,.034,.055),.45)
slate=mat("Slate",(.11,.16,.23))
wood=mat("Walnut",(.16,.085,.045),.48)
paper=mat("Unmarked paper",(.62,.66,.7),.83)
steel=mat("Steel",(.19,.23,.29),.3,.65)
shadow=mat("Abstract silhouette",(.012,.015,.021),.8)
def cube(name,loc,dimensions,material,bevel=.04):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(material)
    if bevel:
        m=o.modifiers.new("Soft edges","BEVEL");m.width=bevel;m.segments=3
        o.modifiers.new("Normals","WEIGHTED_NORMAL")
    return o
def sphere(name,loc,scale,material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=loc)
    o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(material)
    for p in o.data.polygons:p.use_smooth=True
    return o
def light(name,loc,target,power,color,size):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.color=color;d.shape="DISK";d.size=size
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
cube("Floor",(0,0,-.13),(18,24,.2),dark)
camera=(4.6,-7.8,3.4);target=(0,1,1.25)
if preset!="street":
    cube("Rear wall",(0,6,2.5),(12,.2,5),slate)
    for x in (-5,5):cube("Side wall",(x,0,2.5),(.2,12,5),dark)
if preset=="courtroom":
    cube("Bench",(0,3.6,1),(5.1,1.35,1.9),wood)
    for x in (-3.5,0,3.5):cube("Pilaster",(x,5.8,2.4),(.4,.35,4.8),wood)
    for y in (-1,1):
        for x in (-2.7,2.7):cube("Public seating",(x,y,.58),(2.1,.55,.45),wood)
elif preset=="corridor":
    for x in (-4.75,4.75):
        for y in (-3,0,3):cube("Door",(x,y,1.3),(.16,1.4,2.6),wood)
    camera=(0,-8,1.7);target=(0,5,1.45)
elif preset=="interview":
    cube("Table",(0,0,.9),(3.2,1.6,.16),wood)
    for x in (-1.3,1.3):cube("Table leg",(x,0,.45),(.12,.12,.9),steel)
    for y in (-1.5,1.5):
        cube("Empty chair seat",(0,y,.53),(.7,.7,.12),slate)
        cube("Empty chair back",(0,y+(.3 if y>0 else -.3),.98),(.7,.13,.85),slate)
elif preset=="records":
    cube("Desk",(0,0,.9),(5,3,.2),wood)
    for x,y,a in ((-.7,0,.17),(.65,.2,-.23)):
        o=cube("Blank sheet",(x,y,1.04),(.7,.95,.018),paper,.005);o.rotation_euler.z=a
    camera=(2,-3,4.2);target=(0,0,1)
elif preset=="street":
    for side in (-1,1):
        cube("Pavement",(side*3.7,0,.08),(1.1,24,.2),slate)
        for y in (-3,3,9):
            cube("Generic building",(side*5.8,y,2.2),(3,4.8,4.4),dark)
    for y in range(-8,13,3):cube("Road marking",(0,y,.004),(.09,1.4,.008),paper,0)
    camera=(0,-9,1.8);target=(0,7,1.6)
else:
    sphere("Abstract faceless head",(0,0,1.65),(.23,.23,.28),shadow)
    sphere("Abstract shoulders",(0,0,1.03),(.38,.26,.51),shadow)
    camera=(2,-4,1.7);target=(0,0,1.35)
light("Cool key",(-3,-3,5),target,1050,(.66,.8,1),5)
light("Warm rim",(3,4,4),target,1200,(1,.72,.42),3)
light("Soft fill",(2,-2,2.8),target,270,(.55,.67,1),3)
bpy.ops.object.camera_add(location=camera)
c=bpy.context.object;c.rotation_euler=(Vector(target)-c.location).to_track_quat("-Z","Y").to_euler()
c.data.lens=38;scene.camera=c
try:scene.render.engine="BLENDER_EEVEE_NEXT"
except TypeError:scene.render.engine="BLENDER_EEVEE"
scene.world=bpy.data.worlds.new("Dim world");scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.035,.045,.065,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.35
scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG";scene.render.filepath=out
bpy.ops.render.render(write_still=True)
