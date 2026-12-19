"""Material swatches for the facade atlas v2: small patches cut from the rectified photo cells (data/work/facade_atlas/cells/<cell>.png).
Used by pack_atlas.py. rect = [x0, y0, x1, y1] fractions of the whole rectified cell (margin included).
kind: what the 3D window units (pipeline/winunit.py) use it for. m = real-world width in metres that the full patch is meant to cover (uv scale).
smooth = blur px, flat = contrast kept (0..1) , gain = brightness factor, neutral = desaturate towards a plaster-like grey so a vertex colour can tint it (wall colour). size = output px (square-ish, keeps rect aspect)."""
SW = [
    dict(id="paint_green", kind="paint", cell="wt028a", rect=[0.22, 0.25, 0.78, 0.75], m=0.5),
    dict(id="paint_teal", kind="paint", cell="wt028b", rect=[0.22, 0.25, 0.78, 0.75], m=0.5),
    dict(id="paint_brown", kind="paint", cell="wt021a", rect=[0.06, 0.62, 0.40, 0.95], m=0.5),
    dict(id="paint_red", kind="paint", cell="wt035", rect=[0.18, 0.30, 0.48, 0.65], m=0.5),
    dict(id="louvre_teal", kind="louvre", cell="wf002a", rect=[0.18, 0.18, 0.82, 0.62], m=0.5),
    dict(id="louvre_dark", kind="louvre", cell="wf004a", rect=[0.14, 0.25, 0.86, 0.62], m=0.5),
    dict(id="louvre_wood", kind="louvre", cell="wt014b", rect=[0.55, 0.22, 0.95, 0.85], m=0.7),
    dict(id="louvre_red", kind="louvre", cell="d034", rect=[0.14, 0.34, 0.50, 0.60], m=0.4),
    dict(id="iron_black", kind="iron", cell="d021a", rect=[0.22, 0.30, 0.78, 0.55], m=0.4),
    dict(id="iron_rust", kind="iron", cell="wt019", rect=[0.04, 0.30, 0.30, 0.75], m=0.4),
    dict(id="plaster", kind="plaster", cell="wt014a", rect=[0.80, 0.04, 0.97, 0.36], m=0.8, neutral=0.75, smooth=3.0, flat=0.35),
    dict(id="interior_dark", kind="interior", cell="d019", rect=[0.30, 0.30, 0.80, 0.85], m=0.6),
    dict(id="interior_blind", kind="interior", cell="wt036a", rect=[0.12, 0.12, 0.88, 0.40], m=0.8, gain=0.6),
    dict(id="interior_panes", kind="interior", cell="wf004e", rect=[0.18, 0.2, 0.62, 0.7], m=0.8),
]
