#!/usr/bin/env python3
"""Check the USB D+/D- routing in the routed board.

    tools/kc python3 tools/check_usb.py      (writes reports/usb_check.txt, exit 1 on failure)

- every track and via on /USB_DP and /USB_DM must be a locked, hand-placed
  item from gen_pcb.usb_routes() (the autorouter must not have added
  anything), 0.2 mm wide;
- no dangling ends: every track end is on a pad, a via or another track end;
- reports the copper length of each net (all segments) and the length of the
  through path connector pad B6/B7 -> U5 -> MCU pad, and fails if the nets
  differ by more than 1.0 mm in either measure;
- F.Cu segments must run over In1 (GND plane) copper, except within 0.8 mm of
  one of the pair's own vias (antipads);
- no USB track under the USB-C shell (x < 6.25 mm).
"""
import heapq, math, os, sys
import pcbnew

OX = OY = 100.0
T = pcbnew.ToMM
b = pcbnew.LoadBoard('qrng-dongle.kicad_pcb')
out, fails = [], []


def say(ok, msg):
    out.append(('ok   ' if ok else 'FAIL ') + msg)
    if not ok:
        fails.append(msg)


def pt(v):
    return (round(T(v.x) - OX, 3), round(T(v.y) - OY, 3))


def padpt(ref, num):
    for p in b.FindFootprintByReference(ref).Pads():
        if p.GetNumber() == num:
            return pt(p.GetPosition())


gnd = None
for z in b.Zones():
    if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.In1_Cu):
        gnd = z.GetFilledPolysList(pcbnew.In1_Cu)
        say(z.GetNetname() == '/GND', 'In1.Cu zone %s is on net %s' % (z.GetZoneName(), z.GetNetname()))

res = {}
for net, pads in (('/USB_DP', [('J1', 'B6'), ('J1', 'A6'), ('U5', '6'), ('U5', '1'), ('U1', '93')]),
                  ('/USB_DM', [('J1', 'B7'), ('J1', 'A7'), ('U5', '4'), ('U5', '3'), ('U1', '92')])):
    segs, vias, unlocked, widths = [], [], 0, set()
    for t in b.GetTracks():
        if t.GetNetname() != net:
            continue
        if not t.IsLocked():
            unlocked += 1
        if t.Type() == pcbnew.PCB_VIA_T:
            vias.append(pt(t.GetPosition()))
        else:
            a, c = pt(t.GetStart()), pt(t.GetEnd())
            segs.append((a, c, t.GetLayer(), math.hypot(a[0] - c[0], a[1] - c[1])))
            widths.add(round(T(t.GetWidth()), 3))
    say(unlocked == 0, '%s: %d unlocked (autorouted) items; %d locked segments, %d locked vias' % (net, unlocked, len(segs), len(vias)))
    say(widths == {0.2}, '%s: track widths %s' % (net, sorted(widths)))
    padpts = [padpt(*p) for p in pads]
    # dangling ends / connectivity
    ends = {}
    for a, c, l, L in segs:
        for e in (a, c):
            ends[e] = ends.get(e, 0) + 1
    dangling = [e for e, n in ends.items() if n == 1 and e not in padpts and e not in vias]
    say(not dangling, '%s: dangling track ends: %s' % (net, dangling or 'none'))
    missing = [p for p, q in zip(pads, padpts) if q not in ends]
    say(not missing, '%s: pads without a hand-placed track end: %s' % (net, missing or 'none'))
    total = sum(s[3] for s in segs)
    by_layer = {}
    for a, c, l, L in segs:
        by_layer[b.GetLayerName(l)] = by_layer.get(b.GetLayerName(l), 0.0) + L
    # through path: outer connector pad -> MCU pad (Dijkstra over segment end points; vias join layers)
    adj = {}
    for a, c, l, L in segs:
        adj.setdefault(a, []).append((c, L)); adj.setdefault(c, []).append((a, L))
    src, dst = padpts[0], padpts[-1]
    dist, pq = {src: 0.0}, [(0.0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e9):
            continue
        for v, L in adj.get(u, []):
            if d + L < dist.get(v, 1e9):
                dist[v] = d + L; heapq.heappush(pq, (d + L, v))
    through = dist.get(dst)
    say(through is not None, '%s: through path %s.%s -> %s.%s exists' % (net, *pads[0], *pads[-1]))
    for p, q in zip(pads, padpts):
        say(q in dist, '%s: %s.%s reachable over hand-placed copper' % (net, *p))
    # plane under the F.Cu segments
    off, n = [], 0
    for a, c, l, L in segs:
        if l != pcbnew.F_Cu:
            continue
        k = max(1, int(L / 0.1))
        for i in range(k + 1):
            x = a[0] + (c[0] - a[0]) * i / k; y = a[1] + (c[1] - a[1]) * i / k
            n += 1
            if min([math.hypot(x - vx, y - vy) for vx, vy in vias] or [9]) < 0.8:
                continue
            if not gnd.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))):
                off.append((round(x, 2), round(y, 2)))
    say(not off, '%s: F.Cu sample points (every 0.1 mm, %d) not over In1 GND copper, away from own vias: %s' % (net, n, off[:6] or 'none'))
    under = [s for s in segs if s[2] == pcbnew.F_Cu and min(s[0][0], s[1][0]) < 6.25]
    say(not under, '%s: F.Cu segments under the USB-C shell (x < 6.25): %d' % (net, len(under)))
    res[net] = (total, through or 0.0)
    out.append('info %s: total copper %.2f mm (%s); through path %.2f mm; stub to the second connector pad %.2f mm'
               % (net, total, ', '.join('%s %.2f' % kv for kv in sorted(by_layer.items())), through or 0.0, total - (through or 0.0)))

dt = abs(res['/USB_DP'][0] - res['/USB_DM'][0]); dp_ = abs(res['/USB_DP'][1] - res['/USB_DM'][1])
say(dt <= 1.0, 'total copper length mismatch D+ vs D-: %.2f mm (limit 1.0)' % dt)
say(dp_ <= 1.0, 'through-path length mismatch D+ vs D-: %.2f mm (limit 1.0)' % dp_)
# anything else under the shell on F.Cu?
shell = [(t.GetNetname(), pt(t.GetStart()), pt(t.GetEnd())) for t in b.GetTracks()
         if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.F_Cu
         and min(pt(t.GetStart())[0], pt(t.GetEnd())[0]) < 6.25 and 8.0 < (pt(t.GetStart())[1] + pt(t.GetEnd())[1]) / 2 < 18.0]
say(not shell, 'F.Cu tracks of any net under the USB-C shell (x < 6.25, y 8..18): %s' % (shell[:4] or 'none'))
out.append('RESULT: %s' % ('PASS' if not fails else 'FAIL (%d)' % len(fails)))
os.makedirs('reports', exist_ok=True)
open('reports/usb_check.txt', 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
sys.exit(1 if fails else 0)
