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
from gen_sch import uid, ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, '..'))
PCB = os.path.join(OUT, D.PROJECT + '.kicad_pcb')
DSN = os.path.join(OUT, 'routing', 'qrng.dsn')
SES = os.path.join(OUT, 'routing', 'qrng.ses')
FPDIR = '/usr/share/kicad/footprints'

OX, OY = 100.0, 100.0          # board origin on the sheet
BW, BH = 70.0, 26.0            # board size, mm
MM = pcbnew.FromMM

# ref: (x, y, rotation_deg, side)   local board coordinates, mm
PLACE = {
    'J1': (3.15, 13.0, 270, 'F'),     # USB-C, mouth over the left edge
    'U5': (11.4, 13.0, 0, 'F'),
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
    'C17': (22.2, 23.2, 0, 'F'),      # NRST
    'Y1': (27.6, 23.4, 0, 'F'),
    'C18': (24.3, 23.6, 0, 'F'),
    'C19': (31.0, 23.8, 0, 'F'),
    'C15': (32.0, 21.2, 0, 'F'),      # VDDA
    'C16': (33.2, 23.0, 0, 'F'),      # VDDA/VREF+ 1u
    'C12': (36.9, 18.6, 90, 'F'),     # VDD pin 28
    'R8': (38.2, 5.2, 0, 'F'),
    'R9': (38.2, 6.4, 0, 'F'),
    'R5': (37.0, 10.2, 90, 'F'),
    'R12': (38.8, 11.4, 90, 'F'),     # LED PWM filter stage 1 at the MCU
    'C20': (40.2, 11.4, 90, 'F'),
    'R7': (40.2, 15.25, 180, 'F'),    # PCLK series at the connector
    'J2': (44.0, 13.0, 90, 'F'),
    'C5': (40.4, 4.4, 0, 'F'),        # AVDD at connector
    'C7': (40.4, 21.2, 0, 'F'),       # DVDD at connector
    'C8': (40.4, 22.6, 0, 'F'),       # DOVDD at connector
    'U3': (52.0, 2.5, 0, 'F'),
    'C3': (48.2, 2.0, 0, 'F'),
    'C4': (55.6, 1.6, 0, 'F'),
    'U4': (52.0, 23.5, 0, 'F'),
    'R3': (48.2, 24.0, 0, 'F'),
    'C6': (55.6, 22.6, 0, 'F'),
    'R13': (60.0, 1.6, 0, 'F'),
    'C21': (62.2, 1.6, 0, 'F'),
    'R14': (64.4, 1.6, 0, 'F'),
    'R15': (64.4, 24.4, 0, 'F'),
    'D1': (67.6, 13.0, 90, 'F'),      # illumination LED next to the camera head
}
for i in range(7):                     # test pads on the back
    PLACE['TP%d' % (i + 1)] = (50.0 + 2.6 * i, 24.2, 0, 'B')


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
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni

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
        missing = set(p['nets']) - padnums
        if missing:
            raise SystemExit('%s: footprint %s lacks pads %s' % (p['ref'], name, sorted(missing)))
        # keep silkscreen reference small; values on Fab only
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
        fp.Reference().SetTextThickness(MM(0.12))
        if p['ref'][0] in 'RCT' or p['ref'] in ('J1', 'Y1'):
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
    text(board, 'QRNG DONGLE rA', 44.0, 1.0, 0.8)
    text(board, 'BOOT', 13.4, 19.0, 0.8)
    text(board, 'CAMERA HEAD + LED', 57.5, 5.4, 0.8)
    text(board, 'UNDER LIGHT-TIGHT CAP', 57.5, 20.6, 0.8)
    for (x1, y1, x2, y2) in ((49.5, 4.4, 69.4, 4.4), (69.4, 4.4, 69.4, 21.6), (69.4, 21.6, 49.5, 21.6)):
        line(board, x1, y1, x2, y2, pcbnew.F_SilkS)
    for i, n in enumerate(['3V3', 'GND', 'DIO', 'CLK', 'RST', 'TX', 'RX']):
        text(board, n, 50.0 + 2.6 * i, 22.4, 0.7, pcbnew.B_SilkS, 90)
    text(board, 'WCH-LINK / UART2', 58.0, 19.2, 0.8, pcbnew.B_SilkS)

    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    pcbnew.SaveBoard(PCB, board)
    board = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ExportSpecctraDSN(board, DSN)
    print('placed %d footprints, %d nets; DSN export %s' % (len(D.PARTS), len(nets), ok))


def import_ses():
    board = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ImportSpecctraSES(board, SES)
    print('SES import', ok, 'tracks:', len(board.GetTracks()))
    gnd = board.FindNet('GND')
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
