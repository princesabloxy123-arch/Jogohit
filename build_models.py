#!/usr/bin/env python3
"""Build realistic human-proportioned tactical characters and industrial props for ZONA CINZA."""
import os
import shutil
import math
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

WORKSPACE = "/workspace"
MODELS_DIR = os.path.join(WORKSPACE, "assets", "models")
TEX_DIR = os.path.join(WORKSPACE, "assets", "textures")
TMP_TEX = "/tmp/zc_textures"
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(TMP_TEX, exist_ok=True)

# Copy textures to /tmp before loading into Blender
TEX_MAP = {}
for name in ["concrete_wall.jpg", "container_metal.jpg", "asphalt_albedo.jpg"]:
    src = os.path.join(TEX_DIR, name)
    dst = os.path.join(TMP_TEX, name)
    if os.path.exists(src):
        shutil.copy2(src, dst)
        TEX_MAP[name] = dst


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(
    name,
    base_color,
    roughness=0.65,
    metallic=0.1,
    emission=None,
    emission_strength=0.0,
    tex_file=None,
    uv_scale=1.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    if tex_file and tex_file in TEX_MAP:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(TEX_MAP[tex_file], check_existing=True)
        img.pack()
        tex_node.image = img
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.72
        mix.inputs["B"].default_value = (*base_color, 1.0)

        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], tex_node.inputs["Vector"])
        nt.links.new(tex_node.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    return mat


def box_uv_unwrap(obj, scale=1.0):
    """Assign clean box-projected UVs in bmesh without needing edit-mode context."""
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


def add_beveled_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), bevel_w=0.02, mat=None, uv_scale=1.0, smooth=False):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel_w > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_w,
            segments=2,
            affect="EDGES",
            clamp_overlap=True,
        )
    bm.to_mesh(mesh)
    bm.free()

    box_uv_unwrap(obj, scale=uv_scale)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    return obj


def add_tapered_limb(name, r_bottom, r_top, depth, loc=(0, 0, 0), rot=(0, 0, 0), scale_xy=(1.0, 1.0), segs=14, mat=None, uv_scale=1.0):
    """Create a smooth anatomically tapered cylinder/limb segment."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r_bottom,
        radius2=r_top,
        depth=depth,
    )
    if scale_xy != (1.0, 1.0):
        bmesh.ops.scale(bm, vec=Vector((scale_xy[0], scale_xy[1], 1.0)), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    box_uv_unwrap(obj, scale=uv_scale)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def add_sculpted_ellipsoid(name, radii, loc=(0, 0, 0), rot=(0, 0, 0), segs=16, rings=10, mat=None, uv_scale=1.0):
    """Create a smooth organic sphere/ellipsoid for helmets, joints, shoulders, and muscle volume."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    box_uv_unwrap(obj, scale=uv_scale)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def add_dome_helmet(name, radii, loc=(0, 0, 0), rot=(0, 0, 0), segs=18, rings=10, mat=None):
    """Create a ballistic tactical helmet dome (upper hemisphere + flared ear rim)."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    # Trim bottom below z = -0.25 and flare lower rim slightly
    to_del = [v for v in bm.verts if v.co.z < -0.28]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    for v in bm.verts:
        if v.co.z < 0.05:
            v.co.x *= 1.06
            v.co.y *= 1.05
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    box_uv_unwrap(obj, scale=1.0)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, "XYZ")
    if mat:
        obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def join_objects(objs, target_name, pivot_world=(0, 0, 0)):
    """Join list of mesh objects into one mesh with origin at pivot_world."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = target_name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    pv = Vector(pivot_world)
    for v in joined.data.vertices:
        v.co -= pv
    joined.location = pv
    joined.data.update()
    return joined


# =============================================================================
# 1. REALISTIC HUMAN-PROPORTIONED TACTICAL OPERATOR (assets/models/mercenary.glb)
# Faces -Y in Blender -> exports facing +Z (forward) in Three.js.
# Total height ~1.84m, grounded at z = 0.0.
# =============================================================================
def build_mercenary():
    reset_scene()

    suit_mat = make_pbr_mat("SuitMat", (0.16, 0.18, 0.21), roughness=0.82, metallic=0.04)
    armor_mat = make_pbr_mat("ArmorMat", (0.28, 0.31, 0.36), roughness=0.45, metallic=0.38)
    dark_mat = make_pbr_mat("DarkGearMat", (0.09, 0.10, 0.12), roughness=0.58, metallic=0.22)
    skin_mat = make_pbr_mat("SkinMat", (0.58, 0.43, 0.34), roughness=0.68, metallic=0.0)
    weapon_mat = make_pbr_mat("WeaponMat", (0.13, 0.14, 0.16), roughness=0.32, metallic=0.80)
    weapon_steel_mat = make_pbr_mat("WeaponSteelMat", (0.24, 0.26, 0.30), roughness=0.26, metallic=0.88)
    accent_mat = make_pbr_mat(
        "AccentEmissiveMat",
        (1.0, 0.62, 0.15),
        roughness=0.20,
        metallic=0.25,
        emission=(1.0, 0.62, 0.15),
        emission_strength=2.5,
    )

    root = bpy.data.objects.new("MercenaryRoot", None)
    bpy.context.collection.objects.link(root)

    # --- Articulated Human-Proportioned Legs (hip pivot at z = 0.90, soles at z = 0.0) ---
    def make_leg(side_name, x_off):
        parts = [
            # Hip joint sphere
            add_sculpted_ellipsoid(f"{side_name}_Hip", (0.095, 0.10, 0.10), (x_off, 0.0, 0.88), mat=suit_mat),
            # Anatomically tapered thigh + tactical drop-leg holster/pouch
            add_tapered_limb(f"{side_name}_Thigh", 0.078, 0.102, 0.40, (x_off, 0.0, 0.68), scale_xy=(0.95, 1.08), mat=suit_mat),
            add_beveled_box(f"{side_name}_ThighPouch", (0.055, 0.11, 0.15), (x_off + (0.09 if x_off > 0 else -0.09), 0.0, 0.69), bevel_w=0.012, mat=dark_mat),
            add_tapered_limb(f"{side_name}_Strap", 0.092, 0.096, 0.04, (x_off, 0.0, 0.69), scale_xy=(0.98, 1.12), mat=dark_mat),
            # Sculpted knee joint & ballistic knee pad
            add_sculpted_ellipsoid(f"{side_name}_KneeJoint", (0.074, 0.080, 0.080), (x_off, -0.01, 0.48), mat=suit_mat),
            add_sculpted_ellipsoid(f"{side_name}_KneePad", (0.072, 0.045, 0.078), (x_off, -0.075, 0.48), mat=armor_mat),
            # Tapered calf / shin
            add_tapered_limb(f"{side_name}_Shin", 0.058, 0.078, 0.34, (x_off, 0.015, 0.29), scale_xy=(0.94, 1.06), mat=suit_mat),
            # Tactical combat boot (ankle cuff, sculpted vamp, thick lugged sole at z=0)
            add_tapered_limb(f"{side_name}_BootCuff", 0.066, 0.068, 0.12, (x_off, 0.005, 0.13), mat=dark_mat),
            add_sculpted_ellipsoid(f"{side_name}_BootFoot", (0.068, 0.135, 0.052), (x_off, -0.045, 0.062), mat=dark_mat),
            add_beveled_box(f"{side_name}_BootSole", (0.135, 0.27, 0.036), (x_off, -0.042, 0.018), bevel_w=0.008, mat=dark_mat),
        ]
        leg = join_objects(parts, side_name, pivot_world=(x_off, 0.0, 0.90))
        leg.parent = root
        return leg

    make_leg("LegL", -0.115)
    make_leg("LegR", 0.115)

    # --- Torso: Human V-Taper + MOLLE Plate Carrier + Tactical Backpack (pivot at pelvis z = 0.90) ---
    torso_parts = [
        # Pelvis & utility battle belt with side pouches
        add_sculpted_ellipsoid("Pelvis", (0.185, 0.135, 0.11), (0, 0.0, 0.92), mat=suit_mat),
        add_tapered_limb("BattleBelt", 0.195, 0.195, 0.075, (0, 0.0, 0.97), scale_xy=(1.02, 0.74), segs=16, mat=dark_mat),
        add_beveled_box("BeltPouchL", (0.065, 0.09, 0.10), (-0.21, -0.03, 0.97), bevel_w=0.012, mat=armor_mat),
        add_beveled_box("BeltPouchR", (0.065, 0.09, 0.10), (0.21, -0.03, 0.97), bevel_w=0.012, mat=armor_mat),
        # Tapered human abdomen -> broad athletic chest
        add_tapered_limb("Waist", 0.165, 0.195, 0.22, (0, 0.0, 1.09), scale_xy=(1.06, 0.72), segs=16, mat=suit_mat),
        add_tapered_limb("Chest", 0.195, 0.225, 0.26, (0, -0.01, 1.31), scale_xy=(1.10, 0.74), segs=16, mat=suit_mat),
        # Broad sculpted traps / upper shoulders
        add_sculpted_ellipsoid("ShouldersBridge", (0.26, 0.135, 0.09), (0, 0.0, 1.43), mat=suit_mat),
        # Contoured ballistic plate carrier (front & back)
        add_beveled_box("PlateFront", (0.31, 0.075, 0.31), (0, -0.145, 1.27), rot=(0.06, 0, 0), bevel_w=0.022, mat=armor_mat, smooth=True),
        add_beveled_box("PlateBack", (0.30, 0.075, 0.33), (0, 0.145, 1.28), rot=(-0.04, 0, 0), bevel_w=0.022, mat=armor_mat, smooth=True),
        # 3 front rifle mag pouches on plate carrier
        add_beveled_box("MagPouch1", (0.075, 0.055, 0.135), (-0.09, -0.195, 1.19), bevel_w=0.01, mat=dark_mat),
        add_beveled_box("MagPouch2", (0.075, 0.055, 0.135), (0.0, -0.198, 1.19), bevel_w=0.01, mat=dark_mat),
        add_beveled_box("MagPouch3", (0.075, 0.055, 0.135), (0.09, -0.195, 1.19), bevel_w=0.01, mat=dark_mat),
        # Glowing chest ID strip & shoulder straps
        add_beveled_box("ChestIDStrip", (0.20, 0.025, 0.035), (0, -0.188, 1.37), bevel_w=0.006, mat=accent_mat),
        add_beveled_box("VestStrapL", (0.065, 0.24, 0.05), (-0.13, 0.0, 1.46), bevel_w=0.012, mat=armor_mat),
        add_beveled_box("VestStrapR", (0.065, 0.24, 0.05), (0.13, 0.0, 1.46), bevel_w=0.012, mat=armor_mat),
        # Sculpted ballistic shoulder pauldrons + accent trim
        add_sculpted_ellipsoid("ShoulderArmL", (0.095, 0.115, 0.105), (-0.255, 0.0, 1.40), mat=armor_mat),
        add_sculpted_ellipsoid("ShoulderArmR", (0.095, 0.115, 0.105), (0.255, 0.0, 1.40), mat=armor_mat),
        add_beveled_box("ShoulderTrimL", (0.11, 0.055, 0.032), (-0.275, -0.07, 1.41), bevel_w=0.006, mat=accent_mat),
        add_beveled_box("ShoulderTrimR", (0.11, 0.055, 0.032), (0.275, -0.07, 1.41), bevel_w=0.006, mat=accent_mat),
        # Detailed tactical assault backpack + comms radio antenna + IFF beacon
        add_beveled_box("TacPackMain", (0.28, 0.15, 0.34), (0, 0.235, 1.29), bevel_w=0.035, mat=dark_mat, smooth=True),
        add_beveled_box("TacPackTop", (0.24, 0.12, 0.11), (0, 0.25, 1.44), bevel_w=0.025, mat=armor_mat, smooth=True),
        add_beveled_box("BackBeacon", (0.14, 0.03, 0.045), (0, 0.315, 1.41), bevel_w=0.006, mat=accent_mat),
        add_tapered_limb("RadioAntenna", 0.007, 0.004, 0.34, (-0.11, 0.24, 1.63), rot=(0.12, -0.08, 0), segs=8, mat=weapon_mat),
        # Tactical neck gaiter / ballistic collar
        add_tapered_limb("Neck", 0.072, 0.066, 0.12, (0, 0.0, 1.52), mat=dark_mat),
        add_tapered_limb("Collar", 0.115, 0.105, 0.075, (0, 0.01, 1.49), mat=armor_mat),
    ]
    torso = join_objects(torso_parts, "Torso", pivot_world=(0.0, 0.0, 0.90))
    torso.parent = root

    # --- Realistic Head + Ballistic FAST Helmet + Curved Visor + Respirator Mask (pivot at neck z = 1.54) ---
    head_parts = [
        # Anatomical cranium / balaclava head
        add_sculpted_ellipsoid("Cranium", (0.105, 0.118, 0.132), (0, 0.0, 1.67), mat=dark_mat),
        # Subtle bridge of face/skin under goggles
        add_sculpted_ellipsoid("FaceBridge", (0.082, 0.075, 0.055), (0, -0.055, 1.65), mat=skin_mat),
        # Tactical respirator / half-mask over jaw
        add_sculpted_ellipsoid("JawMask", (0.086, 0.085, 0.062), (0, -0.058, 1.595), mat=armor_mat),
        add_tapered_limb("FilterL", 0.028, 0.026, 0.032, (-0.055, -0.115, 1.59), rot=(math.pi / 2, 0, -0.35), segs=10, mat=dark_mat),
        add_tapered_limb("FilterR", 0.028, 0.026, 0.032, (0.055, -0.115, 1.59), rot=(math.pi / 2, 0, 0.35), segs=10, mat=dark_mat),
        # Ballistic helmet dome + side ARC rails + NVG shroud
        add_dome_helmet("HelmetDome", (0.132, 0.145, 0.132), (0, 0.01, 1.715), mat=armor_mat),
        add_beveled_box("NVGShroud", (0.055, 0.045, 0.052), (0, -0.138, 1.745), bevel_w=0.008, mat=dark_mat),
        # Glowing tactical ballistic goggles / curved visor
        add_sculpted_ellipsoid("VisorGlow", (0.104, 0.052, 0.042), (0, -0.095, 1.675), mat=accent_mat),
        # Tactical Comtac ear headsets
        add_sculpted_ellipsoid("EarCupL", (0.032, 0.052, 0.058), (-0.125, 0.005, 1.655), mat=dark_mat),
        add_sculpted_ellipsoid("EarCupR", (0.032, 0.052, 0.058), (0.125, 0.005, 1.655), mat=dark_mat),
    ]
    head = join_objects(head_parts, "Head", pivot_world=(0.0, 0.0, 1.54))
    head.parent = torso
    head.location = Vector((0.0, 0.0, 1.54 - 0.90))

    # --- Articulated Arms + Heavy Powerful Tactical Assault Rifle (pivoted at chest shoulder z = 1.34) ---
    weapon_parts = [
        # Right firing arm (upper arm, elbow pad, forearm, tactical glove)
        add_tapered_limb("UpperArmR", 0.056, 0.068, 0.25, (0.25, -0.09, 1.35), rot=(1.22, 0.15, 0.28), mat=suit_mat),
        add_sculpted_ellipsoid("ElbowR", (0.058, 0.058, 0.058), (0.22, -0.21, 1.29), mat=armor_mat),
        add_tapered_limb("ForearmR", 0.046, 0.056, 0.24, (0.18, -0.32, 1.27), rot=(1.48, 0, 0.36), mat=suit_mat),
        add_sculpted_ellipsoid("GloveR", (0.048, 0.060, 0.048), (0.145, -0.43, 1.26), mat=dark_mat),

        # Left support arm reaching forward onto angled foregrip
        add_tapered_limb("UpperArmL", 0.056, 0.068, 0.26, (-0.23, -0.12, 1.34), rot=(1.18, -0.15, -0.42), mat=suit_mat),
        add_sculpted_ellipsoid("ElbowL", (0.058, 0.058, 0.058), (-0.16, -0.26, 1.27), mat=armor_mat),
        add_tapered_limb("ForearmL", 0.046, 0.056, 0.32, (-0.02, -0.46, 1.26), rot=(1.50, 0, -0.78), mat=suit_mat),
        add_sculpted_ellipsoid("GloveL", (0.048, 0.062, 0.048), (0.115, -0.66, 1.25), mat=dark_mat),

        # === POWERFUL HEAVY TACTICAL ASSAULT RIFLE (larger, detailed, formidable silhouette) ===
        # Collapsible heavy tactical stock & cheek riser
        add_beveled_box("RifleStock", (0.062, 0.27, 0.135), (0.14, -0.17, 1.29), bevel_w=0.012, mat=dark_mat),
        add_beveled_box("StockPad", (0.068, 0.04, 0.145), (0.14, -0.04, 1.285), bevel_w=0.008, mat=armor_mat),
        # Heavy upper & lower receiver with ejection port detail
        add_beveled_box("RifleReceiver", (0.088, 0.42, 0.135), (0.14, -0.46, 1.31), bevel_w=0.014, mat=weapon_mat),
        add_beveled_box("RifleTopRail", (0.062, 0.72, 0.028), (0.14, -0.58, 1.385), bevel_w=0.006, mat=weapon_steel_mat),
        # Pistol grip
        add_beveled_box("PistolGrip", (0.052, 0.085, 0.145), (0.14, -0.34, 1.20), rot=(0.30, 0, 0), bevel_w=0.01, mat=dark_mat),
        # Extended heavy tactical magazine
        add_beveled_box("RifleMag", (0.056, 0.115, 0.26), (0.14, -0.52, 1.15), rot=(-0.22, 0, 0), bevel_w=0.01, mat=dark_mat),
        # Ventilated heavy MLOK handguard / barrel shroud
        add_beveled_box("RifleHandguard", (0.082, 0.44, 0.112), (0.14, -0.82, 1.31), bevel_w=0.014, mat=armor_mat),
        # Angled tactical foregrip
        add_beveled_box("Foregrip", (0.048, 0.09, 0.11), (0.14, -0.74, 1.22), rot=(-0.35, 0, 0), bevel_w=0.01, mat=dark_mat),
        # Heavy rifled barrel + aggressive muzzle compensator / suppressor brake
        add_tapered_limb("HeavyBarrel", 0.026, 0.026, 0.38, (0.14, -1.12, 1.32), rot=(math.pi / 2, 0, 0), segs=12, mat=weapon_steel_mat),
        add_tapered_limb("GasBlock", 0.036, 0.036, 0.08, (0.14, -1.04, 1.32), rot=(math.pi / 2, 0, 0), segs=10, mat=weapon_mat),
        add_beveled_box("MuzzleBrake", (0.068, 0.15, 0.068), (0.14, -1.32, 1.32), bevel_w=0.012, mat=weapon_mat),
        # Dual optic suite (Holographic sight + magnifier)
        add_beveled_box("HoloSight", (0.065, 0.13, 0.085), (0.14, -0.48, 1.43), bevel_w=0.01, mat=dark_mat),
        add_tapered_limb("Magnifier", 0.034, 0.032, 0.11, (0.14, -0.35, 1.43), rot=(math.pi / 2, 0, 0), segs=12, mat=weapon_steel_mat),
        # Side tactical PEQ laser box & glowing power/rail accent strips
        add_beveled_box("LaserBox", (0.048, 0.12, 0.045), (0.195, -0.84, 1.34), bevel_w=0.006, mat=dark_mat),
        add_beveled_box("RifleAccentL", (0.016, 0.30, 0.024), (0.095, -0.82, 1.325), bevel_w=0.004, mat=accent_mat),
        add_beveled_box("RifleAccentR", (0.016, 0.30, 0.024), (0.185, -0.82, 1.325), bevel_w=0.004, mat=accent_mat),
    ]
    weapon_rig = join_objects(weapon_parts, "WeaponRig", pivot_world=(0.0, 0.0, 1.32))
    weapon_rig.parent = torso
    weapon_rig.location = Vector((0.0, 0.0, 1.32 - 0.90))

    out_path = os.path.join(MODELS_DIR, "mercenary.glb")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_lights=False,
        export_image_format="WEBP",
        export_image_quality=85,
    )
    print(f"Exported {out_path}")


# =============================================================================
# 2. INDUSTRIAL PROPS PACK (assets/models/industrial_props.glb)
# Includes ShippingContainer, ConcreteBarrier, IndustrialCrate, StreetLamp,
# UrbanBuilding, FuelTank, and SteelPillar for rich 40-scenario variety!
# =============================================================================
def build_industrial_props():
    reset_scene()

    concrete_mat = make_pbr_mat(
        "ConcreteMat",
        (0.72, 0.74, 0.76),
        roughness=0.88,
        metallic=0.02,
        tex_file="concrete_wall.jpg",
        uv_scale=0.45,
    )
    container_mat = make_pbr_mat(
        "ContainerMat",
        (0.56, 0.60, 0.64),
        roughness=0.58,
        metallic=0.55,
        tex_file="container_metal.jpg",
        uv_scale=0.5,
    )
    container_frame_mat = make_pbr_mat("ContainerFrameMat", (0.24, 0.27, 0.30), roughness=0.52, metallic=0.68)
    crate_mat = make_pbr_mat(
        "CrateMat",
        (0.46, 0.49, 0.46),
        roughness=0.62,
        metallic=0.35,
        tex_file="container_metal.jpg",
        uv_scale=0.8,
    )
    hazard_mat = make_pbr_mat("HazardTrimMat", (0.78, 0.56, 0.14), roughness=0.55, metallic=0.2)
    steel_mat = make_pbr_mat("SteelPoleMat", (0.26, 0.28, 0.31), roughness=0.42, metallic=0.78)
    tank_mat = make_pbr_mat(
        "TankMat",
        (0.62, 0.65, 0.68),
        roughness=0.46,
        metallic=0.62,
        tex_file="container_metal.jpg",
        uv_scale=0.55,
    )
    lamp_glow_mat = make_pbr_mat(
        "LampGlowMat",
        (1.0, 0.82, 0.52),
        roughness=0.2,
        metallic=0.0,
        emission=(1.0, 0.78, 0.42),
        emission_strength=3.0,
    )
    bldg_mat = make_pbr_mat(
        "BuildingMat",
        (0.48, 0.50, 0.54),
        roughness=0.86,
        metallic=0.08,
        tex_file="concrete_wall.jpg",
        uv_scale=0.22,
    )
    window_mat = make_pbr_mat(
        "WindowGlowMat",
        (0.65, 0.76, 0.85),
        roughness=0.22,
        metallic=0.4,
        emission=(0.55, 0.68, 0.82),
        emission_strength=0.45,
    )

    # --- Prop 1: ShippingContainer (6.0 x 2.5 x 2.6m, grounded z=0) ---
    c_parts = [
        add_beveled_box("C_Body", (5.84, 2.38, 2.46), (0, 0, 1.30), bevel_w=0.02, mat=container_mat, uv_scale=0.45),
        add_beveled_box("C_TopRailL", (6.0, 0.14, 0.14), (0, -1.20, 2.53), bevel_w=0.01, mat=container_frame_mat),
        add_beveled_box("C_TopRailR", (6.0, 0.14, 0.14), (0, 1.20, 2.53), bevel_w=0.01, mat=container_frame_mat),
        add_beveled_box("C_BotRailL", (6.0, 0.16, 0.14), (0, -1.20, 0.07), bevel_w=0.01, mat=container_frame_mat),
        add_beveled_box("C_BotRailR", (6.0, 0.16, 0.14), (0, 1.20, 0.07), bevel_w=0.01, mat=container_frame_mat),
    ]
    for sx in (-2.93, 2.93):
        for sy in (-1.20, 1.20):
            c_parts.append(add_beveled_box(f"C_Post_{sx}_{sy}", (0.14, 0.14, 2.60), (sx, sy, 1.30), bevel_w=0.01, mat=container_frame_mat))
    for i in range(-6, 7):
        rx = i * 0.42
        c_parts.append(add_beveled_box(f"C_RibA_{i}", (0.10, 2.46, 2.20), (rx, 0, 1.30), bevel_w=0.01, mat=container_mat, uv_scale=0.5))
    container = join_objects(c_parts, "ShippingContainer", pivot_world=(0, 0, 0))

    # --- Prop 2: ConcreteBarrier (Jersey barrier 2.8 x 0.78 x 1.08m, grounded z=0) ---
    b_parts = [
        add_beveled_box("B_Base", (2.80, 0.78, 0.24), (0, 0, 0.12), bevel_w=0.025, mat=concrete_mat, uv_scale=0.5),
        add_beveled_box("B_Mid", (2.76, 0.52, 0.46), (0, 0, 0.46), bevel_w=0.03, mat=concrete_mat, uv_scale=0.5),
        add_beveled_box("B_Top", (2.74, 0.30, 0.40), (0, 0, 0.88), bevel_w=0.03, mat=concrete_mat, uv_scale=0.5),
        add_beveled_box("B_Stripe", (0.70, 0.32, 0.10), (0, 0, 0.94), bevel_w=0.008, mat=hazard_mat),
    ]
    barrier = join_objects(b_parts, "ConcreteBarrier", pivot_world=(0, 0, 0))

    # --- Prop 3: IndustrialCrate (1.5 x 1.5 x 1.35m, grounded z=0) ---
    cr_parts = [
        add_beveled_box("Cr_Core", (1.42, 1.42, 1.25), (0, 0, 0.675), bevel_w=0.03, mat=crate_mat, uv_scale=0.7),
        add_beveled_box("Cr_Lid", (1.52, 1.52, 0.12), (0, 0, 1.29), bevel_w=0.02, mat=container_frame_mat),
        add_beveled_box("Cr_Base", (1.50, 1.50, 0.10), (0, 0, 0.05), bevel_w=0.015, mat=container_frame_mat),
        add_beveled_box("Cr_Band1", (1.48, 0.14, 1.20), (0, -0.45, 0.66), bevel_w=0.01, mat=hazard_mat),
        add_beveled_box("Cr_Band2", (1.48, 0.14, 1.20), (0, 0.45, 0.66), bevel_w=0.01, mat=hazard_mat),
    ]
    crate = join_objects(cr_parts, "IndustrialCrate", pivot_world=(0, 0, 0))

    # --- Prop 4: StreetLamp (height 6.2m, grounded z=0) ---
    l_parts = [
        add_beveled_box("L_Pedestal", (0.48, 0.48, 0.65), (0, 0, 0.325), bevel_w=0.03, mat=concrete_mat, uv_scale=0.8),
        add_tapered_limb("L_Pole", 0.10, 0.08, 5.6, (0, 0, 3.40), segs=10, mat=steel_mat),
        add_beveled_box("L_Arm", (0.12, 1.65, 0.12), (0, -0.78, 6.12), bevel_w=0.02, mat=steel_mat),
        add_beveled_box("L_Head", (0.36, 0.68, 0.14), (0, -1.52, 6.04), bevel_w=0.02, mat=container_frame_mat),
        add_beveled_box("L_Bulb", (0.28, 0.56, 0.05), (0, -1.52, 5.95), bevel_w=0.008, mat=lamp_glow_mat),
    ]
    lamp = join_objects(l_parts, "StreetLamp", pivot_world=(0, 0, 0))

    # --- Prop 5: UrbanBuilding (10 x 8 x 11m perimeter industrial warehouse, grounded z=0) ---
    u_parts = [
        add_beveled_box("U_Body", (10.0, 8.0, 10.6), (0, 0, 5.30), bevel_w=0.08, mat=bldg_mat, uv_scale=0.18),
        add_beveled_box("U_Parapet", (10.3, 8.3, 0.55), (0, 0, 10.80), bevel_w=0.04, mat=container_frame_mat),
        add_beveled_box("U_HVAC1", (2.6, 2.0, 1.1), (-2.2, 0.8, 11.15), bevel_w=0.05, mat=steel_mat),
        add_beveled_box("U_HVAC2", (1.8, 1.6, 0.9), (2.4, -1.2, 11.05), bevel_w=0.05, mat=steel_mat),
    ]
    for wz in (3.6, 6.4, 8.8):
        u_parts.append(add_beveled_box(f"U_WinF_{wz}", (7.6, 0.14, 0.72), (0, -4.02, wz), bevel_w=0.01, mat=window_mat))
        u_parts.append(add_beveled_box(f"U_WinB_{wz}", (7.6, 0.14, 0.72), (0, 4.02, wz), bevel_w=0.01, mat=window_mat))
    building = join_objects(u_parts, "UrbanBuilding", pivot_world=(0, 0, 0))

    # --- Prop 6: FuelTank (Vertical industrial silo tank, diameter 3.0m, height 3.4m, grounded z=0) ---
    t_parts = [
        add_beveled_box("T_Base", (3.2, 3.2, 0.30), (0, 0, 0.15), bevel_w=0.04, mat=concrete_mat, uv_scale=0.5),
        add_tapered_limb("T_Body", 1.42, 1.42, 2.80, (0, 0, 1.70), segs=18, mat=tank_mat, uv_scale=0.5),
        add_tapered_limb("T_Ring1", 1.48, 1.48, 0.16, (0, 0, 0.95), segs=18, mat=container_frame_mat),
        add_tapered_limb("T_Ring2", 1.48, 1.48, 0.16, (0, 0, 2.45), segs=18, mat=hazard_mat),
        add_tapered_limb("T_Cap", 1.42, 1.15, 0.32, (0, 0, 3.24), segs=18, mat=container_frame_mat),
    ]
    fuel_tank = join_objects(t_parts, "FuelTank", pivot_world=(0, 0, 0))

    # --- Prop 7: ConcretePillar (Heavy concrete column 2.2 x 2.2 x 4.2m, grounded z=0) ---
    p_parts = [
        add_beveled_box("P_Base", (2.35, 2.35, 0.45), (0, 0, 0.225), bevel_w=0.04, mat=concrete_mat, uv_scale=0.5),
        add_beveled_box("P_Shaft", (1.90, 1.90, 3.35), (0, 0, 2.125), bevel_w=0.05, mat=concrete_mat, uv_scale=0.45),
        add_beveled_box("P_Hazard", (1.96, 1.96, 0.22), (0, 0, 1.25), bevel_w=0.015, mat=hazard_mat),
        add_beveled_box("P_Cap", (2.30, 2.30, 0.40), (0, 0, 4.00), bevel_w=0.04, mat=container_frame_mat),
    ]
    pillar = join_objects(p_parts, "ConcretePillar", pivot_world=(0, 0, 0))

    for p in (container, barrier, crate, lamp, building, fuel_tank, pillar):
        p.location = Vector((0, 0, 0))

    out_path = os.path.join(MODELS_DIR, "industrial_props.glb")
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        export_lights=False,
        export_image_format="WEBP",
        export_image_quality=85,
    )
    print(f"Exported {out_path}")


if __name__ == "__main__":
    build_mercenary()
    build_industrial_props()
