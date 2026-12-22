#!/usr/bin/python3
"""Brionix OmniPTT: turn a picture of the logo into the outlines that omniptt_case.py sinks into the lid (logo-lid.json).
Everything that is not white or transparent counts as part of the logo.
usage: make_logo.py <logo.png> <logo.json> [coarseness, default 0.9]      needs opencv (pip install opencv-python-headless)"""
import sys, json, cv2, numpy as np
src, dst = sys.argv[1], sys.argv[2]; EPS = float(sys.argv[3]) if len(sys.argv) > 3 else 0.9
im = cv2.imread(src, cv2.IMREAD_UNCHANGED)
alpha = im[..., 3].astype(np.float32) / 255 if im.shape[2] == 4 else np.ones(im.shape[:2], np.float32)
dark = 1.0 - im[..., :3].min(axis=2).astype(np.float32) / 255            # 0 for white, towards 1 for black and saturated colours
ink = np.clip(alpha * np.clip(dark * 3.0, 0, 1), 0, 1)                       # soft mask, so that upscaling gives smooth edges
K = 8
big = cv2.resize(ink, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC)
big = cv2.GaussianBlur(big, (0, 0), K * 0.35)
mask = (big > 0.5).astype(np.uint8)
cnts, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
H, W = mask.shape
def norm(c):
    c = cv2.approxPolyDP(c, EPS, True)[:, 0, :].astype(float)
    return [[round((x - W / 2) / W, 5), round((y - H / 2) / W, 5)] for x, y in c]      # unit = logo width, origin = centre
polys = []
for i, c in enumerate(cnts):
    if hier[0][i][3] != -1 or cv2.contourArea(c) < 12 * K: continue                    # outer contours only; specks dropped
    holes = []; j = hier[0][i][2]
    while j != -1:
        if cv2.contourArea(cnts[j]) >= 6 * K: holes.append(norm(cnts[j]))
        j = hier[0][j][0]
    polys.append({"outer": norm(c), "holes": holes})
json.dump({"aspect": H / W, "polygons": polys}, open(dst, "w"))
print("logo: %d shapes, %d holes, %d points, height/width %.3f" % (len(polys), sum(len(p["holes"]) for p in polys), sum(len(p["outer"]) + sum(len(h) for h in p["holes"]) for p in polys), H / W))
