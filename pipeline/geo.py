"""Shared lat/lon -> scene metres projection (SPEC "Hợp đồng"). Pure Python: runs inside Blender too.

Local tangent plane at the lake centre; error < 1 cm over the 1.5 km bbox, so no pyproj needed.
Scene axes: +X east, +Y up, -Z north (glTF / three.js).
"""
import math

ORIGIN_LAT = 21.0288
ORIGIN_LON = 105.8525
BBOX = (21.0215, 105.8455, 21.0355, 105.8585)  # S, W, N, E
WATER_Y = -0.6

_A = 6378137.0
_E2 = 6.69437999014e-3
_phi = math.radians(ORIGIN_LAT)
_s = 1 - _E2 * math.sin(_phi) ** 2
M_PER_DEG_LAT = math.radians(1) * _A * (1 - _E2) / _s ** 1.5   # meridional radius
M_PER_DEG_LON = math.radians(1) * _A * math.cos(_phi) / _s ** 0.5  # prime-vertical radius


def east_north(lat, lon):
    """Metres east/north of the origin."""
    return (lon - ORIGIN_LON) * M_PER_DEG_LON, (lat - ORIGIN_LAT) * M_PER_DEG_LAT


def to_scene(lat, lon, y=0.0):
    """(x, y, z) in glTF/three.js scene space."""
    e, n = east_north(lat, lon)
    return e, y, -n


def to_blender(lat, lon, z=0.0):
    """(x, y, z) in Blender space (Z up, +Y north); the glTF exporter's +Y-up conversion maps it to to_scene()."""
    e, n = east_north(lat, lon)
    return e, n, z


def from_scene(x, z):
    """Inverse: scene (x, z) -> (lat, lon)."""
    return ORIGIN_LAT + (-z) / M_PER_DEG_LAT, ORIGIN_LON + x / M_PER_DEG_LON
