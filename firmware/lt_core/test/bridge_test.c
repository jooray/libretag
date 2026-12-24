/*
 * Host tests for lt_road.c (#roadstr 0x0150) and lt_bridge_core.c (LT3 bridge helpers, #nostr).
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "../lt_bridge_core.h"
#include "../lt_road.h"
#include "lt2_vectors.h"
#include "lock_vectors.h"
#include "cmd_round_vectors.h"

static void test_geohash(void)
{
	char g4[5], g5[6], g6[7];
	/* Synthetic coords 48.700000, 21.250000 */
	lt_road_geohash(48700000, 21250000, 4, g4);
	lt_road_geohash(48700000, 21250000, 5, g5);
	lt_road_geohash(48700000, 21250000, 6, g6);
	assert(strncmp(g5, g4, 4) == 0);
	assert(strncmp(g6, g5, 5) == 0);
	assert(strcmp(g6, "u2xj59") == 0);
}

static void test_road_report_and_vote(void)
{
	uint8_t sk[32];
	memset(sk, 0x33, 32);
	uint8_t pk[32];
	assert(lt_secp_pubkey(sk, pk));

	/* Build a signed road.report */
	lt_road_event_t ev;
	memset(&ev, 0, sizeof(ev));
	ev.is_vote = false;
	ev.flags = 0;
	memcpy(ev.pubkey, pk, 32);
	ev.created_at = 1790000000u;
	ev.lat_e6 = 48700000;
	ev.lon_e6 = 21250000;
	ev.type = 0; /* police */
	ev.expiration = ev.created_at + lt_road_lifetime_s(0);
	ev.maxspeed = 50;
	strcpy(ev.comment, "radar");
	ev.comment_len = 5;

	/* Compute id & sign */
	char g4[5], g5[6], g6[7], tags[256];
	lt_road_geohash(ev.lat_e6, ev.lon_e6, 4, g4);
	lt_road_geohash(ev.lat_e6, ev.lon_e6, 5, g5);
	lt_road_geohash(ev.lat_e6, ev.lon_e6, 6, g6);
	snprintf(tags, sizeof(tags),
		 "[[\"lat\",\"48.700000\"],[\"lon\",\"21.250000\"],[\"g\",\"%s\"],[\"g\",\"%s\"],"
		 "[\"g\",\"%s\"],[\"t\",\"police\"],[\"expiration\",\"%lu\"],[\"maxspeed\",\"50\"]]",
		 g4, g5, g6, (unsigned long)ev.expiration);
	assert(lt_nostr_event_id(pk, ev.created_at, LT_ROAD_KIND_REPORT, tags, "radar", 5, ev.id));
	assert(lt_secp_sign(sk, ev.id, ev.sig));

	uint8_t frame[180];
	size_t flen = lt_road_encode(&ev, frame, sizeof(frame));
	assert(flen == LT_ROAD_REPORT_BASE + 5);

	lt_road_event_t dec;
	assert(lt_road_decode_verify(frame, flen, &dec) == 0);
	assert(memcmp(dec.id, ev.id, 32) == 0);
	assert(dec.lat_e6 == 48700000 && dec.lon_e6 == 21250000);
	assert(dec.maxspeed == 50 && strcmp(dec.comment, "radar") == 0);

	char json[700];
	size_t jlen = lt_road_to_nostr_event_json(&dec, json, sizeof(json));
	assert(jlen > 0);
	assert(strstr(json, "\"kind\":1315") != NULL);
	assert(strstr(json, "\"content\":\"radar\"") != NULL);

	/* Corrupt 1 bit -> signature must fail */
	frame[55] ^= 0x01;
	assert(lt_road_decode_verify(frame, flen, &dec) == -3);

	/* Build a signed road.vote */
	lt_road_event_t vev;
	memset(&vev, 0, sizeof(vev));
	vev.is_vote = true;
	memcpy(vev.pubkey, pk, 32);
	vev.created_at = 1790000100u;
	memcpy(vev.report_id, ev.id, 32);
	vev.status = 1; /* still_there */
	char rh[65], vtags[128];
	lt_hex_encode(ev.id, 32, rh);
	snprintf(vtags, sizeof(vtags), "[[\"e\",\"%s\"],[\"status\",\"still_there\"]]", rh);
	assert(lt_nostr_event_id(pk, vev.created_at, LT_ROAD_KIND_VOTE, vtags, "", 0, vev.id));
	assert(lt_secp_sign(sk, vev.id, vev.sig));

	size_t vlen = lt_road_encode(&vev, frame, sizeof(frame));
	assert(vlen == LT_ROAD_VOTE_LEN);
	assert(lt_road_decode_verify(frame, vlen, &dec) == 0);
	assert(dec.is_vote && dec.status == 1 && memcmp(dec.id, vev.id, 32) == 0);
	assert(lt_road_to_nostr_event_json(&dec, json, sizeof(json)) > 0);
}

static void test_dm4x_and_note_decode(void)
{
	uint8_t sk[32], rcpt_sk[32], rcpt_pk[32], iv[16];
	memset(sk, 0x44, 32);
	memset(rcpt_sk, 0x55, 32);
	memset(iv, 0x77, 16);
	assert(lt_secp_pubkey(rcpt_sk, rcpt_pk));

	uint8_t frame[180];
	size_t flen = lt_nostr_dm_frame(sk, rcpt_pk, 1790000200u, "low batt 9%", 11, iv,
					false, true, frame, sizeof(frame));
	assert(flen == 165);

	char json[700];
	lt_nostr_frame_meta_t meta;
	int jlen = lt_bridge_decode_nostr_frame(frame, flen, json, sizeof(json), &meta);
	assert(jlen > 0);
	assert(meta.profile == LT_NP_DM4X_FULL && meta.kind == LT_KIND_DM4);
	assert(strstr(json, "\"expiration\"") != NULL);

	/* Corrupt sig -> rejected */
	frame[flen - 1] ^= 0x80;
	assert(lt_bridge_decode_nostr_frame(frame, flen, json, sizeof(json), &meta) == -2);
}

static void test_base64_and_commit_and_plan(void)
{
	const uint8_t raw[13] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 };
	char b64[32];
	size_t blen = lt_base64_encode(raw, sizeof(raw), b64, sizeof(b64));
	assert(blen == 20);
	uint8_t dec[32];
	int dlen = lt_base64_decode(b64, blen, dec, sizeof(dec));
	assert(dlen == 13 && memcmp(dec, raw, 13) == 0);
	/* Non-canonical padding rejected */
	b64[18] = 'B'; /* low 4 bits non-zero before '==' */
	assert(lt_base64_decode(b64, blen, dec, sizeof(dec)) == -1);

	/* LT3 mailbox commitment over the 61 B report vectors */
	for (size_t i = 0; i < sizeof(V_REPORTS) / sizeof(V_REPORTS[0]); i++) {
		uint8_t P[61];
		memcpy(P, V_REPORTS[i].p, 61);
		assert(lt_bridge_commit_check(V_REPORTS[i].pk, P, 61));
		assert(!lt_bridge_commit_check(V_REPORTS[i].pk, P, 60));
		P[30] ^= 1;
		assert(!lt_bridge_commit_check(V_REPORTS[i].pk, P, 61));
		P[30] ^= 1;
		P[5] ^= 1;
		assert(!lt_bridge_commit_check(V_REPORTS[i].pk, P, 61));
	}

	/* Quiet mesh planner checks (mirrors quietmesh.plan across flood, 0-hop, DIRECT hello, DIRECT copy 11) */
	lt_plan_in_t pi = {
		.is_ack = true, .route = LT_ROUTE_DIRECT, .fb_allowed = false,
		.is_direct = false, .heard_direct = false, .has_path = true, .path_hops = 2,
		.direct_max_hops = 2, .is_ack_26b = true
	};
	lt_plan_out_t po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.use_routed_ack && po.need_claim_round && !po.arm_fallback);
	/* a timed routed ACK goes at its slot: no claim round */
	pi.is_timed = true;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.use_routed_ack && !po.need_claim_round);
	pi.is_timed = false;

	/* 3-hop flood ACK -> along the path (0.11.2: evidence for the tag's ladder); 4 hops -> skipped */
	pi.path_hops = 3;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.use_routed_ack);
	pi.path_hops = 4;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_SKIP);
	/* a command on a 3-hop flood still floods: paths for commands stay at direct_max_hops */
	pi.is_ack = false;
	pi.route = LT_ROUTE_FLOOD;
	pi.path_hops = 3;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_FLOOD);
	pi.is_ack = true;
	pi.route = LT_ROUTE_DIRECT;

	/* 0-hop flood ACK (26 B both) -> near zero-hop; 13 B routed-only -> skipped */
	pi = (lt_plan_in_t){
		.is_ack = true, .route = LT_ROUTE_DIRECT, .is_direct = false, .heard_direct = true,
		.has_path = false, .direct_max_hops = 2, .is_ack_26b = true
	};
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_ZERO_HOP && !po.use_routed_ack);
	pi.is_ack_26b = false;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_SKIP);

	/* DIRECT copy 11 ACK (route=direct): with via path -> PATH (13 B or 26 B); without -> SKIP (never zero-hop!) */
	pi = (lt_plan_in_t){
		.is_ack = true, .route = LT_ROUTE_DIRECT, .is_direct = true, .heard_direct = true,
		.has_path = true, .path_hops = 2, .direct_max_hops = 2, .is_ack_26b = true
	};
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.use_routed_ack && !po.need_claim_round); /* DIRECT: no claim round */
	pi.is_ack_26b = false;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && !po.use_routed_ack && !po.need_claim_round);
	pi.has_path = false;
	pi.is_ack_26b = true;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_SKIP);

	/* DIRECT copy 9 ACK (route=near) -> zero-hop near */
	pi = (lt_plan_in_t){
		.is_ack = true, .route = LT_ROUTE_NEAR, .is_direct = true, .heard_direct = true,
		.has_path = false, .direct_max_hops = 2, .is_ack_26b = false
	};
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_ZERO_HOP && !po.use_routed_ack);

	/* DIRECT copy 11 command with via path (PROTOCOL 4.3): MUST send along path (not zero-hop!) */
	pi = (lt_plan_in_t){
		.is_ack = false, .route = LT_ROUTE_FLOOD, .fb_allowed = true,
		.is_direct = true, .heard_direct = true, .has_path = true, .path_hops = 2, .direct_max_hops = 2
	};
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.arm_fallback && po.need_claim_round);
	pi.route = LT_ROUTE_DIRECT;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && !po.arm_fallback && po.need_claim_round);
	pi.route = LT_ROUTE_BOTH;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.arm_fallback && po.need_claim_round);
	/* route=near stays zero-hop even if a via path was present */
	pi.route = LT_ROUTE_NEAR;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_ZERO_HOP && !po.arm_fallback);

	/* Command route=both heard directly (no via path) -> zero-hop + fallback */
	pi = (lt_plan_in_t){
		.is_ack = false, .route = LT_ROUTE_BOTH, .fb_allowed = true,
		.is_direct = true, .heard_direct = true, .has_path = false, .direct_max_hops = 2
	};
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_ZERO_HOP && po.arm_fallback && !po.need_claim_round);

	/* Reverse path */
	const uint8_t p[4] = { 0xAA, 0xBB, 0xCC, 0xDD };
	uint8_t rev[4];
	assert(lt_bridge_reverse_path(p, 2, 2, rev, sizeof(rev)) == 4);
	assert(rev[0] == 0xCC && rev[1] == 0xDD && rev[2] == 0xAA && rev[3] == 0xBB);

	/* Scope transport codes and reply-scope matching across kraj -> macro -> country */
	const uint8_t grp[19] = { 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18 };
	const char *regs[] = { "sk-ba", "sk-tt", "sk-zapad", "sk" };
	uint16_t c_ba = lt_bridge_scope_code("sk-ba", 0x05, grp, sizeof(grp));
	uint16_t c_zap = lt_bridge_scope_code("sk-zapad", 0x05, grp, sizeof(grp));
	uint16_t c_sk = lt_bridge_scope_code("sk", 0x05, grp, sizeof(grp));
	assert(c_ba != 0 && c_ba == lt_bridge_scope_code("#sk-ba", 0x05, grp, sizeof(grp)));
	assert(c_zap != 0 && c_zap != c_ba && c_zap != c_sk);
	assert(strcmp(lt_bridge_match_scope(c_ba, 0x05, grp, sizeof(grp), regs, 4), "sk-ba") == 0);
	assert(strcmp(lt_bridge_match_scope(c_zap, 0x05, grp, sizeof(grp), regs, 4), "sk-zapad") == 0);
	assert(strcmp(lt_bridge_match_scope(c_sk, 0x05, grp, sizeof(grp), regs, 4), "sk") == 0);
	assert(lt_bridge_match_scope(lt_bridge_scope_code("sk-ke", 0x05, grp, sizeof(grp)), 0x05, grp, sizeof(grp), regs, 4) == NULL);
	assert(lt_bridge_scope_code(NULL, 0x05, grp, sizeof(grp)) == 0);
	assert(lt_bridge_scope_code("", 0x05, grp, sizeof(grp)) == 0);
}

static void test_claim_election(void)
{
	/* the shared rank (index in p, hops, SHA-256(pubkey || y)) and the runner-up place */
	const uint8_t y[4] = { 0x11, 0x22, 0x33, 0x44 };
	uint8_t pk_me[32], pk_a[32], pk_b[32], pk_c[32];
	memset(pk_me, 0x01, 32);
	memset(pk_a, 0x02, 32);
	memset(pk_b, 0x03, 32);
	memset(pk_c, 0x04, 32);
	lt_claim_t me, a, b, b0;
	lt_bridge_claim_make(&me, pk_me, y, 2);
	lt_bridge_claim_make(&a, pk_a, y, 1);
	lt_bridge_claim_make(&b, pk_b, y, 3);
	lt_bridge_claim_make(&b0, pk_b, y, 0);
	lt_claim_t r1[] = { a, b };
	assert(lt_bridge_claim_place(&me, r1, 2, NULL, 0) == 1); /* open entry: a (fewer hops) wins, me runner-up */
	lt_claim_t r2[] = { a, a, me };
	assert(lt_bridge_claim_place(&me, r2, 3, NULL, 0) == 1); /* repeats and my own claim count once / never */
	lt_claim_t r3[] = { a, b0 };
	assert(lt_bridge_claim_place(&me, r3, 2, NULL, 0) == 2); /* third: never takes over */
	/* named entry: the order of p beats hops, a key not named ranks after every named one */
	uint8_t pv[2][LT_CLAIM_ID_LEN];
	memcpy(pv[0], pk_me, LT_CLAIM_ID_LEN);
	memcpy(pv[1], pk_a, LT_CLAIM_ID_LEN);
	const uint8_t (*pp)[LT_CLAIM_ID_LEN] = (const uint8_t (*)[LT_CLAIM_ID_LEN])pv;
	assert(lt_bridge_claim_index(pk_me, pp, 2) == 0);
	assert(lt_bridge_claim_index(pk_b, pp, 2) == 2);
	assert(lt_bridge_claim_place(&me, r3, 2, pp, 2) == 0);
	memcpy(pv[0], pk_a, LT_CLAIM_ID_LEN);
	memcpy(pv[1], pk_me, LT_CLAIM_ID_LEN);
	assert(lt_bridge_claim_place(&me, r3, 2, pp, 2) == 1);
	/* equal index and hops: the smaller SHA-256(pubkey || y) wins, as in lt2svc.claim_score */
	lt_claim_t c;
	lt_bridge_claim_make(&c, pk_c, y, 2);
	uint8_t buf[36], s_me[32], s_c[32];
	memcpy(buf, pk_me, 32);
	memcpy(buf + 32, y, 4);
	lt_sha256(buf, 36, s_me);
	memcpy(buf, pk_c, 32);
	lt_sha256(buf, 36, s_c);
	assert((lt_bridge_claim_cmp(&c, &me, NULL, 0) < 0) == (memcmp(s_c, s_me, 32) < 0));
	/* trust: peer, announced, or named in p; nothing else */
	assert(lt_bridge_ack_claim_counts(true, false, pk_c, NULL, 0));
	assert(lt_bridge_ack_claim_counts(false, true, pk_c, NULL, 0));
	assert(!lt_bridge_ack_claim_counts(false, false, pk_c, NULL, 0));
	assert(lt_bridge_ack_claim_counts(false, false, pk_a, pp, 2));
	assert(!lt_bridge_ack_claim_counts(false, false, pk_c, pp, 2));
}

/* the commitment c a key pk would put into report P (PROTOCOL.md 2): a variant of P with another c */
static void variant_for(const uint8_t *P, const uint8_t pk[32], uint8_t out[61])
{
	uint8_t buf[7 + 32 + 4 + 45 + 8], h[32];
	memcpy(out, P, 61);
	memcpy(buf, "LT3-mbc", 7);
	memcpy(buf + 7, pk, 32);
	memcpy(buf + 39, P, 4);
	memcpy(buf + 43, P + 8, 53);
	lt_sha256(buf, sizeof(buf), h);
	memcpy(out + 4, h, 4);
}

static void test_lock(void)
{
	const uint32_t heard = 10000;
	/* the lock vectors of mailbox-v2.json: a key locks exactly when it fits, given the lead time */
	for (size_t i = 0; i < sizeof(V_LOCK) / sizeof(V_LOCK[0]); i++) {
		const struct vlock *v = &V_LOCK[i];
		for (uint8_t k = 0; k < v->nkeys; k++) {
			assert(lt_bridge_lock_may(heard - LT_ANCHOR_LEAD_S, heard, v->keys[k].pk, v->p, 61) == v->keys[k].fits);
			assert(lt_bridge_lock_may(heard - 3600, heard, v->keys[k].pk, v->p, 61) == v->keys[k].fits);
			/* key posted after the report, or less than 60 s before it: never */
			assert(!lt_bridge_lock_may(heard - LT_ANCHOR_LEAD_S + 1, heard, v->keys[k].pk, v->p, 61));
			assert(!lt_bridge_lock_may(heard + 5, heard, v->keys[k].pk, v->p, 61));
		}
		/* the first minute after a start: nothing locks */
		assert(!lt_bridge_lock_may(0, LT_ANCHOR_LEAD_S - 1, v->keys[0].pk, v->p, 61));
		/* all keys of the vector as candidates: exactly the fitting ones lock */
		lt_lock_cand_t c[4];
		size_t fits = 0;
		for (uint8_t k = 0; k < v->nkeys; k++) { c[k].pk = v->keys[k].pk; c[k].known_s = 100; fits += v->keys[k].fits; }
		lt_lock_set_t set = {0};
		assert(lt_bridge_lock_report(&set, v->p, 61, heard, c, v->nkeys) == (int)fits);
		for (uint8_t k = 0; k < v->nkeys; k++) assert(lt_lock_has(&set, v->keys[k].pk) == v->keys[k].fits);
		assert(lt_bridge_lock_report(&set, v->p, 61, heard, c, v->nkeys) == 0); /* again: nothing new */
	}

	const struct vlock *v = &V_LOCK[0];
	const uint8_t *owner = v->keys[0].pk, *stranger = v->keys[2].pk;
	assert(v->keys[0].fits && !v->keys[2].fits);
	uint8_t var[61];
	variant_for(v->p, stranger, var);
	lt_lock_cand_t both[2] = {{stranger, 100}, {owner, 100}};

	/* variant first: the stranger re-sends P with his own c and the node hears that first. His key locks, and
	 * the genuine packet afterwards still locks the owner's key: both are in the set, none removed */
	lt_lock_set_t set = {0};
	assert(lt_bridge_lock_report(&set, var, 61, heard, both, 2) == 1);
	assert(lt_lock_has(&set, stranger) && !lt_lock_has(&set, owner));
	assert(lt_bridge_lock_report(&set, v->p, 61, heard, both, 2) == 1);
	assert(lt_lock_has(&set, stranger) && lt_lock_has(&set, owner));
	assert(lt_bridge_lock_report(&set, var, 61, heard, both, 2) == 0);
	assert(lt_lock_has(&set, owner));

	/* key posted late: the stranger saw the report and posted his key 10 s later; his variant heard 2 min after
	 * the first hearing does not lock it (the lead counts from the first hearing of x on this node) */
	lt_lock_set_t late = {0};
	lt_lock_cand_t c_late[2] = {{owner, heard - 600}, {stranger, heard + 10}};
	assert(lt_bridge_lock_report(&late, v->p, 61, heard, c_late, 2) == 1);
	assert(lt_bridge_lock_report(&late, var, 61, heard, c_late, 2) == 0);
	assert(late.n == 1 && lt_lock_has(&late, owner) && !lt_lock_has(&late, stranger));

	/* two fitting keys for one x (the genuine c and a variant's), and at most LT_LOCK_KEYS: the first stay */
	lt_lock_set_t full = {0};
	uint8_t pks[LT_LOCK_KEYS + 1][32];
	for (int i = 0; i <= LT_LOCK_KEYS; i++) { memset(pks[i], 0x40 + i, 32); assert(lt_lock_add(&full, pks[i]) == (i < LT_LOCK_KEYS ? 1 : -1)); }
	assert(lt_lock_add(&full, pks[0]) == 0);
	assert(!lt_lock_has(&full, pks[LT_LOCK_KEYS]) && lt_lock_has(&full, pks[LT_LOCK_KEYS - 1]));
}

static void test_del_ring(void)
{
	lt_del_ring_t r;
	memset(&r, 0, sizeof(r));
	uint8_t id[32], pk[32], other[32];
	memset(id, 0xA1, 32);
	memset(pk, 0xB2, 32);
	memset(other, 0xC3, 32);
	uint32_t t = 1763200000u;
	lt_del_ring_add(&r, id, pk, t);
	lt_del_ring_add(&r, id, pk, t + 1); /* the same deletion from a second relay: one slot */
	assert(lt_del_ring_has(&r, id, pk, t + 10));
	assert(!lt_del_ring_has(&r, id, other, t + 10)); /* another author's deletion never drops the entry */
	assert(!lt_del_ring_has(&r, id, pk, t + LT_DEL_KEEP_S + 1)); /* 48 h */
	assert(!r.overflowed);
	/* LT_DEL_RING other live deletions push the first out: overflowed */
	for (int i = 0; i < LT_DEL_RING; i++) {
		uint8_t x[32];
		memset(x, i, 32);
		lt_del_ring_add(&r, x, other, t + 2);
	}
	assert(r.overflowed && !lt_del_ring_has(&r, id, pk, t + 10));
	/* expired slots are reused without overflow */
	lt_del_ring_t q;
	memset(&q, 0, sizeof(q));
	for (int i = 0; i < LT_DEL_RING; i++) {
		uint8_t x[32];
		memset(x, i, 32);
		lt_del_ring_add(&q, x, other, t);
	}
	lt_del_ring_add(&q, id, pk, t + LT_DEL_KEEP_S + 5);
	assert(!q.overflowed && lt_del_ring_has(&q, id, pk, t + LT_DEL_KEEP_S + 6));
}

static void test_done_ring(void)
{
	/* B24: a closed group stays closed until its entries expired, whatever else closes meanwhile */
	lt_done_ring_t r;
	memset(&r, 0, sizeof(r));
	const uint32_t now = 1763200000u;
	uint8_t g[8] = {1, 2, 3, 4, 5, 6, 7, 8}, h[8];
	lt_done_ring_add(&r, g, now + 51u * 3600u, now);
	for (uint32_t i = 0; i < 3 * LT_DONE_RING; i++) {
		memset(h, 0, sizeof(h));
		h[0] = 0xA0;
		h[1] = (uint8_t)i;
		lt_done_ring_add(&r, h, now + 3600u + i, now); /* many short-lived groups close after g */
	}
	assert(lt_done_ring_has(&r, g, now));
	assert(lt_done_ring_has(&r, g, now + 51u * 3600u));
	assert(!lt_done_ring_has(&r, g, now + 51u * 3600u + 1u)); /* its entries expired: nothing to keep out */
	/* the newest short-lived group is kept, an old one was reused */
	h[0] = 0xA0;
	h[1] = (uint8_t)(3 * LT_DONE_RING - 1);
	assert(lt_done_ring_has(&r, h, now));
	h[1] = 0;
	assert(!lt_done_ring_has(&r, h, now));
	/* expired slots are taken before any live one */
	memset(&r, 0, sizeof(r));
	lt_done_ring_add(&r, g, now + 10u, now);
	for (uint32_t i = 0; i < LT_DONE_RING - 1; i++) {
		h[0] = 0xB0;
		h[1] = (uint8_t)i;
		lt_done_ring_add(&r, h, now + 7200u, now);
	}
	uint8_t late[8] = {9, 9, 9, 9, 9, 9, 9, 9};
	lt_done_ring_add(&r, late, now + 7200u, now + 100u); /* g expired at now + 10: its slot */
	for (uint32_t i = 0; i < LT_DONE_RING - 1; i++) {
		h[1] = (uint8_t)i;
		assert(lt_done_ring_has(&r, h, now + 100u));
	}
	assert(lt_done_ring_has(&r, late, now + 100u));
	/* closed again with a later expiry: kept until then */
	lt_done_ring_add(&r, late, now + 9000u, now + 100u);
	assert(lt_done_ring_has(&r, late, now + 8000u));
	/* no clock yet (now = 0): live */
	assert(lt_done_ring_has(&r, late, 0));
}

/* the command claim round against mailbox-v2.json "cmd_round" (the same cases as market.py in Python) */
static void test_cmd_round(void)
{
	assert(V_CMD_CLAIM_WAIT_MS == LT_CMD_CLAIM_WAIT_MS && V_CMD_TAKEOVER_MS == LT_CMD_TAKEOVER_MS &&
	       V_CMD_LATE_MAX_MS == LT_CMD_LATE_MAX_MS && V_CMD_ANSWER_WAIT_MS == LT_ANSWER_WAIT_MS &&
	       V_CMD_HINT_WAIT_MS == LT_HINT_WAIT_MS);
	size_t nc = sizeof(V_CMD_COUNTS) / sizeof(V_CMD_COUNTS[0]), yes = 0;
	for (size_t i = 0; i < nc; i++) {
		const struct vcmdcount *v = &V_CMD_COUNTS[i];
		bool ok = lt_bridge_claim_proof_ok(v->has_proof ? v->proof : NULL, v->has_p ? v->p : NULL,
						   v->has_p ? 61 : 0, v->pk);
		assert(lt_bridge_cmd_claim_counts(v->peer, v->announced, v->named, v->timed, ok) == v->counts);
		yes += v->counts;
	}
	assert(nc >= 8 && yes >= 3 && yes < nc);
	/* the proof itself: SHA-256(P || pubkey), the "proof" vectors */
	uint8_t pr[32];
	lt_bridge_claim_proof(V_CMD_COUNTS[0].p, 61, V_CMD_COUNTS[0].pk, pr);
	assert(memcmp(pr, V_CMD_COUNTS[0].proof, 32) == 0);
	size_t ns = sizeof(V_CMD_STEPS) / sizeof(V_CMD_STEPS[0]);
	unsigned seen = 0;
	for (size_t i = 0; i < ns; i++) {
		const struct vcmdstep *v = &V_CMD_STEPS[i];
		lt_cmd_step_t s = lt_bridge_cmd_round_step(v->stage, v->place, v->noted, v->pending, v->age_ms,
							   v->answer_wait_ms, v->hint_age_ms, v->late_entry);
		assert(s == v->step);
		seen |= 1u << s;
	}
	assert(seen == 0x7Fu); /* every outcome is covered */
}

/* "command sent" notes kept by entry, also before the entry arrives (a late entry at a second bridge) */
static void test_note_ring(void)
{
	lt_note_ring_t r;
	memset(&r, 0, sizeof(r));
	uint8_t e1[8] = {1, 2, 3, 4, 5, 6, 7, 8}, e2[8] = {9, 9, 9, 9, 9, 9, 9, 9}, y[4] = {0xaa, 0xbb, 0xcc, 0xdd};
	uint8_t known[8] = {0x11}, stranger[8] = {0x22}, named[8] = {0x33};
	uint8_t p[1][LT_CLAIM_ID_LEN];
	memcpy(p[0], named, 8);
	uint32_t t = 4000000000u; /* near the uptime wrap */
	lt_note_ring_add(&r, e1, y, stranger, false, false, t);
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, -1, t + 10) == NULL); /* a stranger's note does not count */
	lt_note_ring_add(&r, e1, y, named, false, false, t + 20);
	assert(lt_note_ring_find(&r, e1, p, 1, true, -1, t + 30) != NULL);    /* named in the entry's p */
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, -1, t + 30) == NULL);
	lt_note_ring_add(&r, e1, y, known, true, true, t + 40);
	const lt_cmd_note_t *n = lt_note_ring_find(&r, e1, NULL, 0, true, -1, t + 50);
	assert(n && (n->flags & LT_NOTE_F_FALLBACK) && memcmp(n->y, y, 4) == 0);
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, 0, t + 50) == NULL);   /* only the fallback form from a known one */
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, 1, t + 50) != NULL);
	assert(lt_note_ring_find(&r, e2, NULL, 0, true, -1, t + 50) == NULL);
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, -1, t + 40 + LT_NOTE_KEEP_MS + 1) == NULL); /* too old */
	/* a full ring of live notes drops the oldest written */
	for (uint8_t i = 0; i < LT_NOTE_RING; i++) {
		uint8_t e[8] = {0x40, i};
		lt_note_ring_add(&r, e, y, known, true, false, t + 100 + i);
	}
	uint8_t last[8] = {0x40, LT_NOTE_RING - 1};
	assert(lt_note_ring_find(&r, last, NULL, 0, true, 0, t + 200) != NULL);
	assert(lt_note_ring_find(&r, e1, NULL, 0, true, -1, t + 200) == NULL);
	/* a key that is only announced: a hint, not a trusted note, and only since the report was heard */
	memset(&r, 0, sizeof(r));
	lt_note_ring_add(&r, e1, y, known, true, false, t);
	assert(lt_note_ring_find(&r, e1, p, 1, false, -1, t + 10) == NULL);
	assert(lt_note_ring_find(&r, e1, p, 1, true, -1, t + 10) != NULL);
	assert(lt_note_ring_hint(&r, e1, t + 5, t + 10) == LT_HINT_NONE); /* it came before the hearing */
	assert(lt_note_ring_hint(&r, e1, t, t + 10) == 10);
	lt_note_ring_add(&r, e1, y, stranger, true, false, t + 300);
	assert(lt_note_ring_hint(&r, e1, t, t + 400) == 400);            /* the first one: more notes add no delay */
	assert(lt_note_ring_hint(&r, e1, t + 200, t + 400) == 100);
	assert(lt_note_ring_hint(&r, e2, t, t + 400) == LT_HINT_NONE);
	lt_note_ring_add(&r, e2, y, stranger, false, false, t + 300);
	assert(lt_note_ring_hint(&r, e2, t, t + 400) == LT_HINT_NONE);   /* no announcement: nothing */
	lt_note_ring_add(&r, e2, y, named, false, false, t + 300);
	assert(lt_note_ring_find(&r, e2, p, 1, false, -1, t + 400) != NULL); /* named by the owner: trusted */
}

/* which relays a deletion check waits for (PROTOCOL.md 4, "Cancelling") */
static void test_eose_health(void)
{
	lt_eose_health_t h = {{0}};
	assert(!lt_eose_complete(&h, 0x3, 0x1));       /* relay 1 has not answered yet */
	assert(lt_eose_complete(&h, 0x3, 0x3));
	assert(lt_eose_complete(&h, 0x1, 0x1));        /* relay 1 is not connected */
	lt_eose_note(&h, 1, LT_EOSE_CLOSED);           /* it refuses queries: left out */
	assert(lt_eose_complete(&h, 0x3, 0x1));
	assert(!lt_eose_complete(&h, 0x2, 0x0));       /* but alone it checks nothing */
	lt_eose_note(&h, 0, LT_EOSE_CLOSED);
	assert(!lt_eose_complete(&h, 0x3, 0x0));
	lt_eose_note(&h, 1, LT_EOSE_ANSWERED);         /* an EOSE brings it back */
	assert(!lt_eose_complete(&h, 0x3, 0x1));
	for (int i = 0; i < 2; i++) lt_eose_note(&h, 1, LT_EOSE_TIMEOUT);
	assert(!lt_eose_complete(&h, 0x3, 0x1));
	for (int i = 0; i < 300; i++) lt_eose_note(&h, 1, LT_EOSE_TIMEOUT); /* no wrap */
	assert(lt_eose_complete(&h, 0x3, 0x1));
	lt_eose_note(&h, 9, LT_EOSE_CLOSED);           /* outside the table: ignored */
}

static void test_open_flood_ring(void)
{
	lt_hour_ring_t r;
	memset(&r, 0, sizeof(r));
	for (uint32_t i = 0; i < LT_OPEN_FLOODS_PER_HOUR; i++) {
		assert(!lt_hour_ring_full(&r, 5 + i));
		lt_hour_ring_add(&r, 5 + i * 60);
	}
	assert(lt_hour_ring_full(&r, 400) && lt_hour_ring_full(&r, 3604));
	assert(!lt_hour_ring_full(&r, 3605)); /* the first one is an hour old */
	lt_hour_ring_add(&r, 3605);
	assert(lt_hour_ring_full(&r, 3606) && !lt_hour_ring_full(&r, 3665));
}

static void test_relay_backoff(void)
{
	uint32_t b = 0;
	/* accepts and closes at once: later each time, never at once */
	assert(lt_relay_retry_ms(&b, true, 100, false) == 5000 && lt_relay_retry_ms(&b, true, 100, false) == 10000);
	for (int i = 0; i < 10; i++) lt_relay_retry_ms(&b, false, 0, false);
	assert(lt_relay_retry_ms(&b, false, 0, false) == 60000);
	for (int i = 0; i < 10; i++) lt_relay_retry_ms(&b, false, 0, true);
	assert(lt_relay_retry_ms(&b, false, 0, true) == 300000); /* another relay is up: rarely */
	assert(lt_relay_retry_ms(&b, false, 0, false) == 60000);
	assert(lt_relay_retry_ms(&b, true, 60000, true) == 2000 && b == 5000); /* it had lasted */
}


int main(void)
{
	test_geohash();
	test_road_report_and_vote();
	test_dm4x_and_note_decode();
	test_base64_and_commit_and_plan();
	test_claim_election();
	test_lock();
	test_del_ring();
	test_done_ring();
	test_cmd_round();
	test_note_ring();
	test_eose_health();
	test_open_flood_ring();
	test_relay_backoff();
	printf("OK (bridge_test: road, dm4x, base64, plan, reverse_path, claim election, lock, deletion ring, done ring, "
	       "cmd round)\n");
	return 0;
}
