"""Pure observed map geometry reused by the Qt viewport and scene.

No Tkinter, Qt, or live game dependencies.
"""
from __future__ import annotations

import math

from dashboard_nature_layers import RUNTIME_DEFAULT_CHART_COLOR, parse_map_color

ENEMY_MARKER_FALLBACK = "#d93030"

def enemy_marker_color(entity):
    """Return the colour to draw one observed enemy with.

    Factorio charts an enemy with the prototype's own ``enemy_map_color``.
    The observer reports that colour when the prototype defines one, so the
    observed colour is used when it is available.

    Factorio 2.1.23 returns pure white from the runtime chart-colour
    accessor for every prototype whose real chart colour it does not
    expose there, so white is rejected as "no authoritative colour" rather
    than painted. The fixed threat red is used only when the observer
    reported no usable colour at all.
    """
    if not isinstance(entity, dict):
        return ENEMY_MARKER_FALLBACK
    for key in ("enemy_map_color", "map_color"):
        observed = parse_map_color(entity.get(key))
        if observed is None or observed == RUNTIME_DEFAULT_CHART_COLOR:
            continue
        return observed
    return ENEMY_MARKER_FALLBACK


def viewport_radius(zoom, width, height):
    """1:1 means exactly one screen pixel per world tile (not game sprite parity)."""
    if zoom == "1:1":
        return max(1, min(width, height)) / 2
    return float(zoom)


def map_scale(width, height, radius):
    """Screen pixels per Factorio world tile for an orthographic map."""
    if width <= 0 or height <= 0 or radius <= 0 or not math.isfinite(radius):
        raise ValueError("Invalid map viewport or radius")
    return min(width, height) / (2 * radius)


def project(position, center, width, height, radius):
    scale = map_scale(width, height, radius)
    return width / 2 + (position["x"] - center["x"]) * scale, height / 2 + (
        position["y"] - center["y"]
    ) * scale


def unproject(x, y, center, width, height, radius):
    """Inverse of project; keeps hover/panning on the same world grid."""
    scale = map_scale(width, height, radius)
    return {
        "x": center["x"] + (x - width / 2) / scale,
        "y": center["y"] + (y - height / 2) / scale,
    }


def entity_screen_bounds(entity, x, y, pixels_per_tile):
    """Return observed axis-aligned footprint, or None if dimensions are absent.

    Direction is retained by the feed but not used to rotate arbitrary shapes:
    only an actual observed footprint may be represented at scale.
    """
    if "bounds" in entity:
        b = entity["bounds"]
        a, z = b["left_top"], b["right_bottom"]
        return tuple(
            (x if axis == "x" else y) + (point[axis] - entity[axis]) * pixels_per_tile
            for point, axis in ((a, "x"), (a, "y"), (z, "x"), (z, "y"))
        )
    if "width" not in entity or "height" not in entity:
        return None
    half_width = entity["width"] * pixels_per_tile / 2
    half_height = entity["height"] * pixels_per_tile / 2
    return (x - half_width, y - half_height, x + half_width, y + half_height)



def terrain_color(name):
    if "water" in name or "ocean" in name:
        return "#285d78"
    if "lava" in name:
        return "#a54b22"
    if "grass" in name:
        return "#59653b"
    if "sand" in name:
        return "#a79768"
    if "snow" in name or "ice" in name:
        return "#9facb4"
    if "concrete" in name or "stone-path" in name:
        return "#777b76"
    if "out-of-map" in name:
        return "#111416"
    return "#78694e"


def raster_pixels(terrain, center, width, height, radius):
    """Nearest-tile projection; no repeated oversized cell rectangles when zoomed out."""
    scale = min(width, height) / (2 * radius)
    rasters = terrain.get("rasters")
    if rasters:
        chunks = {}
        for raster in rasters:
            ox, oy = raster["origin"]["x"], raster["origin"]["y"]
            chunks[(int(ox) // 64, int(oy) // 64)] = (
                [bytes.fromhex(row) for row in raster["rows"]],
                [bytes.fromhex(color[1:]) for color in raster["palette"]],
            )
        world_xs = [math.floor(center["x"] + (x - width / 2) / scale) for x in range(width)]
        output = []
        cache = {}
        for y in range(height):
            wy = math.floor(center["y"] + (y - height / 2) / scale)
            if wy not in cache:
                pixels = []
                for wx in world_xs:
                    chunk = chunks.get((wx // 64, wy // 64))
                    if chunk is None:
                        pixels.append(b"\x00\x00\x00")
                    else:
                        rows, palette = chunk
                        pixels.append(palette[rows[wy % 64][wx % 64]])
                cache[wy] = b"".join(pixels)
            output.append(cache[wy])
        return b"".join(output)
    ox, oy = terrain["origin"]["x"], terrain["origin"]["y"]
    palette = [bytes.fromhex(c[1:]) for c in terrain["palette"]]
    rows = [bytes.fromhex(row) for row in terrain["rows"]]
    xs = [math.floor(center["x"] + (x - width / 2) / scale) - int(ox) for x in range(width)]
    output = []
    cache = {}
    for y in range(height):
        iy = math.floor(center["y"] + (y - height / 2) / scale) - int(oy)
        if iy not in cache:
            cache[iy] = (
                b"".join(palette[rows[iy][x]] if 0 <= x < 256 else b"\0\0\0" for x in xs)
                if 0 <= iy < 256
                else b"\0\0\0" * width
            )
        output.append(cache[iy])
    return b"".join(output)
