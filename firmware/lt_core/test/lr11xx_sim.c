/* Host test of the LR11xx driver's "radio off", cut out of ZephCore by tracker_sim.py. The chip here is
 * what matters for a tag's battery: any SPI access wakes it from sleep, and nothing but a sleep command
 * puts it back. */
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>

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

#define CONTAINER_OF(ptr, type, field) ((type *)((char *)(ptr) - offsetof(type, field)))
#define LOG_ERR(...) ((void)0)
#define LOG_WRN(...) ((void)0)
#define K_FOREVER 0
#define EINVAL 22
#define LR11XX_STATUS_OK 0
#define LR11XX_SYSTEM_STANDBY_CFG_RC 0
#define LR11XX_SYSTEM_IRQ_ALL_MASK 0xFFFFFFFFu
#define LR11XX_SYSTEM_IRQ_RX_DONE 0x08u
#define LR11XX_SYSTEM_IRQ_SYNC_WORD_HEADER_VALID 0x20u
#define LR11XX_SYSTEM_IRQ_HEADER_ERROR 0x40u
#define LR11XX_SYSTEM_IRQ_CRC_ERROR 0x80u
#define LR11XX_SYSTEM_IRQ_CAD_DONE 0x100u
#define LR11XX_SYSTEM_IRQ_ERROR 0x800000u
#define LR11XX_CAD_RX_PACKET 2

typedef uint32_t lr11xx_system_irq_mask_t;
typedef int lr11xx_status_t;
typedef struct { bool is_warm_start, is_rtc_timeout; } lr11xx_system_sleep_cfg_t;
struct k_work { int unused; };
struct k_mutex { int held; };
struct hal_ctx { bool radio_is_sleeping; };
struct lr11xx_config { int unused; };
struct lr11xx_data;
struct device { struct lr11xx_data *data; const struct lr11xx_config *config; };
typedef void (*lora_recv_cb)(const struct device *dev, uint8_t *data, uint16_t size, int16_t rssi, int8_t snr,
			     void *user_data);
struct lr11xx_data {
	const struct device *dev;
	struct hal_ctx hal_ctx;
	struct k_mutex spi_mutex;
	struct k_work dio1_work;
	lora_recv_cb async_rx_cb;
	void *async_rx_user_data;
	bool configured, tx_active, in_rx_mode;
	uint32_t last_dio1_ms, header_seen_at_ms;
	int dio1_stuck_count;
};

/* ---- the chip */
static enum { STANDBY, RX, SLEEP, CAD } chip;
static uint32_t chip_irq;
static int cad_done;

static void spi(void *ctx)
{
	((struct hal_ctx *)ctx)->radio_is_sleeping = false;
	if (chip == SLEEP) {
		chip = STANDBY;
	}
}
static int lr11xx_system_get_irq_status(void *ctx, uint32_t *irq) { spi(ctx); *irq = chip_irq; return 0; }
static int lr11xx_system_clear_irq_status(void *ctx, uint32_t mask) { spi(ctx); chip_irq &= ~mask; return 0; }
static int lr11xx_system_set_standby(void *ctx, int cfg) { (void)cfg; spi(ctx); chip = STANDBY; return 0; }
static int lr11xx_system_set_sleep(void *ctx, lr11xx_system_sleep_cfg_t cfg, uint32_t t)
{
	(void)t;
	CHECK(cfg.is_warm_start && !cfg.is_rtc_timeout, "sleep keeps the configuration");
	spi(ctx);
	chip = SLEEP;
	((struct hal_ctx *)ctx)->radio_is_sleeping = true;
	return 0;
}

/* ---- Zephyr and the rest of the driver */
static uint32_t k_uptime_get_32(void) { return 1000; }
static void k_mutex_lock(struct k_mutex *m, int t) { (void)t; CHECK(!m->held, "locked twice"); m->held = 1; }
static void k_mutex_unlock(struct k_mutex *m) { CHECK(m->held, "unlocked twice"); m->held = 0; }
static int lr11xx_restart_rx(struct lr11xx_data *d, bool in_standby)
{
	(void)in_standby;
	spi(&d->hal_ctx);
	chip = RX;
	d->in_rx_mode = true;
	return 0;
}
static void lr11xx_start_rx(struct lr11xx_data *d, const struct lr11xx_config *cfg)
{
	(void)cfg;
	lr11xx_system_set_standby(&d->hal_ctx, 0);
	lr11xx_system_clear_irq_status(&d->hal_ctx, LR11XX_SYSTEM_IRQ_ALL_MASK);
	lr11xx_restart_rx(d, true);
}
static bool lr11xx_cad_rx_resolve(struct lr11xx_data *d, int o) { (void)d; (void)o; return false; }
static bool lr11xx_rx_header_lacks_crc(struct lr11xx_data *d) { (void)d; return false; }
static bool lr11xx_irq_rx_done(struct lr11xx_data *d, uint32_t irq, bool hdr, bool *restarted)
{
	(void)hdr;
	if (!(irq & LR11XX_SYSTEM_IRQ_RX_DONE)) {
		return false;
	}
	lr11xx_restart_rx(d, true);
	*restarted = true;
	k_mutex_unlock(&d->spi_mutex);
	if (d->async_rx_cb) {
		d->async_rx_cb(d->dev, NULL, 1, 0, 0, d->async_rx_user_data);
	}
	return true;
}
static bool lr11xx_irq_cad_done(struct lr11xx_data *d, uint32_t irq, bool *restarted)
{
	(void)d; (void)restarted;
	cad_done += !!(irq & LR11XX_SYSTEM_IRQ_CAD_DONE);
	return false;
}
static void lr11xx_irq_tx_done(struct lr11xx_data *d, const struct lr11xx_config *c, uint32_t irq, bool *r)
{ (void)d; (void)c; (void)irq; (void)r; }
static void lr11xx_irq_timeout(struct lr11xx_data *d, const struct lr11xx_config *c, uint32_t irq, bool *r)
{ (void)d; (void)c; (void)irq; (void)r; }
static bool lr11xx_irq_rx_error(struct lr11xx_data *d, uint32_t irq, bool hdr, bool *r)
{ (void)d; (void)irq; (void)hdr; (void)r; return false; }
static void lr11xx_irq_header_valid(struct lr11xx_data *d, uint32_t irq, bool *r) { (void)d; (void)irq; (void)r; }
static void lr11xx_dio1_recheck_pin(struct lr11xx_data *d, const struct lr11xx_config *c) { (void)d; (void)c; }

//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static void lr11xx_dio1_work_handler(
//@ ../patches/zephyr-new/drivers/lora/lr11xx/lr11xx_lora.c: static int lr11xx_lora_recv_async(

static int packets;
static void on_packet(const struct device *dev, uint8_t *data, uint16_t size, int16_t rssi, int8_t snr, void *ud)
{
	(void)dev; (void)data; (void)size; (void)rssi; (void)snr; (void)ud;
	packets++;
}

int main(void)
{
	static struct lr11xx_data d;
	static const struct lr11xx_config cfg;
	const struct device dev = { &d, &cfg };

	d.dev = &dev;
	d.configured = true;

	lr11xx_lora_recv_async(&dev, on_packet, NULL);
	chip_irq = LR11XX_SYSTEM_IRQ_RX_DONE;
	lr11xx_dio1_work_handler(&d.dio1_work);
	CHECK(packets == 1 && chip == RX && d.in_rx_mode, "a packet is delivered and reception goes on");

	/* the packet's work waits for the mutex that recv_async(NULL) holds */
	static const uint32_t late[] = { LR11XX_SYSTEM_IRQ_RX_DONE, LR11XX_SYSTEM_IRQ_HEADER_ERROR, 0 };
	for (unsigned i = 0; i < sizeof(late) / sizeof(late[0]); i++) {
		lr11xx_lora_recv_async(&dev, on_packet, NULL);
		chip_irq = late[i];
		lr11xx_lora_recv_async(&dev, NULL, NULL);
		CHECK(chip == SLEEP && !chip_irq, "radio off: asleep, DIO1 released");
		lr11xx_dio1_work_handler(&d.dio1_work);
		CHECK(chip == SLEEP && !d.in_rx_mode && d.hal_ctx.radio_is_sleeping && !d.spi_mutex.held,
		      "a late interrupt (0x%x) leaves the radio off, chip state %d", late[i], chip);
	}
	CHECK(packets == 1, "nothing is delivered after radio off");

	/* a CAD from sleep wakes the chip with its first command; its interrupt is served */
	lr11xx_system_clear_irq_status(&d.hal_ctx, LR11XX_SYSTEM_IRQ_ALL_MASK);
	chip = CAD;
	chip_irq = LR11XX_SYSTEM_IRQ_CAD_DONE;
	lr11xx_dio1_work_handler(&d.dio1_work);
	CHECK(cad_done == 1, "CAD done is served although the receiver is off");

	lr11xx_lora_recv_async(&dev, on_packet, NULL);
	chip_irq = LR11XX_SYSTEM_IRQ_RX_DONE;
	lr11xx_dio1_work_handler(&d.dio1_work);
	CHECK(packets == 2 && chip == RX, "reception works again after a sleep");
	printf("lr11xx_sim: %d checks, %d failures\n", checks, fails);
	return fails ? 1 : 0;
}
