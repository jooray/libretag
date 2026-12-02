/*
 * Roadbeacon / Roadstr compact frames (kinds 1315/1316), data_type 0x0150 on #roadstr.
 * Portable C99, no heap allocation. Mirrors host/src/nostrmesh/road.py.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define LT_ROAD_DATA_TYPE        0x0150
#define LT_ROAD_CHANNEL          "#roadstr"
#define LT_ROAD_KIND_REPORT      1315
#define LT_ROAD_KIND_VOTE        1316
#define LT_ROAD_REPORT_BASE      117
#define LT_ROAD_VOTE_LEN         134
#define LT_ROAD_MAX_COMMENT_ENC  46
#define LT_ROAD_MAX_COMMENT_DEC  48
#define LT_ROAD_VOTE_LIFETIME_S  (30u * 86400u)

typedef struct {
	bool is_vote;
	uint8_t flags;
	uint8_t id[32];
	uint8_t pubkey[32];
	uint8_t sig[64];
	uint32_t created_at;
	/* report fields */
	int32_t lat_e6;
	int32_t lon_e6;
	uint8_t type;
	uint32_t expiration;
	uint16_t maxspeed;
	char comment[LT_ROAD_MAX_COMMENT_DEC + 1];
	uint8_t comment_len;
	/* vote fields */
	uint8_t report_id[32];
	uint8_t status; /* 0 = no_longer_there, 1 = still_there */
} lt_road_event_t;

/* Type name (e.g. "police") or NULL if unknown. */
const char *lt_road_type_name(uint8_t type);
/* Type code from name, or -1 if unknown. */
int lt_road_type_code(const char *name);
/* Default lifetime in seconds for a report type (0 if unknown). */
uint32_t lt_road_lifetime_s(uint8_t type);
/* Geohash of (lat_e6, lon_e6) with precision 1..12. out needs precision + 1 bytes. */
void lt_road_geohash(int32_t lat_e6, int32_t lon_e6, uint8_t precision, char *out);

/* Decode a 0x0150 frame, compute NIP-01 event id, and verify BIP-340 signature.
 * Returns 0 on success, <0 on error:
 *  -1 bad length / version / reserved bits
 *  -2 unknown type / bad status / range / non-canonical UTF-8
 *  -3 invalid BIP-340 signature */
int lt_road_decode_verify(const uint8_t *frame, size_t len, lt_road_event_t *ev);

/* Encode a road event into a 0x0150 frame (roundtrip-checked). Returns frame length or 0. */
size_t lt_road_encode(const lt_road_event_t *ev, uint8_t *out, size_t cap);

/* Serialize a decoded/verified road event as a Nostr ["EVENT",{...}] message.
 * Returns length written (excluding NUL) or 0 on overflow. */
size_t lt_road_to_nostr_event_json(const lt_road_event_t *ev, char *out, size_t cap);

#ifdef __cplusplus
}
#endif
