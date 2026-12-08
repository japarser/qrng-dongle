# Snap-on light cap (`cap_snap.scad`), 2026-12-06

A screwless alternative to `cap.scad`. Board interface, coordinates and
keep-outs are those of `cap_interface.md`; the board is not changed. Rendered
and collision-checked in OpenSCAD, **never printed or fitted**: see
"Verified / not verified".

## Design
Two printed parts, both without supports:

- **Cap** (`cap_snap_cap.stl`): the light box. Wall footprint 51.0..71.8 x
  4.9..21.1, cavity 53.5..70.3 x 6.4..19.6 x 9.0 mm high, flex slot 13.0 x
  0.4 mm under the 2.5 mm connector-side wall: all as in the interface
  document. Roof 2.0 mm. Four plain 1.8 mm pegs, 1.4 mm long, sit in H1-H4 and
  locate the cap; they have no barbs and carry no retention load. The bosses
  are 4.4 mm (not 5.0) and are joined to the wall over their full width. At
  the x = 72 end the wall continues 1.45 mm past the board and drops 1.6 mm
  over the board edge (skirt, 0.25 mm clear of the edge).
- **Clip** (`cap_snap_clip.stl`): a C-shaped strap, 8 mm wide, 1.5 mm thick,
  centred on x = 61.0. It sits in a 0.6 mm deep groove across the roof, runs
  down outside both long board edges (0.2 mm clear) and hooks 0.8 mm under
  the back of the board. Its inside height is 0.2 mm less than cap + board
  (`clip_preload`), so it clamps the cap down. It touches the board only at
  the two long edges and the back within 0.8 mm of them, x = 57..65, where
  the back has no pads (test pads are at y = 19).

Why this and not barbed pegs in the 2.2 mm holes: a split peg for a 2.2 mm
hole has prongs about two nozzle widths thick, and with the cap printed
roof-down they stand along Z, so they bend across the layer lines and break.
The strap is printed on its side, so the bending runs along the strands. It is
also the cheap part to reprint while tuning the fit.

## Printing
- Cap: roof on the bed (upside down). Clip: lying on its side. `part =
  "print"` / `cap_snap.stl` has both in that orientation.
- 0.4 mm nozzle, 0.2 mm layers, 3-4 perimeters, 100 % infill. PETG preferred
  for the clip; PLA should work.
- The cavity must be white inside and the cap opaque outside. Print white and
  cover the outside with black paint or tape (roof included), or print black
  and line the cavity with white paper, tape or matt paint.

## Tuning parameters (top of `cap_snap.scad`)
| Parameter | Default | Change it when |
|---|---|---|
| `hole_clear` | 0.2 (radial; peg 1.8 mm) | pegs do not enter the holes / cap rattles in x-y |
| `peg_len` | 1.4 | keep below `board_t` |
| `board_t` | 1.6 | your board measures differently |
| `clip_preload` | 0.2 | clip is loose (raise) or will not hook (lower) |
| `barb` | 0.8 | clip pops off (raise) or is too hard to fit (lower) |
| `clip_t` | 1.5 | clip too stiff / too soft |
| `clip_edge_clear`, `edge_clear` | 0.2, 0.25 | board outline is over/under size |
| `gasket_t` | 0 | set to the compressed thickness of tape/foam on the wall face |
| `cavity`, `cavity_h` | interface values, 9.0 | after measuring the real camera module |
| `wall_t`, `wall_t_flex`, `roof_t` | 1.5, 2.5, 2.0 | wall must stay inside the landing ring (asserted) |
| `flex_h`, `flex_w` | 0.4, 13.0 | after measuring the flex |

## Fitting and removing
1. Fit the camera module into J2 and close the latch first (the latch cannot
   be reached with the cap on). Add the light seals (below).
2. Lower the cap so the four pegs enter H1-H4 and the skirt goes over the
   board end. The flex must lie flat in the slot.
3. Hook one leg of the clip under one long board edge, lay the strap into the
   roof groove and press the other leg down until it snaps under the opposite
   edge. Do it in this order rather than pushing the clip straight down: the
   hooks then never pass over the regulator parts next to the board edges
   (nearest pad is 1.0 mm from the edge, the hook reaches 0.8 mm in).
4. To remove: pull one finger tab outwards until the hook clears the edge,
   swing the clip off, lift the cap straight up.

## Light-tightness
What the print does: the walls land on the part-free ring, the clip presses
them down, the skirt covers the seam and the bare board edge at the LED end.
What it cannot do, so do it by hand:
- Wall-to-board seam on the other three sides: thin black tape or 0.3-0.5 mm
  black foam on the wall face (`gasket_t`), as the interface document says.
- Flex slot: black foam on the slot ceiling so it presses on the flex; black
  tape over the flex and J2 outside the cap. No labyrinth is possible there:
  J2 is 1.35 mm from the wall.
- The four holes are inside the bosses' footprint, outside the cavity: not a
  leak path into the cavity.
- The clip presses along one line (x = 57..65). The cap is stiff, but the two
  ends are only held down through the cap body; if the dark test shows a leak
  at an end, a second clip does not fit (bosses), so use the gasket.

## Verified / not verified
Verified (OpenSCAD 2026.03.16 on this machine):
- The file compiles; the cap and the clip each export as a manifold STL.
- `part = "check"` with `clip_preload = 0`: the intersection of cap + clip
  with a model of the board (outline, four holes) and boxes for J2, C3, C4,
  C6, C22, C23, R17, R18, U3, U4, D1, the worst-case camera head (x = 58..67.4,
  y = 8.5..17.5, 5.85 mm) and the flex is empty. Footprint extents were read
  from `qrng-dongle.kicad_pcb`; part heights in that model are guesses.
- Preview images were looked at: pegs are in the holes, the slot is open, the
  hooks sit under the board (`cap_snap_assembly.png`, `cap_snap_print.png`).
- Clearances by calculation: boss to J2 courtyard 0.65 mm in x (0.79 mm to
  its corner), boss to C22 pad 0.64 mm.

Not verified:
- Nothing was printed. Peg fit, clip force, whether 0.2 mm preload and 0.8 mm
  barb hold or are too tight are FDM rules of thumb. Print the clip first
  (minutes) and try it on a bare board together with the cap.
- Camera module size, head position, flex thickness: still the second-hand
  numbers of the interface document. Measure a module before printing the cap.
- Board outline tolerance and edge finish: the clip and skirt assume a clean
  routed 72.0 x 26.0 mm outline. Leftover panel tabs or mouse-bite stubs on
  the long edges at x = 57..65 or on the x = 72 end must be filed flat (or
  set `edge_skirt = false`).
- Light-tightness and illumination uniformity: untested, as before.
- Long-term creep of the clip under preload (PLA in a warm USB port).
