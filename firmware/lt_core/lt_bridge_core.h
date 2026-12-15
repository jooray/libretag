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
	bool need_claim_round;   /* wait for claim round before TX (ACKs: live routed ACK of a flood copy only) */
} lt_plan_out_t;

typedef struct {
	bool is_ack;
	lt_mb_route_t route;
	bool fb_allowed;         /* false when ["fb","0"] or no group g */
	bool is_direct;          /* true for DIRECT/TDIRECT arrival (copy 9 or 11), false for flood/tflood */
	bool heard_direct;       /* DIRECT arrival or 0-hop flood */
	bool has_path;           /* reversed path available (from flood 1..2 hops or stored via path) */
	uint8_t path_hops;       /* 1 to 3 when has_path is true (3: routed ACKs only) */
	uint8_t direct_max_hops; /* default 2 (commands; ACKs go up to LT_ACK_PATH_MAX) */
	bool is_ack_26b;         /* true if ACK entry carries both near + routed 13 B halves */
	bool is_timed;           /* entry has ["at", t]: a timed ACK goes at its slot without a claim round */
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

/* --- Claim election (PROTOCOL.md 4.1 "Claims", 4.3; the same rules as lt2svc.py _claim and Bridge.kt
 * Election): the lowest (index in the entry's p, hops, SHA-256(pubkey || y)) wins. The index is 0 for
 * everyone on an open entry (no p) and p_count for a key the entry does not name. --- */
#define LT_CLAIM_P_MAX 4
#define LT_CLAIM_ID_LEN 8             /* a p key is kept as its first 8 bytes (RAM); 2^64 to forge one */
#define LT_ACK_TAKEOVER_MS 3000u      /* the runner-up of a lost ACK round waits this long for the winner's note */
#define LT_ACK_LIVE_WINDOW_MS 20000u  /* a live ACK (and a takeover) only while the copy is this young */
/* An untimed entry of a group whose command already went out for another report waits this long after its
 * report was heard: the report may be the tag's answer, and the owner's app deletes the group's entries once
 * it sees CMD_ACK. No time rule can tell the answer from a regular report (formal/lean, section 8). Python
 * answer_wait_s, Bridge.kt answerWaitMs. */
#define LT_ANSWER_WAIT_MS 8000u

typedef struct {
	uint8_t id[LT_CLAIM_ID_LEN]; /* the first bytes of the claim's key (its index in p) */
	uint8_t score[8];            /* the first bytes of SHA-256(pubkey || y): the tie-break */
	uint8_t hops;                /* 255: unknown */
} lt_claim_t;

/* A claim of key pk for report tag y over `hops` repeaters. */
void lt_bridge_claim_make(lt_claim_t *c, const uint8_t pk[32], const uint8_t y[4], uint8_t hops);

/* Index of a key (its first LT_CLAIM_ID_LEN bytes) in p (p_count when not named), 0 when p_count == 0. p
 * holds the first LT_CLAIM_ID_LEN bytes of each key named in the entry's ["p"] tags, in their order. */
uint8_t lt_bridge_claim_index(const uint8_t *id, const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count);

/* < 0 when a ranks before (wins over) b, 0 when equal, > 0 after. */
int lt_bridge_claim_cmp(const lt_claim_t *a, const lt_claim_t *b, const uint8_t (*p)[LT_CLAIM_ID_LEN],
			uint8_t p_count);

/* This bridge's place among the counted rival claims (already filtered by trust): 0 won, 1 the runner-up
 * (the one that takes over an ACK when the winner sends no "ack sent" note), ... Rivals with mine's key,
 * and repeats of one key, are counted once at most. */
size_t lt_bridge_claim_place(const lt_claim_t *mine, const lt_claim_t *rivals, size_t n,
			     const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count);

/* The one trust rule for a routed-ACK claim (["a","1"]) and an "ack sent" note in all three bridges: it
 * counts from a configured peer, an announced bridge (kind 38244), or a key the entry names in p. No
 * proof: an ACK can never cause a flood. */
bool lt_bridge_ack_claim_counts(bool peer, bool announced, const uint8_t *id,
				const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count);

#ifdef __cplusplus
}
#endif
