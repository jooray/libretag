/*
 * Roadbeacon / Roadstr compact frames (0x0150 on #roadstr).
 * Mirrors host/src/nostrmesh/road.py bit-for-bit.
 */
#include "lt_road.h"
#include "lt_nostr.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint32_t rd_be32(const uint8_t *p)
{
	return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}

static uint16_t rd_be16(const uint8_t *p)
{
	return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static void wr_be32(uint8_t *p, uint32_t v)
{
	p[0] = (uint8_t)(v >> 24);
	p[1] = (uint8_t)(v >> 16);
	p[2] = (uint8_t)(v >> 8);
	p[3] = (uint8_t)v;
}

static void wr_be16(uint8_t *p, uint16_t v)
{
	p[0] = (uint8_t)(v >> 8);
	p[1] = (uint8_t)v;
}

static void hex_encode(const uint8_t *in, size_t len, char *out)
{
	static const char H[] = "0123456789abcdef";
	for (size_t i = 0; i < len; i++) {
		out[2 * i] = H[in[i] >> 4];
		out[2 * i + 1] = H[in[i] & 0x0F];
	}
	out[2 * len] = '\0';
}

static const struct {
	uint8_t code;
	const char *name;
	uint32_t lifetime_s;
} ROAD_TYPES[] = {
	{ 0, "police", 4u * 3600u },
	{ 1, "speed_camera", 30u * 86400u },
	{ 2, "traffic_jam", 3600u },
	{ 3, "accident", 4u * 3600u },
	{ 4, "road_closure", 24u * 3600u },
	{ 5, "construction", 15u * 86400u },
	{ 6, "hazard", 4u * 3600u },
	{ 7, "road_condition", 15u * 86400u },
	{ 8, "pothole", 7u * 86400u },
	{ 9, "fog", 4u * 3600u },
	{ 10, "ice", 4u * 3600u },
	{ 11, "animal", 3600u },
	{ 12, "police_station", 30u * 86400u },
	{ 13, "surveillance_camera", 30u * 86400u },
	{ 255, "other", 4u * 3600u },
};

const char *lt_road_type_name(uint8_t type)
{
	for (size_t i = 0; i < sizeof(ROAD_TYPES) / sizeof(ROAD_TYPES[0]); i++) {
		if (ROAD_TYPES[i].code == type) {
			return ROAD_TYPES[i].name;
		}
	}
	return NULL;
}

int lt_road_type_code(const char *name)
{
	if (!name) return -1;
	for (size_t i = 0; i < sizeof(ROAD_TYPES) / sizeof(ROAD_TYPES[0]); i++) {
		if (strcmp(ROAD_TYPES[i].name, name) == 0) {
			return ROAD_TYPES[i].code;
		}
	}
	return -1;
}

uint32_t lt_road_lifetime_s(uint8_t type)
{
	for (size_t i = 0; i < sizeof(ROAD_TYPES) / sizeof(ROAD_TYPES[0]); i++) {
		if (ROAD_TYPES[i].code == type) {
			return ROAD_TYPES[i].lifetime_s;
		}
	}
	return 0;
}

static const char *status_name(uint8_t status)
{
	if (status == 0) return "no_longer_there";
	if (status == 1) return "still_there";
	return NULL;
}

void lt_road_geohash(int32_t lat_e6, int32_t lon_e6, uint8_t precision, char *out)
{
	static const char B32[] = "0123456789bcdefghjkmnpqrstuvwxyz";
	double lat = (double)lat_e6 / 1e6;
	double lon = (double)lon_e6 / 1e6;
	double lat_r[2] = { -90.0, 90.0 };
	double lon_r[2] = { -180.0, 180.0 };
	uint8_t o = 0, bit = 0, ch = 0;
	bool is_lon = true;

	while (o < precision) {
		double *rng = is_lon ? lon_r : lat_r;
		double v = is_lon ? lon : lat;
		double mid = (rng[0] + rng[1]) / 2.0;
		if (v >= mid) {
			ch |= (uint8_t)(1u << (4u - bit));
			rng[0] = mid;
		} else {
			rng[1] = mid;
		}
		is_lon = !is_lon;
		bit++;
		if (bit == 5) {
			out[o++] = B32[ch];
			bit = 0;
			ch = 0;
		}
	}
	out[o] = '\0';
}

static void fmt_e6(int32_t v, char *out, size_t cap)
{
	const char *sign = v < 0 ? "-" : "";
	uint32_t m = v < 0 ? (uint32_t)(-(int64_t)v) : (uint32_t)v;
	snprintf(out, cap, "%s%lu.%06lu", sign, (unsigned long)(m / 1000000u),
		 (unsigned long)(m % 1000000u));
}

/* Strict UTF-8 check + reject all ASCII control chars (<0x20 or 0x7F). */
static bool valid_comment_utf8(const uint8_t *b, size_t len)
{
	size_t i = 0;
	while (i < len) {
		uint8_t c = b[i];
		if (c < 0x20 || c == 0x7F) return false;
		if (c < 0x80) {
			i++;
		} else if ((c & 0xE0) == 0xC0) {
			if (i + 1 >= len) return false;
			if ((b[i + 1] & 0xC0) != 0x80) return false;
			if (c < 0xC2) return false; /* overlong */
			i += 2;
		} else if ((c & 0xF0) == 0xE0) {
			if (i + 2 >= len) return false;
			uint8_t c1 = b[i + 1], c2 = b[i + 2];
			if ((c1 & 0xC0) != 0x80 || (c2 & 0xC0) != 0x80) return false;
			if (c == 0xE0 && c1 < 0xA0) return false; /* overlong */
			if (c == 0xED && c1 >= 0xA0) return false; /* surrogate */
			i += 3;
		} else if ((c & 0xF8) == 0xF0) {
			if (i + 3 >= len) return false;
			uint8_t c1 = b[i + 1], c2 = b[i + 2], c3 = b[i + 3];
			if ((c1 & 0xC0) != 0x80 || (c2 & 0xC0) != 0x80 || (c3 & 0xC0) != 0x80) return false;
			if (c == 0xF0 && c1 < 0x90) return false;
			if (c > 0xF4 || (c == 0xF4 && c1 >= 0x90)) return false;
			i += 4;
		} else {
			return false;
		}
	}
	return true;
}

static size_t build_tags_json(const lt_road_event_t *ev, char *out, size_t cap)
{
	int n;
	if (ev->is_vote) {
		char rh[65];
		const char *st = status_name(ev->status);
		if (!st) return 0;
		hex_encode(ev->report_id, 32, rh);
		n = snprintf(out, cap, "[[\"e\",\"%s\"],[\"status\",\"%s\"]]", rh, st);
	} else {
		const char *tn = lt_road_type_name(ev->type);
		if (!tn) return 0;
		char lat_s[20], lon_s[20], g4[5], g5[6], g6[7];
		fmt_e6(ev->lat_e6, lat_s, sizeof(lat_s));
		fmt_e6(ev->lon_e6, lon_s, sizeof(lon_s));
		lt_road_geohash(ev->lat_e6, ev->lon_e6, 4, g4);
		lt_road_geohash(ev->lat_e6, ev->lon_e6, 5, g5);
		lt_road_geohash(ev->lat_e6, ev->lon_e6, 6, g6);
		if (ev->maxspeed) {
			n = snprintf(out, cap,
				"[[\"lat\",\"%s\"],[\"lon\",\"%s\"],[\"g\",\"%s\"],[\"g\",\"%s\"],"
				"[\"g\",\"%s\"],[\"t\",\"%s\"],[\"expiration\",\"%lu\"],[\"maxspeed\",\"%u\"]]",
				lat_s, lon_s, g4, g5, g6, tn,
				(unsigned long)ev->expiration, (unsigned)ev->maxspeed);
		} else {
			n = snprintf(out, cap,
				"[[\"lat\",\"%s\"],[\"lon\",\"%s\"],[\"g\",\"%s\"],[\"g\",\"%s\"],"
				"[\"g\",\"%s\"],[\"t\",\"%s\"],[\"expiration\",\"%lu\"]]",
				lat_s, lon_s, g4, g5, g6, tn,
				(unsigned long)ev->expiration);
		}
	}
	if (n < 0 || (size_t)n >= cap) return 0;
	return (size_t)n;
}

int lt_road_decode_verify(const uint8_t *frame, size_t len, lt_road_event_t *ev)
{
	if (!frame || !ev || len == 0) return -1;
	memset(ev, 0, sizeof(*ev));

	uint8_t flags = frame[0];
	if ((flags >> 4) != 0) return -1;
	if ((flags & 0x03) != 0) return -1;
	ev->flags = flags;
	ev->is_vote = (flags & 0x08) != 0;

	if (ev->is_vote) {
		if (len != LT_ROAD_VOTE_LEN) return -1;
		memcpy(ev->pubkey, frame + 1, 32);
		ev->created_at = rd_be32(frame + 33);
		memcpy(ev->report_id, frame + 37, 32);
		ev->status = frame[69];
		if (!status_name(ev->status)) return -2;
		memcpy(ev->sig, frame + 70, 64);
	} else {
		if (len < LT_ROAD_REPORT_BASE) return -1;
		uint8_t clen = frame[52];
		if (clen > LT_ROAD_MAX_COMMENT_DEC || len != (size_t)(LT_ROAD_REPORT_BASE + clen)) {
			return -1;
		}
		memcpy(ev->pubkey, frame + 1, 32);
		ev->created_at = rd_be32(frame + 33);
		ev->lat_e6 = (int32_t)rd_be32(frame + 37);
		ev->lon_e6 = (int32_t)rd_be32(frame + 41);
		ev->type = frame[45];
		ev->expiration = rd_be32(frame + 46);
		ev->maxspeed = rd_be16(frame + 50);
		if (!lt_road_type_name(ev->type)) return -2;
		if (ev->lat_e6 < -90000000 || ev->lat_e6 > 90000000 ||
		    ev->lon_e6 < -180000000 || ev->lon_e6 > 180000000) {
			return -2;
		}
		if (ev->maxspeed != 0 && (ev->maxspeed < 5 || ev->maxspeed > 300)) return -2;
		if (!valid_comment_utf8(frame + 53, clen)) return -2;
		memcpy(ev->comment, frame + 53, clen);
		ev->comment[clen] = '\0';
		ev->comment_len = clen;
		memcpy(ev->sig, frame + 53 + clen, 64);
	}

	char tags[256];
	if (!build_tags_json(ev, tags, sizeof(tags))) return -2;

	uint16_t kind = ev->is_vote ? LT_ROAD_KIND_VOTE : LT_ROAD_KIND_REPORT;
	if (!lt_nostr_event_id(ev->pubkey, ev->created_at, kind, tags,
			       ev->comment, ev->comment_len, ev->id)) {
		return -2;
	}
	if (!lt_secp_verify(ev->pubkey, ev->id, ev->sig)) {
		return -3;
	}
	return 0;
}

size_t lt_road_encode(const lt_road_event_t *ev, uint8_t *out, size_t cap)
{
	if (!ev || !out) return 0;
	size_t flen;
	if (ev->is_vote) {
		if (!status_name(ev->status) || ev->comment_len != 0) return 0;
		flen = LT_ROAD_VOTE_LEN;
		if (cap < flen) return 0;
		out[0] = (uint8_t)(0x08 | (ev->flags & 0x04));
		memcpy(out + 1, ev->pubkey, 32);
		wr_be32(out + 33, ev->created_at);
		memcpy(out + 37, ev->report_id, 32);
		out[69] = ev->status;
		memcpy(out + 70, ev->sig, 64);
	} else {
		if (!lt_road_type_name(ev->type)) return 0;
		if (ev->lat_e6 < -90000000 || ev->lat_e6 > 90000000 ||
		    ev->lon_e6 < -180000000 || ev->lon_e6 > 180000000) return 0;
		if (ev->maxspeed != 0 && (ev->maxspeed < 5 || ev->maxspeed > 300)) return 0;
		if (ev->comment_len > LT_ROAD_MAX_COMMENT_ENC) return 0;
		if (!valid_comment_utf8((const uint8_t *)ev->comment, ev->comment_len)) return 0;
		flen = (size_t)LT_ROAD_REPORT_BASE + ev->comment_len;
		if (cap < flen) return 0;
		out[0] = (uint8_t)(ev->flags & 0x04);
		memcpy(out + 1, ev->pubkey, 32);
		wr_be32(out + 33, ev->created_at);
		wr_be32(out + 37, (uint32_t)ev->lat_e6);
		wr_be32(out + 41, (uint32_t)ev->lon_e6);
		out[45] = ev->type;
		wr_be32(out + 46, ev->expiration);
		wr_be16(out + 50, ev->maxspeed);
		out[52] = ev->comment_len;
		if (ev->comment_len) memcpy(out + 53, ev->comment, ev->comment_len);
		memcpy(out + 53 + ev->comment_len, ev->sig, 64);
	}

	lt_road_event_t back;
	if (lt_road_decode_verify(out, flen, &back) != 0) return 0;
	return flen;
}

size_t lt_road_to_nostr_event_json(const lt_road_event_t *ev, char *out, size_t cap)
{
	char id_h[65], pk_h[65], sig_h[129], tags[256];
	if (!ev || !out || !build_tags_json(ev, tags, sizeof(tags))) return 0;
	hex_encode(ev->id, 32, id_h);
	hex_encode(ev->pubkey, 32, pk_h);
	hex_encode(ev->sig, 64, sig_h);
	uint16_t kind = ev->is_vote ? LT_ROAD_KIND_VOTE : LT_ROAD_KIND_REPORT;

	int n = snprintf(out, cap,
		"[\"EVENT\",{\"id\":\"%s\",\"pubkey\":\"%s\",\"created_at\":%lu,"
		"\"kind\":%u,\"tags\":%s,\"content\":\"",
		id_h, pk_h, (unsigned long)ev->created_at, (unsigned)kind, tags);
	if (n < 0 || (size_t)n >= cap) return 0;
	size_t o = (size_t)n;

	for (size_t i = 0; i < ev->comment_len; i++) {
		char c = ev->comment[i];
		if (c == '"' || c == '\\') {
			if (o + 2 >= cap) return 0;
			out[o++] = '\\';
			out[o++] = c;
		} else {
			if (o + 1 >= cap) return 0;
			out[o++] = c;
		}
	}

	int tail = snprintf(out + o, cap - o, "\",\"sig\":\"%s\"}]", sig_h);
	if (tail < 0 || o + (size_t)tail >= cap) return 0;
	return o + (size_t)tail;
}
