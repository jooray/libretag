/*
 * SPDX-License-Identifier: MIT
 * LibreTag: small decisions of the tracker firmware (ZephCore main_tracker.cpp, lt_fieldlog.c) without
 * Zephyr, so that they run in a host test (test/tag_test.c). Header only.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

/* A log of two append-only segment files. A full segment stays full until the first record after it
 * deletes the other one, so a boot can find both full: the one with the newer records is the current
 * one then, and nothing is deleted before the next append.
 * recs: records in each file; next_seq: the sequence number after each file's last record (0: empty). */
static inline uint8_t lt_ring_current(const uint32_t recs[2], const uint32_t next_seq[2], uint32_t seg_recs)
{
	bool full0 = recs[0] >= seg_recs, full1 = recs[1] >= seg_recs;

	if (full0 != full1) {
		return full0 ? 1 : 0; /* the segment that still has room */
	}
	return (int32_t)(next_seq[1] - next_seq[0]) > 0 ? 1 : 0;
}

/* The battery byte of a report (PROTOCOL.md 2, byte 3): a reading of 0 mV is a failed measurement, not
 * an empty cell, so the level is unknown (255), which is above every low-battery limit. */
#define LT_BATT_UNKNOWN 255
static inline uint8_t lt_batt_level(uint16_t mv, uint8_t pct)
{
	return mv ? pct : LT_BATT_UNKNOWN;
}

/* The retry timer of the TX queue fired: is there a packet to try? Not while one is on air (its end
 * starts the next) and not with an empty queue, which would end the listen window that runs. */
static inline bool lt_tx_retry_due(bool asleep, bool on_air, int next, int count)
{
	return !asleep && !on_air && next < count;
}
