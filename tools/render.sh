#!/bin/sh
# Render the board (top view, selected layers) to reports/board_<name>.pdf
kicad-cli pcb export pdf --layers "${2:-F.Cu,F.SilkS,F.Fab,F.CrtYd,Edge.Cuts}" --mode-single -o "reports/board_${1:-top}.pdf" qrng-dongle.kicad_pcb >/dev/null 2>&1
