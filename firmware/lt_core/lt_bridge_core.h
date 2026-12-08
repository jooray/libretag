/*
 * Portable C bridge protocol helpers (LT3 quiet mesh, #nostr frames, Nostr event JSON).
 * No heap allocation, no OS dependencies. Tested on host in firmware/lt_core/test/.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "lt_core.h"
#include "lt_nostr.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Nostr event kinds used by LibreTag bridge */
#define LT_KIND_NOTE          1
#define LT_KIND_DM4           4
#define LT_KIND_DELETE        5
#define LT_KIND_LT2_REPORT    4243
#define LT_KIND_LT2_MAILBOX   4244
#define LT_KIND_LT2_RECEIPT   4245
#define LT_KIND_LT2_CLAIM     24244
#define LT_KIND_LT2_ANNOUNCE  38244

#define LT_REPORT_EXPIRY_S    (14u * 86400u)

/* --- hex / base64 helpers --- */
void lt_hex_encode(const uint8_t *in, size_t len, char *out);
bool lt_hex_decode(const char *hex, uint8_t *out, size_t out_len);
/* Canonical base64 decode (returns decoded length, or -1 on error). */
int lt_base64_decode(const char *in, size_t in_len, uint8_t *out, size_t cap);

/* --- LT3 mailbox commitment check (PROTOCOL.md 2) ---
 * Checks c = SHA-256("LT3-mbc" || pk || x || ct || mac)[0:4] against P[4..7] for a 61 B report. */
bool lt_bridge_commit_check(const uint8_t pk[32], const uint8_t *P, size_t P_len);

/* --- Signed Nostr ["EVENT",{...}] builder ---
 * Computes pubkey from sk, NIP-01 id, BIP-340 signature, and writes ["EVENT",{...}] into out_json.
 * Returns JSON length (excluding NUL) or 0 on error. */
size_t lt_bridge_sign_event_json(const uint8_t sk[32], uint32_t created_at, uint16_t kind,
				 const char *tags_json, const char *content, size_t content_len,
				 char *out_json, size_t cap, uint8_t out_id[32]);

/* Verify a received Nostr event's NIP-01 id and BIP-340 signature. */
bool lt_bridge_verify_event(const uint8_t id[32], const uint8_t pk[32], uint32_t created_at,
			    uint16_t kind, const char *tags_json,
			    const char *content, size_t content_len, const uint8_t sig[64]);

/* --- #nostr (0xFF4E) frame decoder (note, dm4.full, dm4x.full) ---
 * Decodes frame, verifies BIP-340 signature, writes ["EVENT",{...}] JSON into out_json.
 * Returns JSON length (>0) on success, or <=0 on error (-1 format, -2 sig invalid, -3 unsupported). */
typedef struct {
	uint8_t profile;
	uint16_t kind;
	uint32_t created_at;
	uint8_t id[32];
	uint8_t pubkey[32];
} lt_nostr_frame_meta_t;

int lt_bridge_decode_nostr_frame(const uint8_t *frame, size_t len,
				 char *out_json, size_t cap,
				 lt_nostr_frame_meta_t *meta);

/* --- Quiet Mesh send planner (mirrors libretag.quietmesh.plan) --- */
typedef enum {
	LT_ROUTE_NEAR = 0,
	LT_ROUTE_DIRECT = 1,
	LT_ROUTE_FLOOD = 2,
	LT_ROUTE_BOTH = 3,
} lt_mb_route_t;

typedef enum {
	LT_BPLAN_SKIP = 0,
	LT_BPLAN_ZERO_HOP = 1,
	LT_BPLAN_PATH = 2,
	LT_BPLAN_FLOOD = 3,
} lt_bplan_how_t;

typedef struct {
	lt_bplan_how_t how;
	bool arm_fallback;       /* arm 12 s 0xFF6C flood fallback */
	bool use_routed_ack;     /* for 26 B ACK entry: true = second half [13..25], false = first [0..12] */
	bool need_claim_round;   /* wait for claim round before TX */
} lt_plan_out_t;

typedef struct {
	bool is_ack;
	lt_mb_route_t route;
	bool fb_allowed;         /* false when ["fb","0"] or no group g */
	bool heard_direct;       /* DIRECT arrival or 0-hop flood */
	bool has_path;           /* reversed path available (from flood 1..2 hops or stored via path) */
	uint8_t path_hops;       /* 1 or 2 when has_path is true */
	uint8_t direct_max_hops; /* default 2 */
	bool is_ack_26b;         /* true if ACK entry carries both near + routed 13 B halves */
} lt_plan_in_t;

lt_plan_out_t lt_bridge_plan(const lt_plan_in_t *in);

/* Reverse a received MeshCore flood path (count entries of hash_size bytes each) into out.
 * Returns total byte length (count * hash_size), or 0 on invalid arguments. */
size_t lt_bridge_reverse_path(const uint8_t *path, uint8_t count, uint8_t hash_size,
			      uint8_t *out, size_t cap);

/* Compute MeshCore transport code for a flood scope name ("sk-ba" or "#sk-ba") and GRP_DATA payload.
 * Returns 0 when scope is NULL or empty (unscoped). */
uint16_t lt_bridge_scope_code(const char *scope, uint8_t payload_type,
			      const uint8_t *payload, size_t payload_len);

/* Match a received packet's transport code against configured regions (narrowest first).
 * Returns the first matching region name, or NULL if none matches. */
const char *lt_bridge_match_scope(uint16_t rx_code, uint8_t payload_type,
				  const uint8_t *payload, size_t payload_len,
				  const char *const *regions, size_t region_count);

#ifdef __cplusplus
}
#endif
