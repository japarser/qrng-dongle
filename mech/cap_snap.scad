// Snap-on light cap for the QRNG dongle: no screws.
//
// STATUS: compiled and rendered with OpenSCAD (see mech/cap_snap.md), checked
// for collisions against a model of the board in this file (part = "check").
// NOT printed, NOT fitted to a board, NOT tested for light-tightness. The
// camera-module dimensions are second-hand (mech/cap_interface.md): measure
// your module before printing.
//
// ---------------------------------------------------------------------------
// Design: two printed parts
// ---------------------------------------------------------------------------
// 1. "cap":  the light box. Same wall footprint and cavity as cap_interface.md.
//    Four plain round pegs (no barbs) drop into the board's 2.2 mm holes H1-H4
//    and locate it in x/y; they carry shear only. On the far (x = 72) end a
//    skirt wraps over the board edge: a light labyrinth for the seam nearest
//    to the LED, and it shades the bare FR-4 edge there.
// 2. "clip": a C-shaped spring strap. It lies in a shallow groove across the
//    cap's roof, runs down past both LONG board edges (y = 0 and y = 26) and
//    hooks under the back of the board. It is slightly too short
//    (clip_preload), so it presses the cap onto the board.
//
// Why not barbed pegs through the holes: a split peg that fits a 2.2 mm hole
// has two prongs of about 0.9 mm, i.e. two nozzle widths, and on a cap printed
// roof-down the pegs stand along Z, so the bending load of every insertion
// pulls the layers apart. They would print badly and snap off. Why not hooks
// that are part of the cap: same layer problem (arms standing along Z), or the
// cap has to be printed on its side with a bridged wall and a rough cavity.
// The strap is printed lying on its side, so every layer is a complete copy of
// the C profile and the bending stress runs along the extruded strands: the
// strong direction. It is also the part you can reprint in two minutes when
// tuning the fit, without reprinting the cap.
//
// ---------------------------------------------------------------------------
// Printing (0.4 mm nozzle, 0.2 mm layers, no supports for either part)
// ---------------------------------------------------------------------------
// cap:  ROOF ON THE BED (upside down, as in part = "print"). Walls, pegs and
//       skirt then grow straight up; the only bridge is the 0.6 mm deep clip
//       groove in the roof (8.4 mm span). 3 perimeters or more, 100 % infill
//       is simplest (the walls are solid at that width anyway).
// clip: ON ITS SIDE (the C profile flat on the bed, as in part = "print").
//       4 perimeters / 100 % infill. PETG is the better material (tougher
//       hooks); PLA works but can creep under the preload in a warm place.
//
// Material / colour: the inside must be diffuse WHITE (it scatters the LED
// light onto the lens) and the outside must be OPAQUE. One filament does not
// give both: white PLA/PETG is translucent, black is not reflective. Either
//   - print the cap in white and make the outside opaque: black paint, or
//     black tape / aluminium tape all round including the roof, or
//   - print it in black and line the cavity (roof and the four walls) with
//     white paper, white tape or matt white paint.
// The clip can be any colour.
//
// Light seals a printed part cannot make by itself (see cap_snap.md):
//   - wall to board: put thin black tape or 0.3-0.5 mm black foam on the wall
//     face and set gasket_t to its COMPRESSED thickness;
//   - flex slot: stick black foam to the slot ceiling so it presses on the
//     flex, and put black tape over the flex and J2 outside the cap.
//
// ---------------------------------------------------------------------------
// Coordinates (same convention as cap.scad)
// ---------------------------------------------------------------------------
// x as on the board (0 = USB-C end), model y = 26 - board y (right-handed seen
// from the component side), z = 0 at the board's top surface, cap in +z.
// Rectangles are [x1, y1, x2, y2] in BOARD coordinates.

/* [What to render] */
// "assembly" = cap + clip on a ghost board, "print" = both parts as they go on
// the bed, "cap" / "clip" = one part in print orientation, "check" = the
// volume where the parts collide with the board model (must be empty).
part = "assembly"; // [assembly, print, cap, clip, check]

/* [Board, from mech/cap_interface.md: do not tune] */
board_len = 72.0;      // x
board_w   = 26.0;      // y
board_t   = 1.6;       // nominal thickness; measure yours (1.5-1.7 is common)
hole_d    = 2.2;       // H1-H4, non-plated
holes     = [[52.5, 2.8], [69.2, 2.8], [52.5, 23.2], [69.2, 23.2]];
ring_margin = 0.3;     // the board's part-free landing ring = wall +/- this

/* [Cavity: check against the real camera module] */
// Inner faces of the cap. The module head is expected at x = 58..67.4,
// y = 8.5..17.5 (unverified), the LED D1 at x = 68.2..69.8.
cavity    = [53.5, 6.4, 70.3, 19.6];
// Board surface to ceiling. Lens top is about 5.85 mm (unverified); the
// interface document asks for 7.5 mm minimum, 9.0 mm recommended.
cavity_h  = 9.0;

/* [Walls] */
wall_t      = 1.5;     // the three plain walls
wall_t_flex = 2.5;     // connector-side wall: the flex tunnel is this long
roof_t      = 2.0;     // includes the clip groove; 1.4 mm remain under it
// Compressed thickness of tape/foam on the wall face (0 = wall straight on
// the solder mask). Raises the whole cap by this much.
gasket_t    = 0.0;

/* [Flex slot in the connector-side wall] */
flex_w  = 13.0;        // board y = 6.5..19.5
flex_h  = 0.4;         // above the board surface: flex + foam; flex not measured
flex_yc = 13.0;

/* [Locating pegs and bosses] */
hole_clear = 0.2;      // RADIAL clearance peg-to-hole: peg = 2.2 - 2*0.2 = 1.8 mm
peg_len    = 1.4;      // below the board surface; < board_t so it stays flush
boss_d     = 4.4;      // 5.0 allowed by the board, 4.4 clears C22 and J2
boss_clip_x = 50.3;    // nothing of the cap left of this (FPC connector J2)

/* [Edge skirt at the x = 72 board end] */
edge_skirt = true;
edge_clear = 0.25;     // gap skirt-to-board-edge (board outline tolerance +/-0.2)
skirt_t    = 1.2;

/* [Clip] */
clip_xc      = 61.0;   // centre of the strap along the board
clip_w       = 8.0;    // strap width (x); its height on the print bed
clip_t       = 1.5;    // strap thickness: stiffness goes with the cube of this
clip_groove  = 0.6;    // depth of the locating groove in the roof (0 = none)
clip_side_clear = 0.2; // groove is wider than the strap by this on each side
clip_edge_clear = 0.2; // gap leg-to-board-edge on each long edge
barb         = 0.8;    // how far each hook reaches under the board
// The strap is this much shorter than the stack it clamps (cap + gasket +
// board). More = firmer seal but harder to fit; 0 = no clamping force.
clip_preload = 0.2;
clip_tab     = 1.2;    // finger tab at the foot of each leg, for removal

$fn = 48;
eps = 0.01;

// ------------------------------ derived ------------------------------------
wall_out = [cavity[0] - wall_t_flex, cavity[1] - wall_t, cavity[2] + wall_t, cavity[3] + wall_t];
z_bot    = gasket_t;                        // underside of walls and bosses
z_ceil   = gasket_t + cavity_h;             // ceiling of the cavity
z_top    = z_ceil + roof_t;                 // outside of the roof
z_seat   = z_top - clip_groove;             // where the strap rests
peg_d    = hole_d - 2 * hole_clear;
groove   = [clip_xc - clip_w / 2 - clip_side_clear, clip_xc + clip_w / 2 + clip_side_clear];
skirt_x1 = board_len + edge_clear;

function fy(y) = board_w - y;               // board y -> model y

// Sanity checks against the interface document (warnings only for the ones
// that depend on the real module).
assert(cavity_h >= 7.5, "cavity_h below the 7.5 mm minimum of cap_interface.md");
assert(wall_out[0] >= 50.7 && wall_out[1] >= 4.6 && wall_out[3] <= 21.4,
       "wall leaves the part-free landing ring (outer 50.7 / 4.6 / 21.4)");
assert(cavity[0] <= 53.8 && cavity[1] <= 6.7 && cavity[2] >= 70.0 && cavity[3] >= 19.3,
       "wall leaves the part-free landing ring (inner 53.8 / 6.7 / 70.0 / 19.3)");
assert(wall_out[2] <= board_len, "far wall is off the board");
assert(peg_len < board_t + gasket_t + eps, "pegs stick out of the back of the board");
assert(roof_t - clip_groove >= 1.0, "roof under the clip groove is thinner than 1 mm");
assert(groove[0] > holes[0][0] + boss_d / 2 && groove[1] < holes[1][0] - boss_d / 2,
       "clip groove runs into a boss");
assert(flex_yc - flex_w / 2 >= cavity[1] && flex_yc + flex_w / 2 <= cavity[3],
       "flex slot is wider than the cavity: it would cut into the side walls");

// ------------------------------- helpers -----------------------------------
module box(r, z0, z1) {                     // r in board coordinates
    translate([r[0], fy(r[3]), z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);
}

// Boss: a column at the hole, joined to the nearest long wall over its whole
// width (a bare 4.4 mm cylinder would only touch the wall along a line).
module boss(h) {
    near_y = h[1] < board_w / 2 ? wall_out[1] : wall_out[3] - 0.5;
    x1 = max(h[0] - boss_d / 2, wall_out[0]);
    x2 = min(h[0] + boss_d / 2, wall_out[2]);
    hull() {
        translate([h[0], fy(h[1]), z_bot]) cylinder(d = boss_d, h = z_top - z_bot);
        box([x1, near_y, x2, near_y + 0.5], z_bot, z_top);
    }
}

module peg(h) {
    c = 0.4;                                // lead-in chamfer at the tip
    translate([h[0], fy(h[1]), 0]) {
        translate([0, 0, -peg_len + c]) cylinder(d = peg_d, h = peg_len - c + z_bot + eps);
        translate([0, 0, -peg_len]) cylinder(d1 = peg_d - 2 * c, d2 = peg_d, h = c + eps);
    }
}

// --------------------------------- cap -------------------------------------
module cap() {
    difference() {
        union() {
            box(wall_out, z_bot, z_top);
            intersection() {
                union() for (h = holes) boss(h);
                translate([boss_clip_x, -50, -50]) cube([200, 200, 200]);
            }
            if (edge_skirt) {
                // wall thickened out past the board end, then down over the edge
                box([wall_out[2] - eps, wall_out[1], skirt_x1 + skirt_t, wall_out[3]], z_bot, z_top);
                box([skirt_x1, wall_out[1], skirt_x1 + skirt_t, wall_out[3]], -board_t, z_top);
            }
        }
        box(cavity, -board_t - 1, z_ceil);                          // cavity
        // flex slot through the connector-side wall, open towards the board
        translate([wall_out[0] - 5, fy(flex_yc) - flex_w / 2, -board_t - 1])
            cube([cavity[0] - wall_out[0] + 5 + eps, flex_w, board_t + 1 + flex_h]);
        // groove across the roof for the strap
        if (clip_groove > 0)
            translate([groove[0], -50, z_seat]) cube([groove[1] - groove[0], 200, clip_groove + 1]);
    }
    for (h = holes) peg(h);
}

// --------------------------------- clip ------------------------------------
// 2D profile in (model y, z). Drawn in its relaxed shape: the catch faces sit
// clip_preload above the back of the board, so in the assembly view the hooks
// overlap the board by that much.
module clip_half_2d() {
    yi  = -clip_edge_clear;                 // inner face of the leg
    yo  = yi - clip_t;                      // outer face
    zc  = -board_t + clip_preload;          // catch face (touches the board's back)
    nose = 0.4;                             // blunt tip of the hook
    lead = 0.4;                             // ramp continues this far outside the leg face
    zb  = zc - nose - (barb - yi + lead);   // foot of the leg (45 degree ramp)
    polygon([
        [board_w / 2 + eps, z_seat], [board_w / 2 + eps, z_seat + clip_t],
        [yo + 1, z_seat + clip_t], [yo, z_seat + clip_t - 1],          // chamfered shoulder
        [yo, zb + 1.0 + clip_tab], [yo - clip_tab, zb + 1.0], [yo - clip_tab, zb],  // finger tab
        [yi - lead, zb],
        [barb, zc - nose], [barb, zc],                                 // ramp, nose
        [yi, zc],                                                      // catch face
        [yi, z_seat - 1], [yi + 1, z_seat],                            // inside fillet
    ]);
}

module clip_2d() {
    clip_half_2d();
    translate([board_w, 0]) mirror([1, 0]) clip_half_2d();
}

module clip() {                             // in assembly position
    translate([clip_xc - clip_w / 2, 0, 0]) rotate([90, 0, 90]) linear_extrude(clip_w) clip_2d();
}

// --------------------- board model for preview and check -------------------
// Extents read from qrng-dongle.kicad_pcb (pads + courtyards). Heights are
// generous guesses, NOT from datasheets, except the module's 5.85 mm.
obstacles = [   // [x1, y1, x2, y2, height]
    [42.75,  3.70, 49.65, 22.30, 2.5],      // J2 FPC connector
    [55.19, 22.09, 57.01, 23.01, 1.0],      // C22
    [55.99,  2.14, 57.81,  3.06, 1.0],      // C3
    [58.35,  0.80, 62.45,  4.20, 1.6],      // U3
    [57.15, 21.80, 61.25, 25.20, 1.6],      // U4
    [62.27, 21.94, 64.13, 25.17, 1.0],      // C6, R17, R18
    [64.74, 23.49, 65.66, 25.31, 1.0],      // C23
    [63.09,  1.14, 64.91,  2.06, 1.0],      // C4
    [68.20, 11.50, 69.80, 14.50, 1.0],      // D1 (LED), pads + silk
    [58.00,  8.50, 67.40, 17.50, 5.85],     // camera head, worst-case position
    [49.20,  6.75, 58.00, 19.25, 0.25],     // flex lying on the board
];

module board() {
    difference() {
        translate([0, 0, -board_t]) cube([board_len, board_w, board_t]);
        for (h = holes) translate([h[0], fy(h[1]), -board_t - 1]) cylinder(d = hole_d, h = board_t + 2);
    }
}

module obstacle_boxes() { for (o = obstacles) box(o, 0, o[4]); }

// ------------------------------- output ------------------------------------
module cap_for_print()  { translate([-wall_out[0], board_w / 2, z_top]) rotate([180, 0, 0]) translate([0, -board_w / 2, 0]) cap(); }
module clip_for_print() { linear_extrude(clip_w) clip_2d(); }

if (part == "cap") cap_for_print();
else if (part == "clip") clip_for_print();
else if (part == "print") {
    cap_for_print();
    translate([3, board_w + 10, 0]) clip_for_print();
}
else if (part == "check") {
    // Must be empty. Render with clip_preload = 0 (the preload is a
    // deliberate 0.2 mm overlap of the hooks with the board).
    intersection() {
        union() { cap(); clip(); }
        union() { board(); obstacle_boxes(); }
    }
}
else {
    color("ivory") cap();
    color("orange") clip();
    color("green", 0.6) board();
    color("dimgray", 0.6) obstacle_boxes();
}
