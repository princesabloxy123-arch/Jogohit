#!/usr/bin/env python3
"""Build 3D tactical aircraft models (EnemyJet, EnemyDrone, AlliedJet) for ZONA CINZA."""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Euler

WORKSPACE = "/workspace"
MODELS_DIR = os.path.join(WORKSPACE, "assets", "models")
os.makedirs(MODELS_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, color, roughness=0.45, metallic=0.55, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def box_uv_unwrap(obj, scale=0.5):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()


def add_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel_w=0.03, mat=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel_w > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    box_uv_unwrap(obj)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_cone(name, r1, r2, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=12, scale_xy=(1.0, 1.0), mat=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if scale_xy != (1.0, 1.0):
        bmesh.ops.scale(bm, vec=Vector((scale_xy[0], scale_xy[1], 1.0)), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    box_uv_unwrap(obj)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def add_swept_wing(name, side, root_y, tip_y, span, root_chord, tip_chord, thickness, z_off, mat):
    """Create a sleek swept delta wing on left (side=-1) or right (side=+1). Forward is -Y in Blender."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()

    x0 = side * 0.35
    x1 = side * (0.35 + span)
    y_rf = root_y - root_chord * 0.5
    y_rb = root_y + root_chord * 0.5
    y_tf = tip_y - tip_chord * 0.5
    y_tb = tip_y + tip_chord * 0.5
    ht = thickness * 0.5
    ht_tip = thickness * 0.28

    # Top and bottom 4 corners
    v_rf_t = bm.verts.new((x0, y_rf, z_off + ht))
    v_rb_t = bm.verts.new((x0, y_rb, z_off + ht))
    v_tb_t = bm.verts.new((x1, y_tb, z_off + ht_tip))
    v_tf_t = bm.verts.new((x1, y_tf, z_off + ht_tip))

    v_rf_b = bm.verts.new((x0, y_rf, z_off - ht))
    v_rb_b = bm.verts.new((x0, y_rb, z_off - ht))
    v_tb_b = bm.verts.new((x1, y_tb, z_off - ht_tip))
    v_tf_b = bm.verts.new((x1, y_tf, z_off - ht_tip))

    if side > 0:
        bm.faces.new((v_rf_t, v_tf_t, v_tb_t, v_rb_t))
        bm.faces.new((v_rf_b, v_rb_b, v_tb_b, v_tf_b))
        bm.faces.new((v_rf_t, v_rf_b, v_tf_b, v_tf_t))
        bm.faces.new((v_rb_t, v_tb_t, v_tb_b, v_rb_b))
        bm.faces.new((v_tf_t, v_tf_b, v_tb_b, v_tb_t))
        bm.faces.new((v_rf_t, v_rb_t, v_rb_b, v_rf_b))
    else:
        bm.faces.new((v_rf_t, v_rb_t, v_tb_t, v_tf_t))
        bm.faces.new((v_rf_b, v_tf_b, v_tb_b, v_rb_b))
        bm.faces.new((v_rf_t, v_tf_t, v_tf_b, v_rf_b))
        bm.faces.new((v_rb_t, v_rb_b, v_tb_b, v_tb_t))
        bm.faces.new((v_tf_t, v_tb_t, v_tb_b, v_tf_b))
        bm.faces.new((v_rf_t, v_rf_b, v_rb_b, v_rb_t))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    box_uv_unwrap(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def join_and_ground(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # Center around (0, 0, min_z=0)
    min_z = min(v.co.z for v in joined.data.vertices)
    for v in joined.data.vertices:
        v.co.z -= min_z
    joined.location = Vector((0, 0, 0))
    joined.data.update()
    return joined


def build_jet(name, hull_mat, trim_mat, canopy_mat, glow_mat, dark_mat, scale=1.0):
    """Build a tactical stealth strike fighter facing -Y in Blender (+Z in Three.js)."""
    parts = [
        # Main fuselage core
        add_box(f"{name}_Fuselage", (0.95, 3.8, 0.56), (0, 0.1, 0.45), bevel_w=0.06, mat=hull_mat),
        # Tapered stealth nose cone pointing -Y
        add_cone(f"{name}_Nose", 0.48, 0.04, 2.2, (0, -2.75, 0.42), rot=(-math.pi / 2, 0, 0), segs=8, scale_xy=(1.0, 0.62), mat=hull_mat),
        # Side air intakes
        add_box(f"{name}_IntakeL", (0.34, 1.5, 0.36), (-0.62, -0.55, 0.40), bevel_w=0.03, mat=dark_mat),
        add_box(f"{name}_IntakeR", (0.34, 1.5, 0.36), (0.62, -0.55, 0.40), bevel_w=0.03, mat=dark_mat),
        # Cockpit canopy
        add_cone(f"{name}_Canopy", 0.32, 0.14, 1.45, (0, -1.15, 0.78), rot=(-math.pi / 2, 0, 0), segs=10, scale_xy=(0.88, 0.68), mat=canopy_mat),
        # Swept delta main wings
        add_swept_wing(f"{name}_WingL", -1, 0.35, 1.35, 2.65, 2.35, 0.65, 0.12, 0.42, hull_mat),
        add_swept_wing(f"{name}_WingR", 1, 0.35, 1.35, 2.65, 2.35, 0.65, 0.12, 0.42, hull_mat),
        # Wing accent stripes
        add_box(f"{name}_StripeL", (1.6, 0.24, 0.14), (-1.45, 0.95, 0.43), rot=(0, 0, 0.36), bevel_w=0.01, mat=trim_mat),
        add_box(f"{name}_StripeR", (1.6, 0.24, 0.14), (1.45, 0.95, 0.43), rot=(0, 0, -0.36), bevel_w=0.01, mat=trim_mat),
        # Horizontal tail stabilizers
        add_swept_wing(f"{name}_TailHL", -1, 2.05, 2.45, 1.05, 0.85, 0.35, 0.08, 0.44, hull_mat),
        add_swept_wing(f"{name}_TailHR", 1, 2.05, 2.45, 1.05, 0.85, 0.35, 0.08, 0.44, hull_mat),
        # Twin canted vertical tail fins
        add_box(f"{name}_FinL", (0.09, 1.05, 0.95), (-0.52, 1.85, 0.92), rot=(-0.28, -0.22, 0), bevel_w=0.015, mat=hull_mat),
        add_box(f"{name}_FinR", (0.09, 1.05, 0.95), (0.52, 1.85, 0.92), rot=(-0.28, 0.22, 0), bevel_w=0.015, mat=hull_mat),
        # Underwing missile pods
        add_cone(f"{name}_PodL", 0.10, 0.06, 1.15, (-1.45, 0.45, 0.22), rot=(-math.pi / 2, 0, 0), segs=8, mat=dark_mat),
        add_cone(f"{name}_PodR", 0.10, 0.06, 1.15, (1.45, 0.45, 0.22), rot=(-math.pi / 2, 0, 0), segs=8, mat=dark_mat),
        # Twin afterburner nozzles + glowing engine cores
        add_cone(f"{name}_NozL", 0.22, 0.27, 0.55, (-0.28, 2.15, 0.44), rot=(math.pi / 2, 0, 0), segs=12, mat=dark_mat),
        add_cone(f"{name}_NozR", 0.22, 0.27, 0.55, (0.28, 2.15, 0.44), rot=(math.pi / 2, 0, 0), segs=12, mat=dark_mat),
        add_cone(f"{name}_BurnL", 0.18, 0.05, 0.65, (-0.28, 2.60, 0.44), rot=(math.pi / 2, 0, 0), segs=10, mat=glow_mat),
        add_cone(f"{name}_BurnR", 0.18, 0.05, 0.65, (0.28, 2.60, 0.44), rot=(math.pi / 2, 0, 0), segs=10, mat=glow_mat),
    ]
    jet = join_and_ground(parts, name)
    if scale != 1.0:
        jet.scale = Vector((scale, scale, scale))
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return jet


def build_drone(name, hull_mat, dark_mat, glow_mat):
    """Build an armored tactical quad-thruster attack drone."""
    parts = [
        # Central armored body
        add_box(f"{name}_Body", (1.25, 1.55, 0.46), (0, 0, 0.45), bevel_w=0.06, mat=hull_mat),
        # Forward sensor dome / targeting eye
        add_cone(f"{name}_Eye", 0.24, 0.16, 0.35, (0, -0.82, 0.44), rot=(-math.pi / 2, 0, 0), segs=12, mat=glow_mat),
        # Twin autocannon pods underneath
        add_cone(f"{name}_GunL", 0.06, 0.05, 0.85, (-0.36, -0.68, 0.20), rot=(-math.pi / 2, 0, 0), segs=8, mat=dark_mat),
        add_cone(f"{name}_GunR", 0.06, 0.05, 0.85, (0.36, -0.68, 0.20), rot=(-math.pi / 2, 0, 0), segs=8, mat=dark_mat),
        # Four angled rotor arms + ducted thruster rings
        add_box(f"{name}_ArmFL", (0.95, 0.16, 0.12), (-0.88, -0.62, 0.52), rot=(0, 0, -0.52), bevel_w=0.02, mat=dark_mat),
        add_box(f"{name}_ArmFR", (0.95, 0.16, 0.12), (0.88, -0.62, 0.52), rot=(0, 0, 0.52), bevel_w=0.02, mat=dark_mat),
        add_box(f"{name}_ArmBL", (0.95, 0.16, 0.12), (-0.88, 0.62, 0.52), rot=(0, 0, 0.52), bevel_w=0.02, mat=dark_mat),
        add_box(f"{name}_ArmBR", (0.95, 0.16, 0.12), (0.88, 0.62, 0.52), rot=(0, 0, -0.52), bevel_w=0.02, mat=dark_mat),
        add_cone(f"{name}_ThrFL", 0.38, 0.42, 0.18, (-1.28, -0.85, 0.52), segs=14, mat=hull_mat),
        add_cone(f"{name}_ThrFR", 0.38, 0.42, 0.18, (1.28, -0.85, 0.52), segs=14, mat=hull_mat),
        add_cone(f"{name}_ThrBL", 0.38, 0.42, 0.18, (-1.28, 0.85, 0.52), segs=14, mat=hull_mat),
        add_cone(f"{name}_ThrBR", 0.38, 0.42, 0.18, (1.28, 0.85, 0.52), segs=14, mat=hull_mat),
        # Thruster glow cores
        add_cone(f"{name}_GlowFL", 0.24, 0.24, 0.20, (-1.28, -0.85, 0.48), segs=10, mat=glow_mat),
        add_cone(f"{name}_GlowFR", 0.24, 0.24, 0.20, (1.28, -0.85, 0.48), segs=10, mat=glow_mat),
        add_cone(f"{name}_GlowBL", 0.24, 0.24, 0.20, (-1.28, 0.85, 0.48), segs=10, mat=glow_mat),
        add_cone(f"{name}_GlowBR", 0.24, 0.24, 0.20, (1.28, 0.85, 0.48), segs=10, mat=glow_mat),
    ]
    return join_and_ground(parts, name)


def main():
    reset_scene()

    enemy_hull = make_mat("EnemyJetHull", (0.20, 0.22, 0.25), roughness=0.42, metallic=0.65)
    enemy_trim = make_mat("EnemyJetTrim", (0.78, 0.14, 0.16), roughness=0.35, metallic=0.35)
    enemy_canopy = make_mat("EnemyCanopy", (0.95, 0.18, 0.14), roughness=0.15, metallic=0.8, emission=(1.0, 0.22, 0.15), emission_strength=2.2)
    enemy_burn = make_mat("EnemyAfterburner", (1.0, 0.45, 0.10), roughness=0.2, metallic=0.1, emission=(1.0, 0.5, 0.12), emission_strength=4.5)

    allied_hull = make_mat("AlliedJetHull", (0.26, 0.34, 0.42), roughness=0.38, metallic=0.65)
    allied_trim = make_mat("AlliedJetTrim", (0.15, 0.78, 0.55), roughness=0.35, metallic=0.35)
    allied_canopy = make_mat("AlliedCanopy", (0.20, 0.82, 1.0), roughness=0.15, metallic=0.8, emission=(0.2, 0.85, 1.0), emission_strength=2.2)
    allied_burn = make_mat("AlliedAfterburner", (0.25, 0.88, 1.0), roughness=0.2, metallic=0.1, emission=(0.3, 0.92, 1.0), emission_strength=4.5)

    dark_metal = make_mat("AircraftDarkMetal", (0.09, 0.10, 0.12), roughness=0.5, metallic=0.75)

    build_jet("EnemyJet", enemy_hull, enemy_trim, enemy_canopy, enemy_burn, dark_metal, scale=1.05)
    build_drone("EnemyDrone", enemy_hull, dark_metal, enemy_canopy)
    build_jet("AlliedJet", allied_hull, allied_trim, allied_canopy, allied_burn, dark_metal, scale=0.95)

    out_path = os.path.join(MODELS_DIR, "aircraft.glb")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_lights=False,
        export_image_format="WEBP",
        export_image_quality=85,
    )
    print(f"Exported {out_path}")


if __name__ == "__main__":
    main()
