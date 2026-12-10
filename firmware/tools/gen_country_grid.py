# /// script
# requires-python = ">=3.10"
# dependencies = ["pyshp>=2.3", "numpy>=1.26"]
# ///
"""Generate firmware/lt_core/lt_country_grid.c: country raster + radio preset table (SPEC 6.4).

Input: Natural Earth 1:10m admin-0 countries, version 5.1.1 (public domain),
https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip

    uv run firmware/tools/gen_country_grid.py path/to/ne_10m_admin_0_countries.shp

Grid: Europe, lat 34..72, lon -25..45, cells of RES degrees. Each row is run-length
encoded as u16 words: country index (6 bits) << 10 | run length (10 bits). Index 0 is
"unknown" (sea, or a country without a known preset): the tracker keeps its last preset.

Presets: https://api.meshcore.nz/api/v1/config, suggested_radio_settings, read 2026-11-14.
Countries not listed there use "EU/UK (Narrow)" only when they are EU/EEA/UK/CH/microstates
(same 869.4-869.65 MHz rules). Everyone else (UA, BY, RU, TR, Balkans, ...) is unknown.
Regions (flood scope, 0.11.1): sk, cz, hu, nl, ch, at, de, pl from the community catalogues. Unknown region =
unscoped flood.
"""

import sys
from pathlib import Path

import numpy as np
import shapefile

LAT0, LAT1, LON0, LON1, RES = 34.0, 72.0, -25.0, 45.0, 0.05
COAST_CELLS = 1  # one cell (~5.5 km N-S, ~3.5 km E-W at 50 N) of sea around known coasts counts as that country; matches the 5 km halo of gen_subregion_grid.py
OTHER_LAND = 255

# name, freq MHz, bw kHz, sf, cr, path hash size (bytes)
PRESETS = [
    ("EU/UK (Narrow)", 869.618, 62.5, 8, 8, 1),
    ("Slovakia", 869.618, 62.5, 7, 5, 2),
    ("Hungary", 869.618, 62.5, 7, 5, 2),
    ("Czech Republic (Narrow)", 869.432, 62.5, 7, 5, 2),
    ("Netherlands", 869.618, 62.5, 7, 5, 1),
    ("Portugal 868", 869.618, 62.5, 7, 6, 1),
    ("Switzerland", 869.618, 62.5, 8, 8, 1),
]
P = {p[0]: i for i, p in enumerate(PRESETS)}

# ISO 3166 alpha-2, Natural Earth ADM0_A3, preset, region (None = unscoped)
EU_NARROW = """FR FRA IT ITA ES ESP BE BEL LU LUX DK DNK SE SWE NO NOR FI FIN
IE IRL GB GBR SI SVN HR HRV RO ROU BG BGR GR GRC EE EST LV LVA LT LTU IS ISL LI LIE MT MLT
CY CYP MC MCO SM SMR VA VAT AD AND""".split()
COUNTRIES = [
    ("SK", "SVK", P["Slovakia"], "sk"),
    ("HU", "HUN", P["Hungary"], "hu"),          # 0.11.1: meshcore.hu, one flat region
    ("CZ", "CZE", P["Czech Republic (Narrow)"], "cz"),
    ("NL", "NLD", P["Netherlands"], "nl"),      # 0.11.1: settings.dutchmeshcore.nl
    ("PT", "PRT", P["Portugal 868"], None),
    ("CH", "CHE", P["Switzerland"], "ch"),      # 0.11.1: meshcore.ch (repeaters deny unscoped floods)
    ("AT", "AUT", P["EU/UK (Narrow)"], "at"),   # 0.11.1: meshcore.at
    ("DE", "DEU", P["EU/UK (Narrow)"], "de"),   # 0.11.1: meshcore-de.fyi
    ("PL", "POL", P["EU/UK (Narrow)"], "pl"),   # 0.11.1: meshcorepolska.org, diver.net.pl, mcwlkp.pl
] + [(EU_NARROW[i], EU_NARROW[i + 1], P["EU/UK (Narrow)"], None) for i in range(0, len(EU_NARROW), 2)]
assert len(COUNTRIES) < 63


def rings_of(shape):
    pts = shape.points
    parts = list(shape.parts) + [len(pts)]
    for a, b in zip(parts, parts[1:]):
        yield np.asarray(pts[a:b], dtype=np.float64)

# Islands missing from Natural Earth 1:10m: (ISO, lat, lon). Their cell becomes that country's land before
# the outline pass (only if no polygon centre holds it).
EXTRA_ISLANDS = [
    ("DE", 53.9220, 8.4960),  # Neuwerk (Hamburg), 9 km off Cuxhaven
]


def rank_of_idx():
    """Tie order of country indices: by ISO code; other land last."""
    order = sorted(range(len(COUNTRIES)), key=lambda i: COUNTRIES[i][0])
    rank = np.full(256, 255, dtype=np.int64)
    for r, i in enumerate(order):
        rank[i + 1] = r
    return rank


def segments_short(outlines, max_len):
    """All outline edges as (idx, x0, y0, x1, y1), split so no piece is longer than max_len (each piece
    then spans at most 2 x 2 cells; the union of the pieces is the edge, so nothing is lost)."""
    out = []
    for idx, x0, y0, x1, y1 in outlines:
        k = np.maximum(1, np.ceil(np.hypot(x1 - x0, y1 - y0) / max_len)).astype(int)
        j = np.concatenate([np.arange(n) for n in k])
        e = np.repeat(np.arange(len(x0)), k)
        kk = k[e]
        t0, t1 = j / kk, (j + 1) / kk
        dx, dy = x1[e] - x0[e], y1[e] - y0[e]
        out.append(np.column_stack([np.full(len(e), idx, dtype=np.float64), x0[e] + t0 * dx, y0[e] + t0 * dy,
                                    x0[e] + t1 * dx, y0[e] + t1 * dy]))
    s = np.concatenate(out)
    keep = (np.maximum(s[:, 1], s[:, 3]) >= LON0) & (np.minimum(s[:, 1], s[:, 3]) <= LON1) & \
           (np.maximum(s[:, 2], s[:, 4]) >= LAT0) & (np.minimum(s[:, 2], s[:, 4]) <= LAT1)
    return s[keep]


def seg_hits_rect(x0, y0, x1, y1, rx0, ry0, rx1, ry1):
    """Liang-Barsky: does the segment touch the closed rectangle? (vectorised)"""
    dx, dy = x1 - x0, y1 - y0
    lo, hi = np.zeros(len(x0)), np.ones(len(x0))
    ok = np.ones(len(x0), dtype=bool)
    for p, q in ((-dx, x0 - rx0), (dx, rx1 - x0), (-dy, y0 - ry0), (dy, ry1 - y0)):
        par = p == 0
        ok &= ~(par & (q < 0))
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where(par, 0.0, q / np.where(par, 1.0, p))
        lo = np.where(~par & (p < 0), np.maximum(lo, t), lo)
        hi = np.where(~par & (p > 0), np.minimum(hi, t), hi)
    return ok & (lo <= hi)


def seg_dist(x0, y0, x1, y1, px, py):
    """Distance from (px, py) to the segment, longitude scaled by cos(latitude) (vectorised)."""
    k = np.cos(np.radians(py))
    ax, ay, bx, by = (x0 - px) * k, y0 - py, (x1 - px) * k, y1 - py
    vx, vy = bx - ax, by - ay
    vv = vx * vx + vy * vy
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.clip(np.where(vv > 0, -(ax * vx + ay * vy) / np.where(vv > 0, vv, 1.0), 0.0), 0.0, 1.0)
    return np.hypot(ax + t * vx, ay + t * vy)


def _pairs(grid, seg, offsets, hit):
    """(cell, idx, distance from the cell centre) for every piece and every empty cell at the given offsets
    from the piece's lower-left cell; hit=True keeps only cells the piece touches."""
    nrows, ncols = grid.shape
    idx = seg[:, 0].astype(np.int64)
    x0, y0, x1, y1 = seg[:, 1], seg[:, 2], seg[:, 3], seg[:, 4]
    r0 = np.floor((np.minimum(y0, y1) - LAT0) / RES).astype(np.int64)
    c0 = np.floor((np.minimum(x0, x1) - LON0) / RES).astype(np.int64)
    cells, ids, dist = [], [], []
    for dr in offsets:
        for dc in offsets:
            r, c = r0 + dr, c0 + dc
            m = (r >= 0) & (r < nrows) & (c >= 0) & (c < ncols)
            m[m] &= grid[r[m], c[m]] == 0
            if hit:
                rx0, ry0 = LON0 + c * RES, LAT0 + r * RES
                m &= seg_hits_rect(x0, y0, x1, y1, rx0, ry0, rx0 + RES, ry0 + RES)
            cx, cy = LON0 + (c[m] + 0.5) * RES, LAT0 + (r[m] + 0.5) * RES
            cells.append(r[m] * ncols + c[m])
            ids.append(idx[m])
            dist.append(seg_dist(x0[m], y0[m], x1[m], y1[m], cx, cy))
    return np.concatenate(cells), np.concatenate(ids), np.concatenate(dist)


def _pick(cells, ids, dist, rank):
    """Per cell the candidate with the smallest distance, then the lowest rank (country code)."""
    o = np.lexsort((rank[ids], dist, cells))
    cells, ids = cells[o], ids[o]
    first = np.ones(len(cells), dtype=bool)
    first[1:] = cells[1:] != cells[:-1]
    return cells[first], ids[first]


def outline_pass(grid, seg, rank):
    cells, ids, dist = _pairs(grid, seg, (0, 1), True)
    cells, ids = _pick(cells, ids, dist, rank)
    g = grid.copy()
    g.flat[cells] = ids
    return g


def coastal_pass(grid, seg, rank):
    nrows, ncols = grid.shape
    known = (grid != 0) & (grid != OTHER_LAND)
    cand_c, cand_i = [], []
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        r, c = np.nonzero(grid == 0)
        rr, cc = r + dr, c + dc
        m = (rr >= 0) & (rr < nrows) & (cc >= 0) & (cc < ncols)
        r, c, rr, cc = r[m], c[m], rr[m], cc[m]
        m = known[rr, cc]
        cand_c.append(r[m] * ncols + c[m])
        cand_i.append(grid[rr[m], cc[m]].astype(np.int64))
    cand_c, cand_i = np.concatenate(cand_c), np.concatenate(cand_i)
    # the nearest stretch of each country's outline within a cell of the sea cell
    pc, pi, pd = _pairs(grid, seg, (-1, 0, 1, 2), False)
    key = pc * 256 + pi
    o = np.lexsort((pd, key))
    key, pd = key[o], pd[o]
    first = np.ones(len(key), dtype=bool)
    first[1:] = key[1:] != key[:-1]
    key, pd = key[first], pd[first]
    ck = cand_c * 256 + cand_i
    pos = np.searchsorted(key, ck)
    pos = np.minimum(pos, len(key) - 1)
    d = np.where(key[pos] == ck, pd[pos], np.inf)
    cells, ids = _pick(cand_c, cand_i, d, rank)
    g = grid.copy()
    g.flat[cells] = ids
    return g


def write_test_cells(dst, grid, centre, ncols):
    """For region_test.c: the DE and NL cells whose centre is not on that country's land (sea and coast
    cells from the outline and coastal passes), so its coverage check can tell land from water."""
    out = ["/* Generated by firmware/tools/gen_country_grid.py; do not edit. DE and NL cells of",
           " * lt_country_grid whose centre is not on the country's land (r * cols + c, sorted). */",
           "#pragma once", "#include <stdint.h>", ""]
    for iso in ("DE", "NL"):
        idx = next(i + 1 for i, c in enumerate(COUNTRIES) if c[0] == iso)
        cells = np.flatnonzero((grid == idx) & (centre != idx))
        out.append(f"static const uint32_t SEA_CELLS_{iso}[{len(cells)}] = {{")
        for i in range(0, len(cells), 10):
            out.append("\t" + ", ".join(str(int(v)) for v in cells[i:i + 10]) + ",")
        out.append("};")
    dst.write_text("\n".join(out) + "\n")


def main(shp_path):
    reader = shapefile.Reader(shp_path)
    fields = [f[0] for f in reader.fields[1:]]
    ia3 = fields.index("ADM0_A3")
    by_a3 = {c[1]: i + 1 for i, c in enumerate(COUNTRIES)}

    nrows = round((LAT1 - LAT0) / RES)
    ncols = round((LON1 - LON0) / RES)
    grid = np.zeros((nrows, ncols), dtype=np.uint8)
    xs = LON0 + (np.arange(ncols) + 0.5) * RES
    found = set()
    outlines = []  # (idx, x0, y0, x1, y1) of every polygon, for the boundary pass

    for sr in reader.iterShapeRecords():
        idx = by_a3.get(sr.record[ia3], OTHER_LAND)
        bb = sr.shape.bbox
        if bb[2] < LON0 or bb[0] > LON1 or bb[3] < LAT0 or bb[1] > LAT1:
            continue
        if idx != OTHER_LAND:
            found.add(sr.record[ia3])
        edges = []
        for ring in rings_of(sr.shape):
            edges.append(np.column_stack([ring[:-1], ring[1:]]))  # x0 y0 x1 y1
        e = np.concatenate(edges)
        x0, y0, x1, y1 = e.T
        outlines.append((idx, x0, y0, x1, y1))
        for r in range(nrows):
            y = LAT0 + (r + 0.5) * RES
            m = (y0 <= y) != (y1 <= y)
            if not m.any():
                continue
            t = (y - y0[m]) / (y1[m] - y0[m])
            cx = np.sort(x0[m] + t * (x1[m] - x0[m]))
            for a, b in zip(cx[0::2], cx[1::2]):
                sel = (xs >= a) & (xs < b)
                grid[r, sel] = idx

    # Cells whose centre is in no polygon (sea, or a small island between centres) are decided from the
    # outlines, deterministically (0.11.2):
    #  1. outline pass: a cell that an outline crosses (exact segment/cell-rectangle intersection, edges
    #     on the cell's border count) belongs to the polygon whose outline comes nearest to the cell's
    #     centre, ties by country code. Small islands hold no cell centre (Borkum, Juist, Helgoland,
    #     the Wadden islands) and would otherwise get the neighbour's coastal spill.
    #  2. coastal spill: a sea cell next to a known country's cell (4-neighbours) takes the neighbour
    #     whose coastline is nearest to the cell's centre, ties by country code; never other land.
    # Distances in a local metric (longitude scaled by cos(latitude)).
    for iso, la, lo in EXTRA_ISLANDS:
        r, c = int((la - LAT0) // RES), int((lo - LON0) // RES)
        if grid[r, c] == 0:
            grid[r, c] = next(i + 1 for i, cc in enumerate(COUNTRIES) if cc[0] == iso)
    centre = grid.copy()
    seg = segments_short(outlines, RES / 2)
    rank = rank_of_idx()
    grid = outline_pass(grid, seg, rank)
    for _ in range(COAST_CELLS):
        grid = coastal_pass(grid, seg, rank)
    grid[grid == OTHER_LAND] = 0

    missing = {c[1] for c in COUNTRIES} - found
    if missing:
        print("warning: not found in the grid:", sorted(missing), file=sys.stderr)

    words, offsets = [], []
    for r in range(nrows):
        offsets.append(len(words))
        row = grid[r]
        i = 0
        while i < ncols:
            j = i
            while j < ncols and row[j] == row[i] and j - i < 1023:
                j += 1
            words.append((int(row[i]) << 10) | (j - i))
            i = j
    offsets.append(len(words))
    assert len(words) < 65536

    out = [
        "/* Generated by firmware/tools/gen_country_grid.py from Natural Earth 1:10m admin-0",
        " * (public domain) and the MeshCore suggested radio settings (api.meshcore.nz, 2026-11-14).",
        " * Do not edit; regenerate. */",
        '#include "lt_region.h"',
        "",
        f"const lt_grid_t lt_country_grid = {{{LAT0 * 1e7:.0f}, {LON0 * 1e7:.0f}, {RES * 1e7:.0f}, {nrows}, {ncols}}};",
        "",
        "const lt_preset_t lt_presets[] = {",
    ]
    for name, f, bw, sf, cr, hs in PRESETS:
        out.append(f'\t{{"{name}", {f:.3f}f, {bw}f, {sf}, {cr}, {hs}}},')
    out += ["};", f"const size_t lt_preset_count = {len(PRESETS)};", "",
            "/* index 0 = unknown */", "const lt_country_t lt_countries[] = {", '\t{"??", -1, NULL},']
    for iso, a3, p, scope in COUNTRIES:
        s = f'"{scope}"' if scope else "NULL"
        out.append(f'\t{{"{iso}", {p}, {s}}},')
    out += ["};", f"const size_t lt_country_count = {len(COUNTRIES) + 1};", ""]
    out.append(f"const uint16_t lt_grid_rows[{len(offsets)}] = {{")
    for i in range(0, len(offsets), 16):
        out.append("\t" + ", ".join(str(v) for v in offsets[i:i + 16]) + ",")
    out.append("};")
    out.append(f"const uint16_t lt_grid_runs[{len(words)}] = {{")
    for i in range(0, len(words), 12):
        out.append("\t" + ", ".join(f"0x{v:04x}" for v in words[i:i + 12]) + ",")
    out.append("};")

    dst = Path(__file__).resolve().parents[1] / "lt_core" / "lt_country_grid.c"
    dst.write_text("\n".join(out) + "\n")
    write_test_cells(dst.parent / "test" / "country_sea_cells.h", grid, centre, ncols)
    print(f"{dst}: {nrows}x{ncols} cells, {len(words)} runs, "
          f"{2 * (len(words) + len(offsets))} B of grid data", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
