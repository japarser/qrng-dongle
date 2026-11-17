// Light cap for the QRNG dongle  --  UNTESTED: never printed, never even compiled
// (written without OpenSCAD at hand). Starting point only; numbers follow
// mech/cap_interface.md / gen/cap.py. Check everything against a real camera
// module before printing.
//
// Coordinates: x as on the board (0 = USB-C end), y here = 26 - y_board (so the
// model is right-handed seen from the component side), z = 0 at the board's
// top surface, cap grows in +z. Print upside down (roof on the bed).

board_h   = 26.0;
wall_out  = [51.0, 4.9, 71.8, 21.1];     // x1, y1, x2, y2 in BOARD coordinates
cavity    = [53.5, 6.4, 70.3, 19.6];
holes     = [[52.5, 2.8], [69.2, 2.8], [52.5, 23.2], [69.2, 23.2]];
inner_h   = 9.0;      // board surface to ceiling (module with lens ~5.85 mm, unverified)
roof      = 1.6;
boss_d    = 5.0;
boss_clip_x = 50.3;   // bosses are cut flat here to clear the FPC connector J2
pilot_d   = 1.6;      // for M2 thread-forming screws; tune for your printer
pilot_depth = 6.0;
flex_w    = 13.0;     // slot for the camera flex in the connector-side wall
flex_h    = 0.4;      // flex + gasket; flex thickness not measured
flex_yc   = 13.0;     // board y of the flex centre line
$fn = 48;

function fy(y) = board_h - y;            // board y -> model y
total_h = inner_h + roof;

module box(r, z0, z1) {                  // r in board coordinates
    translate([r[0], fy(r[3]), z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);
}

difference() {
    union() {
        box(wall_out, 0, total_h);
        intersection() {
            for (h = holes) translate([h[0], fy(h[1]), 0]) cylinder(d = boss_d, h = total_h);
            translate([boss_clip_x, -10, 0]) cube([100, board_h + 20, total_h]);
        }
    }
    box(cavity, -0.01, inner_h);                                   // cavity
    for (h = holes) translate([h[0], fy(h[1]), -0.01]) cylinder(d = pilot_d, h = pilot_depth);
    // flex slot through the connector-side wall
    translate([wall_out[0] - 0.01, fy(flex_yc) - flex_w / 2, -0.01])
        cube([cavity[0] - wall_out[0] + 0.02, flex_w, flex_h + 0.01]);
}
