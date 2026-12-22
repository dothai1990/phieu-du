"""Species table for pipeline/characters/build_characters.py (pure python + numpy, no bpy). All lengths in metres.
Frame: feet z=0, bird faces +Y (glTF -Z). Texture tiles (u,v in 0..1): body (u around the ring, dorsal at 0/1, belly 0.5; v rump->chest),
neck (v base->head; v>0.9 = head colour patch), wing (u shoulder->tip, v leading->trailing edge), tail (u base->tip, v across the fan)."""
import numpy as np


def mix(img, col, m):
    return img * (1 - m[..., None]) + np.array(col) * m[..., None]


def fill(col, N, rng, k=0.02):
    return np.zeros((N, N, 3)) + np.array(col) + rng.normal(0, k, (N, N, 1))


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ Chim Lac: bronze / ochre with dark bands, drum-like rings + zigzag on the wing
def paint_chimlac(u, v, rng, N):
    DARK, BRZ, OCH, CRM = (0.15, 0.09, 0.05), (0.50, 0.33, 0.14), (0.70, 0.50, 0.23), (0.80, 0.66, 0.40)
    belly = np.sin(np.pi * u) ** 3
    body = fill(BRZ, N, rng, 0.03)
    body = mix(body, OCH, 0.5 * np.sin(np.pi * u) ** 1.5)
    body = mix(body, CRM, belly * 0.8)
    bars = (np.sin(v * 2 * np.pi * 5.5) > 0.72).astype(float) * (1 - np.sin(np.pi * u) ** 0.6)
    body = mix(body, DARK, bars * 0.75)
    neck = fill(OCH, N, rng, 0.03)
    neck = mix(neck, BRZ, 0.6 * (1 - np.sin(np.pi * u) ** 2))
    streak = np.exp(-((u - 0.5) / 0.05) ** 2) * 0.8 + np.exp(-((u - 0.38) / 0.025) ** 2) * 0.5 + np.exp(-((u - 0.62) / 0.025) ** 2) * 0.5
    neck = mix(neck, DARK, streak * smooth(v, 0.05, 0.3) * 0.8)
    neck = mix(neck, CRM, 0.5 * np.exp(-((u - 0.5) / 0.12) ** 2) * smooth(v, 0.55, 0.85))
    neck[v > 0.9] = np.array((0.60, 0.43, 0.20)) + rng.normal(0, 0.02, (int((v > 0.9).sum()), 1))
    # wing tile: u = shoulder -> tip (0.76 m), v 0..0.40 = cambered arm airfoil (coverts, ~0.084 m chord), v 0.40..1 = flight feathers (root -> tip)
    x, y = u * 0.76, v * 0.21
    wing = fill(OCH, N, rng, 0.03)
    wing = mix(wing, BRZ, (1 - smooth(v, 0.36, 0.42)) * 0.8)
    ring = np.zeros_like(u)
    for k in range(5):                                       # concentric rings (drum motif) in a row on the coverts
        d = np.hypot(x - (0.085 + 0.092 * k), y - 0.040)
        ring += ((d > 0.0125) & (d < 0.0165)) + ((d > 0.0235) & (d < 0.0270)) + (d < 0.0050)
    wing = mix(wing, DARK, np.clip(ring, 0, 1) * 0.5)
    zig = np.abs(((x / 0.045) % 2) - 1)                      # dark zigzag line across the feather roots
    wing = mix(wing, DARK, (np.abs(v - (0.46 + 0.035 * zig)) < 0.013) * 0.5 * smooth(v, 0.40, 0.44))
    sec = smooth(v, 0.44, 0.50)
    wing = mix(wing, (0.34, 0.22, 0.10), sec * 0.65)
    for c0 in (0.20, 0.42):                                  # pale bars across the secondaries
        wing = mix(wing, OCH, sec * np.exp(-((u - c0) / 0.045) ** 4) * 0.6)
    prim = smooth(u, 0.54, 0.62) * smooth(v, 0.38, 0.46)
    wing = mix(wing, DARK, prim * 0.8)
    tip = 1 - prim * 0.6                                     # light sawtooth along the feather tips
    wing = mix(wing, CRM, smooth(v - (0.86 + 0.07 * zig), 0, 0.02) * 0.65 * tip)
    wing = mix(wing, DARK, smooth(v, 0.97, 1.0) * 0.4)
    tail = fill(OCH, N, rng, 0.02)
    for c0 in (0.34, 0.62):
        tail = mix(tail, DARK, np.exp(-(((u - c0) / 0.06) ** 4)) * 0.85)
    tail = mix(tail, DARK, smooth(u, 0.9, 0.97) * 0.9)
    tail = mix(tail, BRZ, 0.45 * (1 - smooth(u, 0.0, 0.3)))
    return dict(body=body, neck=neck, wing=wing, tail=tail)


# ------------------------------------------------------------------ Hac: white, black neck with white nape stripe, black secondaries
def paint_hac(u, v, rng, N):
    W, K = (0.90, 0.90, 0.88), (0.05, 0.05, 0.06)
    body = fill(W, N, rng, 0.012)
    body = mix(body, (0.78, 0.78, 0.76), 0.5 * (1 - np.sin(np.pi * u) ** 2) * 0.6)
    neck = fill(K, N, rng, 0.008)
    edge = np.minimum(u, 1 - u)
    neck = mix(neck, W, np.exp(-(edge / 0.09) ** 2) * smooth(v, 0.12, 0.35) * 0.95)
    neck = mix(neck, W, smooth(0.2 - v, 0, 0.2))           # base of the neck merges into the white chest
    neck[v > 0.9] = np.array((0.07, 0.07, 0.08))
    wing = fill(W, N, rng, 0.012)
    sec = smooth(v, 0.40, 0.46) * (1 - smooth(u, 0.54, 0.58)) * smooth(u, 0.02, 0.1)
    wing = mix(wing, K, sec * 0.97)
    wing = mix(wing, (0.62, 0.62, 0.6), smooth(v, 0.94, 1.0) * 0.25 * (1 - sec))
    wing = mix(wing, (0.70, 0.70, 0.68), 0.12 * (np.sin(u * 2 * np.pi * 22) > 0.5) * (1 - sec))
    tail = fill(W, N, rng, 0.012)
    return dict(body=body, neck=neck, wing=wing, tail=tail)


# ------------------------------------------------------------------ Co: all white
def paint_co(u, v, rng, N):
    W = (0.91, 0.91, 0.89)
    body = mix(fill(W, N, rng, 0.012), (0.82, 0.82, 0.78), 0.4 * np.sin(np.pi * u) ** 2)
    neck = fill(W, N, rng, 0.01)
    neck = mix(neck, (0.80, 0.80, 0.76), 0.35 * (np.sin(u * 2 * np.pi * 12) > 0.6))
    wing = fill(W, N, rng, 0.012)
    wing = mix(wing, (0.72, 0.72, 0.70), 0.18 * (np.sin(u * 2 * np.pi * 20) > 0.5))
    wing = mix(wing, (0.70, 0.70, 0.68), smooth(v, 0.93, 1.0) * 0.3)
    tail = fill(W, N, rng, 0.01)
    return dict(body=body, neck=neck, wing=wing, tail=tail)


DARKC = (0.05, 0.05, 0.05)

SPECS = {
    "chimlac": dict(
        name="Chim Lạc", mesh="ChimLac", seed=11, paint=paint_chimlac,
        hz=0.40, bl=0.17, bw=0.07, bh=0.09, tilt=0.15,
        neck=[(0, 0), (-0.035, 0.10), (-0.02, 0.20), (0.05, 0.28), (0.11, 0.31)], rn=(0.036, 0.020),
        head=dict(r=(0.024, 0.042, 0.026), fwd=0.025, up=0.005),
        bill=dict(L=0.17, w0=0.015, h0=0.014, w1=0.003, h1=0.003, pitch=-8, tipfrac=0.3, curve=0.004), eye=0.0065,
        crest=[dict(x=0.0, y=-0.012, d=(0, -1, 0.35), L=0.13, w=0.02, droop=0.035),
               dict(x=-0.008, y=-0.002, d=(-0.25, -1, 0.3), L=0.105, w=0.018, droop=0.03),
               dict(x=0.008, y=-0.002, d=(0.25, -1, 0.3), L=0.105, w=0.018, droop=0.03)],
        HS=0.80, S=0.066, chord=0.75,
        tail=dict(n=7, L=0.30, spread=15, taper=0.45, slope=0.08, w0=0.02, w1=0.034, droop=0.035),
        leg=dict(lx=0.04, zk=0.22, r=0.0075, thigh=0.03, toe=0.07),
        col=dict(bill=(0.36, 0.26, 0.11), billtip=(0.14, 0.10, 0.06), cere=(0.55, 0.4, 0.15), eye=(0.65, 0.40, 0.04),
                 leg=(0.20, 0.14, 0.08), toe=(0.20, 0.14, 0.08), claw=DARKC),
        anim=dict(walk_T=1.1, swing=20, lift=40, bob=6, rootbob=0.008, idle_neck=2, flap_T=0.58, amp=0.9,
                  leg_fly=(-78, 6, 20), neck_fly=(-80, 25, 30, 10)),
    ),
    "hac": dict(
        name="Hạc", mesh="Hac", seed=23, paint=paint_hac,
        hz=0.72, bl=0.28, bw=0.11, bh=0.15, tilt=0.1,
        neck=[(0, 0), (-0.02, 0.17), (-0.01, 0.34), (0.03, 0.50), (0.08, 0.58)], rn=(0.050, 0.028),
        head=dict(r=(0.034, 0.060, 0.035), fwd=0.03, up=0.01),
        bill=dict(L=0.22, w0=0.021, h0=0.020, w1=0.004, h1=0.004, pitch=-8, tipfrac=0.15, curve=0.004), eye=0.009,
        crown=dict(y=-0.2, z=0.62, rx=0.75, ry=0.55, rz=0.5),
        HS=1.10, S=0.105, chord=0.855,
        tail=dict(n=9, L=0.22, spread=14, taper=0.3, slope=0.15, w0=0.02, w1=0.04, droop=0.08),
        leg=dict(lx=0.07, zk=0.40, r=0.011, thigh=0.045, toe=0.09),
        col=dict(bill=(0.62, 0.65, 0.40), billtip=(0.52, 0.54, 0.32), cere=(0.78, 0.06, 0.05), eye=(0.25, 0.12, 0.05),
                 leg=(0.12, 0.12, 0.13), toe=(0.12, 0.12, 0.13), claw=DARKC),
        anim=dict(walk_T=1.5, swing=18, lift=35, bob=7, rootbob=0.012, idle_neck=2, flap_T=0.95, amp=0.85,
                  leg_fly=(-80, 4, 25), neck_fly=(-75, 22, 28, 12)),
    ),
    "co": dict(
        name="Cò trắng", mesh="Co", seed=37, paint=paint_co,
        hz=0.50, bl=0.20, bw=0.075, bh=0.095, tilt=0.1,
        neck=[(0, 0), (-0.05, 0.09), (-0.06, 0.20), (0.0, 0.29), (0.10, 0.33)], rn=(0.034, 0.018),
        head=dict(r=(0.022, 0.040, 0.024), fwd=0.025, up=0.005),
        bill=dict(L=0.14, w0=0.014, h0=0.016, w1=0.003, h1=0.003, pitch=-10, tipfrac=0.22, curve=0.002), eye=0.006,
        plumes=[dict(x=-0.02, y=-0.06, d=(-0.05, -1, -0.08), L=0.38, w=0.012, droop=0.05, lift=0.03),
                dict(x=0.0, y=-0.04, d=(0, -1, -0.06), L=0.42, w=0.012, droop=0.05, lift=0.035),
                dict(x=0.02, y=-0.06, d=(0.05, -1, -0.08), L=0.38, w=0.012, droop=0.05, lift=0.03),
                dict(x=-0.01, y=0.0, d=(-0.03, -1, -0.05), L=0.34, w=0.011, droop=0.04, lift=0.03),
                dict(x=0.01, y=0.0, d=(0.03, -1, -0.05), L=0.34, w=0.011, droop=0.04, lift=0.03)],
        HS=0.75, S=0.07, chord=0.8,
        tail=dict(n=5, L=0.16, spread=12, taper=0.2, slope=0.12, w0=0.02, w1=0.03, droop=0.02),
        leg=dict(lx=0.035, zk=0.27, r=0.007, thigh=0.03, toe=0.085),
        col=dict(bill=(0.88, 0.70, 0.08), billtip=DARKC, cere=(0.8, 0.75, 0.15), eye=(0.9, 0.82, 0.15),
                 leg=(0.05, 0.05, 0.05), toe=(0.80, 0.65, 0.08), claw=DARKC),
        anim=dict(walk_T=1.3, swing=16, lift=40, bob=8, rootbob=0.01, idle_neck=3, flap_T=0.65, amp=0.9,
                  leg_fly=(-80, 3, 22), neck_fly=(-40, 55, -50, 0)),
    ),
}
