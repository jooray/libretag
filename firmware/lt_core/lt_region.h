/*
 * Country from GNSS position -> MeshCore radio preset and region (flood scope). SPEC 6.4.
 *
 * The country raster and the preset table are generated (lt_country_grid.c, from
 * firmware/tools/gen_country_grid.py). Uses lt_core's SHA-256/HMAC hooks.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
	const char *name;
	float freq;     /* MHz */
	float bw;       /* kHz */
	uint8_t sf;
	uint8_t cr;
	uint8_t path_hash_size; /* 1..3 bytes per hop */
} lt_preset_t;

typedef struct {
	char iso[3];
	int8_t preset;     /* index into lt_presets, -1 = unknown */
	const char *scope; /* region name, NULL = unscoped */
} lt_country_t;

typedef struct {
	int32_t lat0_e7, lon0_e7, res_e7;
	uint16_t rows, cols;
} lt_grid_t;

extern const lt_preset_t lt_presets[];
extern const size_t lt_preset_count;
extern const lt_country_t lt_countries[]; /* [0] = unknown */
extern const size_t lt_country_count;
extern const lt_grid_t lt_country_grid;
extern const uint16_t lt_grid_rows[];
extern const uint16_t lt_grid_runs[];

/* Country index at a position, 0 = unknown (sea, outside the grid, no preset known). */
uint8_t lt_country_at(int32_t lat_e7, int32_t lon_e7);

/* Known countries at the position and on two rings (radius, radius/2) around it, distinct,
 * the one at the position first (if known). Returns the count. */
size_t lt_countries_near(int32_t lat_e7, int32_t lon_e7, uint32_t radius_m, uint8_t *out, size_t cap);

/* Regions inside a country (Slovakia and Czechia: the kraje; Austria, Germany: the states; the
 * Netherlands: the provinces), one raster per home network, generated
 * (lt_subregion_grid.c, from firmware/tools/gen_subregion_grid.py). Run-length rows of u16 words:
 * index (5 bits, 0 = none) << 11 | run (11 bits), 0.11.1. PROTOCOL.md 2.7. */
typedef struct {
	char net[3];                /* home network: country ISO code, case ignored */
	lt_grid_t grid;
	const uint16_t *rows;       /* grid.rows + 1 offsets into runs */
	const uint16_t *runs;
	const char *const *scopes;  /* [0] = NULL, [1..n] the scope names */
	const char *const *macros;  /* optional macro-region per subregion ([0] = NULL, [1..n] or NULL) */
	uint8_t n;
} lt_subgrid_t;

extern const lt_subgrid_t lt_subgrids[];
extern const size_t lt_subgrid_count;

/* LT_SUBREGION_MARGIN_M: the tag keeps its region while a point this close to the fix is still in it */
#define LT_SUBREGION_MARGIN_M 500U

/* Region index (1..n) of the home network at a position, 0 = none (outside the country and its
 * 5 km halo, or a network without regions). */
uint8_t lt_subregion_at(const char *home_net, int32_t lat_e7, int32_t lon_e7);
/* The scope of a region index, NULL for 0 or out of range. */
const char *lt_subregion_scope(const char *home_net, uint8_t idx);
/* The macro-region scope above a region index (e.g. sk-ba -> sk-zapad), NULL when none or out of range. */
const char *lt_subregion_macro(const char *home_net, uint8_t idx);
/* The region to use after a new fix, with hysteresis: the tag stays in `cur` while the fix, or a
 * point margin_m or margin_m/2 away from it in one of 8 directions, is in `cur`; otherwise it takes
 * the region at the fix. cur = 0: the region at the fix, at once. */
uint8_t lt_subregion_next(const char *home_net, uint8_t cur, int32_t lat_e7, int32_t lon_e7, uint32_t margin_m);

/* One network to send on. */
typedef struct {
	uint8_t country;        /* the country it was chosen for (first one if merged) */
	uint8_t preset;         /* radio settings */
	uint8_t path_hash_size;
	const char *scope;      /* NULL = unscoped */
} lt_net_t;

#define LT_REGION_MAX_NETS 2

/* Networks for a report at this position: the own country's first, then a neighbour's
 * within border_m if it uses other radio settings. Neighbours on the SAME radio settings
 * get no copy of their own (a repeater marks a packet seen before its region check, so a
 * second scoped copy with the same payload would be dropped): the one copy keeps the own
 * country's region (0.11.2; unscoped before, which repeaters with `region denyf *` drop); the
 * ladder reaches the neighbour with a level in its region (lt_border_neighbour) and the unscoped one. Returns 0 when no known country is near:
 * keep the last network. */
size_t lt_region_plan(int32_t lat_e7, int32_t lon_e7, uint32_t border_m, lt_net_t out[LT_REGION_MAX_NETS]);

bool lt_preset_same_radio(const lt_preset_t *a, const lt_preset_t *b);

/* 0.11.2: the neighbour country across a same-radio border whose region the ladder tries after the home
 * levels (lt_levels' neighbour_scope). lt_region_plan merges such a neighbour into the home copy, so
 * without this level a tag on the home side of Chiasso or Kreuzlingen never floods in `ch`, and Swiss
 * repeaters deny the unscoped level. Returns a country (index) on the same radio as `home`, with a
 * region, other than home, or 0. Hysteresis: `cur` (the one returned before) stays while it is within
 * leave_m (or enter_m) of the position; otherwise the first such country within enter_m (centre, then
 * the rings of lt_countries_near). */
uint8_t lt_border_neighbour(int32_t lat_e7, int32_t lon_e7, uint8_t home, uint8_t cur, uint32_t enter_m,
                            uint32_t leave_m);

/* Region key: SHA256("#" + name)[0:16] (MeshCore TransportKeyStore auto key). */
void lt_scope_key(const char *name, uint8_t key[16]);

/* MeshCore transport code: HMAC-SHA256(key, type || payload)[0:2] as LE u16, 0/0xFFFF reserved. */
uint16_t lt_transport_code(const uint8_t key[16], uint8_t payload_type, const uint8_t *payload, size_t len);

/* Rewrite a freshly built flood packet ([hdr][path_len=0][payload]) for a network: path hash
 * size into path_len, and with a scope key TRANSPORT_FLOOD + transport codes {code, 0} (4 bytes
 * more). Returns the new length, 0 if it does not fit in cap. */
size_t lt_packet_set_route(uint8_t *pkt, size_t len, size_t cap, uint8_t path_hash_size, const uint8_t *scope_key);

#ifdef __cplusplus
}
#endif
