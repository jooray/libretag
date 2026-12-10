/* Country lookup, network plan and scoped packets (lt_region). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../lt_core.h"
#include "../lt_region.h"
#include "country_sea_cells.h"

static int fails;
#define CHECK(c)                                                       \
	do {                                                           \
		if (!(c)) {                                            \
			printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); \
			fails++;                                       \
		}                                                      \
	} while (0)

#define E7(x) ((int32_t)((x) * 1e7))

static const char *iso_at(double lat, double lon)
{
	return lt_countries[lt_country_at(E7(lat), E7(lon))].iso;
}

static size_t plan(double lat, double lon, lt_net_t *n)
{
	return lt_region_plan(E7(lat), E7(lon), 15000, n);
}

/* the tracker's production radii (main_tracker.cpp BORDER_M, COUNTRY_KEEP_M) */
#define BORDER_M 3000U
#define COUNTRY_KEEP_M 1500U

static size_t plan3(double lat, double lon, lt_net_t *n)
{
	return lt_region_plan(E7(lat), E7(lon), BORDER_M, n);
}

static bool near_has(double lat, double lon, uint32_t r, const char *iso)
{
	uint8_t near[16];
	size_t k = lt_countries_near(E7(lat), E7(lon), r, near, sizeof(near));

	for (size_t i = 0; i < k; i++) {
		if (!strcmp(lt_countries[near[i]].iso, iso)) return true;
	}
	return false;
}

static bool cell_in(const uint32_t *cells, size_t n, double lat, double lon)
{
	const lt_grid_t *g = &lt_country_grid;
	uint32_t id = (uint32_t)((E7(lat) - g->lat0_e7) / g->res_e7) * g->cols + (uint32_t)((E7(lon) - g->lon0_e7) / g->res_e7);
	size_t lo = 0, hi = n;

	while (lo < hi) {
		size_t m = (lo + hi) / 2;
		if (cells[m] < id) lo = m + 1;
		else hi = m;
	}
	return lo < n && cells[lo] == id;
}

int main(void)
{
	struct {
		double lat, lon;
		const char *iso;
	} places[] = {
		{48.1486, 17.1077, "SK"}, /* Bratislava */
		{48.7164, 21.2611, "SK"}, /* Kosice */
		{49.2231, 18.7394, "SK"}, /* Zilina */
		{47.4979, 19.0402, "HU"}, /* Budapest */
		{50.0755, 14.4378, "CZ"}, /* Praha */
		{49.1951, 16.6068, "CZ"}, /* Brno */
		{48.2082, 16.3738, "AT"}, /* Wien */
		{50.0647, 19.9450, "PL"}, /* Krakow */
		{52.5200, 13.4050, "DE"}, /* Berlin */
		{52.3676, 4.9041, "NL"},  /* Amsterdam */
		{38.7223, -9.1393, "PT"}, /* Lisboa */
		{46.9480, 7.4474, "CH"},  /* Bern */
		{64.1466, -21.9426, "IS"}, /* Reykjavik (coastal cell) */
		{50.4501, 30.5234, "??"}, /* Kyiv: no preset known */
		{43.0, 15.5, "??"},       /* Adriatic */
		{10.0, 10.0, "??"},       /* outside the grid */
	};
	for (size_t i = 0; i < sizeof(places) / sizeof(places[0]); i++) {
		const char *got = iso_at(places[i].lat, places[i].lon);
		if (strcmp(got, places[i].iso)) {
			printf("FAIL %.4f,%.4f: %s, expected %s\n", places[i].lat, places[i].lon, got, places[i].iso);
			fails++;
		}
	}

	lt_net_t n[LT_REGION_MAX_NETS];
	/* Banska Bystrica: deep in SK -> one copy, scope sk, 2-byte path hashes */
	CHECK(plan(48.7363, 19.1462, n) == 1);
	CHECK(!strcmp(lt_countries[n[0].country].iso, "SK"));
	CHECK(n[0].scope && !strcmp(n[0].scope, "sk"));
	CHECK(n[0].path_hash_size == 2);
	CHECK(lt_presets[n[0].preset].sf == 7);

	/* Komarno: SK/HU border, same radio settings -> one copy in sk (0.11.2; unscoped before) */
	CHECK(plan(47.7630, 18.1280, n) == 1);
	CHECK(n[0].scope && !strcmp(n[0].scope, "sk"));
	CHECK(n[0].path_hash_size == 2);
	/* Basel and Geneve: CH next to DE and FR on the same radio. Swiss repeaters deny unscoped floods, so
	 * the copy has to carry ch (0.11.2) */
	CHECK(plan(47.5596, 7.5886, n) == 1 && !strcmp(lt_countries[n[0].country].iso, "CH") && n[0].scope &&
	      !strcmp(n[0].scope, "ch"));
	CHECK(plan(46.2044, 6.1432, n) == 1 && !strcmp(lt_countries[n[0].country].iso, "CH") && n[0].scope &&
	      !strcmp(n[0].scope, "ch"));

	/* Bratislava: SK + AT (SF8) -> two networks, SK first (HU merged unscoped if near) */
	size_t k = plan(48.1486, 17.1077, n);
	CHECK(k == 2);
	CHECK(!strcmp(lt_countries[n[0].country].iso, "SK"));
	CHECK(lt_presets[n[0].preset].sf == 7);
	CHECK(lt_presets[n[1].preset].sf == 8 && n[1].path_hash_size == 1 && n[1].scope && !strcmp(n[1].scope, "at"));

	/* 0.11.1: country scopes from the community catalogues */
	CHECK(plan(47.4979, 19.0402, n) == 1 && n[0].scope && !strcmp(n[0].scope, "hu")); /* Budapest */
	CHECK(plan(52.5163, 13.3777, n) == 1 && n[0].scope && !strcmp(n[0].scope, "de")); /* Brandenburger Tor */
	CHECK(plan(52.3731, 4.8932, n) == 1 && n[0].scope && !strcmp(n[0].scope, "nl"));  /* Dam, Amsterdam */
	CHECK(plan(46.9480, 7.4474, n) == 1 && n[0].scope && !strcmp(n[0].scope, "ch"));  /* Bundeshaus, Bern */
	CHECK(plan(52.2297, 21.0122, n) == 1 && n[0].scope && !strcmp(n[0].scope, "pl")); /* Warszawa */

	/* Cadca: SK/CZ/PL corner -> SK (or merged) and CZ on another frequency */
	k = plan(49.4380, 18.7900, n);
	CHECK(k == 2);

	/* Kyiv and the sea: nothing known, keep the last network */
	CHECK(plan(50.4501, 30.5234, n) == 0);
	CHECK(plan(43.0, 15.5, n) == 0);

	/* region key and transport code (reference: Python hashlib/hmac) */
	uint8_t key[16];
	lt_scope_key("sk", key);
	static const uint8_t sk_key[16] = {0xc2, 0x6e, 0xce, 0xfb, 0x90, 0x0f, 0xce, 0x28,
	                                   0x90, 0x3c, 0x71, 0x00, 0x64, 0x85, 0x8d, 0x66};
	CHECK(!memcmp(key, sk_key, 16));
	lt_scope_key("#sk", key);
	CHECK(!memcmp(key, sk_key, 16));

	uint8_t pkt[64];
	pkt[0] = LT_MC_HDR_REPORT_FLOOD;
	pkt[1] = 0;
	for (int i = 0; i < 37; i++) pkt[2 + i] = (uint8_t)i;
	size_t l = lt_packet_set_route(pkt, 39, sizeof(pkt), 2, key);
	CHECK(l == 43);
	CHECK(pkt[0] == 0x18);                    /* TRANSPORT_FLOOD | GRP_DATA */
	CHECK(pkt[1] == 0x58 && pkt[2] == 0x42);  /* HMAC[0:2] */
	CHECK(pkt[3] == 0 && pkt[4] == 0);
	CHECK(pkt[5] == 0x40);                    /* 2-byte hashes, 0 hops */
	CHECK(pkt[6] == 0 && pkt[42] == 36);
	const uint8_t *p;
	CHECK(lt_packet_grp_payload(pkt, l, &p) == 37 && p == pkt + 6);

	/* unscoped: only the hash size */
	pkt[0] = LT_MC_HDR_REPORT_FLOOD;
	pkt[1] = 0;
	CHECK(lt_packet_set_route(pkt, 39, sizeof(pkt), 2, NULL) == 39);
	CHECK(pkt[0] == 0x19 && pkt[1] == 0x40);
	/* too small a buffer */
	pkt[1] = 0;
	CHECK(lt_packet_set_route(pkt, 39, 40, 1, key) == 0);

	/* regions inside the country (kraje): each seat's centre, a few towns, near borders, outside */
	struct {
		double lat, lon;
		const char *net, *scope;
	} kraje[] = {
		{48.1486, 17.1077, "sk", "sk-ba"}, /* Bratislava */
		{48.3774, 17.5872, "sk", "sk-tt"}, /* Trnava */
		{48.8945, 18.0444, "sk", "sk-tn"}, /* Trencin */
		{48.3069, 18.0864, "sk", "sk-nr"}, /* Nitra */
		{49.2231, 18.7394, "sk", "sk-za"}, /* Zilina */
		{48.7395, 19.1532, "sk", "sk-bb"}, /* Banska Bystrica */
		{48.9975, 21.2393, "sk", "sk-po"}, /* Presov */
		{48.7164, 21.2611, "SK", "sk-ke"}, /* Kosice, network code in capitals */
		{48.4360, 17.0190, "sk", "sk-ba"}, /* Malacky */
		{48.2196, 17.4000, "sk", "sk-ba"}, /* Senec */
		{48.8450, 17.2260, "sk", "sk-tt"}, /* Skalica */
		{48.5918, 17.8274, "sk", "sk-tt"}, /* Piestany */
		{47.7631, 18.1286, "sk", "sk-nr"}, /* Komarno, on the Danube */
		{49.1200, 18.3260, "sk", "sk-tn"}, /* Puchov */
		{49.0650, 18.9210, "sk", "sk-za"}, /* Martin */
		{48.3320, 19.6670, "sk", "sk-bb"}, /* Lucenec */
		{49.0614, 20.2980, "sk", "sk-po"}, /* Poprad */
		{48.6600, 20.5320, "sk", "sk-ke"}, /* Roznava */
		{48.2082, 16.3738, "sk", NULL},    /* Wien */
		{47.4979, 19.0402, "sk", NULL},    /* Budapest */
		{50.0647, 19.9450, "sk", NULL},    /* Krakow */
		{49.1951, 16.6068, "sk", NULL},    /* Brno */
		{48.1031, 20.7784, "sk", NULL},    /* Miskolc */
		{50.0875, 14.4213, "cz", "cz-pha"}, /* Praha */
		{50.1473, 14.1029, "cz", "cz-stc"}, /* Kladno */
		{48.9745, 14.4743, "cz", "cz-jhc"}, /* Ceske Budejovice */
		{49.7475, 13.3776, "cz", "cz-plz"}, /* Plzen */
		{50.2310, 12.8711, "cz", "cz-kvk"}, /* Karlovy Vary */
		{50.6607, 14.0323, "cz", "cz-ulk"}, /* Usti nad Labem */
		{50.7671, 15.0562, "cz", "cz-lbk"}, /* Liberec */
		{50.2092, 15.8328, "cz", "cz-hkk"}, /* Hradec Kralove */
		{50.0343, 15.7812, "cz", "cz-pak"}, /* Pardubice */
		{49.3961, 15.5912, "cz", "cz-vys"}, /* Jihlava */
		{49.1951, 16.6068, "CZ", "cz-jmk"}, /* Brno, network code in capitals */
		{49.5938, 17.2509, "cz", "cz-olk"}, /* Olomouc */
		{49.2265, 17.6707, "cz", "cz-zlk"}, /* Zlin */
		{49.8347, 18.2820, "cz", "cz-msk"}, /* Ostrava */
		{48.8555, 16.0488, "cz", "cz-jmk"}, /* Znojmo */
		{50.0767, 12.3707, "cz", "cz-kvk"}, /* Cheb */
		{49.9531, 18.0013, "cz", "cz-msk"}, /* Opava */
		{50.1478, 14.1029, "sk", NULL},     /* Kladno on the Slovak network */
		{48.1486, 17.1077, "cz", NULL},     /* Bratislava on the Czech network */
		{52.5200, 13.4050, "cz", NULL},     /* Berlin */
		{48.2085, 16.3731, "at", "at-w"},    /* Stephansdom, Wien */
		{48.2047, 15.6256, "at", "at-noe"},  /* St. Poelten */
		{47.8456, 16.5233, "at", "at-bgld"}, /* Eisenstadt */
		{46.6247, 14.3053, "at", "at-ktn"},  /* Klagenfurt */
		{47.0707, 15.4395, "at", "at-stmk"}, /* Graz */
		{48.3069, 14.2858, "AT", "at-ooe"},  /* Linz, network code in capitals */
		{47.8095, 13.0550, "at", "at-sbg"},  /* Salzburg */
		{47.2692, 11.4041, "at", "at-t"},    /* Innsbruck */
		{47.5031, 9.7471, "at", "at-vbg"},   /* Bregenz */
		{52.5163, 13.3777, "de", "de-be"},   /* Brandenburger Tor */
		{52.3906, 13.0645, "de", "de-bb"},   /* Potsdam */
		{48.1374, 11.5755, "de", "de-by"},   /* Marienplatz, Muenchen */
		{48.7784, 9.1800, "de", "de-bw"},    /* Stuttgart */
		{53.0758, 8.8072, "de", "de-hb"},    /* Bremen */
		{53.5511, 9.9937, "de", "de-hh"},    /* Hamburg */
		{50.0782, 8.2398, "de", "de-he"},    /* Wiesbaden */
		{53.6355, 11.4012, "de", "de-mv"},   /* Schwerin */
		{52.3759, 9.7320, "de", "de-ni"},    /* Hannover */
		{51.2277, 6.7735, "de", "de-nw"},    /* Duesseldorf */
		{49.9929, 8.2473, "de", "de-rp"},    /* Mainz */
		{54.3233, 10.1228, "de", "de-sh"},   /* Kiel */
		{49.2402, 6.9969, "de", "de-sl"},    /* Saarbruecken */
		{51.0504, 13.7373, "de", "de-sn"},   /* Dresden */
		{52.1205, 11.6276, "de", "de-st"},   /* Magdeburg */
		{50.9848, 11.0299, "de", "de-th"},   /* Erfurt */
		{52.3731, 4.8932, "nl", "nl-nh"},    /* Dam, Amsterdam */
		{52.0799, 4.3113, "nl", "nl-zh"},    /* Den Haag */
		{52.0907, 5.1214, "nl", "nl-ut"},    /* Utrecht */
		{53.2194, 6.5665, "nl", "nl-gr"},    /* Groningen */
		{53.2012, 5.7999, "nl", "nl-fr"},    /* Leeuwarden */
		{52.9928, 6.5642, "nl", "nl-dr"},    /* Assen */
		{52.5168, 6.0830, "nl", "nl-ov"},    /* Zwolle */
		{52.5185, 5.4714, "nl", "nl-fl"},    /* Lelystad */
		{51.9851, 5.8987, "nl", "nl-ge"},    /* Arnhem */
		{51.4988, 3.6110, "nl", "nl-ze"},    /* Middelburg */
		{51.6978, 5.3037, "nl", "nl-nb"},    /* 's-Hertogenbosch */
		{50.8514, 5.6910, "nl", "nl-li"},    /* Maastricht */
		{47.4979, 19.0402, "at", NULL},      /* Budapest on the Austrian network */
		{48.1486, 17.1077, "at", "at-noe"},  /* Bratislava: within the 5 km halo of Niederoesterreich */
		{10.0, 10.0, "sk", NULL},          /* outside the grid */
		{48.1486, 17.1077, "hu", NULL},    /* another home network: no regions */
		{47.4979, 19.0402, "hu", NULL},    /* Budapest: Hungary has one flat region */
		{48.1486, 17.1077, NULL, NULL},    /* no home network */
	};
	for (size_t i = 0; i < sizeof(kraje) / sizeof(kraje[0]); i++) {
		const char *got = lt_subregion_scope(kraje[i].net, lt_subregion_at(kraje[i].net, E7(kraje[i].lat), E7(kraje[i].lon)));
		if ((got == NULL) != (kraje[i].scope == NULL) || (got && strcmp(got, kraje[i].scope))) {
			printf("FAIL kraj %.4f,%.4f: %s, expected %s\n", kraje[i].lat, kraje[i].lon, got ? got : "none",
			       kraje[i].scope ? kraje[i].scope : "none");
			fails++;
		}
	}
	/* every Slovak point the country raster names SK has a kraj */
	{
		unsigned sk = 0, none = 0;
		for (double la = 47.70; la < 49.65; la += 0.01) {
			for (double lo = 16.80; lo < 22.60; lo += 0.01) {
				if (strcmp(iso_at(la, lo), "SK")) continue;
				sk++;
				if (!lt_subregion_at("sk", E7(la), E7(lo))) none++;
			}
		}
		CHECK(sk > 40000 && none == 0);
	}
	/* every Czech point the country raster names CZ has a kraj */
	{
		unsigned cz = 0, none = 0;
		for (double la = 48.55; la < 51.06; la += 0.01) {
			for (double lo = 12.09; lo < 18.86; lo += 0.01) {
				if (strcmp(iso_at(la, lo), "CZ")) continue;
				cz++;
				if (!lt_subregion_at("cz", E7(la), E7(lo))) none++;
			}
		}
		CHECK(cz > 70000 && none == 0);
	}
	/* every Austrian point the country raster names AT has a Bundesland (landlocked, 5 km halo) */
	{
		unsigned at = 0, none = 0;
		for (double la = 46.37; la < 49.03; la += 0.01) {
			for (double lo = 9.53; lo < 17.17; lo += 0.01) {
				if (strcmp(iso_at(la, lo), "AT")) continue;
				at++;
				if (!lt_subregion_at("at", E7(la), E7(lo))) none++;
			}
		}
		CHECK(at > 70000 && none == 0);
	}
	/* Germany and the Netherlands have a coast: the country raster takes the sea cells an outline crosses
	 * and one cell (COAST_CELLS = 1) of spill. gen_country_grid.py lists those cells (country_sea_cells.h),
	 * so land and water are checked apart: every point of a land cell (its centre on the country's land,
	 * so the point is within 3.3 km of land) has a state or province; water beyond the 5 km halo of
	 * gen_subregion_grid.py (North Sea, Baltic bays, the Wadden Sea, Jadebusen) has none, and there the
	 * tag floods in de / nl, which is right on water. Natural Earth's land also holds water: Lake
	 * Constance (shared, no border in the lake) and one cell of the Jade mouth, counted as water here. */
	{
		static const double ne_water[][4] = {{47.45, 47.80, 8.90, 9.80}, {53.70, 53.76, 8.10, 8.16}};
		static const struct {
			const char *iso, *net;
			double la0, la1, lo0, lo1;
			const uint32_t *sea;
			size_t n_sea;
			unsigned min_land, max_sea_none;
		} cc[] = {
			{"DE", "de", 47.20, 55.10, 5.80, 15.10, SEA_CELLS_DE, sizeof(SEA_CELLS_DE) / 4, 400000, 4000},
			{"NL", "nl", 50.70, 53.70, 3.30, 7.30, SEA_CELLS_NL, sizeof(SEA_CELLS_NL) / 4, 40000, 600},
		};
		for (size_t q = 0; q < 2; q++) {
			unsigned land = 0, land_none = 0, sea = 0, sea_none = 0;
			for (double la = cc[q].la0; la < cc[q].la1; la += 0.01) {
				for (double lo = cc[q].lo0; lo < cc[q].lo1; lo += 0.01) {
					if (strcmp(iso_at(la, lo), cc[q].iso)) continue;
					bool none = !lt_subregion_at(cc[q].net, E7(la), E7(lo));
					bool water = false;
					for (size_t w = 0; w < 2; w++) {
						water |= la >= ne_water[w][0] && la < ne_water[w][1] && lo >= ne_water[w][2] &&
							 lo < ne_water[w][3];
					}
					if (water || cell_in(cc[q].sea, cc[q].n_sea, la, lo)) {
						sea++;
						sea_none += none;
					} else {
						land++;
						land_none += none;
						if (none) printf("FAIL %s land %.2f,%.2f without a region\n", cc[q].iso, la, lo);
					}
				}
			}
			printf("%s: %u land points (%u without a region), %u water points (%u without)\n", cc[q].iso, land,
			       land_none, sea, sea_none);
			if (!(land > cc[q].min_land && land_none == 0 && sea_none < cc[q].max_sea_none)) {
				printf("FAIL %s: %u land points (%u without a region), %u sea points (%u without)\n", cc[q].iso,
				       land, land_none, sea, sea_none);
				fails++;
			}
		}
	}
	/* islands and coastal towns: their own country and a region (0.11.2: Borkum was NL, Helgoland unknown) */
	{
		static const struct {
			double lat, lon;
			const char *iso, *scope;
		} isl[] = {
			{53.5880, 6.6700, "DE", "de-ni"}, /* Borkum, 5 km from the Dutch coast */
			{53.6800, 7.0000, "DE", "de-ni"}, /* Juist */
			{53.7070, 7.1500, "DE", "de-ni"}, /* Norderney */
			{54.1820, 7.8900, "DE", "de-sh"}, /* Helgoland */
			{53.9220, 8.4960, "DE", "de-hh"}, /* Neuwerk: not in Natural Earth, EXTRA_ISLANDS */
			{54.9100, 8.3100, "DE", "de-sh"}, /* Sylt, List */
			{54.4400, 11.1900, "DE", "de-sh"}, /* Fehmarn */
			{54.5100, 13.6400, "DE", "de-mv"}, /* Ruegen, Sassnitz */
			{47.6600, 9.1750, "DE", "de-bw"}, /* Konstanz */
			{47.5460, 9.6840, "DE", "de-by"}, /* Lindau */
			{53.0500, 4.8000, "NL", "nl-nh"}, /* Texel */
			{53.2960, 5.0700, "NL", "nl-fr"}, /* Vlieland */
			{53.3700, 5.2200, "NL", "nl-fr"}, /* Terschelling */
			{53.4500, 5.7200, "NL", "nl-fr"}, /* Ameland */
			{53.4800, 6.1600, "NL", "nl-fr"}, /* Schiermonnikoog */
			{51.4420, 3.5730, "NL", "nl-ze"}, /* Vlissingen */
		};
		for (size_t i = 0; i < sizeof(isl) / sizeof(isl[0]); i++) {
			const char *iso = iso_at(isl[i].lat, isl[i].lon);
			char net[3] = {(char)(isl[i].iso[0] | 0x20), (char)(isl[i].iso[1] | 0x20), 0};
			const char *s = lt_subregion_scope(net, lt_subregion_at(net, E7(isl[i].lat), E7(isl[i].lon)));
			if (strcmp(iso, isl[i].iso) || !s || strcmp(s, isl[i].scope)) {
				printf("FAIL island %.4f,%.4f: %s %s, expected %s %s\n", isl[i].lat, isl[i].lon, iso, s ? s : "none",
				       isl[i].iso, isl[i].scope);
				fails++;
			}
			/* at the tracker's radius: its own network first, and its country is kept within 1.5 km */
			size_t k = plan3(isl[i].lat, isl[i].lon, n);
			if (!k || strcmp(lt_countries[n[0].country].iso, isl[i].iso) ||
			    !near_has(isl[i].lat, isl[i].lon, COUNTRY_KEEP_M, isl[i].iso)) {
				printf("FAIL island %.4f,%.4f: plan at %u m starts with %s\n", isl[i].lat, isl[i].lon, BORDER_M,
				       k ? lt_countries[n[0].country].iso : "nothing");
				fails++;
			}
		}
		/* Borkum (0.11.2): the town, the lighthouse and the harbour are DE only at the tracker's 3 km, so a
		 * tag that arrives on the Dutch network (SF7, ferry from Eemshaven) switches to DE/SF8 with the first
		 * fix on the island; plan_networks keeps the current radio only while that network is a candidate.
		 * On the water of the Ems, closer to the Dutch coast, both are candidates and it keeps NL. */
		static const double borkum[][2] = {{53.5880, 6.6700}, {53.5872, 6.6631}, {53.5560, 6.7480}};
		for (size_t i = 0; i < 3; i++) {
			CHECK(plan3(borkum[i][0], borkum[i][1], n) == 1 && !strcmp(lt_countries[n[0].country].iso, "DE") &&
			      n[0].scope && !strcmp(n[0].scope, "de") && lt_presets[n[0].preset].sf == 8);
		}
		/* with the old 15 km planning radius the Dutch network is a second candidate (copy 1 on SF7) */
		CHECK(plan(53.5880, 6.6700, n) == 2 && !strcmp(lt_countries[n[0].country].iso, "DE") && n[0].scope &&
		      !strcmp(n[0].scope, "de") && !strcmp(lt_countries[n[1].country].iso, "NL"));
	}
	/* Border towns that the 0.05 degree raster puts on the neighbour's cell. A second scoped copy on the
	 * same radio is impossible (repeaters mark the packet seen before the region check), so these send in
	 * the neighbour's scope (main_tracker.cpp plan_networks keeps the last country while it is within
	 * 1.5 km, which covers the first two). A 0.025 degree raster would fix the first two
	 * only, at 2.3 times the flash. Pinned so that a change of the raster is seen. */
	{
		CHECK(!strcmp(iso_at(47.7980, 18.7180), "HU")); /* Sturovo (SK) */
		CHECK(!strcmp(iso_at(47.6510, 9.1750), "DE"));  /* Kreuzlingen (CH) */
		CHECK(!strcmp(iso_at(45.8320, 9.0320), "IT"));  /* Chiasso (CH) */
		CHECK(!strcmp(iso_at(47.8380, 12.9760), "AT")); /* Freilassing (DE) */
		/* The tracker keeps its country while that country is within 1.5 km on the raster (GNSS jitter
		 * across a cell edge). Sturovo and Kreuzlingen have their own country within 250 m, so a tag
		 * that came from it keeps it there; Chiasso (2.25 km) and Freilassing (2 km) do not. */
		static const struct {
			double lat, lon;
			const char *own;
			bool kept;
		} bt[] = {{47.7980, 18.7180, "SK", true}, {47.6510, 9.1750, "CH", true},
		          {45.8320, 9.0320, "CH", false}, {47.8380, 12.9760, "DE", false}};
		for (size_t i = 0; i < 4; i++) {
			uint8_t near[16];
			size_t nn = lt_countries_near(E7(bt[i].lat), E7(bt[i].lon), 1500, near, sizeof(near));
			bool has = false;
			for (size_t j = 0; j < nn; j++) has |= !strcmp(lt_countries[near[j]].iso, bt[i].own);
			if (has != bt[i].kept) {
				printf("FAIL border town %.4f,%.4f: %s within 1.5 km %d\n", bt[i].lat, bt[i].lon, bt[i].own, has);
				fails++;
			}
		}
	}
	/* hysteresis at the Trnava/Nitra border: walk east along 48.35 N to the first sk-nr cell */
	{
		uint8_t tt = lt_subregion_at("sk", E7(48.3774), E7(17.5872));
		uint8_t nr = lt_subregion_at("sk", E7(48.3069), E7(18.0864));
		int32_t lat = E7(48.35), lon = E7(17.60);
		while (lt_subregion_at("sk", lat, lon) == tt) lon += 1000; /* 0.0001 deg, 7 m */
		CHECK(lt_subregion_at("sk", lat, lon) == nr);
		double m_per_e7 = 111320.0 * 0.6646 / 1e7; /* cos 48.35 */
		int32_t in200 = lon + (int32_t)(200 / m_per_e7), in1k = lon + (int32_t)(1000 / m_per_e7);
		CHECK(lt_subregion_at("sk", lat, in200) == nr && lt_subregion_at("sk", lat, in1k) == nr);
		CHECK(lt_subregion_next("sk", tt, lat, in200, LT_SUBREGION_MARGIN_M) == tt);  /* noise: stays */
		CHECK(lt_subregion_next("sk", tt, lat, in1k, LT_SUBREGION_MARGIN_M) == nr);   /* well inside: switches */
		CHECK(lt_subregion_next("sk", 0, lat, in200, LT_SUBREGION_MARGIN_M) == nr);   /* no region yet: at once */
		CHECK(lt_subregion_next("sk", nr, lat, lon - (int32_t)(200 / m_per_e7), LT_SUBREGION_MARGIN_M) == nr);
		CHECK(lt_subregion_next("sk", tt, E7(48.3069), E7(18.0864), LT_SUBREGION_MARGIN_M) == nr);
		CHECK(lt_subregion_next("sk", tt, E7(48.2082), E7(16.3738), LT_SUBREGION_MARGIN_M) == 0); /* left */
		CHECK(lt_subregion_next("hu", tt, lat, in200, LT_SUBREGION_MARGIN_M) == 0);
		CHECK(lt_subregion_scope("sk", 0) == NULL && lt_subregion_scope("sk", 9) == NULL);
		CHECK(lt_subregion_macro("sk", 0) == NULL && lt_subregion_macro("sk", 9) == NULL);
	}
	/* macro-regions: SK kraje -> sk-zapad / sk-stred / sk-vychod, AT states -> at-ost / at-sued /
	 * at-west; CZ, DE, NL have none */
	{
		struct {
			double lat, lon;
			const char *net, *kraj, *macro;
		} macros[] = {
			{48.1486, 17.1077, "sk", "sk-ba", "sk-zapad"}, /* Bratislava */
			{48.3774, 17.5872, "sk", "sk-tt", "sk-zapad"},
			{48.8945, 18.0444, "sk", "sk-tn", "sk-zapad"},
			{48.3069, 18.0864, "sk", "sk-nr", "sk-zapad"},
			{49.2231, 18.7394, "sk", "sk-za", "sk-stred"},
			{48.7395, 19.1532, "sk", "sk-bb", "sk-stred"},
			{48.9975, 21.2393, "sk", "sk-po", "sk-vychod"},
			{48.7164, 21.2611, "SK", "sk-ke", "sk-vychod"},
			{50.0875, 14.4213, "cz", "cz-pha", NULL},
			{49.1951, 16.6068, "cz", "cz-jmk", NULL},
			{48.2085, 16.3731, "at", "at-w", "at-ost"},
			{47.8456, 16.5233, "at", "at-bgld", "at-ost"},
			{46.6247, 14.3053, "at", "at-ktn", "at-sued"},
			{47.0707, 15.4395, "at", "at-stmk", "at-sued"},
			{48.3069, 14.2858, "at", "at-ooe", "at-west"},
			{47.5031, 9.7471, "at", "at-vbg", "at-west"},
			{48.1374, 11.5755, "de", "de-by", NULL},
			{52.3731, 4.8932, "nl", "nl-nh", NULL},
		};
		for (size_t i = 0; i < sizeof(macros) / sizeof(macros[0]); i++) {
			uint8_t idx = lt_subregion_at(macros[i].net, E7(macros[i].lat), E7(macros[i].lon));
			const char *k = lt_subregion_scope(macros[i].net, idx);
			const char *m = lt_subregion_macro(macros[i].net, idx);
			CHECK(k && !strcmp(k, macros[i].kraj));
			CHECK((m == NULL) == (macros[i].macro == NULL) && (!m || !strcmp(m, macros[i].macro)));
		}
		const char *lv[LT_LEVELS_MAX];
		size_t nl = lt_levels("sk-ba", "sk-zapad", "sk", NULL, lv);
		CHECK(nl == 4 && !strcmp(lv[0], "sk-ba") && !strcmp(lv[1], "sk-zapad") && !strcmp(lv[2], "sk") && lv[3] == NULL);
		nl = lt_levels("sk-zapad", "sk-zapad", "sk", NULL, lv);
		CHECK(nl == 3 && !strcmp(lv[0], "sk-zapad") && !strcmp(lv[1], "sk") && lv[2] == NULL);
		nl = lt_levels("cz-jmk", NULL, "cz", NULL, lv);
		CHECK(nl == 3 && !strcmp(lv[0], "cz-jmk") && !strcmp(lv[1], "cz") && lv[2] == NULL);
	}

	/* 0.11.2: the ladder at same-radio borders, as the tracker builds it (main_tracker.cpp plan_networks and
	 * levels_fill, production radii): the home country after the 1.5 km keep, its region, macro-region and
	 * country, then the neighbour's region from lt_border_neighbour, then unscoped. "from" is the country the
	 * tag arrives from. */
	{
		static const struct {
			const char *name;
			double lat, lon;
			const char *from, *before, *after;
		} bt[] = {
			{"Chiasso station", 45.8320, 9.0310, "IT", "*", "ch *"},
			{"Chiasso station", 45.8320, 9.0310, "CH", "*", "ch *"},
			{"Kreuzlingen station", 47.6510, 9.1750, "DE", "de-bw de *", "de-bw de ch *"},
			{"Kreuzlingen station", 47.6510, 9.1750, "CH", "ch *", "ch de *"},
			{"Basel SBB", 47.5476, 7.5897, "CH", "ch *", "ch *"},
			{"Basel Mittlere Bruecke", 47.5596, 7.5886, "CH", "ch *", "ch *"}, /* FR near, unscoped */
			{"Basel Dreilaendereck", 47.5900, 7.5890, "CH", "ch *", "ch de *"},
			{"Basel Dreilaendereck", 47.5900, 7.5890, "DE", "de-bw de *", "de-bw de ch *"},
			{"Geneve Cornavin", 46.2102, 6.1424, "CH", "ch *", "ch *"},
			{"Geneve Cornavin", 46.2102, 6.1424, "FR", "ch *", "ch *"},
			{"Komarno station", 47.7630, 18.1280, "SK", "sk-nr sk-zapad sk *", "sk-nr sk hu *"},
			{"Komarno station", 47.7630, 18.1280, "HU", "hu *", "hu sk *"},
			{"Sturovo station", 47.7980, 18.7180, "SK", "sk-nr sk-zapad sk *", "sk-nr sk hu *"},
			{"Sturovo station", 47.7980, 18.7180, "HU", "hu *", "hu sk *"},
		};
		for (size_t i = 0; i < sizeof(bt) / sizeof(bt[0]); i++) {
			int32_t la = E7(bt[i].lat), lo = E7(bt[i].lon);
			uint8_t from = 0;
			for (uint8_t c = 1; c < lt_country_count; c++) {
				if (!strcmp(lt_countries[c].iso, bt[i].from)) from = c;
			}
			size_t k = plan3(bt[i].lat, bt[i].lon, n), pri = 0;
			for (size_t j = 0; j < k; j++) {
				if (lt_preset_same_radio(&lt_presets[n[j].preset], &lt_presets[lt_countries[from].preset])) {
					pri = j;
					break;
				}
			}
			uint8_t home = k ? n[pri].country : from;
			if (home != from && lt_preset_same_radio(&lt_presets[lt_countries[from].preset],
								 &lt_presets[lt_countries[home].preset]) &&
			    near_has(bt[i].lat, bt[i].lon, COUNTRY_KEEP_M, bt[i].from)) {
				home = from;
			}
			char net[3] = {(char)(lt_countries[home].iso[0] | 0x20), (char)(lt_countries[home].iso[1] | 0x20), 0};
			uint8_t sub = lt_subregion_at(net, la, lo);
			uint8_t nb = lt_border_neighbour(la, lo, home, 0, BORDER_M, 2 * BORDER_M);
			const char *lv[LT_LEVELS_MAX];
			char got[2][64];
			for (int v = 0; v < 2; v++) {
				size_t nl = lt_levels(lt_subregion_scope(net, sub), lt_subregion_macro(net, sub),
						      lt_countries[home].scope, v && nb ? lt_countries[nb].scope : NULL, lv);
				got[v][0] = 0;
				for (size_t l = 0; l < nl; l++) {
					strcat(got[v], l ? " " : "");
					strcat(got[v], lv[l] ? lv[l] : "*");
				}
			}
			printf("%s from %s: [%s] -> [%s]\n", bt[i].name, bt[i].from, got[0], got[1]);
			if (strcmp(got[0], bt[i].before) || strcmp(got[1], bt[i].after)) {
				printf("FAIL %s from %s: expected [%s] -> [%s]\n", bt[i].name, bt[i].from, bt[i].before, bt[i].after);
				fails++;
			}
		}
		/* hysteresis: a neighbour seen at 3 km stays while it is within 6 km, so GNSS jitter at the 3 km edge
		 * does not change the level list (which resets the ladder); walk north from Chiasso into Switzerland
		 * on the Italian home */
		uint8_t it = lt_country_at(E7(45.8320), E7(9.0310));
		uint8_t ch = lt_border_neighbour(E7(45.8320), E7(9.0310), it, 0, BORDER_M, 2 * BORDER_M);
		CHECK(ch && !strcmp(lt_countries[ch].iso, "CH"));
		int32_t la = E7(45.8320), lo = E7(9.0310);
		while (lt_border_neighbour(la, lo, it, 0, BORDER_M, 2 * BORDER_M) == ch) la -= 1000; /* south, into IT */
		int32_t edge = la;
		CHECK(lt_border_neighbour(edge, lo, it, ch, BORDER_M, 2 * BORDER_M) == ch);      /* kept beyond 3 km */
		CHECK(lt_border_neighbour(edge - 90000, lo, it, ch, BORDER_M, 2 * BORDER_M) == ch); /* 1 km on: kept */
		CHECK(lt_border_neighbour(edge - 90000, lo, it, 0, BORDER_M, 2 * BORDER_M) == 0);   /* not entered there */
		CHECK(lt_border_neighbour(edge - 3000000, lo, it, ch, BORDER_M, 2 * BORDER_M) == 0); /* 33 km: gone */
		CHECK(lt_border_neighbour(E7(46.9480), E7(7.4474), ch, 0, BORDER_M, 2 * BORDER_M) == 0); /* Bern */
		CHECK(lt_border_neighbour(E7(45.8320), E7(9.0310), 0, 0, BORDER_M, 2 * BORDER_M) == 0);   /* no home */
	}

	printf("grid: %u x %u, %u countries, %u presets\n", lt_country_grid.rows, lt_country_grid.cols,
	       (unsigned)lt_country_count, (unsigned)lt_preset_count);
	printf(fails ? "FAILED (%d)\n" : "OK\n", fails);
	return fails ? 1 : 0;
}
