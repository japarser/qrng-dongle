#!/bin/sh
# Export JLCPCB manufacturing files into fab/ (run inside the toolbox: tools/kc tools/fab.sh)
set -e
PCB=qrng-dongle.kicad_pcb
rm -rf fab && mkdir -p fab/gerber
kicad-cli pcb export gerbers -o fab/gerber/ \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --no-x2 "$PCB"
kicad-cli pcb export drill -o fab/gerber/ --format excellon --excellon-units mm \
  --excellon-zeros-format decimal --excellon-separate-th --generate-map --map-format gerberx2 "$PCB"
rm -f fab/gerber/*.gbrjob
(cd fab/gerber && zip -q -r ../qrng-dongle-gerbers.zip .)
kicad-cli pcb export pos -o fab/kicad_pos.csv --format csv --units mm --side both "$PCB"
python3 gen/gen_fab.py fab/kicad_pos.csv fab
kicad-cli sch export pdf -o fab/schematic.pdf qrng-dongle.kicad_sch >/dev/null
kicad-cli pcb export pdf -o fab/assembly_top.pdf --layers F.Fab,F.SilkS,Dwgs.User,Cmts.User,Edge.Cuts --mode-single "$PCB" >/dev/null 2>&1 || true
ls -la fab fab/gerber
