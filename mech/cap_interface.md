# Light cap: board interface (rev A board with cap mounting, 2026-11-16; part positions updated 2026-11-17)

For whoever designs the 3D-printed cap. Numbers come from `gen/cap.py` (the
generator's single source for this geometry) and are checked on the routed
board by `tools/check_cap.py` -> `reports/cap_check.txt`. Nothing here has
been built, printed or measured on real parts: see "Not verified" below.

## Coordinate system
- Origin: the board corner at the USB-C end that is top-left when you look at
  the COMPONENT (top) side with the USB-C connector on the left.
- x to the right (away from the USB-C connector), y DOWN (KiCad convention).
  Sheet coordinates in the .kicad_pcb / Gerbers / drill file are these plus
  (100, 100) mm, with y negated in the Gerber/drill files.
- z up from the top surface of the board (z = 0).

## Board
- Outline 72.0 x 26.0 mm (was 70.0 x 26.0: +2.0 mm in x for the cap wall
  beyond the LED), 1.6 mm thick, square corners.
- All parts are on the top side except seven 1.0 mm test pads on the back.

## Mounting holes
Four non-plated holes, drill 2.20 mm, KiCad footprint
`MountingHole:MountingHole_2.2mm_M2`, references H1-H4, no copper pad.

| Ref | x     | y     | from right edge | from nearest long edge |
|-----|-------|-------|-----------------|------------------------|
| H1  | 52.50 | 2.80  | 19.50           | 2.80                   |
| H2  | 69.20 | 2.80  | 2.80            | 2.80                   |
| H3  | 52.50 | 23.20 | 19.50           | 2.80                   |
| H4  | 69.20 | 23.20 | 2.80            | 2.80                   |

Pattern: 16.70 mm (x) by 20.40 mm (y), symmetric about the board centre line
y = 13.00 (which is also the centre line of the camera connector and the LED).

Fastener: **M2 x 6 mm pan-head thread-forming screw for plastics** (PT / "KA"
style, major diameter 2.0 mm, head diameter up to 4.0 mm), inserted from the
BACK of the board, through the 2.2 mm hole, into a blind pilot hole in a cap
boss (suggested pilot 1.6 mm, at least 5.5 mm deep; the screw engages about
4.4 mm). Why this and not M2 machine screws with heat-set inserts: an M2
insert needs a boss of about 6 mm diameter, which does not fit between the
connector, the regulators and the board edge without growing the board
further; the cap is only removed a few times, which thread-forming screws in
PLA/PETG tolerate. Do not use ST2.2 sheet-metal screws: their thread is
2.2-2.25 mm and will not pass the hole reliably.

Keep-outs the board provides around every hole (enforced by rule areas in the
generator and checked):
- all four copper layers: no copper within 1.6 mm of the hole centre (0.5 mm
  from the hole wall);
- back side, under the screw head: no copper, no pads within r = 2.5 mm
  (5.0 mm diameter);
- top side, under the boss: no pads, no vias within r = 2.8 mm; a boss of up
  to 5.0 mm diameter (r = 2.5 mm) is assumed. Nearest neighbours on top:
  J2 body/latch ends at x = 49.2 (footprint extent 49.7), so a full 5.0 mm
  boss on H1/H3 comes within about 0.3-0.8 mm of the connector: flatten the
  boss on that side (x < 50.3) if needed. Regulator parts lie between the
  bosses (courtyards x = 55.2..65.7), in the strips y < 4.3 and y > 21.6;
  the nearest pad is C22's at x = 55.35, y = 22.55, about 0.4 mm from a full
  5.0 mm boss on H3: shave that boss there or make it 4.4 mm if needed.

## Cap wall landing ring (top side)
The wall is a rectangle with a rectangular cavity:

|                 | x1    | y1    | x2    | y2    |
|-----------------|-------|-------|-------|-------|
| wall outer face | 51.00 | 4.90  | 71.80 | 21.10 |
| cavity (inner)  | 53.50 | 6.40  | 70.30 | 19.60 |

- Wall thickness: 2.5 mm on the connector side (x = 51.0..53.5, the camera
  flex passes under this wall), 1.5 mm on the other three sides.
- Outer size 20.8 x 16.2 mm, cavity 16.8 x 13.2 mm. The right wall is 0.2 mm
  inside the board edge (x = 72.0).
- The four bosses overlap the corners of the wall and are meant to be one
  body with it.
- The board keeps a landing ring free = wall footprint grown by 0.3 mm on
  both sides (outer 50.7/4.6/72.0/21.4, inner 53.8/6.7/70.0/19.3): on the top
  side it contains no pads (so no solder-mask openings and no exposed
  copper), no vias, no silkscreen. What IS in the ring: solder mask over the
  top GND pour and over a few 0.15-0.3 mm tracks that cross under the wall
  (8 track segments in the current routing; the number changes with each
  autorouter run). The surface is therefore flat to within the copper/mask
  step (roughly 0.03-0.05 mm), not optically flat: see "Light-tightness".
- Inside the cavity the only component is the LED D1; there are two tented
  vias in the cavity floor (one is the LED's VBUS feed at (68.0, 12.2), next
  to D1) and silkscreen text under where the module lies.

## What is inside the cap
- Camera module: 24-pin OV2640 module with 21 mm flex, lying lens-up, flex
  plugged into J2 (connector opening faces +x at x = 49.2, centred on
  y = 13.0).
  - Module size used: 21 x 12.5 x 5.85 mm (length x flex width at the
    contacts x height with lens). Source: Arducam's product listing for
    their 24-pin DVP OV2640 mini camera module (M0031), as quoted by a web
    search result on 2026-11-16; the page itself refused a direct fetch
    (HTTP 403), so I did not read it first-hand. A head of about 8 x 8 mm is
    from memory of these modules and is NOT from a source. Other sellers'
    modules differ (one listing found gives a 9 x 9 mm lens body).
  - Expected head position: far edge at about x = 66.2..67.4, so the head
    covers roughly x = 58..67, y = 8.5..17.5 (9 mm allowed for). This
    assumes the flex seats 3.3-4.0 mm into J2 from its opening and a module
    length of 21 +/- 0.5 mm; neither was checked on a part.
- Flex: leaves J2 at x = 49.2, passes UNDER the left wall (x = 51.0..53.5)
  flat on the board, centred on y = 13.0, up to 12.5 mm wide there
  (y = 6.75..19.25). The wall needs a slot for it: 13.0 mm wide
  (y = 6.5..19.5), as low as the flex allows (suggested 0.3-0.4 mm; flex
  thickness not measured).
- LED D1 (0603 white, KT-0603W): centre (69.00, 13.00), pads/silk extent
  x = 68.2..69.8, y = 11.5..14.5, height under 1 mm (not checked in a
  datasheet). At least 0.8 mm from the worst-case head edge.
- Tallest item: the camera lens, 5.85 mm (see source caveat). Required
  internal height (board surface to cap ceiling): at least 7.5 mm;
  recommended 9.0 mm, so the LED light has about 3 mm above the lens to
  spread over a white ceiling. This geometry (how evenly the sensor is lit)
  is untested.
- Outside the cap and reachable with the cap fitted: USB-C J1 (x < 8),
  status LED D2 (15.4, 8.4), BOOT button SW1 (13.4, 22.6), and the test pads
  on the BACK at y = 19.0, x = 50.0 + 2.6 n (n = 0..6: 3V3, GND, SWDIO,
  SWCLK, NRST, TX, RX). The screw heads on the back are at least 0.6 mm
  clear of the test pads. The J2 latch is NOT operable with the cap on
  (the wall starts 1.8 mm from it): fit the module first.

## Light-tightness: how the design handles it, and what is not proven
- Cap-to-board seam: the wall lands on a continuous flat solder-mask ring
  with no pads, vias or silkscreen (above), clamped by four screws at its
  corners. A printed wall on solder mask is not a guaranteed seal: plan on
  a thin black gasket (0.2-0.5 mm closed-cell foam or black tape on the wall
  face) or a bead of black RTV, and allow for its thickness.
- Flex crossing: the flex has to leave the cap, so the left wall has a slot.
  The mitigations are geometric: the wall is 2.5 mm thick there (a 2.5 mm
  long, about 0.2 mm high tunnel above the flex), the board under the flex is
  flat (no parts, pads or vias), and the slot ceiling can carry the same
  black foam so it presses the flex onto the board. Polyimide flex is
  translucent where it has no copper, so some light can travel IN the flex
  itself; black tape over the flex between J2 and the wall (and over J2)
  reduces that. An alternative cap that also covers J2 and lands on the
  board left of it was considered and not done: the wall would cross the
  connector's decoupling parts and the top/bottom walls would sit where the
  regulators are, needing a taller board.
- Through the board: the cavity floor is backed by the solid inner GND and
  +3V3 planes and the top/bottom GND pours, which block light from the back.
  FR-4 itself is translucent, so light entering at the board edge (the right
  wall is 0.2 mm from it) can creep between the copper layers to gaps in the
  top pour inside the cavity. Not quantified. Cheap countermeasures: black
  solder mask, blacken the board edges near the cap.
- Cap material: print in opaque black (walls 1.5 mm or more), make the
  inside white (paint or a paper liner). A white-only print is translucent.
- None of this was tested. The firmware's dark test (LED off, long exposure,
  bright room light on and off) is the real check; until that has been done
  on hardware, treat the cap as "probably fine indoors", not as light-tight.

## Not verified
- Module head size, flex shape between connector and head, flex thickness,
  insertion depth in J2: no module at hand, one second-hand source.
- Nothing holds the camera head down except its flex (many modules have an
  adhesive pad on the back; if used it adds height). A cap rib that lightly
  clamps the head would also keep the lens-to-ceiling distance constant.
- Screw/pilot dimensions are generic rules of thumb for FDM plastic, not
  tested with a particular screw or material.
- `cap.scad` next to this file is an UNTESTED starting point (never printed,
  not even compiled: OpenSCAD is not installed on the machine that wrote it).
