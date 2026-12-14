"""Brionix OmniPTT: studio renders of the board from KiCad's 3D export (GLB), with Blender's Python module (bpy, Cycles).
Copyright (c) 2026 Brionix, MIT License.

    python3 -I render_scene.py -- <board.glb> <shot> <quality> <outfile.png> [<tray.stl> <lid.stl>]
    shots: hero, top, bottom, supply, radio, expansion, case_open, case_closed, case_top, case_radio, case_print       quality: test | final
    The two case shots need the STL files from ../../case (the lid as it is printed, outer face down).

The GLB comes from KiCad 9:
    kicad-cli pcb export glb --subst-models --include-tracks --include-pads --include-zones --include-silkscreen
        --include-soldermask -D KICAD6_3DMODEL_DIR=<3dmodels> -D KICAD7_3DMODEL_DIR=<3dmodels> -o board.glb brionix-omniptt.kicad_pcb
KiCad has no 3D model for the codec's package (QFN-20, 3 x 3 mm) and none for the eFuse; for the export their model paths
were pointed at packages with the same body (QFN-16 3 x 3 mm, DFN-8 2 x 2 mm).  The two jack plugs are simple shapes made
here.  All lengths below in mm in page coordinates (design.py plus 100, y down); the scene is in metres."""
import math
import sys

import bpy
from mathutils import Vector, Euler

args = sys.argv[sys.argv.index("--") + 1:]
GLB, SHOT, QUALITY, OUT = args[0], args[1], args[2], args[3]
MM = 0.001
X0, Y0, X1, Y1, BT = 100.0, 100.0, 159.0, 139.0, 1.2           # bounding box of board and module, board thickness
PLUGS = [(122.75, 2.5, 11.0, 5.0, 4.0), (134.5, 3.5, 14.0, 6.2, 5.0)]   # jack plugs on the right edge: y of the axis, shaft diameter and length, collar diameter and length
PIN8 = (151.78, 135.7, 2.2, 1.1)                                # last pin of the screw terminal: x, y, pad diameter, hole diameter
STL = args[4:6]

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene


def W(x, y, z=0.0):                                             # board coordinates (mm) -> scene coordinates (mm): y flips
    return (x, -y, z)


def set_principled(p, color, metallic=0.0, rough=0.5, coat=0.0, alpha=1.0, transmission=0.0, emission=None):
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.08
    p.inputs["Alpha"].default_value = alpha
    p.inputs["Transmission Weight"].default_value = transmission
    if emission:
        p.inputs["Emission Color"].default_value = (*emission[0], 1.0)
        p.inputs["Emission Strength"].default_value = emission[1]


def mat(name, color, metallic=0.0, rough=0.5, coat=0.0, alpha=1.0, transmission=0.0, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    set_principled(m.node_tree.nodes.get("Principled BSDF"), color, metallic, rough, coat, alpha, transmission, emission)
    return m


def cyl(name, x, y, z0, d, h, material, verts=48, bevel=0.0, parent=None):
    wx, wy, _ = W(x, y)
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=d / 2 * MM, depth=h * MM, location=(wx * MM, wy * MM, (z0 + h / 2) * MM))
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel * MM
        mod.segments = 2
        mod.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if parent:
        o.parent = parent
    return o


def look_at(obj, target):
    d = Vector(target) * MM - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def area_light(name, loc, target, size, power, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = power
    ld.color = color
    ld.size = size * MM
    o = bpy.data.objects.new(name, ld)
    scn.collection.objects.link(o)
    o.location = Vector(loc) * MM
    look_at(o, target)
    return o


def camera(loc, target, lens=85.0, fstop=8.0, focus=None, ortho=None):
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    scn.collection.objects.link(cam)
    cam.location = Vector(loc) * MM
    look_at(cam, target)
    cd.lens = lens
    cd.sensor_width = 36
    cd.clip_start = 0.002
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho * MM
    else:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = ((Vector(focus or target) * MM) - cam.location).length
    scn.camera = cam
    return cam


# ------------------------------------------------------------------ board
bpy.ops.import_scene.gltf(filepath=GLB)
board_root = bpy.data.objects.new("BOARD", None)
scn.collection.objects.link(board_root)
for o in list(scn.objects):
    if o.parent is None and o is not board_root and o.type in ("EMPTY", "MESH"):
        o.parent = board_root
PART = {}                                                       # reference -> its object
for o in scn.objects:
    if o.parent and o.parent.parent is board_root:
        PART[o.name] = o
M = {m.name: m for m in bpy.data.materials}


def repaint(ref, old, new):                                     # give one part its own material in place of a shared one
    if ref not in PART:
        return
    for c in [PART[ref]] + list(PART[ref].children_recursive):
        if c.type == "MESH":
            for s in c.material_slots:
                if s.material and s.material.name == old:
                    s.link = "OBJECT"
                    s.material = new


# KiCad's models carry a colour only, no gloss or metal, and the export numbers its materials differently on every run.
# So each material is recognised by its colour and by the parts that use it.
USERS = {}                                                      # material name -> names of the parts (or board layers) using it
for o in scn.objects:
    if o.type != "MESH":
        continue
    top = o
    while top.parent and top.parent.parent is not board_root:
        top = top.parent
    for sl in o.material_slots:
        if sl.material:
            USERS.setdefault(sl.material.name, set()).add(top.name)


def near(c, ref, tol=0.035):
    return all(abs(a - b) < tol for a, b in zip(c, ref))


GREEN = FERRITE = TIN = None
for name, m in M.items():
    p = m.node_tree.nodes.get("Principled BSDF")
    if p is None:
        continue
    c = tuple(p.inputs["Base Color"].default_value)[:3]
    alpha = p.inputs["Alpha"].default_value
    u = USERS.get(name, set())
    if u and all(n.startswith("=>") for n in u):                # the board itself: copper, pads, silkscreen, mask, body
        if near(c, (0.70, 0.61, 0.0), 0.08):
            set_principled(p, (0.95, 0.60, 0.42), 1.0, 0.32)                                    # copper under the solder mask
        elif min(c) > 0.9:
            set_principled(p, (0.86, 0.86, 0.84), 0.0, 0.62)                                    # silkscreen
        elif alpha < 0.99:
            set_principled(p, (0.010, 0.16, 0.035), 0.0, 0.42, coat=0.06, alpha=0.9)            # solder mask
        elif near(c, (0.5, 0.5, 0.5), 0.08):
            TIN = m
            set_principled(p, (0.80, 0.80, 0.78), 1.0, 0.25)                                    # pads: tin finish
        else:
            set_principled(p, (0.55, 0.52, 0.32), 0.0, 0.65)                                    # board edge
    elif near(c, (0.71, 0.50, 0.21)):
        set_principled(p, (1.0, 0.74, 0.36), 1.0, 0.22)                                         # gold contacts
    elif near(c, (0.09, 0.42, 0.17)):
        GREEN = name
        set_principled(p, (0.02, 0.26, 0.07), 0.0, 0.62)                                        # terminal block (green plastic)
    elif near(c, (0.12, 0.06, 0.04)):
        set_principled(p, (0.34, 0.24, 0.15), 0.0, 0.55)                                        # ceramic capacitors
    elif near(c, (0.11, 0.11, 0.11)) and u == {"U1"}:
        set_principled(p, (0.60, 0.60, 0.58), 1.0, 0.45)                                        # radio module: shield can
    elif near(c, (0.22, 0.22, 0.22)):
        set_principled(p, (0.05, 0.05, 0.055), 0.0, 0.5)                                        # button body
    elif near(c, (0.06, 0.06, 0.06), 0.02):
        FERRITE = name
        set_principled(p, (0.07, 0.07, 0.075), 0.0, 0.6)                                        # ferrite beads
    elif max(c) < 0.05:
        set_principled(p, (0.014, 0.014, 0.016), 0.0, 0.68)                                     # IC, resistor, diode bodies: matt epoxy
    elif min(c) > 0.3:
        set_principled(p, (0.78, 0.78, 0.76), 1.0, 0.28)                                        # tinned leads and end caps
    else:
        print("NOTE: material %s (%.2f %.2f %.2f, used by %s) left as exported" % (name, c[0], c[1], c[2], sorted(u)[:4]))
green = mat("led_green", (0.05, 0.6, 0.12), 0.0, 0.12, transmission=0.6)
red = mat("led_red", (0.75, 0.03, 0.02), 0.0, 0.12, transmission=0.6)
yellow = mat("led_yellow", (0.85, 0.55, 0.02), 0.0, 0.12, transmission=0.6)
if GREEN:
    for ref, m in (("D1", green), ("D4", green), ("D9", green), ("D3", yellow), ("D2", red)):
        repaint(ref, GREEN, m)
if FERRITE:
    repaint("J1", FERRITE, mat("usb_shell", (0.74, 0.74, 0.72), 1.0, 0.3))                   # the USB-C shell is stainless steel
if TIN:
    # On the back, the pad of the terminal's last pin overlaps the land for the sleeve of the 3.5 mm plug (both are the PTT line).  KiCad
    # exports them as two shapes whose faces coincide there, and coinciding faces render black.  A ring just outside them (the pads' outer
    # face is 0.04 mm below the board, the solder mask 0.05 mm) shows the one tinned surface that the board will have.
    x, y, d, hole = PIN8
    n = 64
    pts = [((x + r * math.cos(2 * math.pi * i / n)) * MM, (-y + r * math.sin(2 * math.pi * i / n)) * MM, -0.045 * MM) for r in (d / 2, hole / 2) for i in range(n)]
    me = bpy.data.meshes.new("pad_j2_8")
    me.from_pydata(pts, [], [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)])
    me.materials.append(TIN)
    ring = bpy.data.objects.new("pad_j2_8", me)
    scn.collection.objects.link(ring)
    ring.parent = board_root


# ------------------------------------------------------------------ studio
def studio(floor_color=(0.030, 0.031, 0.034), floor_rough=0.38):
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.006, 0.0065, 0.008, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scn.world = w
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=((X0 + X1) / 2 * MM, -(Y0 + Y1) / 2 * MM, 0))
    fl = bpy.context.object
    fl.name = "floor"
    fl.data.materials.append(mat("floor", floor_color, 0.0, floor_rough))
    return fl


def xcyl(name, x0, y, z, d, length, material, parent, bevel=0.0):   # a cylinder along x (a jack plug's parts)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=d / 2 * MM, depth=length * MM, location=((x0 + length / 2) * MM, -y * MM, z * MM), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = bevel * MM
        mod.segments = 3
        mod.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    o.parent = parent
    return o


def plugs(parent, z):
    """the 2.5 mm and 3.5 mm jack plugs soldered to the lands on the right edge; z = height of the board's middle"""
    nickel = mat("nickel", (0.72, 0.72, 0.70), 1.0, 0.22)
    black = mat("plug_black", (0.012, 0.012, 0.014), 0.0, 0.45)
    for y, d, length, cd, cl in PLUGS:
        x = X1 - 3.2
        xcyl("plug_rear", x, y, z, d + 0.9, 3.4, nickel, parent, 0.1)                     # the part that carries the solder lugs
        xcyl("plug_collar", X1 + 0.2, y, z, cd, cl, nickel, parent, 0.35)
        x = X1 + 0.2 + cl
        xcyl("plug_shaft", x, y, z, d, length - 3.0, nickel, parent)
        for k in (0.36, 0.60):
            xcyl("plug_ring", x + length * k, y, z, d + 0.02, 0.7, black, parent)
        xcyl("plug_neck", x + length - 3.0, y, z, d * 0.62, 1.1, nickel, parent)
        xcyl("plug_tip", x + length - 2.0, y, z, d * 0.9, 2.0, nickel, parent, d * 0.33)


def render_settings():
    final = QUALITY == "final"
    scn.render.engine = "CYCLES"
    scn.render.resolution_x, scn.render.resolution_y = (1920, 1080) if final else (960, 540)
    c = scn.cycles
    c.device = "CPU"
    c.samples = 72 if final else 16
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02 if final else 0.08
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 8
    c.diffuse_bounces = 3
    c.glossy_bounces = 4
    c.transmission_bounces = 6
    c.transparent_max_bounces = 12
    c.caustics_reflective = False
    c.caustics_refractive = False
    scn.render.threads_mode = "FIXED"
    scn.render.threads = 2
    scn.view_settings.view_transform = "AgX"
    try:
        scn.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scn.render.film_transparent = False
    scn.render.image_settings.file_format = "PNG"
    scn.render.image_settings.color_depth = "8"
    scn.render.filepath = OUT


# ------------------------------------------------------------------ shots
CX, CY = (X0 + X1) / 2 + 3.0, (Y0 + Y1) / 2
LIFT = 5.0                                                      # the board floats this far above the table
render_settings()
studio()
c = W(CX, CY)


def lights(t, key=1.5, scale=1.0):
    area_light("key", (t[0] - 150 * scale, t[1] - 30 * scale, 170 * scale), t, 170 * scale, key, (1.0, 0.96, 0.90))
    area_light("top", (t[0] + 12, t[1] - 12, 230 * scale), t, 220 * scale, key * 0.4, (1.0, 1.0, 1.0))
    area_light("fill", (t[0] + 140 * scale, t[1] - 100 * scale, 75 * scale), t, 170 * scale, key * 0.17, (0.85, 0.92, 1.0))
    area_light("rim", (t[0] + 50 * scale, t[1] + 90 * scale, 190 * scale), t, 110 * scale, key * 0.23, (0.95, 0.97, 1.0))


if SHOT == "case_print":                                       # the two parts as they lie on the printer's plate
    for o in [board_root] + list(board_root.children_recursive):
        o.hide_render = True
    shell = mat("case", (0.60, 0.62, 0.64), 0.0, 0.5)
    for k, path in enumerate(STL):
        bpy.ops.wm.stl_import(filepath=path)
        o = bpy.context.object
        o.scale = (MM, MM, MM)
        o.data.materials.append(shell)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
        o.location = (X0 * MM, (-Y0 + (24 if k == 0 else -68)) * MM, 0)
    t = (c[0] + 1, c[1] - 6, 3)
    camera((t[0] - 78, t[1] - 168, 190), t, lens=70, fstop=22, focus=t)
    lights(t, 1.6, 1.0)
elif SHOT in ("case_open", "case_closed", "case_top", "case_radio"):
    # the case's own coordinates: x as on the board drawing, y negated, z = 0 under the tray; the board's top is 5.8 mm up
    ZPT, ZTOP = 5.8, 12.2
    shell = mat("case", (0.035, 0.037, 0.042), 0.0, 0.42)
    objs = []
    for path in STL:
        bpy.ops.wm.stl_import(filepath=path)
        o = bpy.context.object
        o.scale = (MM, MM, MM)
        o.data.materials.append(shell)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))
        objs.append(o)
    tray, lid = objs
    tray.location = (X0 * MM, -Y0 * MM, 0)
    board_root.location = (0, 0, ZPT * MM)
    plugs(board_root, -BT / 2)
    lid.rotation_euler = Euler((math.pi, 0, 0))                 # back from its printing position
    if SHOT == "case_top":                                      # straight from above
        lid.location = (X0 * MM, -Y0 * MM, ZTOP * MM)
        camera((c[0] + 4, c[1], 420), (c[0] + 4, c[1], 0), ortho=92)
    elif SHOT == "case_closed":
        lid.location = (X0 * MM, -Y0 * MM, ZTOP * MM)
        t = (c[0] + 2, c[1], 6)
        camera((t[0] - 78, t[1] - 122, 108), t, lens=80, fstop=22, focus=t)
    elif SHOT == "case_radio":                                  # seen from the radio's side
        lid.location = (X0 * MM, -Y0 * MM, ZTOP * MM)
        t = (c[0] + 22, c[1] - 2, 6)
        camera((t[0] + 120, t[1] - 96, 84), t, lens=85, fstop=22, focus=t)
    else:                                                       # the lid lifted off
        lid.location = (X0 * MM, (-Y0 + 6) * MM, (ZTOP + 30) * MM)
        t = (c[0] + 2, c[1] + 1, 17)
        camera((t[0] - 88, t[1] - 150, 128), t, lens=64, fstop=22, focus=(c[0], c[1], 8))
    lights((c[0], c[1], 6), 1.6, 0.9)
elif SHOT == "bottom":                                          # board turned over (left and right swap)
    board_root.rotation_euler = Euler((0, math.pi, 0))
    board_root.location = ((X0 + X1) * MM, 0, (LIFT + 9.5) * MM)
    camera((c[0] - 3, c[1], 420), (c[0] - 3, c[1], 0), ortho=76)
    area_light("key", (c[0] - 150, c[1] + 120, 260), (c[0], c[1], 0), 260, 1.5, (1.0, 0.97, 0.92))
    area_light("fill", (c[0] + 170, c[1] - 120, 220), (c[0], c[1], 0), 300, 0.55, (0.88, 0.93, 1.0))
else:
    board_root.location = (0, 0, (LIFT + BT) * MM)              # KiCad puts the top copper side at z = 0
    plugs(board_root, -BT / 2)
    if SHOT == "hero":
        t = (c[0] + 4, c[1] + 1, LIFT + 2)
        camera((t[0] - 96, t[1] - 140, LIFT + 108), t, lens=74, fstop=22, focus=(t[0] - 5, t[1] - 6, LIFT + 3))
        lights((c[0], c[1], LIFT))
    elif SHOT == "top":
        camera((c[0] + 4, c[1], 420), (c[0] + 4, c[1], 0), ortho=90)
        area_light("key", (c[0] - 150, c[1] + 120, 260), (c[0], c[1], 0), 260, 1.5, (1.0, 0.97, 0.92))
        area_light("fill", (c[0] + 170, c[1] - 120, 220), (c[0], c[1], 0), 300, 0.55, (0.88, 0.93, 1.0))
    else:                                                       # close-ups: USB-C supply and eFuse / radio side with the filters and the plugs / expansion sockets
        t = W(*{"supply": (131.0, 130.0, LIFT + 3.0), "expansion": (112.5, 131.5, LIFT + 2.0)}.get(SHOT, (153.0, 120.0, LIFT + 2.0)))
        back = {"supply": (-44, -92, 70), "expansion": (-56, -86, 74)}.get(SHOT, (62, -78, 66))
        camera((t[0] + back[0], t[1] + back[1], LIFT + back[2]), t, lens=85, fstop=45, focus=t)
        side = 1 if SHOT == "radio" else -1
        area_light("key", (t[0] + side * 110, t[1] - 30, 130), t, 120, 0.5, (1.0, 0.96, 0.90))
        area_light("top", (t[0], t[1] - 10, 180), t, 170, 0.2, (1.0, 1.0, 1.0))
        area_light("fill", (t[0] - side * 110, t[1] - 80, 70), t, 140, 0.08, (0.85, 0.92, 1.0))
        area_light("rim", (t[0] - side * 30, t[1] + 70, 150), t, 90, 0.12, (0.95, 0.97, 1.0))

bpy.ops.render.render(write_still=True)
print("WROTE", OUT)
