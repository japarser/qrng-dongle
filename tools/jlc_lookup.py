#!/usr/bin/env python3
"""Look up the LCSC part numbers used in gen/design.py in the JLCPCB assembly
parts database mirror (jlcsearch.tscircuit.com) and store price breaks, stock
and basic/extended status in bom/jlc_parts.json.  Only part numbers are sent.
Run on the host:  .venv/bin/python tools/jlc_lookup.py
"""
import json, os, sys, time, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'gen'))
import design as D

out = {}
for lcsc in sorted({p['lcsc'] for p in D.PARTS if p['lcsc']}):
    url = 'https://jlcsearch.tscircuit.com/components/list.json?' + urllib.parse.urlencode({'search': lcsc, 'limit': 20})
    rec = None
    for attempt in range(3):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'bom-lookup'}), timeout=30))
            for c in d.get('components', []):
                if 'C%s' % c.get('lcsc') == lcsc:
                    rec = c
            break
        except Exception as e:
            time.sleep(2)
    out[lcsc] = rec
    print(lcsc, json.dumps(rec)[:200] if rec else 'NOT FOUND')
os.makedirs(os.path.join(HERE, '..', 'bom'), exist_ok=True)
json.dump({'source': 'https://jlcsearch.tscircuit.com (JLCPCB parts DB mirror)', 'retrieved': time.strftime('%Y-%m-%d'),
           'parts': out}, open(os.path.join(HERE, '..', 'bom', 'jlc_parts.json'), 'w'), indent=1)
