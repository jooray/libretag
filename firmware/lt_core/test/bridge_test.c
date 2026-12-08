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

	/* Quiet mesh planner checks */
	lt_plan_in_t pi = {
		.is_ack = true, .route = LT_ROUTE_DIRECT, .fb_allowed = false,
		.heard_direct = false, .has_path = true, .path_hops = 2,
		.direct_max_hops = 2, .is_ack_26b = true
	};
	lt_plan_out_t po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_PATH && po.use_routed_ack && po.need_claim_round && !po.arm_fallback);

	pi.path_hops = 3;
	po = lt_bridge_plan(&pi);
	assert(po.how == LT_BPLAN_SKIP);

	/* Command route=both heard directly -> zero-hop + fallback */
	pi.is_ack = false;
	pi.route = LT_ROUTE_BOTH;
	pi.fb_allowed = true;
	pi.heard_direct = true;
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

int main(void)
{
	test_geohash();
	test_road_report_and_vote();
	test_dm4x_and_note_decode();
	test_base64_and_commit_and_plan();
	printf("OK (bridge_test: road, dm4x, base64, plan, reverse_path)\n");
	return 0;
}
