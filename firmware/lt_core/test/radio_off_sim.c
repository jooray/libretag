/* Host test of "radio off" on the LR11xx, LR20xx and SX126x, cut out of ZephCore and Zephyr by tracker_sim.py: the
 * shared operation handling (lora_radio.c, lora_radio_zc.c) with each chip's sleep and interrupt code. The
 * chip here is what matters for a tag's battery: any SPI access wakes it from sleep, and nothing but a
 * sleep command puts it back. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

static int fails, checks;
static const char *chip_name;
#define CHECK(cond, ...)                                                                           \
	do {                                                                                       \
		checks++;                                                                          \
		if (!(cond)) {                                                                     \
			fails++;                                                                   \
			printf("FAIL %s:%d: %s: ", __FILE__, __LINE__, chip_name);                 \
			printf(__VA_ARGS__);                                                       \
			printf("\n");                                                              \
		}                                                                                  \
	} while (0)

/* ---- Zephyr */
#define ARG_UNUSED(x) (void)(x)
#define CONTAINER_OF(ptr, type, field) ((type *)((char *)(ptr) - offsetof(type, field)))
#define LOG_ERR(...) ((void)0)
#define LOG_WRN(...) ((void)0)
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define K_FOREVER 0
#define LORA_RADIO_MAX_PAYLOAD_LEN 255
typedef long atomic_t;
typedef long atomic_val_t;
struct k_work { int unused; };
struct k_work_q { int unused; };
struct k_work_delayable { int unused; };
struct k_sem { int unused; };
struct k_poll_signal { int unused; };
struct k_mutex { int held; }; /* recursive, like Zephyr's */
struct device { void *data; const void *config; };
typedef void (*lora_recv_cb)(const struct device *dev, uint8_t *data, uint16_t size, int16_t rssi, int8_t snr,
			     void *user_data);
typedef void (*lora_cad_cb)(const struct device *dev, bool detected, void *user_data);

static long atomic_get(atomic_t *a) { return *a; }
static long atomic_set(atomic_t *a, long v) { long o = *a; *a = v; return o; }
static long atomic_inc(atomic_t *a) { return (*a)++; }
static bool atomic_cas(atomic_t *a, long o, long n) { if (*a != o) { return false; } *a = n; return true; }
static uint32_t k_uptime_get_32(void) { return 1000; }
static void k_mutex_lock(struct k_mutex *m, int t) { (void)t; m->held++; }
static void k_mutex_unlock(struct k_mutex *m) { CHECK(m->held > 0, "unlocked twice"); m->held--; }
static void k_sem_init(struct k_sem *s, int a, int b) { (void)s; (void)a; (void)b; }
static void k_sem_give(struct k_sem *s) { (void)s; }
static void k_poll_signal_raise(struct k_poll_signal *s, int v) { (void)s; (void)v; }
static int k_work_cancel_delayable(struct k_work_delayable *w) { (void)w; return 0; }
static int pm_device_runtime_get(const struct device *d) { (void)d; return 0; }
static int pm_device_runtime_put(const struct device *d) { (void)d; return 0; }
static void pm_device_busy_set(const struct device *d) { (void)d; }
static void pm_device_busy_clear(const struct device *d) { (void)d; }
static bool lora_radio_is_suspended(const struct device *d) { (void)d; return false; }

/* ---- the shared operation handling */
//@ ../../zephyr/drivers/lora/native/common/lora_radio.h: enum lora_radio_op {
//@ ../../zephyr/drivers/lora/native/common/lora_radio.h: struct lora_radio_ops {
//@ ../../zephyr/drivers/lora/native/common/lora_radio.h: struct lora_radio_config {
//@ ../../zephyr/drivers/lora/native/common/lora_radio.h: struct lora_radio_waiter {
//@ ../../zephyr/drivers/lora/native/common/lora_radio.h: struct lora_radio_data {
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: int lora_radio_op_begin(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: void lora_radio_op_end(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: void lora_radio_op_abort(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: void lora_radio_register_waiter(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: static int lora_radio_rx_arm(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: void lora_radio_rx_restart(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: static void lora_radio_rx_done(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: static void lora_radio_irq_work_handler(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: static int lora_radio_rx_start(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: static int lora_radio_rx_stop(
//@ ../../zephyr/drivers/lora/native/common/lora_radio.c: int lora_radio_recv_async(

#define LORA_RADIO_ZC(dev) (&((struct lora_radio_zc_head *)(dev)->data)->zc)
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.h: struct lora_radio_zc_ops {
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.h: struct lora_radio_zc {
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.h: struct lora_radio_zc_head {
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.c: static inline bool op_is_rx(
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.c: static void zc_reset_rx_busy(
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.c: static void zc_rx_cancel(
//@ ../patches/zephyr-new/drivers/lora/native/common/lora_radio_zc.c: int lora_radio_zc_recv_async(
static void lora_radio_zc_irq_note(const struct device *dev, uint32_t irq) { (void)dev; (void)irq; }

/* ---- the chip; the interrupt bits are the test's own, the same for both */
enum { IRQ_TX_DONE = 0x04, IRQ_RX_DONE = 0x08, IRQ_HEADER_VALID = 0x20, IRQ_HEADER_ERROR = 0x40,
       IRQ_CRC_ERROR = 0x80, IRQ_CAD_DONE = 0x100, IRQ_TIMEOUT = 0x400, IRQ_ERROR = 0x800000 };
static enum { STANDBY, RX, SLEEP, CAD } chip;
static uint32_t chip_irq;
static int cad_done;
struct hal_ctx { bool radio_is_sleeping; };

static void spi(void *ctx)
{
	((struct hal_ctx *)ctx)->radio_is_sleeping = false;
	if (chip == SLEEP) {
		chip = STANDBY;
	}
}
static int chip_standby(void *ctx) { spi(ctx); chip = STANDBY; return 0; }
static int chip_sleep(void *ctx)
{
	spi(ctx);
	chip = SLEEP;
	((struct hal_ctx *)ctx)->radio_is_sleeping = true;
	return 0;
}
static int chip_clear(void *ctx, uint32_t mask) { spi(ctx); chip_irq &= ~mask; return 0; }

/* what both drivers start their data with, and what the cut functions use of the rest */
#define CHIP_DATA                                                                                  \
	struct lora_radio_data common;                                                             \
	struct lora_radio_zc zc;                                                                   \
	struct hal_ctx hal_ctx;                                                                    \
	int dio1_stuck_count;                                                                      \
	uint32_t last_irq_raw;                                                                     \
	bool in_standby, irq_unhandled;

static void irq_rearm(const struct device *dev) { (void)dev; }
static void irq_other(const struct device *dev, uint32_t irq)
{
	if (irq & IRQ_CAD_DONE) {
		cad_done++;
		lora_radio_op_end(dev, 0);
	}
}
static int rx_prepare(const struct device *dev) { (void)dev; return 0; }
static int rx_read(const struct device *dev, uint32_t irq, uint8_t *buf, uint8_t size, int16_t *rssi, int8_t *snr)
{
	(void)dev; (void)buf; (void)size; (void)rssi; (void)snr;
	return (irq & IRQ_RX_DONE) ? 1 : -EIO;
}
#define COMMON_OPS                                                                                 \
	.irq_tx_done = IRQ_TX_DONE, .irq_rx_done = IRQ_RX_DONE | IRQ_CRC_ERROR | IRQ_HEADER_ERROR, \
	.irq_timeout = IRQ_TIMEOUT, .rx_rearm_before_callback = true, .rx_errors = true,           \
	.irq_other = irq_other, .rx_prepare = rx_prepare, .rx_read = rx_read

/* ---- LR11xx */
#define LR11XX_STATUS_OK 0
#define LR11XX_SYSTEM_STANDBY_CFG_RC 0
#define LR11XX_SYSTEM_IRQ_ALL_MASK 0xFFFFFFFFu
#define LR11XX_SYSTEM_IRQ_SYNC_WORD_HEADER_VALID IRQ_HEADER_VALID
#define LR11XX_SYSTEM_IRQ_HEADER_ERROR IRQ_HEADER_ERROR
#define LR11XX_SYSTEM_IRQ_ERROR IRQ_ERROR
typedef uint32_t lr11xx_system_irq_mask_t;
typedef int lr11xx_status_t;
typedef struct { bool is_warm_start, is_rtc_timeout; } lr11xx_system_sleep_cfg_t;
struct lr11xx_data { CHIP_DATA };

static int lr11xx_system_get_irq_status(void *ctx, uint32_t *irq) { spi(ctx); *irq = chip_irq; return 0; }
static int lr11xx_system_clear_irq_status(void *ctx, uint32_t mask) { return chip_clear(ctx, mask); }
static int lr11xx_system_set_standby(void *ctx, int cfg) { (void)cfg; return chip_standby(ctx); }
static int lr11xx_system_set_sleep(void *ctx, lr11xx_system_sleep_cfg_t cfg, uint32_t t)
{
	(void)t;
	CHECK(cfg.is_warm_start && !cfg.is_rtc_timeout, "sleep keeps the configuration");
	return chip_sleep(ctx);
}
static int lr11xx_status(int st) { return st; }
static int lr11xx_standby(struct lr11xx_data *d) { d->in_standby = true; return chip_standby(&d->hal_ctx); }
/* the real one skips SetStandby when in_standby says the chip is there */
static int lr11xx_rx_start(const struct device *dev, bool continuous)
{
	struct lr11xx_data *d = dev->data;

	(void)continuous;
	CHECK(!(d->in_standby && chip == SLEEP), "in_standby is not claimed of a chip asleep");
	spi(&d->hal_ctx);
	chip_irq = 0;
	chip = RX;
	d->in_standby = false;
	return 0;
}

//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static void lr11xx_idle(
//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static int lr11xx_stop(
//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static int lr11xx_irq_get(
//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static void lr11xx_zc_rx_off(

static const struct lora_radio_ops lr11xx_radio_ops = {
	COMMON_OPS, .irq_rearm = irq_rearm, .idle = lr11xx_idle, .stop = lr11xx_stop, .irq_get = lr11xx_irq_get,
	.rx_start = lr11xx_rx_start,
};
static const struct lora_radio_zc_ops lr11xx_zc_ops = { .rx_off = lr11xx_zc_rx_off };

/* ---- LR20xx */
#define LR20XX_STATUS_OK 0
#define LR20XX_SYSTEM_STANDBY_MODE_RC 0
#define LR20XX_SYSTEM_IRQ_ALL_MASK 0xFFFFFFFFu
#define LR20XX_SYSTEM_IRQ_TX_DONE IRQ_TX_DONE
#define LR20XX_SYSTEM_IRQ_RX_DONE IRQ_RX_DONE
#define LR20XX_SYSTEM_IRQ_SYNC_WORD_HEADER_VALID IRQ_HEADER_VALID
#define LR20XX_SYSTEM_IRQ_LORA_HEADER_ERROR IRQ_HEADER_ERROR
#define LR20XX_SYSTEM_IRQ_CRC_ERROR IRQ_CRC_ERROR
#define LR20XX_SYSTEM_IRQ_CAD_DONE IRQ_CAD_DONE
#define LR20XX_SYSTEM_IRQ_TIMEOUT IRQ_TIMEOUT
#define LR20XX_SYSTEM_IRQ_CMD_ERROR 0x400000
typedef uint32_t lr20xx_system_irq_mask_t;
typedef int lr20xx_status_t;
typedef struct { bool is_clk_32k_enabled, is_ram_retention_enabled; } lr20xx_system_sleep_cfg_t;
struct lr20xx_data { CHIP_DATA };

static int lr20xx_system_get_and_clear_irq_status(void *ctx, uint32_t *irq)
{
	spi(ctx);
	*irq = chip_irq;
	chip_irq = 0;
	return 0;
}
static int lr20xx_system_clear_irq_status(void *ctx, uint32_t mask) { return chip_clear(ctx, mask); }
static int lr20xx_system_clear_errors(void *ctx) { spi(ctx); return 0; }
static int lr20xx_system_set_standby_mode(void *ctx, int cfg) { (void)cfg; return chip_standby(ctx); }
static int lr20xx_system_set_sleep_mode(void *ctx, const lr20xx_system_sleep_cfg_t *cfg, uint32_t t)
{
	(void)t;
	CHECK(cfg->is_ram_retention_enabled && !cfg->is_clk_32k_enabled, "sleep keeps the configuration");
	return chip_sleep(ctx);
}
static int lr20xx_status(int st) { return st; }
static int lr20xx_standby(struct lr20xx_data *d) { return chip_standby(&d->hal_ctx); }
static void lr20xx_irq_status_notes(struct lr20xx_data *d, uint32_t irq) { (void)d; (void)irq; }
static int lr20xx_rx_start(const struct device *dev, bool continuous)
{
	struct lr20xx_data *d = dev->data;

	(void)continuous;
	spi(&d->hal_ctx);
	chip_irq = 0;
	chip = RX;
	return 0;
}

//@ ../patches/zephyr-new/drivers/lora/lr20xx/lr20xx_lora.c: static void lr20xx_idle(
//@ ../patches/zephyr-new/drivers/lora/lr20xx/lr20xx_lora.c: static int lr20xx_stop(
//@ ../patches/zephyr-new/drivers/lora/lr20xx/lr20xx_lora.c: static int lr20xx_irq_get(
//@ ../patches/zephyr-new/drivers/lora/lr20xx/lr20xx_lora.c: static void lr20xx_zc_rx_off(

static const struct lora_radio_ops lr20xx_radio_ops = {
	COMMON_OPS, .irq_rearm = irq_rearm, .idle = lr20xx_idle, .stop = lr20xx_stop, .irq_get = lr20xx_irq_get,
	.rx_start = lr20xx_rx_start,
};
static const struct lora_radio_zc_ops lr20xx_zc_ops = { .rx_off = lr20xx_zc_rx_off };

/* ---- SX126x */
#define IS_ENABLED(x) 0 /* CONFIG_PM_DEVICE_RUNTIME */
#define LOG_DBG(...) ((void)0)
#define SX126X_STANDBY_RC 0
#define SX126X_SLEEP_WARM_START 0x04
#define SX126X_CMD_SET_SLEEP 0x84
#define SX126X_IRQ_ALL 0xFFFF
struct sx126x_data { CHIP_DATA bool asleep, gdfu_receiving; };

static int sx126x_get_irq_status(const struct device *dev, uint16_t *st)
{
	spi(&((struct sx126x_data *)dev->data)->hal_ctx);
	*st = (uint16_t)chip_irq;
	return 0;
}
static int sx126x_clear_irq_status(const struct device *dev, uint16_t mask)
{ return chip_clear(&((struct sx126x_data *)dev->data)->hal_ctx, mask); }
static int sx126x_set_standby(const struct device *dev, uint8_t mode)
{ (void)mode; return chip_standby(&((struct sx126x_data *)dev->data)->hal_ctx); }
static int sx126x_hal_write_cmd(const struct device *dev, uint8_t op, const uint8_t *arg, size_t len)
{
	CHECK(op == SX126X_CMD_SET_SLEEP && len == 1 && *arg == SX126X_SLEEP_WARM_START, "sleep keeps the configuration");
	return chip_sleep(&((struct sx126x_data *)dev->data)->hal_ctx);
}
static int sx126x_wake(const struct device *dev) { spi(&((struct sx126x_data *)dev->data)->hal_ctx); return 0; }
static void sx126x_hal_dio1_irq_enable(const struct device *dev) { (void)dev; }
static void sx126x_set_rf_path(const struct device *dev, bool on, bool tx) { (void)dev; (void)on; (void)tx; }
static int sx126x_stop(const struct device *dev, enum lora_radio_op op) { (void)op; return sx126x_set_standby(dev, 0); }
static int sx126x_rx_start(const struct device *dev, bool continuous)
{
	(void)continuous;
	CHECK(chip != SLEEP, "the claim woke the chip: a command sent while it sleeps waits seconds for BUSY");
	spi(&((struct sx126x_data *)dev->data)->hal_ctx);
	chip_irq = 0;
	chip = RX;
	return 0;
}

//@ ../../zephyr/drivers/lora/native/sx126x/sx126x.c: void sx126x_rx_off(
//@ ../../zephyr/drivers/lora/native/sx126x/sx126x.c: static void sx126x_irq_rearm(
//@ ../../zephyr/drivers/lora/native/sx126x/sx126x.c: static void sx126x_idle(
//@ ../../zephyr/drivers/lora/native/sx126x/sx126x.c: static int sx126x_get_and_clear_irq(

static const struct lora_radio_ops sx126x_radio_ops = {
	COMMON_OPS, .irq_rearm = sx126x_irq_rearm, .idle = sx126x_idle, .stop = sx126x_stop,
	.irq_get = sx126x_get_and_clear_irq, .rx_start = sx126x_rx_start,
};
static const struct lora_radio_zc_ops sx126x_zc_ops = { .rx_off = sx126x_rx_off };

/* ---- the test */
static int packets, errors;
static bool off_in_callback;
static void on_packet(const struct device *dev, uint8_t *data, uint16_t size, int16_t rssi, int8_t snr, void *ud)
{
	(void)data; (void)rssi; (void)snr; (void)ud;
	*(size ? &packets : &errors) += 1;
	if (off_in_callback) {
		lora_radio_zc_recv_async(dev, NULL, NULL);
	}
}

static void test(const char *name, struct lora_radio_data *d, struct hal_ctx *hal, const struct lora_radio_ops *ops,
		 const struct lora_radio_zc_ops *zc_ops)
{
	const struct lora_radio_config cfg = { .ops = ops };
	const struct device dev = { d, &cfg };

	chip_name = name;
	chip = STANDBY;
	chip_irq = 0;
	packets = errors = cad_done = 0;
	off_in_callback = false;
	d->dev = &dev;
	d->configured = true;
	LORA_RADIO_ZC(&dev)->ops = zc_ops;
#define ASLEEP (chip == SLEEP && hal->radio_is_sleeping && d->op == LORA_RADIO_OP_NONE && !d->lock.held)

	CHECK(lora_radio_zc_recv_async(&dev, on_packet, NULL) == 0, "reception starts");
	chip_irq = IRQ_RX_DONE;
	lora_radio_irq_work_handler(&d->irq_work);
	CHECK(packets == 1 && chip == RX && d->op == LORA_RADIO_OP_RX, "a packet is delivered and reception goes on");
	chip_irq = IRQ_CRC_ERROR;
	lora_radio_irq_work_handler(&d->irq_work);
	CHECK(packets == 1 && errors == 1 && chip == RX, "a bad packet is reported and reception goes on");

	/* the packet's work waits for the lock that recv_async(NULL) holds */
	static const uint32_t late[] = { IRQ_RX_DONE, IRQ_HEADER_ERROR, 0 };
	for (unsigned i = 0; i < sizeof(late) / sizeof(late[0]); i++) {
		lora_radio_zc_recv_async(&dev, on_packet, NULL);
		chip_irq = late[i];
		lora_radio_zc_recv_async(&dev, NULL, NULL);
		CHECK(ASLEEP && !chip_irq, "radio off: asleep, DIO1 released");
		lora_radio_irq_work_handler(&d->irq_work);
		CHECK(ASLEEP, "a late interrupt (0x%x) leaves the radio off, chip state %d", late[i], chip);
	}
	CHECK(packets == 1 && errors == 1, "nothing is delivered after radio off");
	lora_radio_zc_recv_async(&dev, NULL, NULL);
	CHECK(ASLEEP, "radio off twice");

	lora_radio_zc_recv_async(&dev, on_packet, NULL);
	off_in_callback = true;
	chip_irq = IRQ_RX_DONE;
	lora_radio_irq_work_handler(&d->irq_work);
	off_in_callback = false;
	CHECK(packets == 2 && ASLEEP, "radio off from the packet callback holds, chip state %d", chip);

	/* a CAD from sleep wakes the chip with its first command; its interrupt is served */
	CHECK(lora_radio_op_begin(&dev, LORA_RADIO_OP_CAD) == 0, "a CAD starts from sleep");
	chip_clear(hal, 0xFFFFFFFFu);
	chip = CAD;
	lora_radio_zc_recv_async(&dev, NULL, NULL);
	CHECK(chip == CAD, "radio off leaves a CAD in flight alone");
	chip_irq = IRQ_CAD_DONE;
	lora_radio_irq_work_handler(&d->irq_work);
	CHECK(cad_done == 1, "CAD done is served although the receiver is off");

	lora_radio_zc_recv_async(&dev, on_packet, NULL);
	chip_irq = IRQ_RX_DONE;
	lora_radio_irq_work_handler(&d->irq_work);
	CHECK(packets == 3 && chip == RX, "reception works again after a sleep");
}

int main(void)
{
	static struct lr11xx_data lr11;
	static struct lr20xx_data lr20;
	static struct sx126x_data sx;

	test("lr11xx", &lr11.common, &lr11.hal_ctx, &lr11xx_radio_ops, &lr11xx_zc_ops);
	test("lr20xx", &lr20.common, &lr20.hal_ctx, &lr20xx_radio_ops, &lr20xx_zc_ops);
	test("sx126x", &sx.common, &sx.hal_ctx, &sx126x_radio_ops, &sx126x_zc_ops);
	printf("radio_off_sim: %d checks, %d failures\n", checks, fails);
	return fails ? 1 : 0;
}
