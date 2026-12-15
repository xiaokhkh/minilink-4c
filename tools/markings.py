"""Build and audit the two print films, in millimetres from the exterior."""

from pathlib import Path
from xml.etree import ElementTree as ET

import ezdxf
from ezdxf import zoom
from shapely import affinity as aft
from shapely import get_parts, union_all
from shapely.geometry import GeometryCollection, LineString, Point, Polygon, box

P = Path(__file__).resolve().parents[1] / "build/print"
F = [17.55 + 24 * i for i in range(4)]
R = [107.10 - 4.55 - q for q in (52.81, 13)]
Z = 7.70
W = 107.10
H = 17.20
INK = "#474c51"


def move(g, x=0, y=0):
    return aft.translate(g, x, y)


def center(g, x=0, y=0):
    a, b, c, d = g.bounds
    return move(g, x - (a + c) * 0.5, y - (b + d) * 0.5)


def dot(x, y, r):
    return Point(x, y).buffer(r, quad_segs=22)


def seg(x1, y1, x2, y2, d=0.35):
    return LineString([(x1, y1), (x2, y2)]).buffer(d / 2, quad_segs=20)


def rr(w, h, r, x=0, y=0):
    r = min(w * 0.49999, h * 0.49999, r)
    return box(x - w / 2 + r, y - h / 2 + r, x + w / 2 - r, y + h / 2 - r).buffer(
        r, quad_segs=20
    )


def plug():
    # top two round pins, shoulders and cable
    g = (
        rr(2.76, 2.54, 1.12)
        .intersection(box(-1.6, -1.4, 1.6, 0.67))
        .difference(rr(1.99, 1.77, 0.735).intersection(box(-1.3, -1.4, 1.3, 0.28)))
    )
    g = union_all(
        [
            g,
            seg(-1.27, 0.475, 1.27, 0.475, 0.39),
            seg(-0.655, 0.54, -0.655, 1.48, 0.39),
            seg(0.655, 0.54, 0.655, 1.48, 0.39),
            seg(0, -1.09, 0, -1.53, 0.39),
        ]
    )
    return center(g)


def svgpath(g):
    return " ".join(
        "M" + " ".join(f"{x:.5f},{y:.5f}" for x, y in list(r.coords)[:-1]) + "Z"
        for a in get_parts(g)
        for r in [a.exterior, *a.interiors]
    )


def svg(g, fill=INK):
    return f'<path fill="{fill}" fill-rule="evenodd" d="{svgpath(g)}"/>'


def laptop():
    g = rr(3.78, 2.63, 0.47, 0, 0.2).difference(rr(3.10, 1.95, 0.13, 0, 0.2))
    base = union_all(
        [seg(-2.18, -1.035, 2.18, -1.035, 0.38), seg(-1.9, -1.21, 1.9, -1.21, 0.35)]
    )
    return center(union_all([base, g]))


def series(i):
    x = 0
    elements = []
    for j in range(4):
        if j == i:
            width = 2.34
            elements.append(seg(x + 0.405, 0, x + width - 0.405, 0, 0.81))
        else:
            width = 0.68
            elements.append(dot(x + width / 2, 0, width / 2))
        x += width + 0.81
    return center(union_all(elements))


def active():
    return [series(i) for i in range(4)], [
        aft.scale(laptop(), 0.98, 0.94),
        aft.scale(plug(), 0.915, 0.85),
    ]


def export(centers, signs, name):
    doc = ezdxf.new("R2010", setup=True)
    doc.units = 4
    doc.header["$INSUNITS"] = 4
    ms = doc.modelspace()
    layer = "PRINT_474C51"
    aux = "GUIDE_NO_PRINT"
    doc.layers.add(layer, color=7)
    doc.layers.get(layer).rgb = (71, 76, 81)
    doc.layers.add(aux, color=8, plot=0)
    ref = {"layer": aux}

    def line(a, b, c, d):
        ms.add_line((a, b), (c, d), dxfattribs=ref)

    def note(x, y, txt, sz=1.5):
        ms.add_text(txt, height=sz, dxfattribs=ref).set_placement((x, y))

    def contour(coords, ly):
        e = ms.add_lwpolyline(list(coords)[:-1], close=True, dxfattribs={"layer": ly})
        if ly == layer:
            e.rgb = (71, 76, 81)

    # Graphic datum is the lower left corner of the projected upper cover when looking toward its outside face.
    hh = 8.175
    zc = Z - 3.225
    outline = box(0, 0, W, hh)
    for x in centers:
        outline = outline.difference(rr(10.26, 4.68, 1.58, x, 0))
    contour(outline.exterior.coords, aux)
    line(0, hh - 1.8, W, hh - 1.8)
    note(
        0,
        hh + 6.4,
        "B4   /   COVER   /   " + name.upper() + "   /   EXTERIOR VIEW   /   1:1 mm",
        1.8,
    )
    note(0, hh + 3.1, "ONLY PRINT SOLID INK ON PRINT_474C51   /   DO NOT MIRROR")
    note(0, -9.3, "107.10 x 8.175     X FROM LEFT EDGE     Y FROM SEAM     Y = 4.475")
    note(0, -12.7, "UPPER COVER SIDE WALL ONLY    /    KEEP TOP AND BASE BLANK")
    allps = []
    count = 0
    for x, s in zip(centers, signs):
        g = move(s, x, zc)
        allps.append(g)
        assert (
            g.bounds[1] - 2.58 > 0.4
            and hh - 1.8 - g.bounds[3] > 0.4
            and g.bounds[0] > 6.65
            and g.bounds[2] < 100.45
        )
        assert g.buffer(-0.1501).buffer(0.1501).symmetric_difference(g).area < 0.002
        line(x, -3.3, x, 1.7)
        note(x - 3.6, -5.55, f"{x:.2f}")
        for obj in get_parts(g):
            for e in [obj.exterior, *obj.interiors]:
                contour(e.coords, layer)
                count += 1
        print(
            name,
            round(x, 2),
            round(g.bounds[1] - 2.58, 3),
            round(hh - 1.8 - g.bounds[3], 3),
        )
    zoom.extents(ms, factor=1.10)
    dest = P / ("Cover-" + name + ".dxf")
    doc.saveas(dest)
    d = ezdxf.readfile(dest)
    assert not d.audit().errors and d.units == 4 and not d.layers.get(aux).dxf.plot
    paths = [v for v in d.modelspace() if v.dxf.layer == layer]
    assert len(paths) == count and all(v.closed for v in paths)
    q = GeometryCollection()
    for v in paths:
        q = q.symmetric_difference(Polygon(v.get_points("xy")))
    a = union_all(allps)
    assert a.symmetric_difference(q).area < 1e-7
    # Plain 1:1 film positives, no reference geometry.
    svgout = P / ("Cover-" + name + ".svg")
    svgout.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{hh}mm" viewBox="0 0 {W} {hh}"><title>Cover {name} / OUTSIDE</title><g transform="translate(0 {hh}) scale(1 -1)">'
        + svg(a)
        + "</g></svg>"
    )
    ET.parse(svgout)
    return a


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable film checks.")
    P.mkdir(parents=True, exist_ok=True)
    front, rear = active()
    export(F, front, "Front")
    export(R, rear, "Rear")
