#!/usr/bin/env python3
"""Check the routed board against the light-cap interface in gen/cap.py.

    tools/kc python3 tools/check_cap.py      (writes reports/cap_check.txt, exit 1 on failure)

Checks: board size; four NPTH mounting holes (position, drill, attributes);
copper-free radius around each hole on all four copper layers (tracks, vias,
pads, filled zones); nothing on the back under the screw heads; on the top
side no pad, via, silkscreen or solder-mask opening on the cap wall landing
ring, and no pad or via under the screw bosses.
"""
import math, os, sys
import pcbnew
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'gen'))
import cap as CAP

OX = OY = 100.0
T = pcbnew.ToMM
b = pcbnew.LoadBoard('qrng-dongle.kicad_pcb')
out, fails = [], []


def say(ok, msg):
    out.append(('ok   ' if ok else 'FAIL ') + msg)
    if not ok:
        fails.append(msg)


def rect_of(bb):
    return (T(bb.GetLeft()) - OX, T(bb.GetTop()) - OY, T(bb.GetRight()) - OX, T(bb.GetBottom()) - OY)


def rects_overlap(a, r):
    return a[0] < r[2] and a[2] > r[0] and a[1] < r[3] and a[3] > r[1]


def in_ring_rect(a):
    return any(rects_overlap(a, r) for r in CAP.RING_RECTS)


def d_rect_pt(r, x, y):
    dx = max(r[0] - x, 0.0, x - r[2]); dy = max(r[1] - y, 0.0, y - r[3])
    return math.hypot(dx, dy)


def d_seg_pt(ax, ay, bx, by, x, y):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


# ---- outline -----------------------------------------------------------------
e = rect_of(b.GetBoardEdgesBoundingBox())
w, h = e[2] - e[0], e[3] - e[1]
say(abs(w - CAP.BW) < 0.11 and abs(h - CAP.BH) < 0.11, 'board outline %.2f x %.2f mm (edge line width 0.1 included)' % (w, h))

# ---- holes -------------------------------------------------------------------
for ref, (hx, hy) in sorted(CAP.HOLES.items()):
    fp = b.FindFootprintByReference(ref)
    if fp is None:
        say(False, '%s missing' % ref); continue
    pads = list(fp.Pads())
    p = pads[0]
    pos = p.GetPosition()
    a = fp.GetAttributes()
    ok = (len(pads) == 1 and p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
          and abs(T(p.GetDrillSize().x) - CAP.HOLE_D) < 1e-6
          and abs(T(pos.x) - OX - hx) < 1e-6 and abs(T(pos.y) - OY - hy) < 1e-6
          and a & pcbnew.FP_EXCLUDE_FROM_BOM and a & pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    say(ok, '%s NPTH %.2f mm at (%.3f, %.3f), %s, excluded from BOM and position file'
        % (ref, T(p.GetDrillSize().x), T(pos.x) - OX, T(pos.y) - OY, fp.GetFPID().GetLibItemName()))

# ---- copper near the holes ---------------------------------------------------
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
hole_r = CAP.HOLE_D / 2
min_edge = {l: 99.0 for l in CU}        # copper edge to hole centre, per layer
vias_ring, vias_boss, min_via_ring = [], [], 99.0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        q = t.GetPosition(); x, y = T(q.x) - OX, T(q.y) - OY
        r = T(t.GetWidth(pcbnew.F_Cu)) / 2
        d = CAP.hole_dist(x, y) - r
        for l in CU:
            min_edge[l] = min(min_edge[l], d)
        if CAP.in_ring(x, y, r):
            vias_ring.append((round(x, 2), round(y, 2), t.GetNetname()))
        if CAP.hole_dist(x, y) < CAP.BOSS_KEEPOUT_R + r:
            vias_boss.append((round(x, 2), round(y, 2), t.GetNetname()))
        min_via_ring = min(min_via_ring, min(d_rect_pt(rr, x, y) for rr in CAP.RING_RECTS) - r)
    else:
        a_, b_ = t.GetStart(), t.GetEnd()
        for hx, hy in CAP.HOLES.values():
            d = d_seg_pt(T(a_.x) - OX, T(a_.y) - OY, T(b_.x) - OX, T(b_.y) - OY, hx, hy) - T(t.GetWidth()) / 2
            min_edge[t.GetLayer()] = min(min_edge[t.GetLayer()], d)
pads_ring, pads_boss, pads_head = [], [], []
for fp in b.GetFootprints():
    if fp.GetReference() in CAP.HOLES:
        continue
    for p in fp.Pads():
        r = rect_of(p.GetBoundingBox())
        on_f = p.IsOnLayer(pcbnew.F_Cu); on_b = p.IsOnLayer(pcbnew.B_Cu)
        for hx, hy in CAP.HOLES.values():
            d = d_rect_pt(r, hx, hy)
            for l in CU:
                if p.IsOnLayer(l):
                    min_edge[l] = min(min_edge[l], d)
            if on_f and d < CAP.BOSS_KEEPOUT_R:
                pads_boss.append((fp.GetReference(), p.GetNumber()))
            if on_b and d < CAP.HEAD_KEEPOUT_R:
                pads_head.append((fp.GetReference(), p.GetNumber()))
        if (on_f or p.IsOnLayer(pcbnew.F_Mask)) and in_ring_rect(r):
            pads_ring.append((fp.GetReference(), p.GetNumber()))
# filled zones: sample circles around each hole
zone_hits = []
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    for l in CU:
        if not z.IsOnLayer(l):
            continue
        poly = z.GetFilledPolysList(l)
        need = CAP.HEAD_KEEPOUT_R if l == pcbnew.B_Cu else CAP.HOLE_CU_R
        for hx, hy in CAP.HOLES.values():
            for rr in (need - 0.02, need * 0.75, hole_r):
                for i in range(72):
                    x = hx + rr * math.cos(i * math.pi / 36); y = hy + rr * math.sin(i * math.pi / 36)
                    if poly.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))):
                        zone_hits.append((z.GetZoneName(), b.GetLayerName(l), round(x, 2), round(y, 2)))
say(not zone_hits, 'zone fill (F/In1/In2: r < %.1f mm, B: r < %.1f mm of a hole centre): %s'
    % (CAP.HOLE_CU_R, CAP.HEAD_KEEPOUT_R, zone_hits[:4] or 'none'))
for l in CU:
    need = CAP.HEAD_KEEPOUT_R if l == pcbnew.B_Cu else CAP.HOLE_CU_R
    say(min_edge[l] >= need - 1e-3, '%s: nearest track/via/pad copper is %.2f mm from a hole centre = %.2f mm from the hole wall (required >= %.2f / %.2f)'
        % (b.GetLayerName(l), min_edge[l], min_edge[l] - hole_r, need, need - hole_r))
say(not pads_head, 'pads on the back under a screw head (r < %.1f): %s' % (CAP.HEAD_KEEPOUT_R, pads_head or 'none'))
say(not pads_boss, 'pads on top under a boss (r < %.1f): %s' % (CAP.BOSS_KEEPOUT_R, pads_boss or 'none'))
say(not vias_boss, 'vias under a boss / screw head (r < %.1f): %s' % (CAP.BOSS_KEEPOUT_R, vias_boss or 'none'))

# ---- landing ring (top side) ---------------------------------------------------
say(not pads_ring, 'pads / solder-mask openings on the wall landing ring: %s' % (pads_ring or 'none'))
say(not vias_ring, 'vias on the wall landing ring: %s (nearest via edge is %.2f mm from the ring)' % (vias_ring or 'none', min_via_ring))
silk, mask = [], []
items = list(b.GetDrawings())
for fp in b.GetFootprints():
    items += list(fp.GraphicalItems())
    items += [f for f in fp.GetFields() if f.IsVisible()]
for g in items:
    if g.GetLayer() == pcbnew.F_SilkS and in_ring_rect(rect_of(g.GetBoundingBox())):
        silk.append((g.GetClass(), g.GetParentFootprint().GetReference() if g.GetParentFootprint() else 'board'))
    if g.GetLayer() == pcbnew.F_Mask and in_ring_rect(rect_of(g.GetBoundingBox())):
        mask.append(g.GetClass())
say(not silk, 'top silkscreen items on the wall landing ring: %s' % (silk or 'none'))
say(not mask, 'solder-mask graphics on the wall landing ring: %s' % (mask or 'none'))
# parts (pad bounding boxes) inside the cavity: only D1 is allowed
inside = sorted({fp.GetReference() for fp in b.GetFootprints() if not fp.IsFlipped() and fp.GetReference() not in CAP.HOLES
                 and any(rects_overlap(rect_of(p.GetBoundingBox()), CAP.CAVITY) for p in fp.Pads())})
say(inside == ['D1'], 'top-side parts with pads inside the cap cavity: %s' % inside)
n_tr = sum(1 for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.F_Cu and in_ring_rect(
    (min(T(t.GetStart().x), T(t.GetEnd().x)) - OX, min(T(t.GetStart().y), T(t.GetEnd().y)) - OY,
     max(T(t.GetStart().x), T(t.GetEnd().x)) - OX, max(T(t.GetStart().y), T(t.GetEnd().y)) - OY)))
out.append('info F.Cu track segments whose bounding box touches the landing ring (allowed, under solder mask): %d' % n_tr)
n_v = sum(1 for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and CAP.CAVITY[0] < T(t.GetPosition().x) - OX < CAP.CAVITY[2]
          and CAP.CAVITY[1] < T(t.GetPosition().y) - OY < CAP.CAVITY[3])
out.append('info vias inside the cavity floor (tented): %d' % n_v)

out.append('RESULT: %s' % ('PASS' if not fails else 'FAIL (%d)' % len(fails)))
os.makedirs('reports', exist_ok=True)
open('reports/cap_check.txt', 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
sys.exit(1 if fails else 0)
