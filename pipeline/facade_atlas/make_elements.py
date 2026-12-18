"""Builds pipeline/facade_atlas/elements.json from the compact hand-picked table below (run: python -I make_elements.py).
Coordinates are in 'view' pixels = the photo scaled to 1500 px wide, exactly as drawn by review.py grid <ref>.
Row: (id, type, ref photo number, rect [x0,y0,x1,y1] OR quad [[TL],[TR],[BR],[BL]], extras)
extras: glass=[fx0,fy0,fx1,fy1] opening inside the element (fractions), lit=bool, blur=[[fx0,fy0,fx1,fy1],..], aspect=w/h override (oblique quads).
Resume rule: add rows here, rerun this script, then rectify.py and pack_atlas.py."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
G = [0.2, 0.1, 0.8, 0.9]
ROWS = [
 # photo 014
 ("wt014a", "window_tube", 14, [545, 648, 782, 830], dict(glass=G)),
 ("wt014b", "window_tube", 14, [650, 215, 815, 357], {}),
 ("d014", "door", 14, [838, 495, 962, 935], {}),
 ("sf014", "shopfront", 14, [1035, 508, 1215, 890], {}),
 # photo 019
 ("wf019a", "window_french", 19, [428, 497, 572, 787], {}),
 ("wf019b", "window_french", 19, [872, 500, 1018, 787], {}),
 ("d019u", "door", 19, [648, 520, 802, 758], {}),
 ("bal019", "balcony", 19, [345, 785, 1112, 935], {}),
 ("sf019a", "shopfront", 19, [393, 1192, 603, 1648], {}),
 ("sf019b", "shopfront", 19, [868, 1192, 1062, 1648], {}),
 ("d019", "door", 19, [648, 1195, 832, 1668], {}),
 ("wt019", "window_tube", 19, [18, 620, 282, 790], {}),
 # photo 018
 ("d018", "door", 18, [585, 1165, 808, 1655], {}),
 ("sf018", "shopfront", 18, [885, 1150, 1160, 1560], {}),
 ("d018b", "door", 18, [235, 1298, 382, 1665], {}),
 ("wt018v", "window_tube", 18, [258, 1065, 383, 1200], {}),
 # photo 026
 ("wt026a", "window_tube", 26, [0, 1075, 362, 1440], dict(glass=G)),
 ("wt026b", "window_tube", 26, [935, 1088, 1210, 1450], dict(glass=G)),
 ("d026a", "door", 26, [350, 1080, 500, 1700], {}),
 ("d026b", "door", 26, [780, 1085, 985, 1700], {}),
 # photo 022 / 025 / 028
 ("sf022", "shopfront", 22, [715, 495, 1105, 820], {}),
 ("d022", "door", 22, [1275, 505, 1435, 840], {}),
 ("sf025", "shopfront", 25, [915, 560, 1260, 845], {}),
 ("d025", "door", 25, [660, 560, 765, 850], {}),
 ("wt028a", "window_tube", 28, [765, 655, 860, 808], {}),
 ("wt028b", "window_tube", 28, [1105, 668, 1172, 785], {}),
 ("d028", "door", 28, [938, 655, 1040, 815], {}),
 # photo 034 / 035
 ("d034", "door", 34, [492, 805, 1050, 1850], {}),
 ("wt035", "window_tube", 35, [330, 620, 1255, 1780], {}),
 # photo 017 (oblique -> quads + aspect)
 ("d017", "door", 17, [[463, 1218], [625, 1235], [610, 1662], [442, 1650]], dict(aspect=0.43)),
 ("sf017", "shopfront", 17, [[700, 1235], [862, 1262], [862, 1592], [695, 1585]], dict(aspect=0.5)),
 # photo 021
 ("wt021a", "window_tube", 21, [655, 555, 803, 735], {}),
 ("wt021b", "window_tube", 21, [888, 600, 1010, 780], dict(glass=G)),
 ("d021a", "door", 21, [478, 1125, 712, 1705], {}),
 ("d021b", "door", 21, [285, 1250, 470, 1700], {}),
 # photo 036
 ("wt036a", "window_tube", 36, [662, 472, 888, 825], dict(glass=G)),
 ("wt036b", "window_tube", 36, [490, 420, 597, 790], {}),
 ("wt036c", "window_tube", 36, [962, 440, 1055, 830], {}),
 ("sf036a", "shopfront", 36, [415, 1300, 720, 1765], {}),
 ("sf036b", "shopfront", 36, [810, 1300, 1085, 1750], {}),
]
EXTRA = os.path.join(HERE, "elements_more.py")  # optional second table (ROWS2) so later picks do not need editing this file
if os.path.exists(EXTRA):
    ns = {}
    exec(open(EXTRA, encoding="utf8").read(), ns)
    ROWS += ns["ROWS2"]

def main():
    els = []
    for id_, typ, n, geo, ex in ROWS:
        e = {"id": id_, "type": typ, "ref": "%03d.jpg" % n}
        if isinstance(geo[0], list):
            e["pts"] = geo
        else:
            e["r"] = geo
        e.update(ex)
        els.append(e)
    json.dump({"note": "pts/r in 1500-px-wide view coords of the photo (see make_elements.py)", "elements": els},
              open(os.path.join(HERE, "elements.json"), "w", encoding="utf8"), indent=1)
    print(len(els), "elements")

if __name__ == "__main__":
    main()
