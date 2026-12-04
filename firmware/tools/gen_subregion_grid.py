# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Generate firmware/lt_core/lt_subregion_grid.c: the regions inside a country (PROTOCOL.md 2.7).

One raster per home network. Each region is a MeshCore flood scope from the community's region
catalogue; districts have no scopes, so the tables hold kraje only.

Slovakia: the eight self-governing regions (kraje, sk-ba ... sk-ke). Input: geoBoundaries gbOpen SVK
ADM1 (from OpenStreetMap, ODbL 1.0), boundaryID SVK-ADM1-25762395 (OSM data of 2023-01-19).
Licence: the generated SK table is a Derivative Database of OpenStreetMap and is available under the
Open Database License 1.0 (this script and the input named above are the method, ODbL 4.6).

Czechia: the fourteen kraje with the codes of meshcore.cz (reference:regiony, cz-pha ... cz-msk).
Input: geoBoundaries gbOpen CZE ADM1 (Czech Office for Surveying, Mapping and Cadastre, CC BY 4.0),
boundaryID CZE-ADM1-73172107 (source data of 2023-01-19).

Both from geoBoundaries build 2026-11-02, snapshot
1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc
(https://www.geoboundaries.org/api/current/gbOpen/<ISO3>/ADM1/ -> gjDownloadURL). The script itself
is MIT. Attribution: THIRD_PARTY_NOTICES.md.

    uv run firmware/tools/gen_subregion_grid.py geoBoundaries-SVK-ADM1.geojson geoBoundaries-CZE-ADM1.geojson

Grid: cells of RES degrees (about 556 x 370 m). A cell takes the region that holds its centre. Cells
outside the country within HALO_M of it take the nearest region, so a fix the country raster (0.05
degree cells) still calls that country gets a region. Each row is run-length encoded as u16 words:
index (4 bits, 0 = none) << 12 | run length (12 bits).
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

RES = 0.005
HALO_M = 5000.0
# net, ISO3 of the input, (lat0, lat1, lon0, lon1), [(geoBoundaries shapeISO, MeshCore scope, macro or None)], source
NETS = [
    ("sk", "SVK", (47.65, 49.70, 16.75, 22.65), [
        ("SK-BL", "sk-ba", "sk-zapad"),  # Bratislavsky -> Zapadne Slovensko
        ("SK-TA", "sk-tt", "sk-zapad"),  # Trnavsky
        ("SK-TC", "sk-tn", "sk-zapad"),  # Trenciansky
        ("SK-NI", "sk-nr", "sk-zapad"),  # Nitriansky
        ("SK-ZI", "sk-za", "sk-stred"),  # Zilinsky -> Stredne Slovensko
        ("SK-BC", "sk-bb", "sk-stred"),  # Banskobystricky
        ("SK-PV", "sk-po", "sk-vychod"), # Presovsky -> Vychodne Slovensko
        ("SK-KI", "sk-ke", "sk-vychod"), # Kosicky
    ], "SVK-ADM1-25762395, OpenStreetMap, ODbL 1.0"),
    ("cz", "CZE", (48.50, 51.10, 12.00, 18.95), [
        ("CZ-10", "cz-pha", None),  # Hlavni mesto Praha
        ("CZ-20", "cz-stc", None),  # Stredocesky
        ("CZ-31", "cz-jhc", None),  # Jihocesky
        ("CZ-32", "cz-plz", None),  # Plzensky
        ("CZ-41", "cz-kvk", None),  # Karlovarsky
        ("CZ-42", "cz-ulk", None),  # Ustecky
        ("CZ-51", "cz-lbk", None),  # Liberecky
        ("CZ-52", "cz-hkk", None),  # Kralovehradecky
        ("CZ-53", "cz-pak", None),  # Pardubicky
        ("CZ-63", "cz-vys", None),  # Vysocina
        ("CZ-64", "cz-jmk", None),  # Jihomoravsky
        ("CZ-71", "cz-olk", None),  # Olomoucky
        ("CZ-72", "cz-zlk", None),  # Zlinsky
        ("CZ-80", "cz-msk", None),  # Moravskoslezsky
    ], "CZE-ADM1-73172107, Czech Office for Surveying, Mapping and Cadastre, CC BY 4.0"),
]
assert all(len(n[3]) < 16 for n in NETS)


def rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        for ring in poly:
            yield np.asarray(ring, dtype=np.float64)[:, :2]


def raster(path, net, bounds, scopes):
    LAT0, LAT1, LON0, LON1 = bounds
    gj = json.loads(Path(path).read_text())
    idx_of = {iso: i + 1 for i, (iso, _, _) in enumerate(scopes)}
    nrows = round((LAT1 - LAT0) / RES)
    ncols = round((LON1 - LON0) / RES)
    assert ncols < 4096
    grid = np.zeros((nrows, ncols), dtype=np.uint8)
    xs = LON0 + (np.arange(ncols) + 0.5) * RES
    found = set()

    for f in sorted(gj["features"], key=lambda f: f["properties"]["shapeISO"]):
        iso = f["properties"]["shapeISO"]
        if iso not in idx_of:
            sys.exit(f"{net}: unknown region {iso!r}")
        found.add(iso)
        e = np.concatenate([np.column_stack([r[:-1], r[1:]]) for r in rings(f["geometry"])])
        x0, y0, x1, y1 = e.T
        assert y0.min() > LAT0 and y0.max() < LAT1 and x0.min() > LON0 and x0.max() < LON1, f"{net}: bounds"
        for r in range(nrows):
            y = LAT0 + (r + 0.5) * RES
            m = (y0 <= y) != (y1 <= y)
            if not m.any():
                continue
            t = (y - y0[m]) / (y1[m] - y0[m])
            cx = np.sort(x0[m] + t * (x1[m] - x0[m]))
            for a, b in zip(cx[0::2], cx[1::2]):
                grid[r, (xs >= a) & (xs < b)] = idx_of[iso]
    missing = set(idx_of) - found
    if missing:
        sys.exit(f"{net}: missing regions: {sorted(missing)}")

    # the halo: outside cells near the country take the nearest region
    lat_m = RES * 111320.0
    lon_m = RES * 111320.0 * np.cos(np.radians((LAT0 + LAT1) / 2))
    dist, (ir, ic) = ndimage.distance_transform_edt(grid == 0, sampling=(lat_m, lon_m), return_indices=True)
    halo = (grid == 0) & (dist <= HALO_M)
    grid[halo] = grid[ir[halo], ic[halo]]

    words, offsets = [], []
    for r in range(nrows):
        offsets.append(len(words))
        row = grid[r]
        i = 0
        while i < ncols:
            j = i
            while j < ncols and row[j] == row[i] and j - i < 4095:
                j += 1
            words.append((int(row[i]) << 12) | (j - i))
            i = j
    offsets.append(len(words))
    assert len(words) < 65536
    return nrows, ncols, offsets, words


def main(paths):
    if len(paths) != len(NETS):
        sys.exit("give the geoBoundaries ADM1 files in this order: " + ", ".join(n[1] for n in NETS))
    out = [
        "/* Generated by firmware/tools/gen_subregion_grid.py from geoBoundaries gbOpen ADM1:",
    ]
    out += [f" * {n[0].upper()}: {n[4]}." for n in NETS]
    out += [
        " * The SK tables are a Derivative Database of OpenStreetMap, (c) OpenStreetMap contributors,",
        " * available under the Open Database License 1.0 (https://opendatacommons.org/licenses/odbl/1-0/).",
        " * The CZ tables are derived from data of the Czech Office for Surveying, Mapping and Cadastre",
        " * (CC BY 4.0). THIRD_PARTY_NOTICES.md. Do not edit; regenerate. */",
        '#include "lt_region.h"',
        "",
    ]
    entries, total = [], 0
    for path, (net, _, bounds, scopes, _src) in zip(paths, NETS):
        nrows, ncols, offsets, words = raster(path, net, bounds, scopes)
        total += 2 * (len(words) + len(offsets))
        out.append(f"static const char *const {net}_scopes[] = {{NULL, " + ", ".join(f'"{s}"' for _, s, _ in scopes) + "};")
        has_macros = any(m for _, _, m in scopes)
        if has_macros:
            out.append(f"static const char *const {net}_macros[] = {{NULL, " +
                       ", ".join(f'"{m}"' if m else "NULL" for _, _, m in scopes) + "};")
        out.append("")
        out.append(f"static const uint16_t {net}_rows[{len(offsets)}] = {{")
        for i in range(0, len(offsets), 16):
            out.append("\t" + ", ".join(str(v) for v in offsets[i:i + 16]) + ",")
        out.append("};")
        out.append(f"static const uint16_t {net}_runs[{len(words)}] = {{")
        for i in range(0, len(words), 12):
            out.append("\t" + ", ".join(f"0x{v:04x}" for v in words[i:i + 12]) + ",")
        out += ["};", ""]
        LAT0, _, LON0, _ = bounds
        macros_ref = f"{net}_macros" if has_macros else "NULL"
        entries.append(f'\t{{"{net}", {{{LAT0 * 1e7:.0f}, {LON0 * 1e7:.0f}, {RES * 1e7:.0f}, {nrows}, {ncols}}}, '
                       f"{net}_rows, {net}_runs, {net}_scopes, {macros_ref}, {len(scopes)}}},")
        print(f"{net}: {nrows}x{ncols} cells, {len(words)} runs, {2 * (len(words) + len(offsets))} B", file=sys.stderr)
    out += ["const lt_subgrid_t lt_subgrids[] = {"] + entries + ["};", f"const size_t lt_subgrid_count = {len(NETS)};", ""]
    dst = Path(__file__).resolve().parents[1] / "lt_core" / "lt_subregion_grid.c"
    dst.write_text("\n".join(out))
    print(f"{dst}: {total} B of grid data", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
