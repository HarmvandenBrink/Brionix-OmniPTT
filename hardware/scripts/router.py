"""Brionix OmniPTT: the router.  Reads pads, tracks, vias and copper areas from the board through pcbnew, writes them down for the core (rcore.c), runs it, and puts the
tracks and vias it found on the board.  Three layers carry tracks: top, second inner layer, bottom.  The first inner layer is one ground plane and stays free of tracks."""
import os, subprocess, tempfile, pcbnew
from shapely.geometry import Polygon, LineString, Point, box as sbox
from shapely.ops import unary_union
mm = pcbnew.ToMM; MM = pcbnew.FromMM
LAY = {pcbnew.F_Cu: 1, pcbnew.In2_Cu: 2, pcbnew.B_Cu: 4}; BACK = {0: pcbnew.F_Cu, 1: pcbnew.In2_Cu, 2: pcbnew.B_Cu}
CLR, VIA, DRILL, HOLE2HOLE, EDGE, GRID = 0.155, 0.5, 0.3, 0.25, 0.4, 0.05
WIDTHS = [0.15, 0.2, 0.25, 0.3, 0.4, 0.5]
class Router:
    def __init__(self, board, outline, bbox):
        self.b, self.outline, self.bbox = board, outline, bbox; self.keepouts = []; self.viapads = set(); self.cost = dict(layers=(1.0, 1.2, 1.0), via=1.3, planevia=0.6, pres=0.35); self.order = 0
        self.codes = {str(k): v.GetNetCode() for k, v in board.GetNetInfo().NetsByName().items()}
    # ---- laying by hand
    def track(self, net, pts, w, layer=pcbnew.F_Cu):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if (x0, y0) == (x1, y1): continue
            t = pcbnew.PCB_TRACK(self.b); t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0))); t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNetCode(self.codes[net]); self.b.Add(t)
    def via(self, net, x, y, d=VIA, drill=DRILL):
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(d)); v.SetDrill(MM(drill)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNetCode(self.codes[net]); self.b.Add(v)
    # ---- what is on the board: (net, layer mask, kind, numbers, shapely shape, through, reference, pad number)
    def items(self):
        out = []
        for f in self.b.GetFootprints():
            for p in f.Pads():
                m = sum(v for k, v in LAY.items() if p.IsOnLayer(k)); x, y = mm(p.GetPosition().x), mm(p.GetPosition().y); w, h = mm(p.GetSizeX()), mm(p.GetSizeY()); a = round(p.GetOrientation().AsDegrees()) % 180
                if a == 90: w, h = h, w
                assert a in (0, 90), (f.GetReference(), a)
                dw, dh = mm(p.GetDrillSizeX()), mm(p.GetDrillSizeY())
                if a == 90: dw, dh = dh, dw
                hole = None
                if dw: r = min(dw, dh) / 2; hole = (x - dw / 2 + r, y - dh / 2 + r, x + dw / 2 - r, y + dh / 2 - r, r)
                npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
                if p.GetShape() in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL): r = min(w, h) / 2; k, n = 1, (x - w / 2 + r, y - h / 2 + r, x + w / 2 - r, y + h / 2 - r, r); sh = LineString([n[:2], n[2:4]]).buffer(r) if n[:2] != n[2:4] else Point(x, y).buffer(r)
                else: k, n = 0, (x, y, w / 2, h / 2); sh = sbox(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                out.append(dict(net=p.GetNetname(), lay=0 if npth else m, kind=k, n=n, sh=sh, through=bool(hole) and not npth, ref=f.GetReference(), pad=p.GetNumber(), hole=hole, npth=npth, smd=not hole))
        for t in self.b.GetTracks():
            x0, y0, r = mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetWidth()) / 2
            if t.GetClass() == "PCB_VIA": out.append(dict(net=t.GetNetname(), lay=7, kind=1, n=(x0, y0, x0, y0, r), sh=Point(x0, y0).buffer(r), through=True, ref="via", pad="", hole=(x0, y0, x0, y0, mm(t.GetDrill()) / 2), npth=False, smd=False))
            else: x1, y1 = mm(t.GetEnd().x), mm(t.GetEnd().y); out.append(dict(net=t.GetNetname(), lay=LAY[t.GetLayer()], kind=1, n=(x0, y0, x1, y1, r), sh=LineString([(x0, y0), (x1, y1)]).buffer(r), through=False, ref="track", pad="", hole=None, npth=False, smd=False))
        for i in range(self.b.GetAreaCount()):
            z = self.b.GetArea(i)
            if z.GetAssignedPriority() == 0: continue
            o = z.Outline().Outline(0); pts = [(mm(o.CPoint(k).x), mm(o.CPoint(k).y)) for k in range(o.PointCount())]
            out.append(dict(net=z.GetNetname(), lay=LAY[z.GetLayer()], kind=2, n=pts, sh=Polygon(pts), through=False, ref="area", pad="", hole=None, npth=False, smd=False))
        return sorted(out, key=lambda i: (i["ref"] in ("track", "via", "area"), i["ref"], i["pad"], i["net"], i["lay"], i["kind"], [round(float(v), 4) for v in (i["n"] if i["kind"] < 2 else [c for p in i["n"] for c in p])]))      # KiCad stores the parts in another order each time
    def groups(self, items):
        """copper of one net that already touches: lists of items"""
        res = {}
        for n in {i["net"] for i in items if i["net"]}:
            its = [i for i in items if i["net"] == n and i["lay"]]; par = list(range(len(its)))
            def root(a):
                while par[a] != a: a = par[a]
                return a
            for a in range(len(its)):
                for c in range(a):
                    if (its[a]["lay"] & its[c]["lay"]) and its[a]["sh"].intersects(its[c]["sh"]): par[root(a)] = root(c)
            g = {}
            for a in range(len(its)): g.setdefault(root(a), []).append(its[a])
            res[n] = list(g.values())
        return res
    @staticmethod
    def shape(i): return "%d %d " % (i["lay"], i["kind"]) + (" ".join("%.4f" % v for v in i["n"]) if i["kind"] < 2 else "%d " % len(i["n"]) + " ".join("%.4f %.4f" % p for p in i["n"]))
    def run(self, width, planes, prio=(), nets=None, core=None, keep=None):
        """width(net, ref, pad) -> track width; planes: net -> None (via anywhere) or the area on the second inner layer that its vias have to hit"""
        items = self.items(); G = self.groups(items); out = []; ids = {}; x0, y0, x1, y1 = self.bbox; lines = []
        for n in sorted(G):
            gr = G[n]; plane = n in planes
            if nets is not None and n not in nets: continue
            if not plane and len(gr) < 2: continue
            terms = []
            for g in gr:
                tree = 0
                if plane: tree = int(any(i["through"] for i in g)) if planes[n] is None else int(any(i["ref"] == "area" for i in g))
                pads = [i for i in g if i["ref"] not in ("track", "via", "area")]; w = max([width(n, i["ref"], i["pad"]) for i in pads] or [0.2])
                if plane and planes[n] is None and not tree and not pads: continue
                terms.append("%d %d %d\n" % (min(range(len(WIDTHS)), key=lambda k: abs(WIDTHS[k] - w)), tree, len(g)) + "\n".join(self.shape(i) for i in g))
            if plane and all(t.split()[1] == "1" for t in terms): continue
            ids[n] = len(ids) + 1; lf = self.cost.get(n, (1, 1, 1))
            lines.append("NET %s %d %g %g %g %g" % (n, 0 if not plane else 1 if planes[n] is None else 2, *lf, 1 if n in prio else 0) + ("\n" + self.shape(planes[n]) if plane and planes[n] is not None else "") + "\n%d\n" % len(terms) + "\n".join(terms))
        def obs(i, net, ct, cv): lines.append("OBS %d %g %g %s" % (ids.get(net, 0) if net else 0, ct, cv, self.shape(i)))
        R = VIA / 2
        for i in items:
            if i["npth"]: h = dict(lay=7, kind=1, n=i["hole"]); obs(h, None, 0.25, 0.25 + R); continue
            area = i["ref"] == "area"; own = area and i["net"] in planes
            obs(i, i["net"], 0.2 if area else CLR, -10 if own else (0.2 if area else CLR) + R)
            if i["smd"] and (i["ref"], i["pad"]) not in self.viapads and i["ref"] not in self.viapads: obs(i, None, -10, 0.05 + R)            # no vias in solder pads, not even of the same net
            if i["hole"]: obs(dict(lay=7, kind=1, n=i["hole"]), None, -10, HOLE2HOLE + DRILL / 2)
        P = self.outline
        for a, c in zip(P, P[1:] + P[:1]): obs(dict(lay=7, kind=1, n=(*a, *c, 0)), None, EDGE, EDGE + R)
        for poly in self.keepouts: obs(dict(lay=poly[0], kind=2, n=poly[1]), None, poly[2] if len(poly) > 2 else 0, poly[3] if len(poly) > 3 else R)
        d = tempfile.mkdtemp(); job, res = os.path.join(d, "job.txt"), os.path.join(d, "result.txt"); c = self.cost
        head = "%d %.4f %.4f %.4f %.4f %g %g %g %g %g %g %g %g %g %g %g\n%d %s" % (int(os.environ.get("ROUTER_ORDER", self.order)), x0, y0, x1 - x0, y1 - y0, GRID, CLR, R, DRILL / 2, HOLE2HOLE, *c["layers"], c["via"], c["planevia"], c["pres"], len(WIDTHS), " ".join(map(str, WIDTHS)))
        open(job, "w").write(head + "\n" + "\n".join(lines) + "\nEND\n")
        keep = keep or os.environ.get("ROUTER_JOB")
        if keep: open(keep, "w").write(open(job).read())
        here = os.path.dirname(os.path.abspath(__file__)); exe = core or os.path.join(d, "rcore")
        if not core: subprocess.check_call(["gcc", "-O2", "-ffp-contract=off", "-o", exe, os.path.join(here, "rcore.c"), "-lm"])   # no options that depend on the machine: the board has to come out the same everywhere
        rc = subprocess.call([exe, job, res]); names = {v: k for k, v in ids.items()}; nt = nv = 0
        for l in open(res):
            q = l.split()
            if q[0] == "T": self.track(q[1], [(float(q[3]), float(q[4])), (float(q[5]), float(q[6]))], float(q[7]), BACK[int(q[2])]); nt += 1
            elif q[0] == "V": self.via(q[1], float(q[2]), float(q[3])); nv += 1
        print("router: %d nets, %d track pieces, %d vias" % (len(ids), nt, nv)); return rc
