#!/usr/bin/env python3
"""Print pad positions (board-local mm) and nets of selected footprints: a
human-checkable record of connector orientation. tools/kc python3 tools/padreport.py J1 J2"""
import sys, pcbnew
b = pcbnew.LoadBoard('qrng-dongle.kicad_pcb')
for ref in sys.argv[1:]:
    fp = b.FindFootprintByReference(ref)
    print(ref, fp.GetFPID().GetLibItemName(), 'rot', fp.GetOrientationDegrees())
    for p in fp.Pads():
        q = p.GetPosition()
        print('  %-3s x=%6.2f y=%6.2f  %s' % (p.GetNumber(), pcbnew.ToMM(q.x) - 100, pcbnew.ToMM(q.y) - 100, p.GetNetname()))
