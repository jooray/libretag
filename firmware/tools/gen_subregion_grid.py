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

Austria (0.11.1): the nine Bundeslaender with the names of meshcore.at (at-w ... at-vbg) under the
macro-regions at-ost / at-sued / at-west (NUTS 1). Input: geoBoundaries gbOpen AUT ADM1 (Federal Office
for Metrology and Survey, CC BY-SA 2.0), boundaryID AUT-ADM1-97560089.

Germany (0.11.1): the sixteen Laender, ISO 3166-2 lowercased (de-by ...), the community scheme of
meshcore-de.fyi. Input: geoBoundaries gbOpen DEU ADM1 (BKG, Datenlizenz Deutschland Namensnennung 2.0),
boundaryID DEU-ADM1-10402087.

Netherlands (0.11.1): the twelve provinces (nl-nh ...) of settings.dutchmeshcore.nl. Input:
geoBoundaries gbOpen NLD ADM1 (National Georegister, CC0 1.0), boundaryID NLD-ADM1-6811986.

All from geoBoundaries build 2026-11-02, snapshot
1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc
(https://www.geoboundaries.org/api/current/gbOpen/<ISO3>/ADM1/ -> gjDownloadURL). The script itself
is MIT. Attribution: THIRD_PARTY_NOTICES.md.

    uv run firmware/tools/gen_subregion_grid.py geoBoundaries-SVK-ADM1.geojson geoBoundaries-CZE-ADM1.geojson \\
        geoBoundaries-AUT-ADM1.geojson geoBoundaries-DEU-ADM1.geojson geoBoundaries-NLD-ADM1.geojson

Grid: cells of RES degrees (about 556 x 370 m). A cell takes the region that holds its centre. Cells
outside the country within HALO_M of it take the nearest region, so a fix the country raster (0.05
degree cells) still calls that country gets a region. Each row is run-length encoded as u16 words:
index (5 bits, 0 = none) << 11 | run length (11 bits) (0.11.1; 4 + 12 bits before).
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
    # Austria (0.11.1): the nine Bundeslaender with meshcore.at's names, under the NUTS-1 macro-regions
    ("at", "AUT", (46.30, 49.10, 9.45, 17.25), [
        ("AT-1", "at-bgld", "at-ost"),   # Burgenland
        ("AT-2", "at-ktn", "at-sued"),   # Kaernten
        ("AT-3", "at-noe", "at-ost"),    # Niederoesterreich
        ("AT-4", "at-ooe", "at-west"),   # Oberoesterreich
        ("AT-5", "at-sbg", "at-west"),   # Salzburg
        ("AT-6", "at-stmk", "at-sued"),  # Steiermark
        ("AT-7", "at-t", "at-west"),     # Tirol
        ("AT-8", "at-vbg", "at-west"),   # Vorarlberg
        ("AT-9", "at-w", "at-ost"),      # Wien
    ], "AUT-ADM1-97560089, Federal Office for Metrology and Survey (BEV), CC BY-SA 2.0"),
    # Germany (0.11.1): the sixteen Laender, ISO 3166-2 lowercased as in meshcore-de.fyi and
    # funkmesh-deutschland/meshcore-region-scopes; the overlapping zones (de-nord ...) are not used
    ("de", "DEU", (47.20, 55.10, 5.80, 15.10), [
        ("DE-BB", "de-bb", None), ("DE-BE", "de-be", None), ("DE-BW", "de-bw", None), ("DE-BY", "de-by", None),
        ("DE-HB", "de-hb", None), ("DE-HE", "de-he", None), ("DE-HH", "de-hh", None), ("DE-MV", "de-mv", None),
        ("DE-NI", "de-ni", None), ("DE-NW", "de-nw", None), ("DE-RP", "de-rp", None), ("DE-SH", "de-sh", None),
        ("DE-SL", "de-sl", None), ("DE-SN", "de-sn", None), ("DE-ST", "de-st", None), ("DE-TH", "de-th", None),
    ], "DEU-ADM1-10402087, Federal Agency for Cartography and Geodesy (BKG), dl-de/by-2-0"),
    # Netherlands (0.11.1): the twelve provinces as in settings.dutchmeshcore.nl and localmesh.nl
    ("nl", "NLD", (50.70, 53.70, 3.20, 7.30), [
        ("NL-DR", "nl-dr", None), ("NL-FL", "nl-fl", None), ("NL-FR", "nl-fr", None), ("NL-GE", "nl-ge", None),
        ("NL-GR", "nl-gr", None), ("NL-LI", "nl-li", None), ("NL-NB", "nl-nb", None), ("NL-NH", "nl-nh", None),
        ("NL-OV", "nl-ov", None), ("NL-UT", "nl-ut", None), ("NL-ZE", "nl-ze", None), ("NL-ZH", "nl-zh", None),
    ], "NLD-ADM1-6811986, National Georegister, CC0 1.0"),
]
assert all(len(n[3]) < 32 for n in NETS)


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
    assert ncols < 2048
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
            while j < ncols and row[j] == row[i] and j - i < 2047:
                j += 1
            words.append((int(row[i]) << 11) | (j - i))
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
        " * (CC BY 4.0). The AT tables are derived from data of the Austrian Federal Office for Metrology",
        " * and Survey (BEV) via geoBoundaries (CC BY-SA 2.0; the AT tables are under the same licence).",
        " * The DE tables are derived from data of the German Federal Agency for Cartography and Geodesy",
        " * (BKG, dl-de/by-2-0). The NL tables come from the National Georegister (CC0 1.0).",
        " * THIRD_PARTY_NOTICES.md. Do not edit; regenerate. */",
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
