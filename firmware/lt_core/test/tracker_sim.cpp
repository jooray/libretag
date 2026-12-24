/* Host test of functions cut out of the tracker firmware. Not a source file of its own: tracker_sim.py
 * replaces every line that begins with the marker by a definition from ZephCore's src directory. The
 * stand-ins below follow Zephyr and LittleFS where it matters: a file changes when it is closed, a rename
 * is atomic, flash is erased to 0xFF, and a power cut can come at every step that changes storage. */
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstddef>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>

extern "C" {
#include "lt_core.h"
}
#include "lt_tag_rules.h"

static int fails, checks;
#define CHECK(cond, ...)                                                                           \
	do {                                                                                       \
		checks++;                                                                          \
		if (!(cond)) {                                                                     \
			fails++;                                                                   \
			printf("FAIL %s:%d: ", __FILE__, __LINE__);                                \
			printf(__VA_ARGS__);                                                       \
			printf("\n");                                                              \
		}                                                                                  \
	} while (0)

/* ---- Zephyr stand-ins */
#define IS_ENABLED(x) x
#define CONFIG_LIBRETAG_WIFI 1
#define CONFIG_BT_OBSERVER 1
#define BUILD_ASSERT(c, m) static_assert(c, m)
#define __packed __attribute__((packed))
#define LOG_ERR(...) ((void)0)
#define LOG_WRN(...) ((void)0)
#define LOG_INF(...) ((void)0)
#undef MIN
#undef MAX
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define CLAMP(v, lo, hi) (((v) < (lo)) ? (lo) : ((v) > (hi)) ? (hi) : (v))
#define K_MSEC(x) (x)
#define K_NO_WAIT 0
enum { LT_ACT_FLASH };
struct diag_act { diag_act(int) {} ~diag_act() {} };

static int64_t now_ms;
static int64_t k_uptime_get() { return now_ms; }
struct k_timer { int64_t at = -1; };
static void k_timer_start(k_timer *t, int64_t d, int) { t->at = now_ms + d; }
static void k_timer_stop(k_timer *t) { t->at = -1; }
static int64_t k_timer_remaining_get(k_timer *t) { return t->at < 0 ? 0 : t->at - now_ms; }
struct k_event { uint32_t b = 0; };
static k_event events;
enum { EV_TX_RETRY = 1, EV_BLECMD = 2 };
static void k_event_clear(k_event *e, uint32_t b) { e->b &= ~b; }
static void k_event_post(k_event *e, uint32_t b) { e->b |= b; }
static uint32_t sys_rand32_get() { return (uint32_t)rand(); }
static uint32_t sys_get_le32(const uint8_t *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static void sys_put_le32(uint32_t v, uint8_t *p) { memcpy(p, &v, 4); }
static uint32_t crc32_ieee(const uint8_t *p, size_t n)
{
	uint32_t c = 0xFFFFFFFFu;

	while (n--) {
		c ^= *p++;
		for (int i = 0; i < 8; i++) {
			c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1)));
		}
	}
	return ~c;
}

/* ---- storage: every change is one step; at step `cut_at` the power goes, or the operation fails */
struct PowerCut {};
static int step, cut_at = -1;
static bool cut_is_error; /* the operation returns an error instead of a power cut */
static bool step_fails()
{
	if (step++ != cut_at) {
		return false;
	}
	if (!cut_is_error) {
		throw PowerCut();
	}
	return true;
}

typedef std::vector<uint8_t> Bytes;
static std::map<std::string, Bytes> disk;
struct fs_dirent { size_t size; };
struct fs_file_t { std::string name; Bytes data; size_t pos; bool write; };
enum { FS_O_READ = 1, FS_O_WRITE = 2, FS_O_CREATE = 4, FS_O_APPEND = 8, FS_O_TRUNC = 16 };
static int fs_stat(const char *n, fs_dirent *d)
{
	if (!disk.count(n)) {
		return -ENOENT;
	}
	d->size = disk[n].size();
	return 0;
}
static void fs_file_t_init(fs_file_t *f) { *f = fs_file_t(); }
static int fs_open(fs_file_t *f, const char *n, int fl)
{
	if (!disk.count(n) && !(fl & FS_O_CREATE)) {
		return -ENOENT;
	}
	f->name = n;
	f->data = fl & FS_O_TRUNC || !disk.count(n) ? Bytes() : disk[n];
	f->pos = 0;
	f->write = fl & FS_O_WRITE;
	return 0;
}
static ssize_t fs_read(fs_file_t *f, void *b, size_t n)
{
	n = std::min(n, f->data.size() - f->pos);
	memcpy(b, f->data.data() + f->pos, n);
	f->pos += n;
	return (ssize_t)n;
}
static ssize_t fs_write(fs_file_t *f, const void *b, size_t n)
{
	f->data.insert(f->data.end(), (const uint8_t *)b, (const uint8_t *)b + n);
	return (ssize_t)n;
}
static int fs_close(fs_file_t *f)
{
	if (f->write) {
		if (step_fails()) {
			return -EIO;
		}
		disk[f->name] = f->data;
	}
	return 0;
}
static int fs_unlink(const char *n)
{
	if (step_fails()) {
		return -EIO;
	}
	return disk.erase(n) ? 0 : -ENOENT;
}
static int fs_rename(const char *a, const char *b)
{
	if (step_fails()) {
		return -EIO;
	}
	disk[b] = disk[a];
	disk.erase(a);
	return 0;
}

struct flash_area { Bytes m; };
static flash_area key_flash;
static const flash_area *keys_fa = &key_flash;
static int flash_area_read(const flash_area *f, int o, void *d, size_t n)
{
	memcpy(d, f->m.data() + o, n);
	return 0;
}
static int flash_area_erase(const flash_area *, int o, int n)
{
	if (step++ == cut_at) {
		if (cut_is_error) {
			return -EIO;
		}
		memset(key_flash.m.data() + o, 0xFF, (size_t)n / 2); /* cut in the middle of it */
		throw PowerCut();
	}
	memset(key_flash.m.data() + o, 0xFF, (size_t)n);
	return 0;
}
static int flash_area_write(const flash_area *, int o, const void *d, size_t n)
{
	if (step++ == cut_at) {
		memcpy(key_flash.m.data() + o, d, n / 2);
		if (cut_is_error) {
			return -EIO;
		}
		throw PowerCut();
	}
	memcpy(key_flash.m.data() + o, d, n);
	return 0;
}

/* ---- types and constants of the firmware */
#define STATE_DIR "/lfs/libretag"
#define STATE_FILE STATE_DIR "/state"
#define STATE_TMP STATE_DIR "/state.tmp"
#define WZ_FILE STATE_DIR "/wzones"
#define WZ_TMP STATE_DIR "/wzones.tmp"
#define STATE_EXT_MAGIC 0x4C543130u
#define N_CHECKPOINT 16
#define ZONES_MAX 8
#define ANCHORS_MAX 8
#define HIST_SEG STATE_DIR "/hist3_%u"
#define HIST_SEG_RECS 256
#define HIST_MAGIC 0xA8
#define KEYS_MAGIC 0x4C544B32u
#define KEYS_PAGE 4096
#define KEYS_EXT_MAGIC 0x4C544E31u
//@ main_tracker.cpp: struct anchor {
//@ main_tracker.cpp: struct persisted {
//@ main_tracker.cpp: struct histrec {
//@ main_tracker.cpp: struct keyrec {
//@ main_tracker.cpp: struct keyext {
//@ main_tracker.cpp: struct keypage {
//@ main_tracker.cpp: struct bootrec {
//@ main_tracker.cpp: struct ring {
//@ main_tracker.cpp: struct gridx {
static struct persisted cfg;
static struct keyrec keys;
static uint32_t key_n_floor, n_cur, n_report;
static bool wipe_due, n_report_valid, usb_session;
static struct { void random(uint8_t *b, size_t n) { while (n--) *b++ = (uint8_t)rand(); } } rng;
#define NOSTR 0
#define BCON 0

/* ---- history and the two ring logs */
static bool hist_open;
static uint8_t hist_seg;
static uint16_t hist_count;
static uint32_t hist_seq;
//@ main_tracker.cpp: static void hist_name(
//@ main_tracker.cpp: static void hist_init(void)
//@ main_tracker.cpp: static void hist_write(
//@ main_tracker.cpp: static void hist_each(
//@ main_tracker.cpp: static bool file_gone(
//@ main_tracker.cpp: static bool hist_clear(void)
//@ main_tracker.cpp: static void ring_init(
//@ main_tracker.cpp: static void ring_append(
//@ main_tracker.cpp: static void ring_each(

static std::vector<uint32_t> seen;

static void test_history(void)
{
	disk.clear();
	hist_init();
	for (uint32_t n = 1; n <= 1100; n++) {
		struct histrec h = {};

		h.magic = HIST_MAGIC;
		h.n = n;
		hist_write(&h);
		if (n % 256 > 1 && n % 256 < 255) {
			continue;
		}
		hist_init(); /* a reboot around every segment end */
		seen.clear();
		hist_each(0, [](const struct histrec *r) { seen.push_back(r->n); });
		CHECK(seen.size() >= MIN(n, 256u), "after %u reports %zu are kept", n, seen.size());
		CHECK(seen.back() == n && seen.front() == n + 1 - seen.size(), "after %u reports: %u..%u", n,
		      seen.front(), seen.back());
		CHECK(hist_seq == n, "after %u reports the next number is %u", n, hist_seq);
	}
}

static void test_boot_log(void)
{
	disk.clear();
	for (uint32_t boot = 1; boot <= 100; boot++) {
		struct ring r = {STATE_DIR "/boot%u", sizeof(struct bootrec), 16, 0, 0, 0, false};
		struct bootrec b = {};

		ring_init(&r);
		b.magic = 0xB7;
		b.n = boot;
		ring_append(&r, &b);
		seen.clear();
		ring_each(&r, 0xB7, [](const void *p) { seen.push_back(((const struct bootrec *)p)->n); });
		CHECK(seen.size() >= MIN(boot, 16u) && seen.back() == boot && seen.front() == boot + 1 - seen.size(),
		      "boot %u: %zu records, %u..%u", boot, seen.size(), seen.front(), seen.back());
		CHECK(r.seq == boot, "boot %u: next number %u", boot, r.seq);
	}
}

/* ---- keys */
//@ main_tracker.cpp: static uint32_t keyrec_crc(
//@ main_tracker.cpp: static uint32_t keyext_crc(
//@ main_tracker.cpp: static bool keys_read(
//@ main_tracker.cpp: static uint32_t keys_read_floor(
//@ main_tracker.cpp: static bool keys_save(void)
//@ main_tracker.cpp: static void keys_new(
//@ main_tracker.cpp: static bool keys_replace(
//@ main_tracker.cpp: static uint32_t state_crc(
//@ main_tracker.cpp: static bool save_cfg(void)
//@ main_tracker.cpp: static void counter_guard(

/* the record a boot would use */
static bool keys_boot(struct keyrec *k)
{
	struct keyrec a, b;
	bool ka = keys_read(0, &a), kb = keys_read(1, &b);

	*k = ka && (!kb || a.seq > b.seq) ? a : b;
	return ka || kb;
}

static void test_key_page(void)
{
	struct keyrec k;

	key_flash.m.assign(2 * KEYS_PAGE, 0xFF);
	disk.clear();
	memset(&keys, 0, sizeof(keys));
	keys_new(NULL);
	n_cur = key_n_floor = 0;
	CHECK(keys_save(), "first save");
	cut_is_error = true;
	for (int i = 0; i < 6; i++) {
		step = 0;
		cut_at = i & 1; /* the erase, the write */
		CHECK(!keys_save(), "a failed save says so");
		CHECK(keys_boot(&k) && !memcmp(k.k0, keys.k0, LT_K0_SIZE), "failure %d in a row: a good page is left", i + 1);
	}
	/* the counter bound: not raised in RAM when it is not on flash */
	uint32_t floor_was = key_n_floor;

	cfg.n_next = 1000;
	step = 0;
	cut_at = 0;
	counter_guard(floor_was + 5);
	CHECK(key_n_floor == floor_was, "bound %u after a failed save", key_n_floor);
	cut_at = -1;
	counter_guard(floor_was + 5);
	CHECK(key_n_floor > floor_was + 5 && keys_read_floor(keys.seq & 1) == key_n_floor, "the next report saves it");
}

/* ---- unpair: the field log is a file here too */
#define FL_FILE "/ext/fl0"
static bool lt_fl_clear(void) { return file_gone(FL_FILE); }
//@ main_tracker.cpp: static bool private_wipe(void)
static int forgot, printed;
static void private_forget(void) { forgot++; }
static void print_status(void) { printed++; }
static std::string said;
static void out(const char *fmt, ...) { said = fmt; }
//@ main_tracker.cpp: static void cli_unpair(void)

static const int32_t SECRET_LAT = 487012345;

static void paired_tag(void)
{
	struct histrec h = {};

	disk.clear();
	key_flash.m.assign(2 * KEYS_PAGE, 0xFF);
	step = 0;
	cut_at = -1;
	memset(&cfg, 0, sizeof(cfg));
	cfg.zone_count = 1;
	cfg.zones[0].lat_e7 = SECRET_LAT;
	cfg.anchor_count = 1;
	cfg.anchors[0].kind = 1;
	cfg.last_fix_time = 1;
	cfg.last_lat_e7 = cfg.ref_lat_e7 = cfg.path_lat_e7 = SECRET_LAT;
	cfg.has_owner = 1;
	cfg.mode = LT_MODE_LOST;
	cfg.interval_min = 60;
	cfg.n_next = 512;
	save_cfg();
	disk[FL_FILE] = Bytes(48, 1);
	disk[WZ_FILE] = Bytes(48, 1);
	hist_init();
	h.magic = HIST_MAGIC;
	hist_write(&h);
	memset(&keys, 0, sizeof(keys));
	keys_new(NULL);
	memset(keys.k0, 0, sizeof(keys.k0));
	keys.has_k0 = 0;
	keys.locked = 1;
	n_cur = 500;
	keys_save();
}

static bool secrets_on_flash(void)
{
	struct persisted p;

	if (disk.count(FL_FILE) || disk.count(WZ_FILE) || disk.count(STATE_DIR "/hist3_0")) {
		return true;
	}
	memcpy(&p, disk[STATE_FILE].data(), sizeof(p));
	return p.zone_count || p.anchor_count || p.last_fix_time || p.last_lat_e7 || p.ref_lat_e7 || p.path_lat_e7 ||
	       p.has_owner || p.mode != LT_MODE_IDLE || p.zones[0].lat_e7 || p.anchors[0].kind;
}

static void test_unpair(void)
{
	struct keyrec k, old;
	int steps;

	paired_tag();
	step = 0;
	cli_unpair();
	steps = step;
	CHECK(keys_boot(&k) && !k.locked && k.has_k0 && !secrets_on_flash(), "a complete unpair");
	CHECK(forgot == 1 && printed == 1 && n_cur == 0 && cfg.n_next == N_CHECKPOINT, "and its state");
	CHECK(cfg.interval_min == 60, "settings stay");
	CHECK(steps > 8, "only %d storage steps seen", steps);
	for (int err = 0; err < 2; err++) {
		for (int at = 0; at < steps; at++) {
			paired_tag();
			old = keys;
			cut_is_error = err;
			cut_at = at;
			step = 0;
			said = "";
			try {
				cli_unpair();
			} catch (PowerCut &) {
			}
			cut_at = -1;
			CHECK(keys_boot(&k), "%s at step %d: no key page", err ? "error" : "cut", at);
			CHECK(k.locked || !secrets_on_flash(), "%s at step %d: unlocked with the owner's data", err ? "error" : "cut", at);
			CHECK(!k.locked || !memcmp(&k.k, &old.k, sizeof(k.k)), "locked with keys nobody has");
			if (err) {
				/* the running tag and its flash agree, and an ERR leaves the console locked */
				CHECK(keys.locked == k.locked && !memcmp(&keys.k, &k.k, sizeof(k.k)), "step %d: RAM and flash differ", at);
				CHECK(!keys.locked || said.substr(0, 3) == "ERR", "step %d: no error told", at);
				CHECK(!keys.locked || n_cur == 500, "step %d: counter %u with the old keys", at, n_cur);
			}
		}
	}
	/* data that could not be deleted at a boot without keys: no key page, so the next boot tries again */
	key_flash.m.assign(2 * KEYS_PAGE, 0xFF);
	wipe_due = true;
	CHECK(!keys_save() && !keys_boot(&k), "no key page while old data is left");
	wipe_due = false;
}

/* ---- the TX queue and its retry timer */
#define TXQ_MAX 6
enum { PH_SLEEP, PH_WAIT_FIX, PH_TX, PH_LISTEN, PH_BLESCAN, PH_CHECK };
enum { RT_NEAR, RT_FLOOD, RT_PATH, FLK_REPORT, EVT_TXDROP, FLW_LISTEN, HF_DROPPED = 8 };
static int phase;
static k_timer retry_timer, listen_timer, retx_timer;
struct preset { float freq, bw; int sf, cr; };
#define lt_preset_t struct preset
#define lt_presets sim_presets
static struct preset sim_presets[1];
static struct { int preset; } alt_net;
static struct { uint8_t flags; } hist_cur;
static struct { bool unscoped_ok; uint32_t last_unscoped_s; } lk;
static struct {
	bool on, wide_restart, wide_armed, batch_flood, acked, uns_was_ok;
	int n_levels, wide_lvl;
	uint32_t uns_was_s;
} rp;
static bool txq_alt[TXQ_MAX], txq_done[TXQ_MAX];
static uint8_t txq[TXQ_MAX][256], txq_kind[TXQ_MAX], txq_j[TXQ_MAX], txq_rt[TXQ_MAX], txq_lvl[TXQ_MAX];
static size_t txq_len[TXQ_MAX];
static int txq_n, txq_i, tx_tries, wake_txfail;
static int64_t tx_start_ms, listen_start_ms, busy_until, air_until = -1;
static uint32_t en_tx_ms;
static bool txq_no_listen, wake_tx_ok, ble_cmd_deferred;
static struct {
	bool hasRadioOverride() { return false; }
	void setRadioOverride(float, float, int, int) {}
	void recoverRxState() {}
	bool startSendRaw(uint8_t *, int)
	{
		if (now_ms < busy_until || air_until >= 0) {
			return false;
		}
		air_until = now_ms + 450;
		return true;
	}
} radio;
static void radio_home() {}
template <class... A> static void fl_tx(A...) {}
static const char *txq_scope(int) { return NULL; }
static void flood_count() {}
static void tx_started_report(uint8_t) {}
static void ev_log(int, int, int, int, int) {}
static void fl_win(int, bool, int, int, int) {}
static uint32_t wide_after_ms() { return 12000; }
static uint32_t listen_len_ms() { return 60000; }
static bool ble_start_deferred() { return false; }
static void go_to_sleep() { phase = PH_SLEEP; }
static void tx_queue_done(void);
//@ main_tracker.cpp: static void txq_reset(void)
//@ main_tracker.cpp: static void try_tx(void)
//@ main_tracker.cpp: static void tx_queue_done(void)
//@ main_tracker.cpp: static void tx_finished(void)
#undef lt_preset_t
#undef lt_presets

static void queue_one(uint8_t j, uint8_t rt)
{
	txq_kind[txq_n] = FLK_REPORT;
	txq_j[txq_n] = j;
	txq_rt[txq_n] = rt;
	txq_len[txq_n++] = 69;
}

/* Copy 10 waits for a free channel while a command comes in. Its answer is a new queue: its listen window
 * has to stay open. Lost and Track start a GPS search instead: nothing of the old queue goes out in it. */
static void test_retry(void)
{
	int cut = 0, stale = 0;

	for (int s = 1; s <= 400; s++) {
		bool search = s & 1, cmd = false;
		int sent = 0;
		int64_t open = 0;

		srand((unsigned)s);
		now_ms = 12000;
		air_until = -1;
		tx_start_ms = 0;
		events.b = 0;
		retry_timer.at = listen_timer.at = retx_timer.at = -1;
		phase = PH_LISTEN;
		listen_start_ms = 1;
		rp.on = true;
		int64_t rx_end = now_ms + 100 + rand() % 200;

		busy_until = rx_end;
		txq_reset();
		queue_one(10, RT_FLOOD);
		try_tx();
		for (; now_ms < 40000 && phase != PH_SLEEP; now_ms++) {
			bool retry = retry_timer.at >= 0 && now_ms >= retry_timer.at;

			if (retry) {
				retry_timer.at = -1;
				k_event_post(&events, EV_TX_RETRY);
			}
			if (!cmd && now_ms == rx_end) {
				cmd = true; /* report_close(), then the answer or the search of look_now() */
				listen_start_ms = 0;
				k_timer_stop(&listen_timer);
				txq_reset();
				if (search) {
					phase = PH_WAIT_FIX;
				} else {
					queue_one(9, RT_NEAR);
					try_tx();
				}
				continue;
			}
			if (air_until >= 0 && now_ms >= air_until) {
				air_until = -1;
				sent++;
				tx_finished();
				open = now_ms;
			}
			if (events.b & EV_TX_RETRY) {
				k_event_clear(&events, EV_TX_RETRY);
				if (lt_tx_retry_due(phase == PH_SLEEP, phase == PH_TX && tx_start_ms, txq_i, txq_n)) {
					try_tx();
				}
			}
		}
		if (search) {
			stale += sent != 0 || phase != PH_WAIT_FIX;
		} else {
			cut += sent != 1 || phase != PH_LISTEN || !open;
		}
	}
	CHECK(!cut, "the answer's window was cut in %d of 200 runs", cut);
	CHECK(!stale, "the old queue disturbed the search in %d of 200 runs", stale);
}

/* ---- grids */
static lt_sched_t sched;
static struct gridx gx[2];
static bool slot_on[2];
//@ main_tracker.cpp: static uint8_t report_every(void)
static uint16_t check_window_s(void) { return cfg.check_s; }
static struct { bool cheap_first; int64_t t_first; } rp_grid;
#define rp rp_grid
//@ main_tracker.cpp: static const lt_sgrid_t *grid_of(
//@ main_tracker.cpp: static bool grid_valid(
//@ main_tracker.cpp: static void grid_step(
//@ main_tracker.cpp: static int64_t slot_tk_ms(
//@ main_tracker.cpp: static int64_t slot_open_ms(
//@ main_tracker.cpp: static int64_t slot_close_ms(
//@ main_tracker.cpp: static void grid_seek(
//@ main_tracker.cpp: static void grid_set(
//@ main_tracker.cpp: static void grid_keep_prev(void)
//@ main_tracker.cpp: static void sched_flood(
//@ main_tracker.cpp: static void sched_window_ack(
#undef rp

static void grids_reset(void)
{
	lt_sched_on_reboot(&sched);
	memset(gx, 0, sizeof(gx));
	memset(&cfg, 0, sizeof(cfg));
	cfg.interval_min = 60;
	cfg.report_every = 3;
	cfg.check_s = 30;
	now_ms = 1000000;
	sched_flood(100, now_ms);
}

static void test_grids(void)
{
	/* the anchor moves before, in and after the window of slot 2 of the old grid */
	for (int64_t d = -40000; d <= 60000; d += 500) {
		for (int ack = 0; ack < 2; ack++) {
			grids_reset();
			struct gridx g = gx[0];
			int64_t t0 = now_ms, want[3];
			int64_t t2 = t0 + 1000 * (int64_t)lt_slot_offset(g.ks, 2, g.base_s);

			now_ms = t2 + d;
			for (int k = 1, i = 0; i < 3; k++) {
				int64_t t = t0 + 1000 * (int64_t)lt_slot_offset(g.ks, (uint16_t)k, g.base_s);

				if (t > now_ms) {
					want[i++] = t;
				}
			}
			ack ? sched_window_ack(101, now_ms) : sched_flood(101, now_ms);
			CHECK(sched.anchor.n == 101 && sched.prev.n == 100, "the anchor moved");
			for (int i = 0; i < 3; i++) {
				CHECK(grid_valid(1) && slot_tk_ms(1) == want[i], "moved %lld ms after slot 2: slot %d of 3",
				      (long long)d, i + 1);
				if (!grid_valid(1)) {
					break;
				}
				now_ms = slot_close_ms(1) + 1;
				grid_seek(1, now_ms, true);
			}
			CHECK(!grid_valid(1), "a fourth slot");
		}
	}
	/* an ACK for the report whose flood moved the anchor changes nothing, also after an interval change */
	grids_reset();
	struct gridx g = gx[0];

	cfg.interval_min = 30;
	now_ms += 5000;
	sched_window_ack(100, now_ms);
	CHECK(!memcmp(&g, &gx[0], sizeof(g)) && !sched.prev.valid, "the grid of report 100 was rebuilt");
	sched_window_ack(101, now_ms);
	CHECK(gx[0].base_s == 1800 && gx[1].base_s == 3600, "the next report's grid has the new interval");
}

/* ---- the command advert of the owner's phone */
enum { BLE_NONE, BLE_PRESENCE, BLE_CHECK };
static int ble_purpose = BLE_CHECK;
static bool blecmd_armed, blecmd_full, blecmd_taken, blecmd_inject, owner_finish_pending, owner_seen, listen_only = true;
static uint8_t blecmd_buf[LT_BLE_CMD_LEN], blecmd_inject_buf[LT_BLE_CMD_LEN], blecmd_hit, blecmd_wants;
static uint32_t blecmd_seen, blecmd_ok;
static int32_t blecmd_first_ms;
static int64_t blecmd_arm_ms;
static uint8_t rep_cmd_key[32];
static void ble_scan_halt() {}
static int took_k, took_seq;
static void take_command(const lt_command_t *c, bool, bool, uint16_t k, bool)
{
	took_k = k;
	took_seq = c->seq;
}
//@ main_tracker.cpp: struct blewant {
static struct blewant blecmd_want[2];
//@ main_tracker.cpp: static int blecmd_match(
//@ main_tracker.cpp: static void blecmd_arm(void)
//@ main_tracker.cpp: static void blecmd_handle(void)

/* one wake-up on the given grids; the phone advertises for grid `g` (-1: "the next wake-up") */
static bool phone_command(bool on0, bool on1, int g)
{
	lt_command_t c = {};

	c.op = LT_OP_SET_MODE;
	c.seq = 7;
	phase = PH_CHECK;
	listen_only = true;
	ble_purpose = BLE_CHECK;
	slot_on[0] = on0;
	slot_on[1] = on1;
	blecmd_taken = false;
	took_k = took_seq = -1;
	bool sealed = g < 0 ? lt_ble_command_seal(rep_cmd_key, n_report, LT_BLE_K_NEXT, &c, blecmd_inject_buf)
			    : lt_ble_slot_command_seal(gx[g].ks, gx[g].k, &c, blecmd_inject_buf);
	CHECK(sealed, "the command has a Bluetooth form");
	blecmd_inject = true;
	blecmd_arm();
	blecmd_handle();
	return took_seq == 7 && took_k == (g < 0 ? 0 : gx[g].k);
}

static void test_phone_command(void)
{
	grids_reset();
	now_ms += 100;
	sched_flood(101, now_ms);
	grid_seek(0, now_ms, false);
	n_report = 101;
	n_report_valid = true;
	memset(rep_cmd_key, 0x5A, sizeof(rep_cmd_key));
	CHECK(phone_command(true, false, 0), "the anchor's slot");
	CHECK(phone_command(false, true, 1), "the previous grid's slot");
	CHECK(phone_command(true, true, 0) && phone_command(true, true, 1), "both slots at one wake-up");
	CHECK(phone_command(false, false, -1), "a wake-up without a slot");
	CHECK(phone_command(false, true, -1), "the previous grid's slot, the phone knows no schedule");
	CHECK(!phone_command(true, false, 1) && !phone_command(false, false, 0), "a slot that is not now");
}

/* ---- scans and searches that meet */
enum { BLE_USER = 100, BLE_LOST, BLE_CMD };
#undef BCON
#define BCON 1
static const int BLECMD_CHECK_MS = 1500;
static bool ble_scanning, bcon_on, search_suspended, fix_in_suspend, lost_scan_pending, fix_valid, wake_forced;
static bool check_wait, check_wait_fix, scan_deferred;
static uint32_t blecmd_scans;
static uint8_t ble_def_sec = 8, ble_def_np = 2, ble_cmd_seconds, ble_cmd_packets;
static bool ble_def_active;
static k_timer ble_tmr;
static int64_t wake_start_ms;
static int finished, searches, armed;
static struct { bool early; } rp_look;
static int ble_scan_begin(int why, bool, uint32_t sec)
{
	if (ble_scanning) {
		return -EBUSY;
	}
	ble_scanning = true;
	ble_purpose = why;
	k_timer_start(&ble_tmr, sec * 1000, 0);
	return 0;
}
static void ble_scan_halt_sim() { ble_scanning = false; k_timer_stop(&ble_tmr); }
static void wake_finish(bool fix) { finished = fix ? 2 : 1; lost_scan_pending = false; }
static void check_rx_close() {}
static void report_close() { listen_start_ms = 0; }
static void start_report()
{
	searches++;
	CHECK(phase == PH_SLEEP, "a search starts from sleep");
	phase = PH_WAIT_FIX;
}
#define ble_scan_halt ble_scan_halt_sim
#define blecmd_arm() armed++
#define ble_cmd_deferred scan_deferred
#define ble_start_deferred ble_start_deferred_fw
#define rp rp_look
//@ main_tracker.cpp: static void lost_scan_over(void)
//@ main_tracker.cpp: static void blecheck_stop(void)
//@ main_tracker.cpp: static void blecheck_start(void)
//@ main_tracker.cpp: static bool ble_start_deferred(void)
//@ main_tracker.cpp: static void look_now(void)
#undef rp

static void test_scans(void)
{
	/* BLE_SCAN was acknowledged: it runs also when a scan of the wake-up is still on */
	for (int why : {(int)BLE_NONE, (int)BLE_PRESENCE, (int)BLE_LOST, (int)BLE_CHECK}) {
		ble_scan_halt_sim();
		ble_purpose = why;
		ble_scanning = why != BLE_NONE;
		search_suspended = true;
		fix_in_suspend = false;
		lost_scan_pending = fix_valid = why == BLE_LOST;
		finished = 0;
		CHECK(ble_start_deferred_fw() && ble_purpose == BLE_CMD && ble_scanning, "BLE_SCAN during scan %d", why);
		CHECK(!finished && !lost_scan_pending && fix_in_suspend == (why == BLE_LOST),
		      "the search goes on after the answer, with the fix it had");
	}
	ble_scan_halt_sim();
	ble_purpose = BLE_USER;
	ble_scanning = true;
	CHECK(!ble_start_deferred_fw() && ble_purpose == BLE_USER, "a console scan is not cut");
	/* the console wake advert is looked for before the first report too */
	for (int i = 0; i < 16; i++) {
		ble_scan_halt_sim();
		ble_purpose = BLE_NONE;
		blecmd_taken = i & 1;
		keys.locked = !!(i & 2);
		bcon_on = i & 4;
		n_report_valid = i & 8;
		armed = 0;
		blecheck_start();
		CHECK(armed == (!blecmd_taken && (n_report_valid || (keys.locked && !bcon_on))), "scan in case %d", i);
	}
	/* Lost by flood in the window of an answer sent during a search: a new search, nothing of the old */
	searches = 0;
	phase = PH_LISTEN;
	search_suspended = fix_in_suspend = lost_scan_pending = true;
	txq_reset();
	queue_one(10, RT_FLOOD);
	k_timer_start(&retry_timer, 300, 0);
	look_now();
	CHECK(searches == 1 && phase == PH_WAIT_FIX && wake_forced, "the search began");
	CHECK(!search_suspended && !fix_in_suspend && !lost_scan_pending, "no search is left to resume");
	CHECK(txq_n == 0 && retry_timer.at < 0, "no packet is left to send");
}

/* ---- the buzzer and its supply (ThinkNode M3) */
struct k_work;
struct device {};
struct pwm_dt_spec {};
#define ARG_UNUSED(x) ((void)(x))
#define PWM_HZ(x) (1000000000u / (x))
static const pwm_dt_spec buzzer_pwm;
static const device rail_dev;
static const device *const buzz_rail = &rail_dev;
static bool buzz_rail_on;
static int rail_uses, buzz_left, buzz_work;
static uint32_t buzz_pulse;
static bool buzz_queued;
static bool device_is_ready(const device *) { return true; }
static bool pwm_is_ready_dt(const pwm_dt_spec *) { return true; }
static int regulator_enable(const device *) { return rail_uses++, 0; }
static int regulator_disable(const device *) { return rail_uses--, 0; }
static int pwm_set_dt(const pwm_dt_spec *, uint32_t, uint32_t pulse) { buzz_pulse = pulse; return 0; }
static void k_work_reschedule(int *, int) { buzz_queued = true; }
//@ main_tracker.cpp: static void buzz_power(
//@ main_tracker.cpp: static void buzz_step(
//@ main_tracker.cpp: static void buzz(

static void test_buzz(void)
{
	for (int again = 0; again < 2; again++) {
		int steps = 0, beeps = 0;

		buzz(3);
		if (again) { /* a second command while it beeps starts the time over */
			buzz_queued = false;
			buzz_step(nullptr);
			buzz(3);
		}
		while (buzz_queued && steps++ < 100) {
			buzz_queued = false;
			buzz_step(nullptr);
			beeps += buzz_pulse > 0;
			CHECK(!buzz_pulse || rail_uses == 1, "no beep without the supply");
		}
		CHECK(steps == 13 && beeps == 6, "3 s: %d steps, %d beeps", steps, beeps);
		CHECK(rail_uses == 0 && buzz_pulse == 0, "supply off afterwards, %d uses", rail_uses);
	}
}

int main(void)
{
	test_scans();
	test_buzz();
	test_history();
	test_boot_log();
	test_key_page();
	test_unpair();
	test_retry();
	test_grids();
	test_phone_command();
	printf("tracker_sim: %d checks, %d failures\n", checks, fails);
	return fails ? 1 : 0;
}
