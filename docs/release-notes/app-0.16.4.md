# LibreTag Android app 0.16.4 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## Stable check schedules and protocol fixes

- **Keep schedule anchor on routine hellos (firmware 0.10.7):** live ACKs can now set bit 6 (`KEEP_ANCHOR`, `0x40`) so a tag with firmware 0.10.7 or newer confirms its link and resets `hold` without shifting its listening grid on every hello. The app refreshes the anchor every 12 hours (within the bridges' 25-hour `via` window) and keeps legacy behavior (`0`) for tags on 0.10.0 to 0.10.6.
- **Honest schedule display:** while an unconfirmed candidate grid exists, or after a gap of two or more unseen reports, the app and web app show "schedule not known" instead of a possibly stale slot time, while still sending commands on every grid they hold.
- **No false "silent" alerts when the tag answers over Bluetooth:** a requested Bluetooth console advert (from "Check if it's here" or the BLE console) now counts as "With you" and clears an active silent notification right away.
- **Blind Lost commands and timed ACKs:** blind Lost entries now include `via` tags and stay within the 25-hour bridge plausibility window; timed ACKs respect the same 25-hour limit and skip empty `via` lists.
- **Bridge and web app parity:** Android bridge 0.6.2 closes a legacy bypass in `done` claim verification and requires authenticated peer or announced keys on `"ack"` notes; Python bridge 0.7.2 fixes the 51-hour anchor TTL cap order; Heltec ZephCore bridge (patch 0069) adds multi-`via`, priority FIFO mailbox eviction, 25-hour plausibility checks, multi-`e` NIP-09 deletion, and proper ACK-before-command delay ordering; web app 0.5.5 adds `KEEP_ANCHOR`, link-aware silence deadlines, and command-confirmed anchor settling.

## Upgrading

Install over 0.16.3. This release bundles tracker firmware **0.10.7** for Wio Tracker L1 and MeshTracker X1 (also attached as UF2, DFU zip, and Heltec tracker/bridge binaries for PWA and standalone users). Standalone Android bridge is 0.6.2, Python bridge is 0.7.2, and the web app is 0.5.5.
