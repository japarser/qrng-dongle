#!/usr/bin/env python3
"""Generate qrng-dongle.kicad_sch (KiCad 9 format) + the project symbol library
from design.py.  Style: every pin gets a net label at its end (no wires); the
parts are grouped by function.  Run inside the toolbox container:

    docker run --rm -v $PWD:/work qrng-kicad python3 gen/gen_sch.py
"""
import os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import Sym, dump, find, first
import libsym
import design as D

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
NS = uuid.UUID('6a1f0f0e-51c7-4c0b-9d53-71726e672d31')
S = Sym


def uid(*a):
    return str(uuid.uuid5(NS, '/'.join(str(x) for x in a)))


ROOT = uid('root')
FONT = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]


def eff(justify=None, hide=False):
    e = [S('effects'), [S('font'), [S('size'), 1.27, 1.27]]]
    if justify:
        e.append([S('justify')] + [S(j) for j in justify.split()])
    if hide:
        e.append([S('hide'), S('yes')])
    return e


# ---------------------------------------------------------------- MCU symbol
def mcu_symbol():
    name = 'CH32V307VCT6'
    half_w, pitch = 20.32, 2.54
    top = 63.5
    pins = []
    for n, pname in D.MCU_PINS.items():
        if n <= 50:
            x, y, ang = -(half_w + 2.54), top - (n - 1) * pitch, 0
        else:
            x, y, ang = (half_w + 2.54), top - (100 - n) * pitch, 180
        if pname in D.MCU_POWER:
            et = 'power_in'
        elif pname == 'NC':
            et = 'no_connect'
        elif pname in ('NRST', 'BOOT0'):
            et = 'input'
        elif pname.startswith('OSC'):
            et = 'passive'
        else:
            et = 'bidirectional'
        shown = '~{RST}' if pname == 'NRST' else pname
        pins.append([S('pin'), S(et), S('line'), [S('at'), x, y, ang], [S('length'), 2.54],
                     [S('name'), shown, eff()], [S('number'), str(n), eff()]])
    def prop(k, v, x, y, hide=False):
        return [S('property'), k, v, [S('at'), x, y, 0], eff(hide=hide)]
    sym = [S('symbol'), name,
           [S('pin_names'), [S('offset'), 1.016]],
           [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
           prop('Reference', 'U', -20.32, 68.58),
           prop('Value', name, 10.16, 68.58),
           prop('Footprint', 'Package_QFP:LQFP-100_14x14mm_P0.5mm', 0, -71.12, True),
           prop('Datasheet', 'https://www.wch-ic.com/downloads/CH32V307DS0_PDF.html', 0, -73.66, True),
           prop('Description', 'WCH CH32V307VCT6 RISC-V MCU, USB HS PHY, DVP, LQFP-100', 0, -76.2, True),
           [S('symbol'), name + '_0_1',
            [S('rectangle'), [S('start'), -half_w, 66.04], [S('end'), half_w, -66.04],
             [S('stroke'), [S('width'), 0.254], [S('type'), S('default')]],
             [S('fill'), [S('type'), S('background')]]]],
           [S('symbol'), name + '_1_1'] + pins]
    lib = [S('kicad_symbol_lib'), [S('version'), 20241209], [S('generator'), 'qrng_gen'],
           [S('generator_version'), '9.0'], sym]
    open(os.path.join(OUT, 'qrng.kicad_sym'), 'w').write(dump(lib) + '\n')
    open(os.path.join(OUT, 'sym-lib-table'), 'w').write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "qrng")(type "KiCad")'
        '(uri "${KIPRJMOD}/qrng.kicad_sym")(options "")(descr "QRNG dongle project symbols"))\n)\n')
    import copy
    s = copy.deepcopy(sym)
    s[1] = 'qrng:' + name
    return s


# ---------------------------------------------------------------- placement
# group -> (origin x, origin y, title); parts are laid out left to right.
GROUPS = [
    ('USB-C device port, ESD', 25.4, 38.1, ['J1', 'U5', 'R1', 'R2']),
    ('Power: 5V -> 3.3V; sensor rails 2.8V (AVDD) and 1.3V (DVDD) straight from VBUS, switchable',
     25.4, 127.0, ['U2', 'C1', 'C2', 'U3', 'C3', 'C4', 'U4', 'C22', 'C6', 'R17', 'R18', 'C23', 'R3']),
    ('MCU decoupling, clock, reset, boot', 25.4, 190.5,
     ['C9', 'C10', 'C11', 'C12', 'C13', 'C14', 'C15', 'C16', 'C17', 'Y1', 'C18', 'C19',
      'SW1', 'R4', 'R5']),
    ('Illumination LED: PWM -> 2-pole RC -> NPN current sink, LED from VBUS; LED_HI low = x11 range',
     25.4, 254.0, ['R12', 'C20', 'R13', 'C21', 'Q1', 'R14', 'R15', 'D1']),
    ('Status LED, debug pads (WCH-LinkE SWDIO/SWCLK, UART2), ERC power flags',
     25.4, 317.5, ['R16', 'D2', 'TP1', 'TP2', 'TP3', 'TP4', 'TP5', 'TP6', 'TP7']),
    ('MCU: CH32V307VCT6 (USB 2.0 HS PHY + DVP)', 330.2, 38.1, ['U1']),
    ('Mechanical: 4 x NPTH 2.2 mm for the light cap (M2 thread-forming screws), see mech/cap_interface.md',
     330.2, 317.5, ['H1', 'H2', 'H3', 'H4']),
    ('OV2640 24-pin FPC camera module (bottom-contact connector, pad n = module pin 25-n)',
     431.8, 38.1, ['J2', 'R6', 'R7', 'R8', 'R9', 'R10', 'R11', 'C5', 'C7', 'C8']),
]
WIDTH = {'Device:R': 12.7, 'Device:C': 12.7, 'Connector:TestPoint': 12.7, 'Mechanical:MountingHole': 20.32}


def grid(v):
    return round(v / 1.27) * 1.27


def build():
    parts = {p['ref']: p for p in D.PARTS}
    lib_nodes = {}
    items = []

    def libsymbol(lib_id):
        if lib_id not in lib_nodes:
            lib_nodes[lib_id] = mcu_symbol() if lib_id.startswith('qrng:') else libsym.load(lib_id)
        return lib_nodes[lib_id]

    labels = set()
    ncs = set()

    def add_label(net, x, y, ang):
        key = (net, round(x, 2), round(y, 2))
        if key in labels:
            return
        labels.add(key)
        lang, just = {0: (180, 'right bottom'), 180: (0, 'left bottom'),
                      90: (270, 'right bottom'), 270: (90, 'left bottom')}[ang]
        items.append([S('label'), net, [S('at'), x, y, lang], eff(just), [S('uuid'), uid('lbl', *key)]])

    def place(p, X, Y):
        node = libsymbol(p['lib_id'])
        pins = libsym.pins(node)
        xs = [q[3] for q in pins]; ys = [q[4] for q in pins]
        ytop = Y - max(ys) if pins else Y
        vertical2 = p['lib_id'] in ('Device:R', 'Device:C')
        if vertical2:
            rpos, vpos, just = (X + 2.54, Y - 1.27), (X + 2.54, Y + 1.27), 'left'
        elif p['lib_id'] == 'Connector:TestPoint':
            rpos, vpos, just = (X + 1.27, Y - 5.08), (X + 1.27, Y - 7.62), 'left'
        else:
            rpos, vpos, just = (X, ytop - 7.62), (X, ytop - 5.08), None
        sym = [S('symbol'), [S('lib_id'), p['lib_id']], [S('at'), X, Y, 0], [S('unit'), 1],
               [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes' if p['bom'] else 'no')],
               [S('on_board'), S('yes')], [S('dnp'), S('yes' if p['dnp'] else 'no')],
               [S('uuid'), uid('sym', p['ref'])],
               [S('property'), 'Reference', p['ref'], [S('at'), rpos[0], rpos[1], 0], eff(just)],
               [S('property'), 'Value', p['value'], [S('at'), vpos[0], vpos[1], 0], eff(just)],
               [S('property'), 'Footprint', p['footprint'], [S('at'), X, Y, 0], eff(hide=True)],
               [S('property'), 'Datasheet', '', [S('at'), X, Y, 0], eff(hide=True)],
               [S('property'), 'Description', '', [S('at'), X, Y, 0], eff(hide=True)]]
        if p['mpn']:
            sym.append([S('property'), 'MPN', p['mpn'], [S('at'), X, Y, 0], eff(hide=True)])
        if p['lcsc']:
            sym.append([S('property'), 'LCSC', p['lcsc'], [S('at'), X, Y, 0], eff(hide=True)])
        seen = set()
        for num, name, et, px, py, ang, unit in pins:
            if num not in seen:
                seen.add(num)
                sym.append([S('pin'), num, [S('uuid'), uid('pin', p['ref'], num)]])
            if num not in p['nets']:
                raise SystemExit('%s: pin %s (%s) not assigned in design.py' % (p['ref'], num, name))
            net = p['nets'][num]
            sx, sy = round(X + px, 2), round(Y - py, 2)
            if net:
                add_label(net, sx, sy, ang)
            elif et != 'no_connect':
                ncs.add((sx, sy))
        extra = set(p['nets']) - {q[0] for q in pins}
        if extra:
            raise SystemExit('%s: design.py assigns unknown pins %s' % (p['ref'], extra))
        sym.append([S('instances'), [S('project'), D.PROJECT,
                    [S('path'), '/' + ROOT, [S('reference'), p['ref']], [S('unit'), 1]]]])
        items.append(sym)
        return pins

    placed = set()
    for title, gx, gy, refs in GROUPS:
        items.append([S('text'), title, [S('exclude_from_sim'), S('no')], [S('at'), gx, gy - 17.78, 0],
                      [S('effects'), [S('font'), [S('size'), 2.0, 2.0], [S('bold'), S('yes')]],
                       [S('justify'), S('left'), S('bottom')]], [S('uuid'), uid('title', title)]])
        x = gx
        for ref in refs:
            p = parts[ref]
            node = libsymbol(p['lib_id'])
            pins = libsym.pins(node)
            xs = [q[3] for q in pins] or [0]; ys = [q[4] for q in pins] or [0]
            lib = p['lib_id']
            if lib in WIDTH:
                w = WIDTH[lib]; X = x + w / 2; Y = gy + 12.7
            else:
                left = -min(xs) + (25.4 if any(q[5] == 0 for q in pins) else 5.08)
                right = max(xs) + (27.94 if any(q[5] == 180 for q in pins) else 5.08)
                w = left + right; X = x + left; Y = gy + max(ys) + 5.08
            X, Y = grid(X), grid(Y)
            place(p, X, Y)
            placed.add(ref)
            x += w
        if title.startswith('Status'):
            # ERC power flags
            for net in D.FLAGS:
                x += 7.62
                fx, fy = grid(x), grid(gy + 12.7)
                libsymbol('power:PWR_FLAG')
                ref = '#FLG_' + net
                items.append([S('symbol'), [S('lib_id'), 'power:PWR_FLAG'], [S('at'), fx, fy, 0], [S('unit'), 1],
                              [S('exclude_from_sim'), S('no')], [S('in_bom'), S('yes')], [S('on_board'), S('yes')],
                              [S('dnp'), S('no')], [S('uuid'), uid('sym', ref)],
                              [S('property'), 'Reference', ref, [S('at'), fx, fy, 0], eff(hide=True)],
                              [S('property'), 'Value', 'PWR_FLAG', [S('at'), fx, fy - 5.08, 0], eff()],
                              [S('property'), 'Footprint', '', [S('at'), fx, fy, 0], eff(hide=True)],
                              [S('property'), 'Datasheet', '', [S('at'), fx, fy, 0], eff(hide=True)],
                              [S('property'), 'Description', '', [S('at'), fx, fy, 0], eff(hide=True)],
                              [S('pin'), '1', [S('uuid'), uid('pin', ref, 1)]],
                              [S('instances'), [S('project'), D.PROJECT,
                               [S('path'), '/' + ROOT, [S('reference'), ref], [S('unit'), 1]]]]])
                add_label(net, fx, fy, 90)
    missing = set(parts) - placed
    if missing:
        raise SystemExit('parts not placed on the sheet: %s' % sorted(missing))

    for (x, y) in sorted(ncs):
        items.append([S('no_connect'), [S('at'), x, y], [S('uuid'), uid('nc', x, y)]])

    notes = [
        (330.2, 228.6, 'Notes\n'
         '1. DVP: sensor Y[9:0] -> DVP_D[9:0] (RAW10). DVP_D5 is on PB3: with DVPEN+USBHSEN set the\n'
         '   CH32V307 moves D5 from PB6 to PB3 automatically (datasheet note 8, lots with 5th-from-last\n'
         '   lot digit > 1).\n'
         '2. XCLK from PA8 (MCO or TIM1_CH1, 12/24 MHz). SCCB on I2C2 (PB10/PB11).\n'
         '3. USB 2.0 high speed on PB6/PB7 (internal PHY, no series resistors). HSE 8 MHz is the\n'
         '   USBHS PLL reference.\n'
         '4. Programming: WCH-LinkE on TP3/TP4 (SWDIO/SWCLK), or the ROM USB loader on PB6/PB7 (WCH EVT\n'
         '   manual V1.9 section 5): hold BOOT (BOOT0 high, BOOT1 low) while plugging in.\n'
         '5. J2 is bottom-contact; the module lies lens-up with the flex straight. Connector pad n\n'
         '   carries module pin 25-n. CHECK against the actual module before ordering.\n'
         '6. LED D1 current = (V(LED_F2) - Vbe(Q1)) / R14 (10k; R14 || R15 = 909 R when LED_HI is driven low),\n'
         '   V(LED_F2) = 3.3 V x TIM3_CH3 duty; servo on mean pixel value. Never drive LED_HI as a PWM.\n'
         '7. U3/U4 take VBUS; their enables are pulled up to +3V3, so DOVDD (3.3 V) is up before AVDD/DVDD.\n'
         '   DVDD = 0.8 V x (1 + R17/R18) = 1.32 V (OV2640 v2.2: 1.24..1.36 V).'),
    ]
    for x, y, t in notes:
        items.append([S('text'), t, [S('exclude_from_sim'), S('no')], [S('at'), x, y, 0],
                      [S('effects'), [S('font'), [S('size'), 1.5, 1.5]], [S('justify'), S('left'), S('top')]],
                      [S('uuid'), uid('note', x, y)]])

    sch = [S('kicad_sch'), [S('version'), 20250114], [S('generator'), 'qrng_gen'],
           [S('generator_version'), '9.0'], [S('uuid'), ROOT], [S('paper'), 'A2'],
           [S('title_block'), [S('title'), 'QRNG dongle: OV2640 shot-noise entropy source, CH32V307 USB HS'],
            [S('date'), '2026-11-16'], [S('rev'), 'A'],
            [S('comment'), 1, 'Generated by gen/gen_sch.py from gen/design.py - edit the generator, not this file']],
           [S('lib_symbols')] + [lib_nodes[k] for k in sorted(lib_nodes)]]
    sch += items
    sch.append([S('sheet_instances'), [S('path'), '/', [S('page'), '1']]])
    sch.append([S('embedded_fonts'), S('no')])
    open(os.path.join(OUT, D.PROJECT + '.kicad_sch'), 'w').write(dump(sch) + '\n')
    print('wrote schematic:', len(parts), 'parts,', len(labels), 'labels,', len(ncs), 'no-connects')


if __name__ == '__main__':
    build()
