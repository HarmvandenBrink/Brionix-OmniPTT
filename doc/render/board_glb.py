#!/usr/bin/env python3
"""Brionix OmniPTT: the board as a 3D file (GLB) for render_scene.py, made with KiCad 7.
Copyright (c) 2026 Brionix, MIT License.

    python3 board_glb.py <board.kicad_pcb> <folder with KiCad's 3D models> <board.glb>

KiCad 7 has no GLB export of its own.  This script takes the shapes on every layer of the board from KiCad's Python module
(pcbnew) and the parts from the STEP files of KiCad's model library (package kicad-packages3d), and builds the file from
them: one node per part, named by its reference, and one node per layer of the board, named "=>...".
Needs: KiCad 7 (its pcbnew runs in KICAD_PYTHON, /usr/bin/python3 unless set); pip install cadquery trimesh shapely mapbox_earcut.

Units: millimetres in page coordinates, y up; the top of the bare board is z = 0.  The file itself is in metres."""
import json
import math
import os
import subprocess
import sys
import tempfile

TB, TCU, TPAD, TMASK, TSILK = 1.2, 0.035, 0.040, 0.050, 0.060              # thickness of the board; height of copper, pads, solder mask and silkscreen above it
# Models that KiCad 7's library lacks, and what has the same body
SAME_BODY = {"SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm": "Package_SO.3dshapes/SSOP-10_3.9x4.9mm_P1.00mm",
             "QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm": "Package_DFN_QFN.3dshapes/QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm",
             "L_Changjiang_FNR5040S": "Inductor_SMD.3dshapes/L_Sunlord_SWPA5040S"}
NO_MODEL = {"U9": "Package_DFN_QFN.3dshapes/DFN-8-1EP_2x2mm_P0.5mm_EP0.7x1.3mm"}      # the eFuse's footprint is this project's own
SOCKETS = {"J3", "J4"}                                                      # drawn here, see socket()


def dump(board_file, out):
    """runs in KiCad's Python: write outline, holes, layers and part positions as plain numbers"""
    import pcbnew
    b = pcbnew.LoadBoard(board_file)
    mm, err = 1e-6, 5000                                                    # KiCad counts in nanometres; circles are approximated to 5 um

    def rings(ps):
        ps.Simplify(pcbnew.SHAPE_POLY_SET.PM_FAST)
        chain = lambda c: [[c.CPoint(k).x * mm, -c.CPoint(k).y * mm] for k in range(c.PointCount())]
        return [[chain(ps.Outline(i)), [chain(ps.Hole(i, h)) for h in range(ps.HoleCount(i))]] for i in range(ps.OutlineCount())]

    def layer(l):
        ps = pcbnew.SHAPE_POLY_SET()
        b.ConvertBrdLayerToPolygonalContours(l, ps)
        return rings(ps)

    def pads(cu, mask, margin):
        ps = pcbnew.SHAPE_POLY_SET()
        for p in b.GetPads():
            if p.IsOnLayer(cu) and p.IsOnLayer(mask):
                p.TransformShapeToPolygon(ps, cu, p.GetSolderMaskExpansion() if margin else 0, err)
        return rings(ps)

    edge = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(edge)
    holes, front, back = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    for p in b.GetPads():
        if p.GetDrillSizeX():
            p.TransformHoleToPolygon(holes, 0, err)
            for mask, ps in ((pcbnew.F_Mask, front), (pcbnew.B_Mask, back)):               # elsewhere the solder mask closes the hole (thermal vias)
                if p.IsOnLayer(mask):
                    p.TransformHoleToPolygon(ps, 0, err)
    vias = [[t.GetX() * mm, -t.GetY() * mm, t.GetDrillValue() * mm] for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    parts = [[f.GetReference(), f.GetX() * mm, -f.GetY() * mm, f.GetOrientationDegrees(), [m.m_Filename for m in f.Models()], f.GetLayer() == pcbnew.B_Cu] for f in b.GetFootprints()]
    json.dump({"edge": rings(edge), "holes": rings(holes), "F.holes": rings(front), "B.holes": rings(back), "vias": vias, "parts": parts,
               "F.Cu": layer(pcbnew.F_Cu), "B.Cu": layer(pcbnew.B_Cu), "F.SilkS": layer(pcbnew.F_SilkS), "B.SilkS": layer(pcbnew.B_SilkS),
               "F.pads": pads(pcbnew.F_Cu, pcbnew.F_Mask, False), "B.pads": pads(pcbnew.B_Cu, pcbnew.B_Mask, False),
               "F.open": pads(pcbnew.F_Cu, pcbnew.F_Mask, True), "B.open": pads(pcbnew.B_Cu, pcbnew.B_Mask, True)}, open(out, "w"))


if len(sys.argv) > 1 and sys.argv[1] == "--dump":
    dump(sys.argv[2], sys.argv[3])
    sys.exit(0)

import cadquery as cq                                                       # noqa: E402  (only here: KiCad's Python need not have these)
import numpy as np                                                          # noqa: E402
import trimesh                                                              # noqa: E402
from OCP.IFSelect import IFSelect_RetDone                                   # noqa: E402
from OCP.Message import Message_ProgressRange                               # noqa: E402
from OCP.RWGltf import RWGltf_CafWriter                                     # noqa: E402
from OCP.RWMesh import RWMesh_CoordinateSystem                              # noqa: E402
from OCP.STEPCAFControl import STEPCAFControl_Reader                        # noqa: E402
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString      # noqa: E402
from OCP.TColStd import TColStd_IndexedDataMapOfStringString                # noqa: E402
from OCP.TDF import TDF_LabelSequence                                       # noqa: E402
from OCP.TDocStd import TDocStd_Document                                    # noqa: E402
from OCP.XCAFDoc import XCAFDoc_DocumentTool                                # noqa: E402
from OCP.BRepMesh import BRepMesh_IncrementalMesh                           # noqa: E402
from shapely.geometry import MultiPolygon, Point, Polygon                   # noqa: E402
from shapely.ops import unary_union                                         # noqa: E402

BOARD, MODELS, OUT = sys.argv[1:4]
tmp = tempfile.mkdtemp()
subprocess.run([os.environ.get("KICAD_PYTHON", "/usr/bin/python3"), os.path.abspath(__file__), "--dump", BOARD, tmp + "/board.json"], check=True)
D = json.load(open(tmp + "/board.json"))

UP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float) @ np.diag([1e-3, 1e-3, 1e-3, 1])       # mm with z up -> metres with y up, as glTF wants it
scene = trimesh.Scene()                                                     # its base frame is not written to the file, so "board" is the top node
scene.graph.update(frame_from=scene.graph.base_frame, frame_to="board", matrix=np.eye(4))
MATERIALS = {}


def material(rgba):
    """one material per colour (linear RGB), shared by all parts: render_scene.py recognises materials by their colour"""
    key = tuple(round(float(v), 2) for v in rgba)
    if key not in MATERIALS:
        MATERIALS[key] = trimesh.visual.material.PBRMaterial(name="mat_%d" % (len(MATERIALS) + 1), baseColorFactor=[float(v) for v in rgba], metallicFactor=0.0, roughnessFactor=0.5,
                                                             alphaMode="BLEND" if rgba[3] < 0.99 else "OPAQUE", doubleSided=True)
    return MATERIALS[key]


def node(name, meshes, at=np.eye(4)):
    """meshes: list of (geometry name, mesh or None when it is in the scene already, matrix)"""
    scene.graph.update(frame_from="board", frame_to=name, matrix=UP @ at)
    for k, (geometry, mesh, m) in enumerate(meshes):
        if mesh is not None and geometry not in scene.geometry:
            scene.geometry[geometry] = mesh
        scene.graph.update(frame_from=name, frame_to="%s.%d" % (name, k), geometry=geometry, matrix=m)


# ------------------------------------------------------------------ the bare board, layer by layer
def shape(rings):
    return unary_union([Polygon(o, h).buffer(0) for o, h in rings if len(o) > 2])


def slab(name, area, z0, z1, rgba):
    solids = []
    for p in (area.geoms if isinstance(area, MultiPolygon) else [area]):
        if p.area > 1e-4:
            m = trimesh.creation.extrude_polygon(p.simplify(0.002), z1 - z0, engine="earcut")
            m.apply_translation([0, 0, z0])
            solids.append(m)
    m = trimesh.util.concatenate(solids)
    m.unmerge_vertices()                                                    # flat faces, sharp edges
    m.visual = trimesh.visual.TextureVisuals(material=material(rgba))
    node("=>" + name, [("layer " + name, m, np.eye(4))])


edge, holes = shape(D["edge"]), shape(D["holes"])
drilled = unary_union([holes] + [Point(x, y).buffer(d / 2, 6) for x, y, d in D["vias"]])
slab("board", edge.difference(drilled), -TB, 0, (0.40, 0.40, 0.20, 1))
for side in "FB":
    z = (lambda h: h) if side == "F" else (lambda h: -TB - h)
    lay = lambda name, area, h0, h1, rgba: slab(side + "." + name, area, min(z(h0), z(h1)), max(z(h0), z(h1)), rgba)
    opening = unary_union([shape(D[side + ".open"]), shape(D[side + ".holes"])])       # of the solder mask
    lay("copper", shape(D[side + ".Cu"]).difference(drilled), 0, TCU, (0.70, 0.61, 0.0, 1))
    lay("pads", shape(D[side + ".pads"]).difference(drilled).intersection(edge), 0, TPAD, (0.5, 0.5, 0.5, 1))
    lay("mask", edge.difference(opening), 0, TMASK, (0.08, 0.3, 0.14, 0.83))
    lay("silkscreen", shape(D[side + ".SilkS"]).intersection(edge).difference(opening), TMASK, TSILK, (0.95, 0.95, 0.95, 1))


# ------------------------------------------------------------------ the parts
def load(step):
    """a STEP file with its colours -> [(geometry name, mesh, matrix)] in mm, z up"""
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    reader = STEPCAFControl_Reader()
    reader.SetColorMode(True)
    reader.SetNameMode(True)
    if reader.ReadFile(step) != IFSelect_RetDone or not reader.Transfer(doc, Message_ProgressRange()):
        raise SystemExit("cannot read " + step)
    tool, free = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), TDF_LabelSequence()
    tool.GetFreeShapes(free)
    for i in range(1, free.Length() + 1):
        BRepMesh_IncrementalMesh(tool.GetShape_s(free.Value(i)), 0.02, False, 0.35, True)
    glb = os.path.join(tmp, "part.glb")
    w = RWGltf_CafWriter(TCollection_AsciiString(glb), True)
    w.ChangeCoordinateSystemConverter().SetInputCoordinateSystem(RWMesh_CoordinateSystem.RWMesh_CoordinateSystem_Yup)      # leave the axes as they are; lengths come out in metres
    if not w.Perform(doc, TColStd_IndexedDataMapOfStringString(), Message_ProgressRange()):
        raise SystemExit("cannot convert " + step)
    part, by_colour = trimesh.load(glb, force="scene"), {}
    for n in sorted(part.graph.nodes_geometry):                             # the converter writes every face apart: join those of one colour
        m, geometry = part.graph[n]
        mesh = part.geometry[geometry]
        c = mesh.visual.material.baseColorFactor
        c = material(np.asarray([128, 128, 128, 255] if c is None else c, float) / 255)
        by_colour.setdefault(c.name, (c, []))[1].append(((mesh.vertices @ m[:3, :3].T + m[:3, 3]) * 1000, mesh.vertex_normals @ m[:3, :3].T, mesh.faces))
    out = []
    for name, (c, pieces) in by_colour.items():
        base = np.cumsum([0] + [len(p[0]) for p in pieces])
        mesh = trimesh.Trimesh(np.vstack([p[0] for p in pieces]), np.vstack([p[2] + k for p, k in zip(pieces, base)]), vertex_normals=np.vstack([p[1] for p in pieces]), process=False)
        mesh.visual = trimesh.visual.TextureVisuals(material=c)
        out.append(("%s %s" % (os.path.basename(step)[:-5], name), mesh, np.eye(4)))
    size = np.ptp(np.vstack([m.bounds for _, m, _ in out]), axis=0)
    if not 0.5 < size.max() < 40:
        raise SystemExit("%s: size %s mm cannot be right" % (step, size))
    return out


def socket():
    """the expansion socket (4 pins, 1 mm, top entry): KiCad 7 has no model of it.  Body as in the maker's drawing, 6.3 x 3.15 x 4.4 mm"""
    body = cq.Workplane("XY").box(3.15, 6.3, 4.4, centered=(True, True, False)).edges("|Z").fillet(0.15)
    body = body.cut(cq.Workplane("XY").workplane(offset=1.0).center(0.2, 0).rect(1.75, 4.9).extrude(4)).cut(cq.Workplane("XY").workplane(offset=2.6).center(-1.3, 0).rect(1.2, 2.4).extrude(3))
    pins = cq.Workplane("XY").workplane(offset=0.5).pushPoints([(0.25, y) for y in (-1.5, -0.5, 0.5, 1.5)]).rect(0.25, 0.25).extrude(3.0)
    feet = cq.Workplane("XY").pushPoints([(-1.75, y) for y in (-1.5, -0.5, 0.5, 1.5)]).rect(0.9, 0.25).extrude(0.2)
    tabs = cq.Workplane("XY").pushPoints([(0.75, y) for y in (-3.05, 3.05)]).rect(1.0, 0.7).extrude(0.5)
    out = []
    for name, s, c in (("body", body, (0.80, 0.77, 0.68, 1)), ("metal", pins.union(feet).union(tabs), (0.70, 0.70, 0.70, 1))):
        v, f = s.val().tessellate(0.02, 0.3)
        m = trimesh.Trimesh([p.toTuple() for p in v], f)
        m.unmerge_vertices()
        m.visual = trimesh.visual.TextureVisuals(material=material(c))
        out.append(("socket " + name, m, np.eye(4)))
    return out


cache = {}
for ref, x, y, angle, files, back in D["parts"]:
    a = math.radians(angle)
    turn = np.array([[math.cos(a), -math.sin(a), 0, x], [math.sin(a), math.cos(a), 0, y], [0, 0, 1, 0], [0, 0, 0, 1]])
    if back:                                                                # on the back: turned over (half a turn about its x axis) and put under the board
        turn = turn @ np.diag([1.0, -1.0, -1.0, 1.0])
        turn[2, 3] = -TB
    if ref in SOCKETS:                                                      # drawn as it lies at 270 degrees
        node(ref, cache.setdefault("socket", socket()), turn @ trimesh.transformations.rotation_matrix(math.radians(90), [0, 0, 1]) @ trimesh.transformations.translation_matrix([0.45, 0, 0]))
        continue
    path = NO_MODEL.get(ref) or (os.path.splitext(files[0].split("}/")[1])[0] if files else None)
    if path is None:
        continue                                                            # mounting holes, lands of the jack plugs
    path = SAME_BODY.get(os.path.basename(path), path)
    if path not in cache:
        cache[path] = load(os.path.join(MODELS, path + ".step"))
    node(ref, cache[path], turn)

open(OUT, "wb").write(scene.export(file_type="glb", include_normals=True))
print("%s: %d parts, %d models, %d materials, %.1f MB" % (OUT, sum(1 for p in D["parts"] if p[0] in scene.graph.nodes), len(cache), len(MATERIALS), os.path.getsize(OUT) / 1e6))
for key, m in MATERIALS.items():
    users = sorted({scene.graph.transforms.parents.get(n, "?") for n in scene.graph.nodes_geometry if scene.geometry[scene.graph[n][1]].visual.material is m})
    print("  %-7s %s  %s" % (m.name, key, " ".join(users[:8])))
