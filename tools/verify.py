"""Check the B4 release against its electrical, purchasing and fabrication records."""

import csv
import json
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
FAB = ROOT / "fabrication"
EDA = ROOT / "electronics"
CHECKS = ROOT / "checks"
UPDATES = {
    "LED1": ("C72038", "C125100"),
    **{f"U{i}": ("C2863322", "C2862895") for i in range(2, 6)},
}


def read_json(path):
    return json.loads(path.read_bytes())


def by_reference(path):
    values = read_json(path)["components"].values()
    result = {part["props"]["Designator"]: part for part in values}
    assert len(values) == len(result) == 83, path
    return result


def pins(parts):
    return {
        (ref, pin): line["net"]
        for ref, part in parts.items()
        for pin, line in part["pinInfoMap"].items()
    }


def table(name):
    book = load_workbook(FAB / f"MiniLink-4C_{name}.xlsx", read_only=True)
    try:
        rows = book.active.values
        columns = next(rows)
        return [dict(zip(columns, row)) for row in rows]
    finally:
        book.close()


def check_parts():
    schematic = by_reference(EDA / "schematic.enet")
    board = by_reference(EDA / "pcb.enet")
    assert pins(board) == pins(schematic) and len(pins(board)) == 368
    bom, cpl = table("BOM"), table("CPL")
    assert len(bom) == len({r["Supplier Part"] for r in bom}) == 30
    per_part = {}
    for row in bom:
        refs = row["Designator"].split(",")
        assert len(refs) == row["Quantity"]
        for ref in refs:
            assert ref not in per_part, ref
            per_part[ref] = row
    assert len(cpl) == len(per_part) == 83
    assert {row["Designator"] for row in cpl} == set(per_part) == set(board)
    for row in cpl:
        ref = row["Designator"]
        item = per_part[ref]
        original = board[ref]["props"]["Supplier Part"]
        ordered = item["Supplier Part"]
        assert (original, ordered) == UPDATES.get(ref, (original, original)), ref
        assert row["Layer"] == "T" and row["Footprint"] == item["Footprint"], ref
        assert row["Device"].removesuffix("_" + ordered) == item["Manufacturer Part"], (
            ref
        )
    assert {ref for ref, r in per_part.items() if r["Supplier Part"] == "C165948"} == {
        f"J{i}" for i in range(1, 7)
    }
    print("83 top placements, 30 BOM lines, 368 pin mappings, 6 USB-C connectors")
    with (ROOT / "docs/components.csv").open(encoding="utf-8-sig", newline="") as f:
        quote = list(csv.DictReader(f))
    assert len(quote) == len(bom)
    for price, item in zip(quote, bom):
        assert price["位号"] == item["Designator"]
        assert price["嘉立创编号"] == item["Supplier Part"]
        assert int(price["2板用量"]) == 2 * item["Quantity"]
        assert int(price["页面备料数"]) >= int(price["2板用量"])
    assert sum(Decimal(r["金额（元）"]) for r in quote) == Decimal("208.64")
    print("Component quote matches the fabrication BOM for two boards")


def check_files():
    with ZipFile(EDA / "MiniLink-4C-B4.epro2") as z:
        assert z.testzip() is None
        assert json.loads(z.read("project2.json"))["title"] == "MiniLink-4C-B4"
    with ZipFile(FAB / "MiniLink-4C_Gerber.zip") as z:
        assert z.testzip() is None
        extensions = [Path(name).suffix for name in z.namelist()]
        for layer in [".GTL", ".G1", ".G2", ".GBL", ".GKO", ".GTP"]:
            assert extensions.count(layer) == 1, layer
        assert extensions.count(".DRL") == 3
    assert read_json(CHECKS / "erc.json") == []
    drc = read_json(CHECKS / "drc.json")
    assert drc["state"] == "passed" and drc["totalCount"] == 0
    assert read_json(CHECKS / "unrouted.json")["total"] == 0
    lengths = read_json(CHECKS / "lengths-mm.json")
    pairs = [("UP", "UM")] + [(f"DP{i}", f"DM{i}") for i in range(1, 5)]
    delta = max(abs(lengths[p] - lengths[m]) for p, m in pairs)
    assert delta < 0.2130
    print(
        f"B4 archives OK. Saved ERC, DRC and unrouted counts zero. Max pair delta {delta:.4f} mm."
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks.")
    check_parts()
    check_files()
