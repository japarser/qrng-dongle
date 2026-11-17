#!/bin/sh
# Full regeneration: schematic -> ERC -> placement -> autoroute -> import -> DRC.
# Run inside the toolbox:  tools/kc tools/build.sh
set -e
mkdir -p reports
python3 gen/gen_pro.py
python3 gen/gen_sch.py
kicad-cli sch erc --severity-all -o reports/erc.rpt qrng-dongle.kicad_sch | tail -1
python3 gen/gen_pcb.py place
tools/route.sh 100 > reports/freerouting.log 2>&1
python3 gen/gen_pcb.py import
kicad-cli pcb drc --severity-all --schematic-parity -o reports/drc.rpt qrng-dongle.kicad_pcb | tail -3
grep -E "^\[" reports/drc.rpt | sort | uniq -c || true
tail -1 reports/erc.rpt
python3 tools/check_cap.py > /dev/null && tail -1 reports/cap_check.txt   # light-cap interface (gen/cap.py)
python3 tools/check_usb.py > /dev/null && tail -1 reports/usb_check.txt   # USB pair: hand route only, lengths, plane
