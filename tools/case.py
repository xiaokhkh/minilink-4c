"""Rebuild B4 base, cover and assembly and check nominal clearances (mm)."""

import math
from pathlib import Path

import trimesh
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import (
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakePrism,
)
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.StlAPI import StlAPI_Writer
from OCP.TopAbs import TopAbs_EDGE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Iterator

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"


def children(shape):
    it = TopoDS_Iterator(shape)
    while it.More():
        yield it.Value()
        it.Next()


def bbox(e):
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(e, b)
    if b.IsVoid():
        return []
    return b.CornerMin().Coord() + b.CornerMax().Coord()


def vol(a):
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(a, p)
    return p.Mass()


def cut(a, b):
    return BRepAlgoAPI_Cut(a, b).Shape()


def add(a, b):
    return BRepAlgoAPI_Fuse(a, b).Shape()


def combine(*a):
    b = BRep_Builder()
    c = TopoDS_Compound()
    b.MakeCompound(c)
    for e in a:
        b.Add(c, e)
    return c


def edges(s, k=TopAbs_EDGE):
    it = TopExp_Explorer(s, k)
    while it.More():
        yield it.Current()
        it.Next()


def box(x, y, z, w, d, h):
    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), w, d, h).Shape()


def fillet(s, r, test):
    f = BRepFilletAPI_MakeFillet(s)
    for e in edges(s):
        if test(*bbox(e)):
            f.Add(r, TopoDS.Edge(e))
    return f.Shape()


def cyl(x, y, z, r, h):
    return BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h
    ).Shape()


def rr(x, y, z, w, d, h, r):
    return fillet(box(x, y, z, w, d, h), r, lambda x, y, z, X, Y, Z: Z - z > 0.1)


def wall(z, H, base):
    p = rr(-4.55, -1.22, z, 107.1, 72.44, H, 6.65)
    p = fillet(
        p,
        1.8,
        lambda x, y, t, X, Y, T: (
            abs(t - (z if base else z + H)) < 0.01 and T - t < 0.01
        ),
    )
    if base:
        p = cut(p, rr(-1.48, 0.18, -3.6, 100.96, 69.64, 6, 3.47))
        return cut(p, rr(-1.48, -0.32, -0.5, 100.96, 70.64, 8.5, 2.97))
    return cut(p, rr(-1.48, 0.79, 2.2, 100.96, 68.42, 7.1, 3.57))


def prism(coords, z, h):
    w = BRepBuilderAPI_MakePolygon()
    for x, y in coords:
        w.Add(gp_Pnt(float(x), float(y), z))
    w.Close()
    return BRepPrimAPI_MakePrism(
        BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(0, 0, h)
    ).Shape()


def plug(x, y):
    return fillet(
        box(x - 5.13, y, 0.885, 10.26, 6, 4.68),
        1.58,
        lambda x, y, z, X, Y, Z: Y - y > 1,
    )


def write(a, name):
    w = STEPControl_Writer()
    w.Transfer(a, STEPControl_AsIs)
    w.Write(name + ".step")


def export(a, name):
    solid = list(edges(a, TopAbs_SOLID))
    print(
        name, len(solid), BRepCheck_Analyzer(a).IsValid(), bbox(a), vol(a), flush=True
    )
    assert len(solid) == 1 and BRepCheck_Analyzer(a).IsValid()
    a = solid[0]
    write(a, name)
    BRepMesh_IncrementalMesh(a, 0.012, False, 0.11, False)
    w = StlAPI_Writer()
    w.ASCIIMode = False
    assert w.Write(a, name + ".stl")
    t = trimesh.load(name + ".stl")
    print(
        "mesh",
        t.is_volume,
        t.is_watertight,
        t.euler_number,
        len(t.faces),
        t.volume,
        flush=True,
    )
    assert t.is_watertight and t.is_volume and len(t.split()) == 1


mount = [(25, 4.4), (73, 4.4), (3.7, 66.3), (94.3, 66.3)]
ports = [(x, -4.5) for x in [13, 37, 61, 85]] + [(13, 68.5), (52.81, 68.5)]


def generate():
    (BUILD / "case").mkdir(parents=True, exist_ok=True)
    for base in [True, False]:
        z, H = (-5.8, 9.025) if base else (3.225, 8.175)
        p = wall(z, H, base)
        cuts = []
        for x, y in mount:
            if base:
                p = add(p, cyl(x, y, -4, 3.85, 4))
                cuts.extend([cyl(x, y, -7, 1.55, 9), cyl(x, y, -7, 2.77, 4.2)])
            else:
                p = add(p, cyl(x, y, 1.84, 3.35, 4.1))
                p = add(p, cyl(x, y, 5.4, 4.15, 4.3))
                # Side entry slot for a captive M2.5 nut
                pts = [(-2.75, 7), (2.75, 7), (2.75, -1.59), (0, -3.18), (-2.75, -1.59)]
                cuts.extend(
                    [
                        cyl(x, y, 1, 1.55, 8.8),
                        prism(
                            [(x + a, y + (b if y < 35 else -b)) for a, b in pts],
                            6.12,
                            2.52,
                        ),
                    ]
                )
        for x, y in ports:
            p = cut(p, plug(x, y))
        p = fillet(
            p,
            0.24,
            lambda x, y, z, X, Y, Z: (
                (abs(y + 1.22) < 0.01 or abs(y - 71.22) < 0.01)
                and Y - y < 0.01
                and z > 0.6
                and Z < 5.8
                and (Z - z > 0.1 or abs(z - 3.225) > 0.01)
            ),
        )
        for q in cuts:
            p = cut(p, q)
        name = "case/" + ("Base" if base else "Cover")
        export(p, str(BUILD / name))


def load(name):
    s = STEPControl_Reader()
    assert s.ReadFile(str(name))
    s.TransferRoots()
    return s.OneShape()


def check(a, b, name):
    t = BRepAlgoAPI_Common(a, b)
    assert t.IsDone()
    v = vol(t.Shape())
    print(name, "intersection mm3", round(v, 5), flush=True)
    assert abs(v) < 1e-5, name


def check_assembly():
    board = load(ROOT / "mechanical/MiniLink-4C-B4-PCBA.step")
    base = load(BUILD / "case/Base.step")
    cover = load(BUILD / "case/Cover.step")
    check(base, cover, "base / cover")
    parts = list(children(board))
    data = [(i, bbox(a)) for i, a in enumerate(parts)]
    for plane, k in [(base, "base"), (cover, "cover")]:
        check(plane, parts[0], k + " / PCB")
        for i, (x, y, z, u, v, w) in [(i, bb) for i, bb in data[1:] if bb]:
            test = box(x, y, z, u - x, v - y, w - z)
            t = BRepAlgoAPI_Common(plane, test)
            if abs(vol(t.Shape())) > 1e-6:
                check(plane, parts[i], k + f" / part {i}")
        print(k, "all fitted bodies passed", flush=True)
        fast = []
        for x, y in mount:
            a = cyl(x, y, -2.8, 1.25, 12)
            nut = prism(
                [
                    (
                        x + math.cos(i * math.pi / 3 + math.pi / 6) * 5 / math.sqrt(3),
                        y + math.sin(i * math.pi / 3 + math.pi / 6) * 5 / math.sqrt(3),
                    )
                    for i in range(6)
                ],
                6.12,
                2,
            )
            fast.extend([a, nut, cyl(x, y, -5.3, 2.25, 2.5)])
        check(plane, combine(*fast), k + " / 4 M2.5 screws and nuts")
        for x, y in ports:
            # 13.5 mm x 7.2 mm overmold with 1.5 mm corner radii
            mol = fillet(
                box(x - 6.75, -7.33 if y < 10 else 71.33, -0.375, 13.5, 6, 7.2),
                1.5,
                lambda x, y, z, X, Y, Z: Y - y > 1,
            )
            check(plane, mol, k + f" / plug {x} {y}")
    check(parts[0], combine(*fast), "PCB / screws")
    write(combine(board, base, cover), str(BUILD / "MiniLink-4C-B4-Assembly"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable geometry checks.")
    generate()
    check_assembly()
