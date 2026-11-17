#!/usr/bin/env python3
"""Per-unit cost estimate at several build quantities from bom/jlc_parts.json.

Component prices: JLCPCB parts DB mirror (see jlc_parts.json, retrieved date inside).
Everything in FEES/ASSUMED below is an ASSUMPTION from JLCPCB's published price
structure, not a quote: get a real quote by uploading fab/ to jlcpcb.com.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'gen'))
import design as D

db = json.load(open(os.path.join(HERE, 'jlc_parts.json')))['parts']

ASSUMED = {
    'pcb_4layer_72x26': {5: 7.0, 10: 9.0, 100: 45.0},   # USD per lot, ENIG not included (unverified; same figure as assumed for 70x26)
    'smt_setup': 8.0, 'stencil': 1.5,                    # economic PCBA, single side
    'extended_fee': 3.0,                                 # per unique extended part
    'per_joint': 0.0017,
    'camera_module': {5: 3.0, 10: 3.0, 100: 2.0},        # OV2640 24-pin FPC module, hand-fitted (unverified street price)
    'shipping': {5: 20.0, 10: 20.0, 100: 40.0},          # unverified
}


def unit_price(rec, qty):
    best = None
    for tier in rec['price'].split(','):
        rng, pr = tier.split(':')
        lo = int(rng.split('-')[0])
        if qty >= lo:
            best = float(pr)
    return best if best is not None else float(rec['price'].split(',')[0].split(':')[1])


lines = {}
for p in D.PARTS:
    if not p['bom'] or p['dnp']:
        continue
    l = lines.setdefault(p['lcsc'], dict(refs=[], mpn=p['mpn'], value=p['value'], fp=p['footprint'].split(':')[1]))
    l['refs'].append(p['ref'])

if __name__ == '__main__':
    joints = 0
    import pathlib
    ext = [k for k in lines if not (db[k] and (db[k].get('is_basic') or db[k].get('is_preferred')))]
    print('%-9s %-22s %-4s %-5s %-8s %s' % ('LCSC', 'MPN', 'qty', 'type', '$@10brd', 'refs'))
    tot = {5: 0.0, 10: 0.0, 100: 0.0}
    for k, l in sorted(lines.items(), key=lambda kv: kv[1]['refs'][0]):
        rec = db[k]
        typ = 'BASIC' if rec.get('is_basic') else ('pref' if rec.get('is_preferred') else 'ext')
        for q in tot:
            tot[q] += unit_price(rec, q * len(l['refs'])) * len(l['refs'])
        print('%-9s %-22s %-4d %-5s %-8.4f %s' % (k, l['mpn'], len(l['refs']), typ,
              unit_price(rec, 10 * len(l['refs'])) * len(l['refs']), ','.join(l['refs'])))
    npads = {'U1': 100, 'J1': 20, 'J2': 26, 'U2': 5, 'U3': 5, 'U4': 5, 'U5': 6, 'Y1': 4, 'SW1': 4, 'Q1': 3}
    joints = sum(npads.get(p['ref'], 2) for p in D.PARTS if p['bom'])
    print('\nunique BOM lines: %d, of which extended: %d (%s)' % (len(lines), len(ext), ', '.join(sorted(ext))))
    print('solder joints: %d' % joints)
    print('\n%-34s %10s %10s %10s' % ('per board, USD', 'qty 5', 'qty 10', 'qty 100'))
    rows = [('components (JLC parts DB)', {q: tot[q] for q in tot}),
            ('PCB 4-layer 72x26 mm (assumed)', {q: ASSUMED['pcb_4layer_72x26'][q] / q for q in tot}),
            ('SMT setup+stencil+ext fees (assumed)', {q: (ASSUMED['smt_setup'] + ASSUMED['stencil'] + ASSUMED['extended_fee'] * len(ext)) / q for q in tot}),
            ('SMT per-joint (assumed)', {q: joints * ASSUMED['per_joint'] for q in tot}),
            ('OV2640 module (assumed)', {q: ASSUMED['camera_module'][q] for q in tot})]
    s = {q: 0.0 for q in tot}
    for name, r in rows:
        print('%-34s %10.2f %10.2f %10.2f' % (name, r[5], r[10], r[100]))
        for q in tot:
            s[q] += r[q]
    print('%-34s %10.2f %10.2f %10.2f' % ('TOTAL ex shipping/tax', s[5], s[10], s[100]))
    print('%-34s %10.2f %10.2f %10.2f' % ('  of which silicon+passives+module', *(tot[q] + ASSUMED['camera_module'][q] for q in (5, 10, 100))))
