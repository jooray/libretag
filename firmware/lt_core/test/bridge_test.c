/*
 * Host tests for lt_road.c (#roadstr 0x0150) and lt_bridge_core.c (LT3 bridge helpers, #nostr).
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "../lt_bridge_core.h"
#include "../lt_road.h"
#include "lt2_vectors.h"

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

int main(void)
{
	test_geohash();
	test_road_report_and_vote();
	test_dm4x_and_note_decode();
	test_base64_and_commit_and_plan();
	test_claim_election();
	printf("OK (bridge_test: road, dm4x, base64, plan, reverse_path, claim election)\n");
	return 0;
}
