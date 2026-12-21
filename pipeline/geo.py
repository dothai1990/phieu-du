"""Shared lat/lon -> scene metres projection (SPEC "Hợp đồng"). Pure Python: runs inside Blender too.

Local tangent plane at the lake centre; error < 1 cm over the 1.5 km bbox, so no pyproj needed.
Scene axes: +X east, +Y up, -Z north (glTF / three.js).

D18/P2: `Region(origin)` holds the same maths for any origin; the module-level functions below are the ha-noi region
(origin = lake centre) and stay byte-identical in behaviour, so landmarks/pigeon/characters keep `import geo`.
"""
import math

ORIGIN_LAT = 21.0288
ORIGIN_LON = 105.8525
BBOX = (21.0215, 105.8455, 21.0355, 105.8585)  # S, W, N, E
WATER_Y = -0.6

_A = 6378137.0
_E2 = 6.69437999014e-3


class Region:
    """Local tangent plane at `origin` = (lat, lon) or {"lat":..,"lon":..}. Same formulas as the module-level functions."""

    def __init__(self, origin):
        if isinstance(origin, dict):
            origin = (origin["lat"], origin["lon"])
        self.lat0, self.lon0 = float(origin[0]), float(origin[1])
        phi = math.radians(self.lat0)
        s = 1 - _E2 * math.sin(phi) ** 2
        self.m_per_deg_lat = math.radians(1) * _A * (1 - _E2) / s ** 1.5   # meridional radius
        self.m_per_deg_lon = math.radians(1) * _A * math.cos(phi) / s ** 0.5  # prime-vertical radius

    def east_north(self, lat, lon):
        """Metres east/north of the origin."""
        return (lon - self.lon0) * self.m_per_deg_lon, (lat - self.lat0) * self.m_per_deg_lat

    def to_scene(self, lat, lon, y=0.0):
        """(x, y, z) in glTF/three.js scene space."""
        e, n = self.east_north(lat, lon)
        return e, y, -n

    def to_blender(self, lat, lon, z=0.0):
        """(x, y, z) in Blender space (Z up, +Y north); the glTF exporter's +Y-up conversion maps it to to_scene()."""
        e, n = self.east_north(lat, lon)
        return e, n, z

    def from_scene(self, x, z):
        """Inverse: scene (x, z) -> (lat, lon)."""
        return self.lat0 + (-z) / self.m_per_deg_lat, self.lon0 + x / self.m_per_deg_lon


_HANOI = Region((ORIGIN_LAT, ORIGIN_LON))
M_PER_DEG_LAT = _HANOI.m_per_deg_lat
M_PER_DEG_LON = _HANOI.m_per_deg_lon


def east_north(lat, lon):
    return _HANOI.east_north(lat, lon)


def to_scene(lat, lon, y=0.0):
    return _HANOI.to_scene(lat, lon, y)


def to_blender(lat, lon, z=0.0):
    return _HANOI.to_blender(lat, lon, z)


def from_scene(x, z):
    return _HANOI.from_scene(x, z)
