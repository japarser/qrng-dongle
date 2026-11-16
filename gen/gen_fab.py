#!/usr/bin/env python3
"""JLCPCB BOM and CPL (pick-and-place) CSVs from design.py and KiCad's position export.

    gen_fab.py <kicad_pos.csv> <outdir>
BOM columns:  Comment,Designator,Footprint,LCSC Part #
CPL columns:  Designator,Mid X,Mid Y,Layer,Rotation
Rotations are KiCad's (no per-package JLCPCB offsets applied): check every
polarised part in JLCPCB's placement preview before confirming an order.
"""
import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D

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
with open(pos_csv) as f, open(os.path.join(outdir, 'cpl_jlcpcb.csv'), 'w', newline='') as g:
    w = csv.writer(g)
    w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    seen = set()
    for row in csv.DictReader(f):
        ref = row['Ref']
        if ref not in parts:
            continue
        seen.add(ref)
        w.writerow([ref, '%.4fmm' % float(row['PosX']), '%.4fmm' % float(row['PosY']),
                    'Top' if row['Side'].lower().startswith('top') else 'Bottom', '%g' % float(row['Rot'])])
        n += 1
missing = set(parts) - seen
if missing:
    raise SystemExit('parts missing from the position file: %s' % sorted(missing))
print('BOM lines: %d, placements: %d' % (len(groups), n))
