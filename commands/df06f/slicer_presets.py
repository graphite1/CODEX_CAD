"""Partial print settings for the PrusaSlicer 2.9.2 CLI, intentionally no machine/temperatures."""

import sys
from pathlib import Path

profiles = {
    "01-Solid": ("100%", "rectilinear", 0, 0),
    "02-Flat": ("30%", "gyroid", 0, 5),
    "03-Drive": ("30%", "gyroid", 0, 5),
    "04-Frame": ("30%", "gyroid", 0, 5),
}


def save(root):
    d = Path(root) / "Settings"
    d.mkdir(parents=True, exist_ok=True)
    for name, (fill, pattern, support, brim) in profiles.items():
        (d / (name + ".ini")).write_text(
            f"""# KC-S603 F | {name} | print geometry settings only | PrusaSlicer 2.9.2 CLI
# Select your actual 0.4 mm printer and PETG profiles separately.
layer_height = {0.12 if name == "03-Drive" else 0.15}
first_layer_height = 0.20
perimeter_generator = arachne
perimeters = 4
bottom_solid_layers = {7 if name == "03-Drive" else 5}
top_solid_layers = {7 if name == "03-Drive" else 5}
extrusion_width = 0.45
external_perimeter_extrusion_width = 0.42
fill_density = {fill}
fill_pattern = {pattern}
brim_width = {brim}
brim_type = outer_only
skirts = 0
support_material = {support}
support_material_auto = 1
support_material_buildplate_only = 0
support_material_style = snug
support_material_contact_distance = 0.2
support_material_xy_spacing = 0.65
support_material_threshold = 0
support_material_spacing = 2.5
support_material_interface_layers = 3
support_material_interface_spacing = 0
dont_support_bridges = 1
""",
            encoding="ascii",
        )


if __name__ == "__main__":
    save(sys.argv[1])
