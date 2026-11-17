"""Light-cap interface geometry: single source for gen_pcb.py, tools/check_cap.py
and mech/cap_interface.md (keep the document in step when changing numbers).

All coordinates are board-local millimetres: origin = top-left board corner seen
from the component (top) side, x to the right (USB-C is at x = 0), y DOWN (KiCad
convention; sheet coordinates are these plus 100, 100).
"""
BW, BH = 72.0, 26.0            # board outline (was 70 x 26 before the cap mounting was added)
BOARD_T = 1.6

# four non-plated holes for M2 thread-forming screws (major dia 2.0 mm) that go
# through the board from the BACK into blind pilot holes in the cap's bosses
HOLE_D = 2.2
HOLES = {'H1': (52.5, 2.8), 'H2': (69.2, 2.8), 'H3': (52.5, 23.2), 'H4': (69.2, 23.2)}
HOLE_CU_R = 1.6                # no copper on any layer inside this radius (0.5 mm from the hole wall)
HEAD_KEEPOUT_R = 2.5           # back side: no copper, no parts (screw head <= 4.0 mm dia)
BOSS_R = 2.5                   # top side: printed boss, 5.0 mm dia
BOSS_KEEPOUT_R = 2.8           # top side: no vias, no pads

# cap wall where it lands on the board: (x1, y1, x2, y2)
WALL_OUT = (51.0, 4.9, 71.8, 21.1)
CAVITY = (53.5, 6.4, 70.3, 19.6)      # inner faces: left wall 2.5 mm thick (flex tunnel), others 1.5 mm
RING_MARGIN = 0.3
# landing ring = wall +/- RING_MARGIN, clipped to the board: no pads, vias or
# silkscreen on the top side.  Four rectangles (left, right, top, bottom).
RO = (WALL_OUT[0] - RING_MARGIN, WALL_OUT[1] - RING_MARGIN, min(BW, WALL_OUT[2] + RING_MARGIN), WALL_OUT[3] + RING_MARGIN)
RI = (CAVITY[0] + RING_MARGIN, CAVITY[1] + RING_MARGIN, CAVITY[2] - RING_MARGIN, CAVITY[3] - RING_MARGIN)
RING_RECTS = [
    (RO[0], RO[1], RI[0], RO[3]),      # left wall (the camera flex passes under this one)
    (RI[2], RO[1], RO[2], RO[3]),      # right wall
    (RI[0], RO[1], RI[2], RI[1]),      # top wall
    (RI[0], RI[3], RI[2], RO[3]),      # bottom wall
]


def in_ring(x, y, margin=0.0):
    return any(r[0] - margin < x < r[2] + margin and r[1] - margin < y < r[3] + margin for r in RING_RECTS)


def hole_dist(x, y):
    return min(((x - hx) ** 2 + (y - hy) ** 2) ** 0.5 for hx, hy in HOLES.values())
