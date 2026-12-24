/* The tracker's small decisions (lt_tag_rules.h). Build: make -C firmware/lt_core/test tag_test */
#include <stdio.h>
#include <string.h>

#include "../lt_tag_rules.h"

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

#define SEG 4U

static uint8_t cur(uint32_t r0, uint32_t s0, uint32_t r1, uint32_t s1)
{
	const uint32_t recs[2] = {r0, r1}, next[2] = {s0, s1};

	return lt_ring_current(recs, next, SEG);
}

static void ring(void)
{
	CHECK(cur(0, 0, 0, 0) == 0, "empty log");
	CHECK(cur(2, 2, 0, 0) == 0, "first segment filling");
	CHECK(cur(4, 4, 0, 0) == 1, "first full, second not begun");
	CHECK(cur(4, 4, 3, 7) == 1, "second filling");
	CHECK(cur(4, 4, 4, 8) == 1, "both full, second newer");
	CHECK(cur(1, 9, 4, 8) == 0, "first refilling");
	CHECK(cur(4, 12, 4, 8) == 0, "both full, first newer");
	CHECK(cur(0, 0, 3, 7) == 1, "only the second exists");
	CHECK(cur(4, 0xFFFFFFFEu, 4, 2) == 1, "sequence wrapped");

	/* a reboot after every record: the newest SEG records are always there, numbers never repeat */
	uint32_t recs[2] = {0, 0}, next[2] = {0, 0}, seq = 0;

	for (int i = 0; i < 100; i++) {
		uint8_t s = lt_ring_current(recs, next, SEG);
		uint32_t top = next[0] > next[1] ? next[0] : next[1];

		CHECK(top == seq, "record %d: next number %u, want %u", i, top, seq);
		CHECK(recs[0] + recs[1] >= (seq < SEG ? seq : SEG), "record %d: %u + %u kept", i, recs[0], recs[1]);
		if (recs[s] >= SEG) {
			s ^= 1;
			recs[s] = 0;
			next[s] = 0;
		}
		recs[s]++;
		next[s] = ++seq;
	}
}

int main(void)
{
	ring();
	CHECK(lt_batt_level(3900, 60) == 60, "a reading");
	CHECK(lt_batt_level(3000, 0) == 0, "an empty cell");
	CHECK(lt_batt_level(0, 0) == LT_BATT_UNKNOWN, "0 mV is no reading");
	CHECK(lt_tx_retry_due(false, false, 0, 1), "a packet waits");
	CHECK(!lt_tx_retry_due(true, false, 0, 1), "asleep");
	CHECK(!lt_tx_retry_due(false, true, 0, 1), "on air");
	CHECK(!lt_tx_retry_due(false, false, 0, 0), "empty queue");
	CHECK(!lt_tx_retry_due(false, false, 2, 2), "queue done");
	printf("tag_test: %d checks, %d failures\n", checks, fails);
	return fails ? 1 : 0;
}
