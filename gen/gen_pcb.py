#!/usr/bin/env python3
"""Generate qrng-dongle.kicad_pcb with the KiCad 9 pcbnew API from design.py.

    gen_pcb.py place            # footprints + nets + outline + inner planes,
                                # writes the unrouted board and routing/qrng.dsn
    gen_pcb.py import           # imports routing/qrng.ses (Freerouting result),
                                # adds outer GND pours, fills zones, saves

Run inside the toolbox container (tools/kc python3 gen/gen_pcb.py place).
"""
import os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import design as D
import cap as CAP
from gen_sch import uid, ROOT
import libsym

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..'))
PCB = os.path.join(OUT, D.PROJECT + '.kicad_pcb')
DSN = os.path.join(OUT, 'routing', 'qrng.dsn')
SES = os.path.join(OUT, 'routing', 'qrng.ses')
FPDIR = '/usr/share/kicad/footprints'

OX, OY = 100.0, 100.0          # board origin on the sheet
BW, BH = CAP.BW, CAP.BH        # board size, mm (72 x 26 since the cap mounting holes)
MM = pcbnew.FromMM

# ref: (x, y, rotation_deg, side)   local board coordinates, mm
PLACE = {
    'J1': (3.15, 13.0, 270, 'F'),     # USB-C, mouth over the left edge
    'U5': (12.4, 13.0, 180, 'F'),
    'R1': (9.9, 9.4, 0, 'F'),
    'R2': (9.9, 16.6, 0, 'F'),
    'U2': (12.2, 4.6, 0, 'F'),
    'C1': (9.2, 5.0, 90, 'F'),
    'C2': (15.6, 4.4, 90, 'F'),
    'D2': (15.4, 8.4, 0, 'F'),
    'R16': (15.4, 10.0, 0, 'F'),
    'SW1': (13.4, 22.6, 0, 'F'),
    'R4': (18.4, 21.6, 90, 'F'),
    'C10': (17.6, 17.6, 90, 'F'),     # VIO pin 100
    'U1': (27.0, 11.5, 90, 'F'),
    'C9': (20.4, 1.5, 0, 'F'),        # VDD pin 75
    'R6': (24.6, 1.5, 0, 'F'),        # XCLK series
    'R10': (27.4, 1.5, 0, 'F'),
    'R11': (29.6, 1.5, 0, 'F'),
    'C11': (33.8, 1.5, 0, 'F'),       # VIO pin 50
    'C14': (22.2, 21.2, 0, 'F'),      # VBAT
    'C13': (24.4, 21.2, 0, 'F'),      # VDD pin 11
    'C17': (29.4, 21.0, 0, 'F'),      # NRST
    'Y1': (27.6, 23.4, 0, 'F'),
    'C18': (24.3, 23.6, 0, 'F'),
    'C19': (31.0, 23.8, 0, 'F'),
    'C15': (32.0, 21.2, 0, 'F'),      # VDDA
    'C16': (33.2, 23.0, 0, 'F'),      # VDDA/VREF+ 1u
    'C12': (36.9, 18.6, 90, 'F'),     # VDD pin 28
    'R8': (36.2, 1.5, 0, 'F'),
    'R9': (38.4, 1.5, 0, 'F'),
    'R5': (36.9, 21.4, 90, 'F'),
    'R12': (36.0, 24.6, 0, 'F'),      # LED PWM filter stage 1 near the MCU
    'C20': (38.2, 24.6, 0, 'F'),
    'R7': (41.6, 15.25, 180, 'F'),    # PCLK series at the connector
    'J2': (45.5, 13.0, 90, 'F'),
    'C5': (41.9, 4.4, 0, 'F'),        # AVDD at connector
    'C7': (41.9, 21.2, 0, 'F'),       # DVDD at connector
    'C8': (41.9, 22.6, 0, 'F'),       # DOVDD at connector
    # sensor LDOs: in the strips beside the cap, between the cap screw bosses
    'U3': (60.4, 2.5, 0, 'F'),
    'C3': (56.9, 2.6, 0, 'F'),        # U3 input cap (VBUS), next to the VBUS trunk tap
    'R3': (44.5, 2.2, 0, 'F'),        # CAM_PWR_EN pull-up to +3V3 (above J2)
    'C4': (64.0, 1.6, 0, 'F'),
    'U4': (59.2, 23.5, 0, 'F'),       # AP2127K-ADJ, 1.3 V
    'C22': (56.1, 22.55, 180, 'F'),   # U4 input cap (VBUS pad 1.5 mm from pin 1)
    'C6': (63.2, 22.4, 0, 'F'),       # U4 output cap
    'R17': (63.2, 23.55, 0, 'F'),     # 1.3 V divider, top (+1V3 -> FB)
    'R18': (63.2, 24.7, 180, 'F'),    # 1.3 V divider, bottom (FB -> GND)
    'C23': (65.2, 24.4, 270, 'F'),    # feed-forward cap across R17
    # LED filter stage 2 and the current sink Q1/R14/R15: outside the cap, left of J2
    'R13': (40.4, 24.6, 0, 'F'),
    'C21': (42.6, 24.6, 0, 'F'),
    'Q1': (45.5, 24.2, 0, 'F'),
    'R14': (48.4, 23.5, 0, 'F'),
    'R15': (48.4, 24.9, 0, 'F'),
    'D1': (69.0, 13.0, 90, 'F'),      # illumination LED beyond the camera head, inside the cap
}
TP_Y = 19.0                            # test pads on the back, clear of the cap screw heads
SILK_REF_ON_FAB = {'J1', 'Y1', 'U3', 'U4', 'SW1', 'Q1'}   # designators shown on the Fab layer only
SHELL_X2 = 6.25                        # USB-C shell keep-out ends just before J1's SMD pad row (x >= 6.47)
for i in range(7):
    PLACE['TP%d' % (i + 1)] = (50.0 + 2.6 * i, TP_Y, 0, 'B')
for _ref, (_x, _y) in CAP.HOLES.items():   # cap mounting holes (NPTH)
    PLACE[_ref] = (_x, _y, 0, 'F')


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def rect_zone(board, net, layer, name, prio, inset=0.0, thermal=True):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetZoneName(name)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((inset, inset), (BW - inset, inset), (BW - inset, BH - inset), (inset, BH - inset)):
        o.Append(MM(OX + x), MM(OY + y))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.2))
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetIsFilled(False)
    board.Add(z)
    return z


def rule_area(board, name, layers, pts, tracks=False, vias=False, pads=False, pour=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetZoneName(name)
    z.SetDoNotAllowTracks(tracks)
    z.SetDoNotAllowVias(vias)
    z.SetDoNotAllowPads(pads)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowCopperPour(pour)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(OX + x), MM(OY + y))
    board.Add(z)
    return z


def circle_pts(cx, cy, r, n=48):
    import math
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def cap_features(board):
    """Rule areas and drawing-layer graphics for the light cap (geometry: cap.py).
    - landing ring of the cap wall, top side: no pads, no vias (tracks and the
      GND pour under solder mask are allowed and keep the surface level)
    - around each mounting hole: no copper at all within HOLE_CU_R on every
      layer; no copper on the back under the screw head; no vias under the boss"""
    ALL = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
    for i, r in enumerate(CAP.RING_RECTS):
        rule_area(board, 'CAP_RING_%d' % i, (pcbnew.F_Cu,),
                  ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])), vias=True, pads=True)
    for ref, (hx, hy) in CAP.HOLES.items():
        rule_area(board, 'CAP_%s_HOLE' % ref, ALL, circle_pts(hx, hy, CAP.HOLE_CU_R), tracks=True, vias=True, pour=True)
        rule_area(board, 'CAP_%s_HEAD' % ref, (pcbnew.B_Cu,), circle_pts(hx, hy, CAP.HEAD_KEEPOUT_R), tracks=True, vias=True, pour=True)
        rule_area(board, 'CAP_%s_BOSS' % ref, (pcbnew.F_Cu,), circle_pts(hx, hy, CAP.BOSS_KEEPOUT_R), vias=True)
    # drawing layer: wall outline (outer, inner), bosses, screw heads
    D_ = pcbnew.Dwgs_User
    for (x1, y1, x2, y2) in (CAP.WALL_OUT, CAP.CAVITY):
        for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
            line(board, a[0], a[1], b[0], b[1], D_, 0.1)
    for ref, (hx, hy) in CAP.HOLES.items():
        c = pcbnew.PCB_SHAPE(board)
        c.SetShape(pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(P(hx, hy)); c.SetEnd(P(hx + CAP.BOSS_R, hy))
        c.SetLayer(D_); c.SetWidth(MM(0.1))
        board.Add(c)
    text(board, 'CAP WALL (see mech/cap_interface.md)', 61.4, 5.65, 0.5, D_)


def text(board, s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    if rot:
        t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)
    return t


def line(board, x1, y1, x2, y2, layer, w=0.12):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2))
    s.SetLayer(layer); s.SetWidth(MM(w))
    board.Add(s)


def place():
    if os.path.exists(PCB):
        os.remove(PCB)
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(4)
    nl = D.netlist()
    nets = {}
    for name in sorted(nl):
        ni = pcbnew.NETINFO_ITEM(board, '/' + name)   # root-sheet local label naming
        board.Add(ni)
        nets[name] = ni
    pin_names = {}

    for p in D.PARTS:
        lib, name = p['footprint'].split(':')
        fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + '.pretty'), name)
        if fp is None:
            raise SystemExit('footprint not found: ' + p['footprint'])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(p['ref'])
        fp.SetValue(p['value'])
        fp.SetPath(pcbnew.KIID_PATH('/' + uid('sym', p['ref'])))
        if p['mpn']:
            fp.SetField('MPN', p['mpn'])
        if p['lcsc']:
            fp.SetField('LCSC', p['lcsc'])
        for f in fp.GetFields():
            if f.GetName() in ('MPN', 'LCSC', 'Datasheet', 'Description', 'Footprint'):
                f.SetVisible(False)
        x, y, rot, side = PLACE[p['ref']]
        board.Add(fp)
        fp.SetPosition(P(x, y))
        if side == 'B':
            fp.Flip(P(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        if not p['bom']:
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        padnums = set()
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num == '':
                continue
            padnums.add(num)
            if num not in p['nets']:
                raise SystemExit('%s pad %s has no entry in design.py' % (p['ref'], num))
            net = p['nets'][num]
            if net:
                pad.SetNet(nets[net])
            else:
                # same single-pad net names KiCad derives from the schematic
                if p['ref'] not in pin_names:
                    if p['ref'] == 'U1':
                        pin_names['U1'] = {str(k): (v, 'no_connect' if v == 'NC' else 'x') for k, v in D.MCU_PINS.items()}
                    else:
                        pin_names[p['ref']] = {q[0]: (q[1], q[2]) for q in libsym.pins(libsym.load(p['lib_id']))}
                pname, etype = pin_names[p['ref']][num]
                nm = 'unconnected-(%s-%s-Pad%s)' % (p['ref'], pname, num)
                ni = board.FindNet(nm)
                if ni is None:
                    ni = pcbnew.NETINFO_ITEM(board, nm)
                    board.Add(ni)
                pad.SetNet(ni)
            if p['ref'] in ('U1', 'J1', 'J2'):
                # fine-pitch pads: solid connection to pours (no room for thermal spokes)
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        missing = set(p['nets']) - padnums
        if missing:
            raise SystemExit('%s: footprint %s lacks pads %s' % (p['ref'], name, sorted(missing)))
        # keep silkscreen reference small; values on Fab only
        # silkscreen designators at JLCPCB's minimum legible size (1.0 mm high,
        # 0.15 mm stroke); the ones that do not fit at that size live on Fab
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
        fp.Reference().SetTextThickness(MM(0.15))
        if p['ref'][0] in 'RCTH' or p['ref'] in SILK_REF_ON_FAB:
            # dense 0402 area: designators live on the Fab layer / assembly drawing only
            fp.Reference().SetLayer(pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab)

    # J1: drop the silkscreen that would hang over the board edge
    j1 = board.FindFootprintByReference('J1')
    for g in list(j1.GraphicalItems()):
        if g.GetLayer() == pcbnew.F_SilkS:
            j1.Remove(g)

    # outline
    for (a, b) in (((0, 0), (BW, 0)), ((BW, 0), (BW, BH)), ((BW, BH), (0, BH)), ((0, BH), (0, 0))):
        line(board, a[0], a[1], b[0], b[1], pcbnew.Edge_Cuts, 0.1)

    # inner planes: In1 = GND, In2 = +3V3 (solid connections on inner layers)
    rect_zone(board, nets['GND'], pcbnew.In1_Cu, 'GND_PLANE', 0, thermal=False)
    rect_zone(board, nets['+3V3'], pcbnew.In2_Cu, '3V3_PLANE', 0, thermal=False)

    # silkscreen
    text(board, 'QRNG DONGLE rA  OV2640 + CH32V307', 27.0, 6.0, 1.0, pcbnew.B_SilkS)
    # all board text >= 1.0 mm high, 0.15 mm stroke (JLCPCB silkscreen minimum)
    text(board, 'BOOT', 13.4, 18.9, 1.0)
    # (no silkscreen on the cap wall landing ring: text sits inside the cavity)
    text(board, 'CAMERA + LED', 60.5, 7.9, 1.0)
    text(board, 'UNDER CAP', 60.5, 18.1, 1.0)
    for i, n in enumerate(['3V3', 'GND', 'DIO', 'CLK', 'RST', 'TX', 'RX']):
        text(board, n, 50.0 + 2.6 * i, TP_Y - 2.6, 1.0, pcbnew.B_SilkS, 90)
    text(board, 'WCH-LINK / UART2', 58.0, TP_Y - 6.2, 1.0, pcbnew.B_SilkS)
    cap_features(board)
    # no top-layer tracks or vias under the USB-C shell (review finding m3);
    # the GND pour is allowed there (the shell is GND)
    rule_area(board, 'J1_SHELL', (pcbnew.F_Cu,), ((0.0, 8.0), (SHELL_X2, 8.0), (SHELL_X2, 18.0), (0.0, 18.0)),
              tracks=True, vias=True)

    usb_routes(board)
    vbus_trunk(board)
    # no vias over the VBUS trunk corridors (it runs on In2 along three edges)
    for i, r in enumerate(((10.0, 0.0, BW, 1.15), (BW - 1.15, 0.0, BW, BH), (56.0, BH - 1.15, BW, BH))):
        rule_area(board, 'VBUS_TRUNK_%d' % i, (pcbnew.F_Cu,),
                  ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])), vias=True)
    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    pcbnew.SaveBoard(PCB, board)
    board = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ExportSpecctraDSN(board, DSN)
    plan = plan_fanout(board)
    patch_dsn(plan)
    nv = add_fanout(board, plan)
    pcbnew.SaveBoard(PCB, board)
    print('placed %d footprints, %d nets; DSN export %s; plane fanout: %d stubs, %d vias'
          % (len(D.PARTS), len(nets), ok, len(plan), nv))


def padpos(board, ref, num):
    fp = board.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() == num:
            p = pad.GetPosition()
            return (pcbnew.ToMM(p.x) - OX, pcbnew.ToMM(p.y) - OY)
    raise KeyError((ref, num))


def usb_routes(board):
    """Hand-placed, locked USB 2.0 HS routing, complete from connector to MCU:
    J1 -> U5 pads 4/6 -> straight under U5 -> pads 3/1 -> U1 (pads 92/93).
    0.2 mm tracks on F.Cu over the In1 GND plane.  The two inner connector
    pads (A6/A7) are joined to the outer pair through two short B.Cu links.
    U5's VBUS pin (pad 5, enclosed by the pair on the top layer) gets a locked
    stub and via under the package; the autorouter continues from that via.
    Nothing on /USB_DP or /USB_DM is left for the autorouter (tools/check_usb.py
    fails the build if it finds an unlocked item on either net).
    Every via position on a track is also a track vertex (the checker builds
    a graph from segment end points)."""
    dp, dm = board.FindNet('/USB_DP'), board.FindNet('/USB_DM')
    if any(t.GetNetCode() in (dp.GetNetCode(), dm.GetNetCode()) for t in board.GetTracks()):
        return
    W = 0.2

    def seg(net, pts, layer=pcbnew.F_Cu, w=W):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net)
            t.SetLocked(True)
            board.Add(t)

    def via(net, x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(x, y)); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(net)
        v.SetLocked(True)
        board.Add(v)

    b7, a6, a7, b6 = (padpos(board, 'J1', n) for n in ('B7', 'A6', 'A7', 'B6'))
    x0 = b7[0]
    ys = [round(q[1], 3) for q in (b7, a6, a7, b6)]
    assert ys == sorted(ys) and abs(ys[3] - ys[0] - 1.5) < 1e-3, ys     # B7(D-) A6(D+) A7(D-) B6(D+), top to bottom
    u_dm_in, u_dp_in = padpos(board, 'U5', '4'), padpos(board, 'U5', '6')
    u_dm_out, u_dp_out = padpos(board, 'U5', '3'), padpos(board, 'U5', '1')
    u_vbus = padpos(board, 'U5', '5')
    assert u_dm_in[0] < u_dm_out[0] and u_dm_in[1] < u_dp_in[1], (u_dm_in, u_dp_in)
    assert abs(u_dm_in[1] - u_dm_out[1]) < 1e-6 and abs(u_dp_in[1] - u_dp_out[1]) < 1e-6
    m_dm, m_dp = padpos(board, 'U1', '92'), padpos(board, 'U1', '93')
    assert m_dm[1] < m_dp[1]
    # escape rows of the outer pair.  D+ swings 0.3 mm wider than D- on both
    # sides of U5: that makes up the length D- gains on its longer way to U1.
    yt, yb = u_dm_in[1] - 0.2, u_dp_in[1] + 0.5
    # the pair leaves the pads straight for xs mm before it spreads: that
    # leaves CC1 (pad A5, just above D-) and CC2 a way out to the right now
    # that nothing may run under the connector shell
    xs = 1.36
    vb7 = (x0 + 3.05, yt)              # D- link via on the D- row
    vb6 = (x0 + 2.31, yb)              # D+ link via on the D+ row
    # outer pads -> ESD
    seg(dm, [b7, (x0 + xs, b7[1]), (x0 + xs + (b7[1] - yt), yt), vb7, (u_dm_in[0] - 0.86, yt),
             (u_dm_in[0] - 0.66, u_dm_in[1]), u_dm_in])
    seg(dp, [b6, (x0 + xs, b6[1]), (x0 + xs + (yb - b6[1]), yb), vb6,
             (u_dp_in[0] - 0.66 - (yb - u_dp_in[1]), yb), (u_dp_in[0] - 0.66, u_dp_in[1]), u_dp_in])
    # through the ESD part: pad 4 -> pad 3 and pad 6 -> pad 1, straight under the body
    seg(dm, [u_dm_in, u_dm_out])
    seg(dp, [u_dp_in, u_dp_out])
    # inner pads -> vias -> B.Cu links to the outer rows
    va6 = (x0 + 2.01, a6[1] - 0.2)
    seg(dp, [a6, (x0 + 1.61, a6[1]), (x0 + 1.81, va6[1]), va6])
    via(dp, *va6)
    via(dp, *vb6)
    seg(dp, [va6, vb6], pcbnew.B_Cu)
    va7 = (x0 + 2.80, a7[1])
    seg(dm, [a7, va7])
    via(dm, *va7)
    via(dm, *vb7)
    seg(dm, [va7, vb7], pcbnew.B_Cu)
    # ESD -> MCU
    xk = m_dm[0] - 1.6
    seg(dm, [u_dm_out, (xk - (m_dm[1] - u_dm_out[1]), u_dm_out[1]), (xk, m_dm[1]), m_dm])
    yd = u_dp_out[1] + 0.3
    seg(dp, [u_dp_out, (u_dp_out[0] + 0.46, u_dp_out[1]), (u_dp_out[0] + 0.76, yd),
             (xk - 0.5 - (yd - m_dp[1]), yd), (xk - 0.5, m_dp[1]), m_dp])
    # U5 pad 5 (VBUS): stub + via between the pad columns, under the package
    vbus = board.FindNet('/VBUS')
    vv = (u_vbus[0] + 1.04, u_vbus[1])
    seg(vbus, [u_vbus, vv], w=0.3)
    via(vbus, *vv)


# VBUS trunk on In2 (the +3V3 plane layer) along three board edges: it feeds
# the two sensor regulators and the LED on the far side of the board, which the
# autorouter could not reach with a 0.3 mm track through the MCU/connector
# area.  Edge runs only, so the +3V3 plane is not cut anywhere it is used.
TRUNK_W = 0.4
TRUNK = [(10.6, 0.7), (71.3, 0.7), (71.3, 25.3), (56.58, 25.3)]
TRUNK_TAPS = {                       # name: (via position, point on the trunk it joins)
    'usb': ((10.6, 1.9), (10.6, 0.7)),       # autorouter joins J1 / C1 / U2 / U5 to this via
    'u3': ((56.42, 1.55), (56.42, 0.7)),
    'u4': ((56.58, 24.1), (56.58, 25.3)),
    'led': ((68.0, None), (71.3, None)),     # y = D1 anode pad
}


def vbus_trunk(board):
    if any(t.IsLocked() and t.GetLayer() == pcbnew.In2_Cu and t.Type() != pcbnew.PCB_VIA_T for t in board.GetTracks()):
        return
    vbus = board.FindNet('/VBUS')

    def seg(pts, layer, w):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(vbus)
            t.SetLocked(True)
            board.Add(t)

    def via(x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(x, y)); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(vbus)
        v.SetLocked(True)
        board.Add(v)

    d1a = padpos(board, 'D1', '2')
    c3, u3 = padpos(board, 'C3', '1'), padpos(board, 'U3', '1')
    c22, u4 = padpos(board, 'C22', '1'), padpos(board, 'U4', '1')
    taps = dict(TRUNK_TAPS)
    taps['led'] = ((68.0, d1a[1]), (71.3, d1a[1]))
    assert abs(c3[0] - taps['u3'][0][0]) < 1e-6 and abs(c22[0] - taps['u4'][0][0]) < 1e-6, (c3, c22)
    # split the trunk at the tap points so every junction is a track vertex
    pts = [TRUNK[0], taps['u3'][1], TRUNK[1], taps['led'][1], TRUNK[2], TRUNK[3]]
    seg(pts, pcbnew.In2_Cu, TRUNK_W)
    for name, (v, j) in taps.items():
        if v != j:
            seg([j, v], pcbnew.In2_Cu, TRUNK_W)
        via(*v)
    # consumers on the far side: locked top-layer stubs to the taps
    seg([c3, taps['u3'][0]], pcbnew.F_Cu, 0.3)
    seg([u3, (taps['u3'][0][0], u3[1])], pcbnew.F_Cu, 0.3)
    seg([c22, taps['u4'][0]], pcbnew.F_Cu, 0.3)
    seg([u4, (c22[0], u4[1])], pcbnew.F_Cu, 0.3)
    seg([d1a, taps['led'][0]], pcbnew.F_Cu, 0.3)


def _dist_pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    cx, cy = ax + t * dx, ay + t * dy
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5


def _dist_pt_rect(px, py, r):
    dx = max(r[0] - px, 0.0, px - r[2])
    dy = max(r[1] - py, 0.0, py - r[3])
    return (dx * dx + dy * dy) ** 0.5


VIA_D, VIA_H, CLR, STUB_W = 0.6, 0.3, 0.15, 0.25


def plan_fanout(board):
    """Plane connections for every SMD pad on GND / +3V3: a short stub and a
    through via to the In1 (GND) / In2 (+3V3) planes.  Returns
    [(netname, (padx, pady), (viax, viay))] in board-local mm.  Deterministic
    greedy search with explicit clearance checks against pads, the USB tracks
    and the vias chosen so far (the autorouter then gets them as keepouts)."""
    pads = []          # (net, rect, ref)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            pads.append((pad.GetNetname(), (pcbnew.ToMM(bb.GetLeft()) - OX, pcbnew.ToMM(bb.GetTop()) - OY,
                                            pcbnew.ToMM(bb.GetRight()) - OX, pcbnew.ToMM(bb.GetBottom()) - OY),
                         fp.GetReference(), pad,
                         '*' if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else ('B' if fp.IsFlipped() else 'F')))
    segs = []          # existing tracks (USB): (net, ax, ay, bx, by, halfwidth)
    vias = []          # (net, x, y)
    for t in board.GetTracks():
        if not t.IsLocked():
            continue           # only the hand-placed (locked) USB routing is an input
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            vias.append((t.GetNetname(), pcbnew.ToMM(q.x) - OX, pcbnew.ToMM(q.y) - OY))
        else:
            a, b = t.GetStart(), t.GetEnd()
            segs.append((t.GetNetname(), pcbnew.ToMM(a.x) - OX, pcbnew.ToMM(a.y) - OY,
                         pcbnew.ToMM(b.x) - OX, pcbnew.ToMM(b.y) - OY, pcbnew.ToMM(t.GetWidth()) / 2))
    u1 = board.FindFootprintByReference('U1').GetPosition()
    u1c = (pcbnew.ToMM(u1.x) - OX, pcbnew.ToMM(u1.y) - OY)
    plan = []

    def ok_point(net, x, y, radius, side='*'):
        """copper disc of the given radius at (x, y) on net: clear of other nets?
        side '*' = through (via), else the copper side of a stub."""
        for pnet, r, ref, pad, pside in pads:
            if pnet != net and (side == '*' or pside in ('*', side)) and _dist_pt_rect(x, y, r) < radius + CLR + 0.02:
                return False
        for snet, ax, ay, bx, by, hw in segs:
            if snet != net and _dist_pt_seg(x, y, ax, ay, bx, by) < radius + hw + CLR + 0.02:
                return False
        return True

    def ok_via(net, x, y):
        if not (0.8 <= x <= BW - 0.8 and 0.8 <= y <= BH - 0.8):
            return False
        # light cap: no vias in the wall landing ring, under a boss or a screw head
        if CAP.in_ring(x, y, VIA_D / 2 + 0.1) or CAP.hole_dist(x, y) < CAP.BOSS_KEEPOUT_R + VIA_D / 2 + 0.1:
            return False
        if not ok_point(net, x, y, VIA_D / 2):
            return False
        for vnet, vx, vy in vias:
            d = ((x - vx) ** 2 + (y - vy) ** 2) ** 0.5
            if d < (VIA_H + 0.5 + 0.02) or (vnet != net and d < VIA_D + CLR + 0.02):
                return False
        # keep clear of plated holes of through-hole pads (hole-to-hole)
        for pnet, r, ref, pad, pside in pads:
            if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) and _dist_pt_rect(x, y, r) < 0.5 + VIA_H / 2:
                return False
        return True

    def ok_stub(net, side, *pts):
        return all(ok_seg(net, side, a, b) for a, b in zip(pts, pts[1:]))

    def ok_seg(net, side, a, b):
        n = max(2, int(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 / 0.05))
        for i in range(n + 1):
            x = a[0] + (b[0] - a[0]) * i / n; y = a[1] + (b[1] - a[1]) * i / n
            if not ok_point(net, x, y, STUB_W / 2, side):
                return False
            if CAP.hole_dist(x, y) < CAP.BOSS_KEEPOUT_R + STUB_W / 2:      # copper-free around the cap screws
                return False
            for vnet, vx, vy in vias:
                if vnet != net and ((x - vx) ** 2 + (y - vy) ** 2) ** 0.5 < STUB_W / 2 + VIA_D / 2 + CLR + 0.02:
                    return False
        return True

    todo = [(n, r, ref, pad, side) for n, r, ref, pad, side in pads
            if n in ('/GND', '/+3V3') and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    # fine-pitch parts first (fewest options)
    todo.sort(key=lambda t: (0 if t[2] in ('U1', 'J2', 'J1') else 1, t[2], t[3].GetNumber()))
    for net, r, ref, pad, side in todo:
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        hx, hy = (r[2] - r[0]) / 2, (r[3] - r[1]) / 2
        # reuse a same-net via that is already next to this pad
        reuse = None
        for vnet, vx, vy in vias:
            if vnet == net and _dist_pt_rect(vx, vy, r) < 0.9 and ok_stub(net, side, (cx, cy), (vx, vy)):
                reuse = (vx, vy); break
        if reuse:
            plan.append((net, [(cx, cy), reuse], False, side))
            continue
        cands = []
        if ref == 'U1':                      # inward, under the package
            ux, uy = (1 if u1c[0] > cx else -1, 0) if hx > hy else (0, 1 if u1c[1] > cy else -1)
            for d in (1.45, 1.8, 2.4, 3.1, 3.9):
                for lat in (0.0, 0.4, -0.4, 0.8, -0.8):
                    # straight in past the pad row, then a dog-leg to the via
                    knee = (cx + ux * 1.05, cy + uy * 1.05)
                    cands.append(((cx + ux * d + abs(uy) * lat, cy + uy * d + abs(ux) * lat), knee))
        elif ref in ('J2', 'J1'):            # along the pad axis
            # J2: first choice is under the connector body (tented via, no copper
            # there), which keeps the signal fan-in side of the pad row free
            for sgn in ((1, -1) if ref == 'J2' else (1,)):
                for d in (1.25, 1.95, 2.65, 3.35):
                    for off in (0.0, 0.25, -0.25):
                        cands.append((cx + sgn * d, cy + off))
        else:
            for d in (0.75, 1.0, 1.3, 1.7, 2.2, 2.8, 3.5):
                for ux, uy in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7), (-0.7, -0.7)):
                    ex = hx if ux else 0.0
                    ey = hy if uy else 0.0
                    cands.append((cx + ux * (ex + d * 0.7), cy + uy * (ey + d * 0.7)))
        for c in cands:
            knee = None
            if isinstance(c[0], tuple):
                c, knee = c
            vx, vy = round(c[0], 3), round(c[1], 3)
            pts = [(cx, cy)] + ([knee] if knee else []) + [(vx, vy)]
            if ok_via(net, vx, vy) and ok_stub(net, side, *pts):
                vias.append((net, vx, vy))
                plan.append((net, pts, True, side))
                break
        else:
            raise SystemExit('fanout: no via position for %s pad %s (%s)' % (ref, pad.GetNumber(), net))
    return plan


def add_fanout(board, plan):
    have, have_t = set(), set()
    L = lambda v: round(pcbnew.ToMM(v), 3)
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            have.add((round(L(q.x) - OX, 3), round(L(q.y) - OY, 3)))
        else:
            a, b = t.GetStart(), t.GetEnd()
            have_t.add((round(L(a.x) - OX, 3), round(L(a.y) - OY, 3), round(L(b.x) - OX, 3), round(L(b.y) - OY, 3)))
    nv = 0
    for net, pts, new, side in plan:
        ni = board.FindNet(net)
        v = pts[-1]
        for a, b in zip(pts, pts[1:]):
            if (round(a[0], 3), round(a[1], 3), round(b[0], 3), round(b[1], 3)) in have_t:
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(STUB_W)); t.SetNet(ni)
            t.SetLayer(pcbnew.B_Cu if side == 'B' else pcbnew.F_Cu)
            board.Add(t)
        if new and (round(v[0], 3), round(v[1], 3)) not in have:
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(P(*v)); via.SetWidth(pcbnew.F_Cu, MM(VIA_D)); via.SetDrill(MM(VIA_H)); via.SetNet(ni)
            board.Add(via)
            nv += 1
    return nv


def patch_dsn(plan):
    """Make the Specctra file describe what the autorouter should do: route the
    signal nets on F.Cu/B.Cu only.  The planes and the GND/+3V3 nets are taken
    out (they are connected by plan_fanout), the plane layers are typed
    'power', and the fanout stubs/vias are passed as keepouts."""
    import re
    dsn = open(DSN).read()
    for lay in ('In1.Cu', 'In2.Cu'):
        a = '(layer %s\n      (type signal)' % lay
        assert a in dsn
        dsn = dsn.replace(a, '(layer %s\n      (type power)' % lay)
    dsn, n = re.subn(r'\n    \(plane /(?:GND|\+3V3) \(polygon [^)]*\)\)', '', dsn)
    assert n == 2, n
    dsn, n = re.subn(r'\n    \(net /(?:GND|\+3V3)\n      \(pins [^)]*\)\n    \)', '', dsn)
    assert n == 2, n
    head, tail = dsn.split('(class ', 1)
    tail = re.sub(r'(?<=\s)/(?:GND|\+3V3)(?=\s)', '', '(class ' + tail)
    dsn = head + tail
    ko = []
    U = lambda v: '%d' % round(v * 1000)
    for net, pts, new, side in plan:
        vx, vy = OX + pts[-1][0], -(OY + pts[-1][1])
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):       # each stub segment as a rectangle
            L = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1e-9
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            h = STUB_W / 2
            cs = [(x1 - uy * h, y1 + ux * h), (x2 - uy * h, y2 + ux * h), (x2 + uy * h, y2 - ux * h), (x1 + uy * h, y1 - ux * h)]
            cs.append(cs[0])
            ko.append('    (keepout "" (polygon %s.Cu 0  %s))' % (side, '  '.join(
                '%s %s' % (U(OX + x), U(-(OY + y))) for x, y in cs)))
        if new:
            for lay in ('F.Cu', 'B.Cu'):
                ko.append('    (keepout "" (circle %s %s %s %s))' % (lay, U(VIA_D), U(vx), U(vy)))
    # pull the routing boundary in by 0.15 mm: with the router's own 0.15 mm
    # clearance this keeps copper >= 0.3 mm from the board edge
    b0 = dsn.index('(boundary')
    b1 = min(i for i in (dsn.find(k, b0) for k in ('(keepout', '(via_keepout', '(wire_keepout', '(via ')) if i > 0)
    blk = dsn[b0:b1]
    for old, new in (('%d' % ((OX + BW) * 1000), '%d' % ((OX + BW - 0.15) * 1000)), ('-%d' % ((OY + BH) * 1000), '-%d' % ((OY + BH - 0.15) * 1000)),
                     (' %d ' % (OX * 1000), ' %d ' % ((OX + 0.15) * 1000)), ('-%d' % (OY * 1000), '-%d' % ((OY + 0.15) * 1000))):
        assert old in blk, old
        blk = blk.replace(old, new)
    dsn = dsn[:b0] + blk + dsn[b1:]
    a = '    (via "Via[0-3]_600:300_um")'
    assert a in dsn
    dsn = dsn.replace(a, '\n'.join(ko) + '\n' + a, 1)
    open(DSN, 'w').write(dsn)


def import_ses():
    board = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ImportSpecctraSES(board, SES)
    inner = [t for t in board.GetTracks() if t.GetLayer() in (pcbnew.In1_Cu, pcbnew.In2_Cu) and t.Type() != pcbnew.PCB_VIA_T]
    print('SES import', ok, 'tracks:', len(board.GetTracks()), '| inner-layer segments:', len(inner))
    usb_routes(board)
    vbus_trunk(board)
    add_fanout(board, plan_fanout(board))
    gnd = board.FindNet('/GND')
    rect_zone(board, gnd, pcbnew.F_Cu, 'GND_TOP', 0, thermal=True)
    rect_zone(board, gnd, pcbnew.B_Cu, 'GND_BOT', 0, thermal=True)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


def fill_only():
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)


if __name__ == '__main__':
    {'place': place, 'import': import_ses, 'fill': fill_only}[sys.argv[1]]()
