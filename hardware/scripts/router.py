#!/usr/bin/python3
"""Grid router for KiCad boards (pcbnew API + C core). 2 layers, 45-degree tracks, design-rule clearances.
The result is always verified afterwards with KiCad's own DRC."""
import pcbnew, ctypes, os, math
import numpy as np
from numpy.ctypeslib import ndpointer
from matplotlib.path import Path
mm = pcbnew.ToMM; MM = pcbnew.FromMM
_lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "librcore.so"))
_u8 = ndpointer(np.uint8, flags="C_CONTIGUOUS"); _i32 = ndpointer(np.int32, flags="C_CONTIGUOUS")
_lib.route.argtypes = [ctypes.c_int, ctypes.c_int, _u8, _u8, _u8, _u8, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float, _i32, ctypes.c_int]
_lib.route.restype = ctypes.c_int
LAYERS = [pcbnew.F_Cu, pcbnew.B_Cu]

class Shape:
    __slots__ = ("kind", "layers", "net", "a", "tag", "round")
    def __init__(s, kind, layers, net, a, tag=None, round=False): s.kind, s.layers, s.net, s.a, s.tag, s.round = kind, layers, net, a, tag, round

class Router:
    def __init__(s, board, bounds, outline, barriers=(), res=0.05, clr=0.2, edge=0.3, via_d=0.6, via_drill=0.3, zone_nets=("GND", "/GNDU")):
        s.b = board; s.X0, s.Y0, s.X1, s.Y1 = bounds; s.res = res; s.clr = clr; s.edge = edge; s.via_d = via_d; s.via_drill = via_drill
        s.W = int(round((s.X1 - s.X0) / res)) + 1; s.H = int(round((s.Y1 - s.Y0) / res)) + 1
        s.outline = outline; s.barriers = list(barriers); s.zone_nets = zone_nets; s.keepouts = []
        s._static = {}; s.log = []; s.shapes = s._collect()
    # ---- geometry helpers -------------------------------------------------------------
    def gx(s, x): return int(round((x - s.X0) / s.res))
    def gy(s, y): return int(round((y - s.Y0) / s.res))
    def _win(s, x0, y0, x1, y1, r):
        ix0 = max(s.gx(x0 - r) - 1, 0); ix1 = min(s.gx(x1 + r) + 1, s.W - 1); iy0 = max(s.gy(y0 - r) - 1, 0); iy1 = min(s.gy(y1 + r) + 1, s.H - 1)
        if ix1 < ix0 or iy1 < iy0: return None
        return ix0, ix1, iy0, iy1, (s.X0 + np.arange(ix0, ix1 + 1) * s.res)[None, :], (s.Y0 + np.arange(iy0, iy1 + 1) * s.res)[:, None]
    def mark(s, mask, sh, r):
        if sh.kind == 'rect':
            x0, y0, x1, y1 = sh.a; w = s._win(x0, y0, x1, y1, r)
            if not w: return
            ix0, ix1, iy0, iy1, xs, ys = w
            dx = np.maximum(np.maximum(x0 - xs, xs - x1), 0); dy = np.maximum(np.maximum(y0 - ys, ys - y1), 0); d = np.sqrt(dx * dx + dy * dy)
        elif sh.kind == 'seg':
            ax, ay, bx, by, hw = sh.a; w = s._win(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), r + hw)
            if not w: return
            ix0, ix1, iy0, iy1, xs, ys = w
            vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy
            t = np.clip(((xs - ax) * vx + (ys - ay) * vy) / L2, 0, 1) if L2 > 0 else 0 * xs + 0 * ys
            d = np.sqrt((xs - (ax + t * vx)) ** 2 + (ys - (ay + t * vy)) ** 2) - hw
        else:
            cx, cy, rad = sh.a; w = s._win(cx, cy, cx, cy, r + rad)
            if not w: return
            ix0, ix1, iy0, iy1, xs, ys = w
            d = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2) - rad
        mask[iy0:iy1 + 1, ix0:ix1 + 1] |= (d < r - 1e-6)
    def _collect(s):
        shapes = []; b = s.b
        # footprints by reference and pads by number: KiCad stores them in an order that changes from one build to the next,
        # and the order in which pads are met decides the order of routing
        for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
            for p in sorted(f.Pads(), key=lambda p: (p.GetNumber(), p.GetPosition().x, p.GetPosition().y)):
                bb = p.GetBoundingBox(); rect = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
                ls = [l for l in LAYERS if p.IsOnLayer(l)]
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    ls = LAYERS; rect = (rect[0] - 0.1, rect[1] - 0.1, rect[2] + 0.1, rect[3] + 0.1)
                elif not ls: continue                                    # paste-only aperture, no copper
                shapes.append(Shape('rect', ls, p.GetNetname(), rect, tag=(f.GetReference(), p.GetNumber()), round=p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL)))
        for t in b.GetTracks():
            a, e = t.GetStart(), t.GetEnd()
            if t.GetClass() == "PCB_VIA": shapes.append(Shape('circ', LAYERS, t.GetNetname(), (mm(a.x), mm(a.y), mm(t.GetWidth()) / 2)))
            else: shapes.append(Shape('seg', [t.GetLayer()], t.GetNetname(), (mm(a.x), mm(a.y), mm(e.x), mm(e.y), mm(t.GetWidth()) / 2)))
        return shapes
    def static(s, r):
        key = round(r, 3)
        if key not in s._static:
            m = np.zeros((s.H, s.W), bool)
            xs = s.X0 + np.arange(s.W) * s.res; ys = s.Y0 + np.arange(s.H) * s.res; XX, YY = np.meshgrid(xs, ys)
            m |= ~Path(s.outline).contains_points(np.c_[XX.ravel(), YY.ravel()]).reshape(s.H, s.W)
            n = len(s.outline)
            for i in range(n):
                a, c = s.outline[i], s.outline[(i + 1) % n]; s.mark(m, Shape('seg', LAYERS, '', (a[0], a[1], c[0], c[1], 0.0)), r)
            for bar in s.barriers: s.mark(m, Shape('rect', LAYERS, '', bar), r)
            s._static[key] = m
        return s._static[key]
    def masks(s, net, hw, clr):
        c = clr + 0.011
        blk = np.empty((2, s.H, s.W), bool); st = s.static(max(s.edge, c) + hw)
        for li, l in enumerate(LAYERS):
            blk[li] = st
            for sh in s.shapes:
                if sh.net != net and l in sh.layers: s.mark(blk[li], sh, c + hw)
            for (kl, rect) in s.keepouts:
                if kl is None or kl == l: s.mark(blk[li], Shape('rect', LAYERS, '', rect), hw)
        vb = s.static(max(s.edge, c) + s.via_d / 2).copy()
        for sh in s.shapes:
            if sh.net != net: s.mark(vb, sh, c + s.via_d / 2)
            elif sh.kind == 'rect': s.mark(vb, sh, s.via_d / 2)          # no via in own pads
            elif sh.kind == 'circ': s.mark(vb, sh, 0.6)                 # hole-to-hole spacing
        for (kl, rect) in s.keepouts: s.mark(vb, Shape('rect', LAYERS, '', rect), s.via_d / 2)
        return blk, vb
    def pad(s, ref, num):
        r = [sh for sh in s.shapes if sh.tag == (ref, num)]
        assert r, (ref, num); return r[0]
    @staticmethod
    def _inner(sh):
        if sh.kind != 'rect': return sh
        x0, y0, x1, y1 = sh.a
        if sh.round:                                             # round pad: a track must end inside the copper, not in a corner of the bounding box
            h = min(x1 - x0, y1 - y0) / 2 / 1.4143 - 0.05; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            return Shape('rect', sh.layers, sh.net, (cx - h, cy - h, cx + h, cy + h), sh.tag)
        d = min(0.15, (x1 - x0) / 2 - 0.01, (y1 - y0) / 2 - 0.01)
        return Shape('rect', sh.layers, sh.net, (x0 + d, y0 + d, x1 - d, y1 - d), sh.tag)
    # ---- routing ------------------------------------------------------------------------
    def _search(s, blk, vb, smask, tmask, via_cost, bcost, margins=(4.0, 12.0, None)):
        sy, sx = np.nonzero(smask.any(0)); ty, tx = np.nonzero(tmask.any(0))
        if len(sx) == 0 or len(tx) == 0: return None
        cx, cy = sx.mean(), sy.mean(); k = np.argmin((tx - cx) ** 2 + (ty - cy) ** 2)
        for mgn in margins:
            if mgn is None: x0, x1, y0, y1 = 0, s.W - 1, 0, s.H - 1
            else:
                g = int(mgn / s.res)
                x0 = max(min(sx.min(), tx[k]) - g, 0); x1 = min(max(sx.max(), tx[k]) + g, s.W - 1)
                y0 = max(min(sy.min(), ty[k]) - g, 0); y1 = min(max(sy.max(), ty[k]) + g, s.H - 1)
            x0, x1, y0, y1 = int(x0), int(x1), int(y0), int(y1); w, h = x1 - x0 + 1, y1 - y0 + 1
            cb = np.ascontiguousarray(blk[:, y0:y1 + 1, x0:x1 + 1]).astype(np.uint8); cv = np.ascontiguousarray(vb[y0:y1 + 1, x0:x1 + 1]).astype(np.uint8)
            cs = np.ascontiguousarray(smask[:, y0:y1 + 1, x0:x1 + 1]).astype(np.uint8); ct = np.ascontiguousarray(tmask[:, y0:y1 + 1, x0:x1 + 1]).astype(np.uint8)
            out = np.zeros(200000, np.int32)
            n = _lib.route(w, h, cb, cv, cs, ct, via_cost / s.res, bcost, 0.6, 2.5, out, len(out))
            if n > 0:
                cells = out[:n][::-1]; l = cells // (w * h); r = cells % (w * h)
                return [(int(a), int(b_) + int(y0), int(c_) + int(x0)) for a, b_, c_ in zip(l, r // w, r % w)]
        return None
    def _emit(s, net, path, width):
        b = s.b; ni = b.FindNet(net); new = []
        def P(x, y): return pcbnew.VECTOR2I(MM(s.X0 + x * s.res), MM(s.Y0 + y * s.res))
        i = 0; n = len(path)
        while i < n - 1:
            li, y, x = path[i]; lj, y2, x2 = path[i + 1]
            if lj != li:
                v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(MM(s.via_d)); v.SetDrill(MM(s.via_drill)); v.SetNet(ni)
                v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v)
                new.append(Shape('circ', LAYERS, net, (s.X0 + x * s.res, s.Y0 + y * s.res, s.via_d / 2))); i += 1; continue
            d = (x2 - x, y2 - y); j = i + 1
            while j < n - 1 and path[j + 1][0] == li and (path[j + 1][2] - path[j][2], path[j + 1][1] - path[j][1]) == d: j += 1
            _, ye, xe = path[j]
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(x, y)); t.SetEnd(P(xe, ye)); t.SetWidth(MM(width)); t.SetLayer(LAYERS[li]); t.SetNet(ni); b.Add(t)
            new.append(Shape('seg', [LAYERS[li]], net, (s.X0 + x * s.res, s.Y0 + y * s.res, s.X0 + xe * s.res, s.Y0 + ye * s.res, width / 2)))
            i = j
        return new
    def _mask_of(s, shapes):
        m = np.zeros((2, s.H, s.W), bool)
        for sh in shapes:
            ish = s._inner(sh)
            for li, l in enumerate(LAYERS):
                if l in sh.layers: s.mark(m[li], ish, 0.03)
        return m
    def connect(s, net, src, tree, width, clr=None, via_cost=3.0, bcost=2.0):
        """route from shape src to any shape in tree; returns new shapes or None"""
        clr = s.clr if clr is None else clr
        blk, vb = s.masks(net, width / 2, clr)
        path = s._search(blk, vb, s._mask_of([src]), s._mask_of(tree), via_cost, bcost)
        if path is None: return None
        new = s._emit(net, path, width); s.shapes += new; return new
    def route_net(s, net, width, clr=None, via_cost=3.0, bcost=2.0, pads=None, first=None):
        """connect all pads of a net (Prim order); existing copper of the net is part of the tree"""
        allp = [sh for sh in s.shapes if sh.net == net and sh.kind == 'rect']
        if pads is not None: allp = [s.pad(*p) for p in pads]
        if len(allp) < 2 and not [sh for sh in s.shapes if sh.net == net and sh.kind != 'rect']: return True
        ctr = lambda sh: ((sh.a[0] + sh.a[2]) / 2, (sh.a[1] + sh.a[3]) / 2)
        tree = [sh for sh in s.shapes if sh.net == net and sh.kind != 'rect']
        todo = list(allp)
        if not tree:
            f = s.pad(*first) if first else min(todo, key=lambda p: sum(math.dist(ctr(p), ctr(q)) for q in todo))
            todo.remove(f); tree.append(f)
        ok = True
        while todo:
            def dmin(p):
                return min(math.dist(ctr(p), ctr(t)) if t.kind == 'rect' else math.dist(ctr(p), (t.a[0], t.a[1])) for t in tree)
            p = min(todo, key=dmin); todo.remove(p)
            new = s.connect(net, p, tree, width, clr, via_cost, bcost)
            if new is None:
                ok = False; s.log.append("FAILED %s %s" % (net, p.tag)); print("FAILED", net, p.tag)
            else: tree += new
            tree.append(p)
        return ok
    def drop_via(s, net, ref, num, width=0.3, clr=None):
        """short stub from an SMD pad to a via into the bottom-layer pour"""
        clr = s.clr if clr is None else clr
        src = s.pad(ref, num); blk, vb = s.masks(net, width / 2, clr)
        tm = np.zeros((2, s.H, s.W), bool); tm[1] = ~blk[1]
        sm = s._mask_of([src]); sm[1] = False
        path = s._search(blk, vb, sm, tm, 0.5, 1.0, margins=(2.5, 5.0))
        if path is None: s.log.append("NOVIA %s %s.%s" % (net, ref, num)); return False
        s.shapes += s._emit(net, path, width); return True
    def track(s, net, pts, width, layer=pcbnew.F_Cu):
        """hand-placed track through the given points (mm)"""
        ni = s.b.FindNet(net); assert ni is not None, net
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(s.b); t.SetStart(pcbnew.VECTOR2I(MM(ax), MM(ay))); t.SetEnd(pcbnew.VECTOR2I(MM(bx), MM(by))); t.SetWidth(MM(width)); t.SetLayer(layer); t.SetNet(ni); s.b.Add(t)
            s.shapes.append(Shape('seg', [layer], net, (ax, ay, bx, by, width / 2)))
    def via(s, net, x, y, d=None, drill=None):
        ni = s.b.FindNet(net); assert ni is not None, net; d = d or s.via_d; drill = drill or s.via_drill
        v = pcbnew.PCB_VIA(s.b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(d)); v.SetDrill(MM(drill)); v.SetNet(ni)
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); s.b.Add(v)
        s.shapes.append(Shape('circ', LAYERS, net, (x, y, d / 2)))
    def stitch(s, net, pitch=2.5, margin=0.55, pad_margin=0.7, area=None):
        """ground stitching vias on a grid wherever both layers are free; returns the positions"""
        blk, vb = s.masks(net, s.via_d / 2, margin)
        pm = np.zeros((s.H, s.W), bool)
        for sh in s.shapes:
            if sh.kind == 'rect': s.mark(pm, sh, pad_margin + s.via_d / 2)
        out = []; x0, y0, x1, y1 = area or (s.X0 + 2.5, s.Y0 + 2.5, s.X1 - 2.5, s.Y1 - 2.5)
        y = y0
        while y <= y1 + 1e-6:
            x = x0
            while x <= x1 + 1e-6:
                iy, ix = s.gy(y), s.gx(x)
                if not (vb[iy, ix] or blk[0][iy, ix] or blk[1][iy, ix] or pm[iy, ix]): s.via(net, round(x, 3), round(y, 3)); out.append((round(x, 3), round(y, 3)))
                x += pitch
            y += pitch
        return out
    def nets(s):
        d = {}
        for sh in s.shapes:
            if sh.kind == 'rect' and sh.tag and sh.net and not sh.net.startswith("unconnected"): d.setdefault(sh.net, []).append(sh)
        return d
