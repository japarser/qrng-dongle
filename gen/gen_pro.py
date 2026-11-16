#!/usr/bin/env python3
"""Write qrng-dongle.kicad_pro (net classes + board constraints for JLCPCB 4-layer)."""
import json, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'qrng-dongle.kicad_pro')
pro = {
    "board": {
        "design_settings": {
            "defaults": {},
            "rules": {
                # JLCPCB multilayer capability: 0.09 mm trace/space, 0.2 mm drill / 0.45 mm via.
                # We stay well inside it.
                "min_clearance": 0.127,
                "min_copper_edge_clearance": 0.25,
                "min_hole_clearance": 0.25,
                "min_hole_to_hole": 0.25,
                "min_through_hole_diameter": 0.3,
                "min_track_width": 0.127,
                "min_via_annular_width": 0.13,
                "min_via_diameter": 0.56,
                "min_microvia_diameter": 0.2,
                "min_microvia_drill": 0.1,
                "min_silk_clearance": 0.0,
                "min_text_height": 0.8,
                "min_text_thickness": 0.08,
                "solder_mask_to_copper_clearance": 0.0,
                "use_height_for_length_calcs": True
            },
            "track_widths": [0.0, 0.15, 0.2, 0.3, 0.5],
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}],
            "zones_allow_external_fillets": False
        },
        "layer_pairs": [], "layer_presets": [], "viewports": []
    },
    "boards": [],
    "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
    "meta": {"filename": "qrng-dongle.kicad_pro", "version": 3},
    "net_settings": {
        "classes": [
            {"name": "Default", "clearance": 0.15, "track_width": 0.15,
             "via_diameter": 0.6, "via_drill": 0.3,
             "microvia_diameter": 0.3, "microvia_drill": 0.1,
             "diff_pair_width": 0.2, "diff_pair_gap": 0.15, "diff_pair_via_gap": 0.25,
             "bus_width": 12, "wire_width": 6, "line_style": 0,
             "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
             "priority": 2147483647},
            {"name": "Power", "clearance": 0.15, "track_width": 0.3,
             "via_diameter": 0.6, "via_drill": 0.3,
             "microvia_diameter": 0.3, "microvia_drill": 0.1,
             "diff_pair_width": 0.2, "diff_pair_gap": 0.15, "diff_pair_via_gap": 0.25,
             "bus_width": 12, "wire_width": 6, "line_style": 0,
             "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
             "priority": 0}
        ],
        "meta": {"version": 4},
        "net_colors": None,
        "netclass_assignments": None,
        "netclass_patterns": [
            {"netclass": "Power", "pattern": "/+3V3"}, {"netclass": "Power", "pattern": "/+2V8"},
            {"netclass": "Power", "pattern": "/+1V2"}, {"netclass": "Power", "pattern": "/VBUS"},
            {"netclass": "Power", "pattern": "/GND"}
        ]
    },
    "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
    "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
    "sheets": [], "text_variables": {}
}
json.dump(pro, open(OUT, 'w'), indent=2)
print('wrote', OUT)
