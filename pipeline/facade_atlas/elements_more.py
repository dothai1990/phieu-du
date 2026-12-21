# second table of hand-picked elements (same row format as make_elements.ROWS). Coordinates: 1500-px-wide view of the photo.
G = [0.2, 0.1, 0.8, 0.9]
ROWS2 = [
 # photo 002 (frontal French public building, green louvred windows, ochre surround)
 ("wf002a", "window_french", 2, [270, 510, 336, 598], {}),
 ("wf002b", "window_french", 2, [388, 508, 458, 598], {}),
 ("wf002c", "window_french", 2, [507, 507, 582, 598], {}),
 ("wf002d", "window_french", 2, [943, 503, 1018, 592], {}),
 ("wf002e", "window_french", 2, [1067, 502, 1143, 592], {}),
 ("wf002h", "window_french", 2, [505, 676, 578, 768], {}),
 ("wf002i", "window_french", 2, [952, 672, 1020, 768], {}),
 # photo 004 (oblique French building)
 ("wf004a", "window_french", 4, [[944, 622], [1010, 614], [1010, 768], [944, 764]], dict(aspect=0.45)),
 ("wf004c", "window_french", 4, [948, 423, 992, 546], {}),
 ("wf004d", "window_french", 4, [1062, 402, 1098, 530], {}),
 ("wf004e", "window_french", 4, [1168, 397, 1243, 527], dict(glass=[0.25, 0.1, 0.65, 0.9])),
]

# ---- 2026-12-21 round 2 (photos 060-072). View coords = 1500-px-wide photo. City per photo: refs.json "city" field -> pack_atlas copies it to meta.
# 060-065 = Ji-Elle "Immeuble a Hanoi" (Hoan Kiem, Hang Bong / Hang But / Bat Su area), 066-072 = Hoi An shophouses (Vietnam, 2nd choice).
ROWS2 += [
 # 062 aluminium bay windows, tube house, Hanoi
 ("wm062d", "window_modern", 62, [920, 625, 1050, 765], {}),
 ("wm062g", "window_modern", 62, [545, 1165, 935, 1595], {}),
 ("wm062h", "window_modern", 62, [585, 790, 895, 1015], {}),
 # 060
 ("wm060a", "window_modern", 60, [[48, 462], [415, 462], [395, 568], [28, 568]], {}),
 ("wm060b", "window_modern", 60, [[34, 790], [300, 790], [290, 945], [26, 945]], {}),
 ("wm060c", "window_modern", 60, [255, 282, 525, 345], {}),
 ("wm060d", "window_modern", 60, [[48, 1205], [230, 1205], [205, 1470], [22, 1470]], {}),
 ("wm060e", "window_modern", 60, [622, 240, 1022, 292], {}),
 ("bal060a", "balcony", 60, [570, 560, 1090, 625], {}),
 ("bal060b", "balcony", 60, [645, 960, 1175, 1075], {}),
 # 061
 ("bal061b", "balcony", 61, [20, 1468, 555, 1648], {}),
 ("bal061d", "balcony", 61, [815, 740, 1500, 880], {}),
 # 063
 ("bal063a", "balcony", 63, [585, 672, 1040, 765], {}),
 ("bal063b", "balcony", 63, [580, 1050, 1115, 1185], {}),
 ("d063a", "door", 63, [650, 948, 852, 1175], {}),
 ("wf063b", "window_french", 63, [895, 940, 1025, 1170], {}),
 ("wt063c", "window_tube", 63, [410, 1425, 1115, 1735], {}),
 # 064
 ("bal064a", "balcony", 64, [545, 1075, 735, 1180], {}),
 ("bal064b", "balcony", 64, [510, 1550, 850, 1680], {}),
 ("d064a", "door", 64, [505, 1320, 825, 1545], {}),
 ("wt064b", "window_tube", 64, [520, 690, 760, 845], {}),
 # 065
 ("wf065a", "window_french", 65, [1105, 925, 1310, 1175], {}),
 ("wf065d", "window_french", 65, [1100, 515, 1260, 690], {}),
 # 067 Hoi An
 ("wt067a", "window_tube", 67, [192, 505, 398, 672], {}),
 ("wt067b", "window_tube", 67, [260, 170, 395, 355], {}),
 ("wt067c", "window_tube", 67, [650, 272, 885, 390], {}),
 ("wf067d", "window_french", 67, [1095, 505, 1232, 672], {}),
 ("wf067e", "window_french", 67, [1098, 195, 1235, 360], {}),
 ("d067", "door", 67, [590, 583, 910, 812], dict(blur=[[0.72, 0.45, 1.0, 0.78]])),
 # 068 Hoi An
 ("wf068a", "window_french", 68, [303, 315, 386, 438], {}),
 ("wf068b", "window_french", 68, [458, 315, 525, 435], {}),
 ("wf068c", "window_french", 68, [578, 315, 646, 433], {}),
 ("wf068e", "window_french", 68, [853, 315, 932, 430], {}),
 ("wf068g", "window_french", 68, [567, 585, 658, 712], {}),
 ("wf068h", "window_french", 68, [718, 585, 800, 712], {}),
 ("d068", "door", 68, [835, 583, 940, 780], {}),
 # 070 Hoi An
 ("wt070c", "window_tube", 70, [138, 228, 235, 320], {}),
 ("wt070d", "window_tube", 70, [405, 228, 482, 318], {}),
 # 072 Hoi An
 ("wt072a", "window_tube", 72, [470, 235, 660, 412], dict(blur=[[0.3, 0.7, 0.95, 1.0]])),
 ("wt072b", "window_tube", 72, [710, 238, 835, 410], dict(blur=[[0.2, 0.7, 0.95, 1.0]])),
 ("wt072c", "window_tube", 72, [890, 235, 1065, 410], dict(blur=[[0.3, 0.7, 0.8, 1.0]])),
 ("d072", "door", 72, [705, 610, 838, 900], {}),
 ("sf072a", "shopfront", 72, [515, 615, 665, 845], dict(blur=[[0.0, 0.0, 1.0, 0.2], [0.2, 0.55, 0.85, 0.95]])),
 ("sf072b", "shopfront", 72, [880, 615, 1025, 845], dict(blur=[[0.0, 0.0, 1.0, 0.2], [0.2, 0.55, 0.85, 0.95]])),
 # shopfronts (Hoi An; no readable text: signs outside the rect or blurred)
 ("sf069a", "shopfront", 69, [785, 585, 1005, 820], {}),
 ("sf069b", "shopfront", 69, [1085, 585, 1300, 885], {}),
 ("sf070a", "shopfront", 70, [1005, 452, 1190, 650], {}),
 ("sf068a", "shopfront", 68, [275, 575, 410, 790], {}),
]
