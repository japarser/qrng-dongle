#!/usr/bin/env python3
"""JLCPCB BOM and CPL (pick-and-place) CSVs from design.py and KiCad's position export.

    gen_fab.py <kicad_pos.csv> <outdir>
BOM columns:  Comment,Designator,Footprint,LCSC Part #
CPL columns:  Designator,Mid X,Mid Y,Layer,Rotation
Rotation = KiCad rotation + a per-footprint correction (ROTATION_OFFSETS
below), modulo 360, written as a non-negative number.  The corrections are
the community tables' values, not something JLCPCB publishes per part:
JLCPCB's PLACEMENT PREVIEW IS THE FINAL ARBITER; check every part listed in
fab/cpl_rotations.txt there before confirming an order.
"""
import re
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D

# (footprint-name regex, degrees added to KiCad's rotation, confidence, source / reasoning)
# Sources (retrieved 2026-11-16):
#   [B] bennymeg/Fabrication-Toolkit plugins/transformations.csv
#   [M] matthewlai/JLCKicadTools jlc_kicad_tools/cpl_rotations_db.csv
# Both ADD the correction to KiCad's angle.  They agree on LQFP (+270) and
# disagree on SOT-23 ([B] +180, [M] -90).  Resolution: JLCPCB's library draws
# parts as they sit in the tape with the sprocket holes on the LEFT.  For
# gull-wing ICs that view puts the pin-1 row along the bottom with pin 1
# bottom-left, i.e. KiCad's 0-degree drawing turned +90, hence +270 for
# SOIC/QFP in both tables.  SOT-23 family parts sit in the tape turned a
# quarter turn relative to SOIC (EIA-481: SOT-23 single-lead side towards
# the sprocket holes; SOT-23-5 pin 1 in quadrant 3), which in the same view
# is KiCad's drawing turned 180: [B]'s +180 is the value consistent with the
# +270 both tables use for SOIC/QFP; [M]'s -90 is not.  This is reasoning
# about a convention, not a measurement.
ROTATION_OFFSETS = [
    (r'^LQFP-', 270, 'high (both tables agree)', '[B],[M] ^LQFP- +270'),
    (r'^SOT-23', 180, 'medium (tables disagree: [B] +180, [M] -90; see reasoning in gen_fab.py)', '[B] ^SOT-23 +180'),
    (r'^USB_C_Receptacle_HRO_TYPE-C-31-M-12', 180, 'medium (one table, entry is for this exact footprint)', '[M] +180'),
    (r'^LED_0603', 0, 'medium (no entry in either table; KiCad pad 1 = cathode on the left)', 'no correction'),
    (r'^Jushuo_AFC07', 0, 'low (no entry in either table)', 'no correction'),
    (r'^Crystal_SMD_3225', 0, 'n/a electrically (pads 1/3 crystal, 2/4 GND: symmetric under 180); a 90 error would show', 'no correction'),
    (r'^SW_Push_1P1T_XKB_TS-1187A', 0, 'n/a electrically (symmetric under 180); a 90 error would show', 'no correction'),
]


def rotation_offset(footprint):
    for pat, off, conf, src in ROTATION_OFFSETS:
        if re.search(pat, footprint):
            return off, conf, src
    return 0, '', ''


pos_csv, outdir = sys.argv[1], sys.argv[2]
parts = {p['ref']: p for p in D.PARTS if p['bom'] and not p['dnp']}

groups = {}
for ref, p in parts.items():
    key = (p['lcsc'], p['value'], p['footprint'].split(':')[1])
    groups.setdefault(key, []).append(ref)

def refkey(r):
    head = r.rstrip('0123456789')
    return (head, int(r[len(head):] or 0))

with open(os.path.join(outdir, 'bom_jlcpcb.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for (lcsc, value, fp), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
        mpn = parts[refs[0]]['mpn']
        comment = value if value == mpn or not mpn else '%s (%s)' % (value, mpn)
        w.writerow([comment, ','.join(sorted(refs, key=refkey)), fp, lcsc])

n = 0
rot_report = []
with open(pos_csv) as f, open(os.path.join(outdir, 'cpl_jlcpcb.csv'), 'w', newline='') as g:
    w = csv.writer(g)
    w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    seen = set()
    for row in csv.DictReader(f):
        ref = row['Ref']
        if ref not in parts:
            continue
        seen.add(ref)
        fpname = parts[ref]['footprint'].split(':')[1]
        off, conf, src = rotation_offset(fpname)
        krot = float(row['Rot']) % 360
        rot = (krot + off) % 360
        w.writerow([ref, '%.4fmm' % float(row['PosX']), '%.4fmm' % float(row['PosY']),
                    'Top' if row['Side'].lower().startswith('top') else 'Bottom', '%g' % rot])
        if conf:
            rot_report.append((ref, fpname, krot, off, rot, conf, src))
        n += 1
missing = set(parts) - seen
if missing:
    raise SystemExit('parts missing from the position file: %s' % sorted(missing))
with open(os.path.join(outdir, 'cpl_rotations.txt'), 'w') as f:
    f.write('CPL rotation corrections applied by gen/gen_fab.py (KiCad angle + offset, mod 360).\n'
            'All other parts are unpolarised 0402/0603 R and C: KiCad angle unchanged.\n'
            'CONFIRM EVERY LINE IN JLCPCB\'S PLACEMENT PREVIEW: the preview is the final arbiter.\n\n')
    f.write('%-4s %-42s %6s %7s %5s  %s | %s\n' % ('Ref', 'Footprint', 'KiCad', 'offset', 'CPL', 'confidence', 'source'))
    for ref, fpname, krot, off, rot, conf, src in sorted(rot_report, key=lambda r: refkey(r[0])):
        f.write('%-4s %-42s %6g %+7d %5g  %s | %s\n' % (ref, fpname, krot, off, rot, conf, src))
print('BOM lines: %d, placements: %d, rotation-corrected/polarised parts listed: %d' % (len(groups), n, len(rot_report)))
