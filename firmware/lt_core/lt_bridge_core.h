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

/* --- Mailbox key lock (PROTOCOL.md 4.2), the rule of lt2svc.py _lock and Bridge.kt lockReport ---
 * The first hearing of report x locks every key that named x (an anchor, or an untimed entry) at least
 * LT_ANCHOR_LEAD_S before x was first heard on this node and fits the report's commitment c. A key known later
 * never locks: c is 32 bits, so a key ground against a report already on air must not buy a lock. Every
 * hearing of x is checked the same way, so a variant of P with another c can add a key, never removes one and
 * never refuses the genuine packet. At most LT_LOCK_KEYS keys per x on this node, the first ones stay.
 * Times are this node's own clock in seconds (uptime): when the key's event arrived here, never its
 * created_at. After a restart every key is new, so nothing locks for the first LT_ANCHOR_LEAD_S. */
#define LT_ANCHOR_LEAD_S 60u
#define LT_LOCK_KEYS 4
#define LT_LOCK_ID_LEN 8              /* a locked key is kept as its first 8 bytes (RAM, as LT_CLAIM_ID_LEN); 2^64 to forge one */

typedef struct {
	uint8_t n;
	uint8_t keys[LT_LOCK_KEYS][LT_LOCK_ID_LEN];
} lt_lock_set_t;

typedef struct {
	const uint8_t *pk;  /* 32 B */
	uint32_t known_s;   /* when its event first arrived on this node */
} lt_lock_cand_t;

/* May key pk, known here since known_s, lock report P (61 B) first heard here at first_s? */
bool lt_bridge_lock_may(uint32_t known_s, uint32_t first_s, const uint8_t pk[32], const uint8_t *P, size_t P_len);
/* Is pk (32 B) in the set? */
bool lt_lock_has(const lt_lock_set_t *set, const uint8_t pk[32]);
/* Add pk: 1 added, 0 already there, -1 the set is full (the first keys stay). */
int lt_lock_add(lt_lock_set_t *set, const uint8_t pk[32]);
/* One hearing of report P: every candidate that may lock joins the set. Returns the number of keys added. */
int lt_bridge_lock_report(lt_lock_set_t *set, const uint8_t *P, size_t P_len, uint32_t first_s,
			  const lt_lock_cand_t *cands, size_t n);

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

/* --- The command claim round (PROTOCOL.md 4.1; market.cmd_claim_counts and market.cmd_round_step in Python,
 * vectors mailbox-v2.json "cmd_round"). A bridge claims an untimed command entry with a proof that it heard the
 * report, waits LT_CMD_CLAIM_WAIT_MS and sends only when it won. The runner-up sends LT_CMD_TAKEOVER_MS later
 * when no "command sent" note came and the report is at most LT_CMD_LATE_MAX_MS old. When this bridge knows a
 * send of the entry's group for another report, the winner may be in its answer wait (LT_ANSWER_WAIT_MS, 4.3):
 * then no takeover before the report is LT_ANSWER_WAIT_MS + LT_CMD_TAKEOVER_MS old. --- */
#define LT_CMD_CLAIM_WAIT_MS 1500u
#define LT_CMD_TAKEOVER_MS 4000u
#define LT_CMD_LATE_MAX_MS 40000u

/* proof = SHA-256(P || pubkey): only a bridge that heard report P can make it before P is on the relays */
void lt_bridge_claim_proof(const uint8_t *p, size_t p_len, const uint8_t pk[32], uint8_t out[32]);
/* proof (32 B) is the proof of key pk over P; false without either */
bool lt_bridge_claim_proof_ok(const uint8_t *proof, const uint8_t *p, size_t p_len, const uint8_t pk[32]);
/* A rival command claim counts from a configured peer, or, for an untimed entry, from an announced bridge (or
 * one the entry names in p) whose proof matched the P this bridge heard (proof_ok). Timed: only peers. */
bool lt_bridge_cmd_claim_counts(bool peer, bool announced, bool named, bool timed, bool proof_ok);

typedef enum {
	LT_CMD_STEP_SEND = 0, /* send now */
	LT_CMD_STEP_TAKEOVER, /* the runner-up: wait LT_CMD_TAKEOVER_MS for the winner's note */
	LT_CMD_STEP_LOST,     /* third place or below, or a late entry with a hint: never sends for this copy */
	LT_CMD_STEP_NOTED,    /* a trusted "command sent" note came: the report counts as answered */
	LT_CMD_STEP_GONE,     /* the entry was deleted or expired meanwhile, or the tag answered */
	LT_CMD_STEP_LATE,     /* the report is too old for a takeover */
	LT_CMD_STEP_WAIT,     /* the winner may be in its answer wait: ask again once the report is
			       * answer_wait_ms + LT_CMD_TAKEOVER_MS old, then with answer_wait_ms 0; or a hint came: ask
			       * again once it is lt_hint_wait_ms(place) old */
} lt_cmd_step_t;
enum { LT_CMD_STAGE_ROUND = 0, LT_CMD_STAGE_TAKEOVER = 1 };
/* stage ROUND: after the claim wait, by place among the counted claims (0 won). stage TAKEOVER: after the
 * runner-up's wait; age_ms is the age of the report; noted: a "command sent" note of a trusted key (a peer, or a
 * key the entry names in p) names the entry, at any time (lt_note_ring); answer_wait_ms: LT_ANSWER_WAIT_MS when a
 * send of the entry's group for another report is known here, else 0.
 * hint_age_ms: the age of the first note of a key that is only announced, since the report was heard
 * (lt_note_ring_hint; LT_HINT_NONE: none). Anyone can announce a key and the note proves nothing, so it delays the
 * send by lt_hint_wait_ms (the winner's too: ROUND gives WAIT) and does not end it. late_entry: the entry came after
 * its report; the tag may then have an ACK without MORE and stop listening before that delay is over, so the winner
 * sends at once and the runner-up not at all. */
#define LT_HINT_NONE UINT32_MAX
#define LT_HINT_WAIT_MS 8000u
/* The runner-up waits LT_CMD_TAKEOVER_MS longer: after one note both wait, and it must see the winner's send. */
static inline uint32_t lt_hint_wait_ms(size_t place)
{
	return place == 0 ? LT_HINT_WAIT_MS : LT_HINT_WAIT_MS + LT_CMD_TAKEOVER_MS;
}
lt_cmd_step_t lt_bridge_cmd_round_step(int stage, size_t place, bool noted, bool pending, uint32_t age_ms,
				       uint32_t answer_wait_ms, uint32_t hint_age_ms, bool late_entry);

/* "Command sent" notes by entry (PROTOCOL.md 4.1), kept LT_NOTE_KEEP_MS also for entries this bridge does not
 * hold yet: an entry that arrives after another bridge sent it (a late entry, a slow relay) is not sent again.
 * Python lt2svc.cmd_notes, Bridge.kt cmdNotes. Times are uptime ms (wrapping). */
#define LT_NOTE_RING 8
#define LT_NOTE_KEEP_MS 120000u

typedef struct {
	uint8_t e8[8];               /* the first bytes of the entry id (["e"]) */
	uint8_t y[4];                /* the report the send was for */
	uint8_t id[LT_CLAIM_ID_LEN]; /* the first bytes of the note's key */
	uint8_t flags;               /* LT_NOTE_F_* ; 0 = free */
	uint32_t up_ms;
} lt_cmd_note_t;
enum { LT_NOTE_F_USED = 1, LT_NOTE_F_KNOWN = 2, LT_NOTE_F_FALLBACK = 4 };

typedef struct {
	lt_cmd_note_t e[LT_NOTE_RING];
	uint8_t pos;
} lt_note_ring_t;

void lt_note_ring_add(lt_note_ring_t *r, const uint8_t e8[8], const uint8_t y[4], const uint8_t id[LT_CLAIM_ID_LEN],
		      bool known, bool fallback, uint32_t up_ms);
/* The newest note for entry e8 of a key the entry names in p (hints: also of a known bridge), at most
 * LT_NOTE_KEEP_MS old; fallback < 0: either form, 0: only "1", 1: only "2". NULL when none. */
const lt_cmd_note_t *lt_note_ring_find(const lt_note_ring_t *r, const uint8_t e8[8],
				       const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count, bool hints, int fallback,
				       uint32_t up_ms);
/* The age of the first note of a known bridge for entry e8 that came since heard_ms, when this bridge heard the
 * report (no bridge can have sent for it before that); LT_HINT_NONE when none. */
uint32_t lt_note_ring_hint(const lt_note_ring_t *r, const uint8_t e8[8], uint32_t heard_ms, uint32_t up_ms);

/* Which relays answer queries (PROTOCOL.md 4, "Cancelling"). One that refused a query (CLOSED), or did not answer
 * LT_EOSE_MISSES in a row, is left out of a deletion check until it sends an EOSE again: such a relay must not block
 * the commands for good. At least one relay must have answered. relays.py Relay.refuses, RelayPool.kt EoseHealth. */
#define LT_EOSE_RELAYS 8u
#define LT_EOSE_MISSES 3u
typedef struct {
	uint8_t miss[LT_EOSE_RELAYS];
} lt_eose_health_t;
typedef enum { LT_EOSE_ANSWERED = 0, LT_EOSE_CLOSED, LT_EOSE_TIMEOUT } lt_eose_t;
void lt_eose_note(lt_eose_health_t *h, unsigned relay, lt_eose_t what);
/* Masks: bit = relay index. up_mask: connected now; eose_mask: answered this check. */
bool lt_eose_complete(const lt_eose_health_t *h, uint8_t up_mask, uint8_t eose_mask);

/* Floods for entries that name no bridge (PROTOCOL.md 4.1, "Airtime order"): a rolling hour. Times: uptime s. */
#define LT_OPEN_FLOODS_PER_HOUR 6u
typedef struct {
	uint32_t s[LT_OPEN_FLOODS_PER_HOUR];
	uint8_t pos, n;
} lt_hour_ring_t;
bool lt_hour_ring_full(const lt_hour_ring_t *r, uint32_t now_s);
void lt_hour_ring_add(lt_hour_ring_t *r, uint32_t now_s);

/* How long a relay that is down waits for its next connect. was_up: the connection ended after up_for_ms, else a
 * connect failed. Only a connection that lasted resets the backoff, so a relay that accepts and closes at once is not
 * tried in a loop. A connect blocks the only relay thread for seconds: while another relay is up (other_up) a dead one
 * is tried more rarely. */
#define LT_RELAY_STABLE_MS 60000u
#define LT_RELAY_RECONNECT_MS 2000u
#define LT_RELAY_BACKOFF_MS 5000u
#define LT_RELAY_BACKOFF_MAX_MS 60000u
#define LT_RELAY_BACKOFF_OTHER_MS 300000u
uint32_t lt_relay_retry_ms(uint32_t *backoff_ms, bool was_up, uint32_t up_for_ms, bool other_up);

/* Deletions that came before their entry (PROTOCOL.md 4, "Cancelling"). A deletion of an entry the bridge holds
 * is a flag on that entry; one for an entry not seen yet goes into this small ring: the first 8 bytes of the event
 * id and of the deletion's author. It drops the entry when it arrives only if the author prefixes match. A slot
 * lives 48 h; writing over a live slot sets `overflowed` (a deletion was forgotten), which a bridge reports and
 * answers by checking each command entry with the relays before it goes out. */
#define LT_DEL_RING 16
#define LT_DEL_ID_LEN 8
#define LT_DEL_KEEP_S (48u * 3600u)

typedef struct {
	uint8_t id[LT_DEL_ID_LEN];
	uint8_t pk[LT_DEL_ID_LEN];
	uint32_t at; /* unix s, 0 = free */
} lt_del_early_t;

typedef struct {
	lt_del_early_t e[LT_DEL_RING];
	uint8_t pos;
	bool overflowed;
} lt_del_ring_t;

void lt_del_ring_add(lt_del_ring_t *r, const uint8_t id[32], const uint8_t pk[32], uint32_t now);
/* True when a deletion of event id by pk is remembered (and not older than 48 h). */
bool lt_del_ring_has(const lt_del_ring_t *r, const uint8_t id[32], const uint8_t pk[32], uint32_t now);

/* Closed command groups (PROTOCOL.md 4, "Command groups"; F11/B24). A group stays closed until its entries can
 * no longer come back from a relay (`until`: the latest expiration of its entries known when it closed). When
 * the ring is full the slot whose `until` comes first is reused, never a live one in a fixed order. */
#define LT_DONE_RING 16

typedef struct {
	uint8_t g[8];
	uint32_t until; /* unix s; 0 = free */
} lt_done_t;

typedef struct {
	lt_done_t e[LT_DONE_RING];
} lt_done_ring_t;

void lt_done_ring_add(lt_done_ring_t *r, const uint8_t g[8], uint32_t until, uint32_t now);
bool lt_done_ring_has(const lt_done_ring_t *r, const uint8_t g[8], uint32_t now);

#ifdef __cplusplus
}
#endif
