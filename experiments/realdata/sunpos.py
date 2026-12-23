"""Small NOAA-style solar position (accuracy ~0.5 deg, enough for shadow sanity checks)."""
import math, datetime as dt


def sun(lat, lon, t_utc):
    """returns (azimuth deg clockwise from north, elevation deg)."""
    doy = t_utc.timetuple().tm_yday
    hr = t_utc.hour + t_utc.minute / 60 + t_utc.second / 3600
    g = 2 * math.pi / 365 * (doy - 1 + (hr - 12) / 24)
    eot = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g) \
        - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    tst = hr * 60 + eot + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    z = math.acos(max(-1, min(1, cz)))
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(decl) * math.cos(la))) + 180
    return az % 360, 90 - math.degrees(z)


if __name__ == "__main__":
    for hh in range(8, 15):
        for mm in (0, 30):
            t = dt.datetime(2025, 6, 1, hh - 7, mm)
            a, e = sun(21.028, 105.852, t)
            print(f"{hh:02d}:{mm:02d} local  az {a:6.1f}  el {e:5.1f}  shadow az {(a + 180) % 360:6.1f}  L/h {1 / math.tan(math.radians(e)):.2f}")
