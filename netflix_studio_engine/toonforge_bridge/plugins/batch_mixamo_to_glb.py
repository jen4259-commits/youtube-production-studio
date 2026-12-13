import os
import sys
import glob
import bpy

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def normalize_and_export(fbx_path, output_dir):
    clear_scene()
    base_name = os.path.splitext(os.path.basename(fbx_path))[0]
    glb_path = os.path.join(output_dir, f"{base_name}.glb")

    bpy.ops.import_scene.fbx(
        filepath=fbx_path,
        use_anim=True,
        ignore_leaf_bones=True,
        automatic_bone_orientation=True
    )

    armatures = [obj for obj in bpy.context.scene.objects if obj.type == 'ARMATURE']
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']

    if armatures:
        arm = armatures[0]
        bpy.context.view_layer.objects.active = arm
        arm.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        if arm.animation_data and arm.animation_data.action:
            arm.animation_data.action.name = base_name

    for mesh in meshes:
        mesh.select_set(True)
        for mat in mesh.data.materials:
            if mat and mat.use_nodes:
                for node in mat.node_tree.nodes:
                    if node.type == 'BSDF_PRINCIPLED':
                        if 'Roughness' in node.inputs and not node.inputs['Roughness'].is_linked:
                            node.inputs['Roughness'].default_value = max(0.35, node.inputs['Roughness'].default_value)

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_cameras=False,
        export_lights=False,
        export_animations=True,
        export_frame_range=True,
        export_force_sampling=True,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10
    )
    print(f"[STUDIO PIPELINE] Exported optimized GLB: {glb_path}")

def main():
    argv = sys.argv
    if "--" not in argv:
        print("Usage: blender -b -P batch_mixamo_to_glb.py -- <input_folder> <output_folder>")
        sys.exit(1)

    args = argv[argv.index("--") + 1:]
    input_dir = os.path.abspath(args[0])
    output_dir = os.path.abspath(args[1])
    os.makedirs(output_dir, exist_ok=True)

    fbx_files = sorted(glob.glob(os.path.join(input_dir, "*.fbx")))
    if not fbx_files:
        print(f"[STUDIO PIPELINE] No .fbx files found in {input_dir}")
        sys.exit(0)

    print(f"[STUDIO PIPELINE] Processing {len(fbx_files)} Mixamo FBX files...")
    for fbx_path in fbx_files:
        normalize_and_export(fbx_path, output_dir)

    print("[STUDIO PIPELINE] Batch conversion complete.")

if __name__ == "__main__":
    main()
