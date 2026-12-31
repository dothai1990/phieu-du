"""Tòa Thượng thẩm / old Palais de Justice (node ToaThuongTham, OSM w704134579, 1906), south of the new Supreme Court
(iconic.toa_an). Run inside Blender: iconic.py BUILDERS['ToaThuongTham'] imports this lazily. Same kit and materials.

Refs (docs/research/landmarks.md "Tòa án Nhân dân Tối cao + Tòa thượng thẩm"): yellow render, white trim, ground floor on a
raised basement + one tall storey, white pilasters, grey slate mansard roofs, projecting central block on the Lý Thường Kiệt
(south) front with a giant column portico, a wide flight of steps and a triangular pediment; end pavilions with taller
mansard caps. The yellow block is also what shows between the columns of the new court's rotunda (gallery photo).
"""
import math

import iconic as I
from mathutils import Matrix


def toa_thuong_tham(k, pts):
    M = k.M
    H, top = I.facade(k, pts, dict(wall='yellow', floors=[(5.8, 'arch'), (5.6, 'rect')], shutter='shutter_g', bay=3.8, plinth=1.6,
                                   pilasters=True, roof=dict(type='mansard', mat='slate', h=4.0, inset=2.2)))
    F = I.front_edge(pts, (0.0, -1.0))           # Lý Thường Kiệt front (south)
    L = F[3]
    u = L / 2
    wu = min(24.0, L * 0.4)
    Fp = I.pavilion(k, F, u, wu, 4.0, H + 1.5, M['yellow'], M['trim'], 2)
    I.columns(k, F, u - wu / 2 + 1.5, u + wu / 2 - 1.5, 6, 4.9, 1.6, H - 1.6, r=0.42)
    k.obox(M['trim'], F, u, 4.4, H - 0.1, wu + 0.8, 1.4, 1.2)
    k.tent(M['slate'], F, u, -0.25, H + 1.5, wu + 0.4, 8.5, 4.2)
    k.panel(M['trim'], Fp, wu / 2, [(-wu / 2 - 0.2, H + 1.5), (wu / 2 + 0.2, H + 1.5), (0, H + 5.6)], 0.08)
    k.panel(M['yellow'], Fp, wu / 2, [(-wu / 2 + 1.2, H + 1.9), (wu / 2 - 1.2, H + 1.9), (0, H + 4.9)], 0.12)
    I.stairs(k, F, u, 4.0, wu - 3.0, 9)
    ang = math.atan2(F[1][1], F[1][0])
    for s in (0, 1):                             # end pavilions: taller truncated mansard caps
        c = I.P(F, 5.5 if s == 0 else L - 5.5, 0, -5.5)
        Mx = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(ang, 4, 'Z')
        hc = top - H + 1.5
        k.B.frustum(M['slate'], (0, 0, H + 0.25), 11.5, 11.5, 5.5, 5.5, hc, M=Mx)
        k.B.frustum(M['iron'], (0, 0, H + 0.2 + hc), 5.8, 5.8, 5.8, 5.8, 0.25, M=Mx)
