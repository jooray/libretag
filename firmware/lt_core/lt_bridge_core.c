/*
 * Portable C bridge protocol helpers (LT3 Quiet Mesh, #nostr frames, Nostr event JSON).
 */
#include "lt_bridge_core.h"
#include "lt_region.h"

#include <stdio.h>
#include <string.h>

static uint32_t rd_be32(const uint8_t *p)
{
	return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}

void lt_hex_encode(const uint8_t *in, size_t len, char *out)
{
	static const char H[] = "0123456789abcdef";
	for (size_t i = 0; i < len; i++) {
		out[2 * i] = H[in[i] >> 4];
		out[2 * i + 1] = H[in[i] & 0x0F];
	}
	out[2 * len] = '\0';
}

static int hex_val(char c)
{
	if (c >= '0' && c <= '9') return c - '0';
	if (c >= 'a' && c <= 'f') return c - 'a' + 10;
	if (c >= 'A' && c <= 'F') return c - 'A' + 10;
	return -1;
}

bool lt_hex_decode(const char *hex, uint8_t *out, size_t out_len)
{
	if (!hex || !out) return false;
	for (size_t i = 0; i < out_len; i++) {
		int hi = hex_val(hex[2 * i]);
		int lo = hex_val(hex[2 * i + 1]);
		if (hi < 0 || lo < 0) return false;
		out[i] = (uint8_t)((hi << 4) | lo);
	}
	return true;
}

static int b64_val(char c)
{
	if (c >= 'A' && c <= 'Z') return c - 'A';
	if (c >= 'a' && c <= 'z') return c - 'a' + 26;
	if (c >= '0' && c <= '9') return c - '0' + 52;
	if (c == '+') return 62;
	if (c == '/') return 63;
	return -1;
}

int lt_base64_decode(const char *in, size_t in_len, uint8_t *out, size_t cap)
{
	if (!in || !out || (in_len % 4) != 0) return -1;
	size_t o = 0;
	for (size_t i = 0; i < in_len; i += 4) {
		int v0 = b64_val(in[i]);
		int v1 = b64_val(in[i + 1]);
		if (v0 < 0 || v1 < 0) return -1;
		bool pad2 = (in[i + 2] == '=');
		bool pad3 = (in[i + 3] == '=');
		if (pad2 && !pad3) return -1;
		if ((pad2 || pad3) && (i + 4 != in_len)) return -1;

		int v2 = pad2 ? 0 : b64_val(in[i + 2]);
		int v3 = pad3 ? 0 : b64_val(in[i + 3]);
		if (v2 < 0 || v3 < 0) return -1;

		if (o >= cap) return -1;
		out[o++] = (uint8_t)((v0 << 2) | (v1 >> 4));
		if (!pad2) {
			if (o >= cap) return -1;
			out[o++] = (uint8_t)(((v1 & 0x0F) << 4) | (v2 >> 2));
		} else if ((v1 & 0x0F) != 0) {
			return -1; /* non-canonical padding bits */
		}
		if (!pad3) {
			if (o >= cap) return -1;
			out[o++] = (uint8_t)(((v2 & 0x03) << 6) | v3);
		} else if (!pad2 && (v2 & 0x03) != 0) {
			return -1; /* non-canonical padding bits */
		}
	}
	return (int)o;
}

bool lt_bridge_commit_check(const uint8_t pk[32], const uint8_t *P, size_t P_len)
{
	if (!pk || !P || P_len != LT_REPORT_P_LEN) return false;
	/* c = SHA-256("LT3-mbc" || pk || x(4) || ct(45) || mac(8))[0:4] */
	uint8_t buf[7 + 32 + 4 + 45 + 8];
	memcpy(buf, "LT3-mbc", 7);
	memcpy(buf + 7, pk, 32);
	memcpy(buf + 39, P, 4);              /* x */
	memcpy(buf + 43, P + 8, 45 + 8);     /* ct || mac */
	uint8_t hash[32];
	lt_sha256(buf, sizeof(buf), hash);
	return memcmp(hash, P + LT_COMMIT_OFF, LT_COMMIT_LEN) == 0;
}

static size_t format_event_json(const uint8_t id[32], const uint8_t pk[32], uint32_t created_at,
				uint16_t kind, const char *tags_json,
				const char *content, size_t content_len,
				const uint8_t sig[64], char *out, size_t cap)
{
	char id_h[65], pk_h[65], sig_h[129];
	lt_hex_encode(id, 32, id_h);
	lt_hex_encode(pk, 32, pk_h);
	lt_hex_encode(sig, 64, sig_h);

	int n = snprintf(out, cap,
		"[\"EVENT\",{\"id\":\"%s\",\"pubkey\":\"%s\",\"created_at\":%lu,"
		"\"kind\":%u,\"tags\":%s,\"content\":\"",
		id_h, pk_h, (unsigned long)created_at, (unsigned)kind, tags_json);
	if (n < 0 || (size_t)n >= cap) return 0;
	size_t o = (size_t)n;

	for (size_t i = 0; i < content_len; i++) {
		char c = content[i];
		const char *esc = NULL;
		if (c == '"') esc = "\\\"";
		else if (c == '\\') esc = "\\\\";
		else if (c == '\n') esc = "\\n";
		else if (c == '\t') esc = "\\t";
		else if ((uint8_t)c < 0x20 || c == 0x7F) return 0;
		if (esc) {
			if (o + 2 >= cap) return 0;
			out[o++] = esc[0];
			out[o++] = esc[1];
		} else {
			if (o + 1 >= cap) return 0;
			out[o++] = c;
		}
	}

	int tail = snprintf(out + o, cap - o, "\",\"sig\":\"%s\"}]", sig_h);
	if (tail < 0 || o + (size_t)tail >= cap) return 0;
	return o + (size_t)tail;
}

size_t lt_bridge_sign_event_json(const uint8_t sk[32], uint32_t created_at, uint16_t kind,
				 const char *tags_json, const char *content, size_t content_len,
				 char *out_json, size_t cap, uint8_t out_id[32])
{
	uint8_t pk[32], id[32], sig[64];
	if (!sk || !tags_json || !out_json) return 0;
	if (!lt_secp_pubkey(sk, pk)) return 0;
	if (!lt_nostr_event_id(pk, created_at, kind, tags_json, content, content_len, id)) return 0;
	if (!lt_secp_sign(sk, id, sig)) return 0;
	if (out_id) memcpy(out_id, id, 32);
	return format_event_json(id, pk, created_at, kind, tags_json, content, content_len,
				 sig, out_json, cap);
}

bool lt_bridge_verify_event(const uint8_t id[32], const uint8_t pk[32], uint32_t created_at,
			    uint16_t kind, const char *tags_json,
			    const char *content, size_t content_len, const uint8_t sig[64])
{
	uint8_t calc[32];
	if (!id || !pk || !tags_json || !sig) return false;
	if (!lt_nostr_event_id(pk, created_at, kind, tags_json, content, content_len, calc)) {
		return false;
	}
	if (memcmp(calc, id, 32) != 0) return false;
	return lt_secp_verify(pk, id, sig);
}

int lt_bridge_decode_nostr_frame(const uint8_t *frame, size_t len,
				 char *out_json, size_t cap,
				 lt_nostr_frame_meta_t *meta)
{
	if (!frame || !out_json || len < 2) return -1;
	uint8_t ver = frame[0] >> 6;
	uint8_t prof = frame[0] & 0x3F;
	if (ver != 0) return -1;

	uint8_t id[32], pk[32], sig[64];
	uint32_t created_at = 0;
	uint16_t kind = 0;
	char tags[160];
	char content[256];
	size_t content_len = 0;

	if (prof == LT_NP_NOTE) {
		/* [0]:prof [1..32]:pk [33..36]:ts [37]:M [38..38+M-1]:content [38+M..]:sig(64) */
		if (len < 102) return -1;
		uint8_t m = frame[37];
		if (len != (size_t)(102 + m)) return -1;
		memcpy(pk, frame + 1, 32);
		created_at = rd_be32(frame + 33);
		kind = LT_KIND_NOTE;
		strcpy(tags, "[]");
		memcpy(content, frame + 38, m);
		content_len = m;
		memcpy(sig, frame + 38 + m, 64);
	} else if (prof == LT_NP_DM4_FULL || prof == LT_NP_DM4X_FULL) {
		/* [0]:prof [1..32]:pk [33..36]:ts [37..68]:rcpt [69..84]:iv [85..85+L-1]:ct [85+L..]:sig */
		if (len < 149 + 16) return -1;
		size_t L = len - 149;
		if ((L % 16) != 0 || L > 128) return -1;
		memcpy(pk, frame + 1, 32);
		created_at = rd_be32(frame + 33);
		char rcpt_h[65];
		lt_hex_encode(frame + 37, 32, rcpt_h);
		kind = LT_KIND_DM4;
		if (prof == LT_NP_DM4X_FULL) {
			uint32_t exp = created_at + LT_NOSTR_DM_EXPIRY_S;
			snprintf(tags, sizeof(tags), "[[\"p\",\"%s\"],[\"expiration\",\"%lu\"]]",
				 rcpt_h, (unsigned long)exp);
		} else {
			snprintf(tags, sizeof(tags), "[[\"p\",\"%s\"]]", rcpt_h);
		}
		size_t b1 = lt_base64_encode(frame + 85, L, content, sizeof(content));
		if (!b1 || b1 + 4 + 25 >= sizeof(content)) return -1;
		memcpy(content + b1, "?iv=", 4);
		size_t b2 = lt_base64_encode(frame + 69, 16, content + b1 + 4,
					     sizeof(content) - (b1 + 4));
		if (!b2) return -1;
		content_len = b1 + 4 + b2;
		memcpy(sig, frame + 85 + L, 64);
	} else {
		return -3;
	}

	if (!lt_nostr_event_id(pk, created_at, kind, tags, content, content_len, id)) return -1;
	if (!lt_secp_verify(pk, id, sig)) return -2;

	size_t n = format_event_json(id, pk, created_at, kind, tags, content, content_len,
				     sig, out_json, cap);
	if (!n) return -1;
	if (meta) {
		meta->profile = prof;
		meta->kind = kind;
		meta->created_at = created_at;
		memcpy(meta->id, id, 32);
		memcpy(meta->pubkey, pk, 32);
	}
	return (int)n;
}

lt_plan_out_t lt_bridge_plan(const lt_plan_in_t *in)
{
	lt_plan_out_t out = { LT_BPLAN_SKIP, false, false, false };
	if (!in) return out;
	uint8_t max_h = in->direct_max_hops ? in->direct_max_hops : 2;
	bool can_path = in->has_path && in->path_hops >= 1 && in->path_hops <= max_h;
	/* 0.11.2: a routed ACK also goes back over 3 repeaters (the tag takes it as evidence, not as a path) */
	bool can_path_ack = in->has_path && in->path_hops >= 1 && in->path_hops <= LT_ACK_PATH_MAX;

	if (in->is_ack) {
		/* 0-hop flood: near form zero-hop (both 13 B near and 26 B near||routed) */
		if (!in->is_direct && in->heard_direct) {
			if (in->route == LT_ROUTE_NEAR || in->is_ack_26b) {
				out.how = LT_BPLAN_ZERO_HOP;
				out.use_routed_ack = false;
			}
			return out;
		}
		/* DIRECT arrival with route=near (copy 9 hello): near form zero-hop */
		if (in->is_direct && in->route == LT_ROUTE_NEAR) {
			out.how = LT_BPLAN_ZERO_HOP;
			out.use_routed_ack = false;
			return out;
		}
		/* Routed form: 1..3 hop flood (26 B) or DIRECT copy 11 with stored via path (13 B or 26 B) */
		if (in->route == LT_ROUTE_DIRECT && (in->is_direct ? can_path : can_path_ack)) {
			out.how = LT_BPLAN_PATH;
			out.use_routed_ack = in->is_ack_26b;
			/* the first routed ACK of a flood only (lt2svc.py, Bridge.kt): a timed ACK goes at its slot and a
			 * DIRECT copy 11 reached this bridge alone, so neither waits for a claim round */
			out.need_claim_round = !in->is_direct && !in->is_timed;
		}
		return out;
	}

	/* Command entry (mirrors quietmesh.plan) */
	bool may_flood = (in->route == LT_ROUTE_FLOOD || in->route == LT_ROUTE_BOTH);
	if (in->heard_direct) {
		/* DIRECT arrival with a stored via path (copy 11): send along path, not zero-hop */
		if (in->is_direct && can_path && in->route != LT_ROUTE_NEAR) {
			out.how = LT_BPLAN_PATH;
			out.arm_fallback = may_flood && in->fb_allowed;
			out.need_claim_round = true;
			return out;
		}
		out.how = LT_BPLAN_ZERO_HOP;
		out.arm_fallback = (in->route == LT_ROUTE_BOTH) && in->fb_allowed;
		return out;
	}
	if (in->route == LT_ROUTE_NEAR) {
		return out;
	}
	if (can_path) {
		out.how = LT_BPLAN_PATH;
		out.arm_fallback = may_flood && in->fb_allowed;
		out.need_claim_round = true;
		return out;
	}
	if (may_flood) {
		out.how = LT_BPLAN_FLOOD;
		out.need_claim_round = true;
	}
	return out;
}

size_t lt_bridge_reverse_path(const uint8_t *path, uint8_t count, uint8_t hash_size,
			      uint8_t *out, size_t cap)
{
	if (!path || !out || count == 0 || hash_size == 0 || hash_size > 3) return 0;
	size_t total = (size_t)count * hash_size;
	if (cap < total) return 0;
	for (uint8_t i = 0; i < count; i++) {
		memcpy(out + (size_t)i * hash_size,
		       path + (size_t)(count - 1 - i) * hash_size,
		       hash_size);
	}
	return total;
}

uint16_t lt_bridge_scope_code(const char *scope, uint8_t payload_type,
			      const uint8_t *payload, size_t payload_len)
{
	if (!scope || !scope[0] || !payload || !payload_len) return 0;
	uint8_t key[16];
	lt_scope_key(scope, key);
	return lt_transport_code(key, payload_type, payload, payload_len);
}

const char *lt_bridge_match_scope(uint16_t rx_code, uint8_t payload_type,
				  const uint8_t *payload, size_t payload_len,
				  const char *const *regions, size_t region_count)
{
	if (!rx_code || !payload || !payload_len || !regions) return NULL;
	for (size_t i = 0; i < region_count; i++) {
		if (!regions[i] || !regions[i][0]) continue;
		if (lt_bridge_scope_code(regions[i], payload_type, payload, payload_len) == rx_code) {
			return regions[i];
		}
	}
	return NULL;
}

/* ---------------------------------------------------------------- claim election (PROTOCOL.md 4.1, 4.3) */

void lt_bridge_claim_make(lt_claim_t *c, const uint8_t pk[32], const uint8_t y[4], uint8_t hops)
{
	uint8_t buf[36], h[32];
	memcpy(buf, pk, 32);
	memcpy(buf + 32, y, 4);
	lt_sha256(buf, sizeof(buf), h);
	memcpy(c->id, pk, LT_CLAIM_ID_LEN);
	memcpy(c->score, h, sizeof(c->score));
	c->hops = hops;
}

uint8_t lt_bridge_claim_index(const uint8_t *id, const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count)
{
	if (!p || p_count == 0) return 0;
	for (uint8_t i = 0; i < p_count; i++) {
		if (memcmp(p[i], id, LT_CLAIM_ID_LEN) == 0) return i;
	}
	return p_count;
}

int lt_bridge_claim_cmp(const lt_claim_t *a, const lt_claim_t *b, const uint8_t (*p)[LT_CLAIM_ID_LEN],
			uint8_t p_count)
{
	uint8_t ia = lt_bridge_claim_index(a->id, p, p_count), ib = lt_bridge_claim_index(b->id, p, p_count);
	if (ia != ib) return ia < ib ? -1 : 1;
	if (a->hops != b->hops) return a->hops < b->hops ? -1 : 1;
	return memcmp(a->score, b->score, sizeof(a->score));
}

size_t lt_bridge_claim_place(const lt_claim_t *mine, const lt_claim_t *rivals, size_t n,
			     const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count)
{
	size_t place = 0;
	for (size_t i = 0; i < n; i++) {
		if (memcmp(rivals[i].id, mine->id, LT_CLAIM_ID_LEN) == 0) continue;
		bool repeat = false;
		for (size_t j = 0; j < i && !repeat; j++) repeat = memcmp(rivals[j].id, rivals[i].id, LT_CLAIM_ID_LEN) == 0;
		if (repeat) continue; /* the same claim via two relays: one rival */
		if (lt_bridge_claim_cmp(&rivals[i], mine, p, p_count) < 0) place++;
	}
	return place;
}

bool lt_bridge_ack_claim_counts(bool peer, bool announced, const uint8_t *id,
				const uint8_t (*p)[LT_CLAIM_ID_LEN], uint8_t p_count)
{
	if (peer || announced) return true;
	return p_count > 0 && lt_bridge_claim_index(id, p, p_count) < p_count;
}
