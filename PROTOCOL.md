# LibreTag wire protocol, version 3 (LT3)

Status: 2026-12-19, firmware 0.12.0 (LT3 on the wire; `cmd_seq` is a serial number the tag executes only in order, and report bytes 44 and 45 carry two more fingerprint bytes, 3; update the apps before the tags). Before: firmware 0.11.3 (the scope ladder of 2.7, routed ACKs over 3 repeaters in 3.3 and 4.3). LT3 since firmware 0.11.0 (released together with app 0.17.0, Android bridge 0.7.0, Python bridge 0.8.0 and PWA 0.6.0, a clean breaking upgrade over LT2 / 0.10.x): 61 B sealed reports on 4 exact AES blocks (full 64-bit MAC, 32-bit commitment `c`, exact `anchor_delta`, active `sched_cfg` + `SCHED_MISMATCH`, `MUST_FLOOD`, `link`, `PREV_ACTIVE`, full 8-bit `cmd_seq` + 8-bit `cmd_fp`, `hold_left_q`, `check_s`, dedicated `boot_info`, `radio_budget`, `link_cfg`), unconditional `KEEP_ANCHOR`, challenge-bound BLE console/wake adverts (`0x35`/`0x36`), separate 45 B Wi-Fi extra packets (`j = 4`), 58 B history records (`j = 2, 3`), and `["v", "3"]` mailbox entries and kind `38244` bridge announcements. Root KDF labels (`"LT2-id"`, `"LT2-usb"`, `"LT2-dm"`, `"LT2-view"`, `"LT2-cmd"`, `"LT2-next"`, `"LT2-auth"`) are preserved so paired tags upgrade over USB-C DFU without losing keys or backups; all wire, packet, mailbox, slot, ACK, and BLE labels use `"LT3-*"`. Reference implementation: `host/src/libretag/lt2.py` and `host/src/libretag/quietmesh.py`. C core: `firmware/lt_core/`. Test vectors: `host/tests/vectors/lt2.json`, `docs/vectors/quiet-mesh-v1.json`, `host/tests/vectors/mailbox-v2.json`.

All integers are little-endian. `||` is concatenation. `HMAC` is HMAC-SHA256. `u32(n)` is 4 bytes LE, `u16(k)` 2 bytes LE, `u8(j)` 1 byte.

Why v2: resistance to a repeated `n` (SIV), separate keys for reading and for commands, a ratchet (the past is protected if the tracker is stolen), a 4 B tag for lookup on the radio and on Nostr, neighbouring repeaters in every report, a fixed length on the 16 B grid of a MeshCore channel.

## 1. Keys

At pairing the tracker generates `K0` (a 32 B random secret). The app reads it over USB while the tracker is not locked (section 6). From `K0`:

```
id      = HMAC(K0, "LT2-id")[0:8]       # public identifier for USB, reveals nothing
V_0     = HMAC(K0, "LT2-view")          # chain for reading and recognising reports
C_0     = HMAC(K0, "LT2-cmd")           # chain for commands
usb_key = HMAC(K0, "LT2-usb")           # unlocking the USB console
dm_sk   = HMAC(K0, "LT2-dm") mod n(secp256k1)   # the tracker's Nostr key for DMs to the owner
```

**Ratchet:** epoch `e(n) = floor(n / 64)`. `V_{e+1} = HMAC(V_e, "LT2-next")`, likewise `C_{e+1}`. The tracker keeps only the current `V_e`, `C_e` (plus `id`, `usb_key`, `dm_sk`) and deletes `K0` after locking. The old epoch is physically overwritten (the keys are in a raw flash page, not in LittleFS). Whoever steals the tracker and reads it out cannot read older reports. The app keeps `K0` and computes the epochs.

**Sharing:** `V_e` from a given epoch (without `C`) is enough to find and read reports from that epoch onward, but not for commands or for the past. The app shares a tag at one of three levels, always from the current epoch `e` and never with `K0`:

| Level | Link carries | The other device can |
|---|---|---|
| View | `V_e` | read reports from epoch `e` on |
| View and control | `V_e`, `C_e` | also send commands (section 3) and sign mailbox entries (4.2) |
| Full access (app 0.13.3) | `V_e`, `C_e`, `usb_key`, `id` | also unlock the USB console (6) and open the Bluetooth console and its wake advert (6.2, 3.2) |

```
libretag://share?v=1&name=<name>&type=<type>&mark=<colour>-<symbol>&e=<e>&ve=<hex V_e>[&ce=<hex C_e>[&uk=<hex usb_key>&id=<hex id>]]
```

Values are percent-encoded (a space as `%20`). `uk` (32 B) comes only together with `ce` and `id` (8 B); a link with `uk` but without either one, or with a key of the wrong length, is invalid as a whole. `id` is what a locked tracker prints (`LIBRETAG ID`), so the app knows which tag is on the cable or behind a Bluetooth advert without trying the key on every tag.

Full access gives the console key and not `K0`, because the console needs nothing else: the USB unlock (6), the Bluetooth handshake and session keys (6.2) and the wake advert (3.2) are all keyed with `usb_key`. Without `K0` the other device still cannot read reports before epoch `e` or sign as the tracker's Nostr key `dm_sk` (section 5). That limit only holds for the past: an unlocked console takes `newkey` and `unpair` on the cable, so whoever has full access can re-key the tracker and lock the owner out. The app says so before it shows the code. A device that re-keys the tracker gets the new `K0` from `status` and becomes its owner. Vectors: `host/tests/vectors/share.json` (`uv run python -m libretag.share vectors`), used by the Python and Kotlin tests.

## 2. Report (tracker → network)

Report `n` can be sent in several copies `j`. Copies 0, 1, 9, 10 and 11 carry the same report; the app merges them by `n`. Other values of `j` seal other packets that belong to report `n` (0.6):

| `j` | What | On air | Plaintext |
|---|---|---|---|
| 0 | report, flood on the home network at the tag's scope level (2.7) | yes | report (46 B) |
| 1 | report, neighbouring network near a border, or without a fix the previous network (SPEC 6.4) | yes | report (46 B) |
| 2 | history record of a sent report (section 6) | never | report (46 B) |
| 3 | history record of a wake-up without a report, `n` = the next counter (several records may share it) | never | report (46 B) |
| 4 | Wi-Fi packet after report `n` (LOST) | yes | Wi-Fi (33 B), 2.4 |
| 5 + k, k = 0…3 | BLE packet k after report `n` (`BLE_SCAN`, LOST) | yes | BLE (129 B), 2.3 |
| 9 | report, zero-hop: the "hello" | yes, DIRECT with an empty path | report (46 B) |
| 10 | report, flood one scope level wider than copy 0 of the same report (2.7) | yes | report (46 B) |
| 11 | report, DIRECT along the tag's stored path to a bridge (3.4) | yes | report (46 B) |

A copy 9 was only ever sent zero-hop, so whoever delivered it heard the tag directly. A copy 11 was only ever sent along the path, so the bridge that delivered it sits at the end of that path. At a bridge both arrive as a DIRECT packet with an empty path and look the same; only the app, which knows `j`, tells them apart.

**Sealing v3 (LT3, 0.11.0), copies on air (`j` = 0, 1, 9, 10, 11).** The type byte `0x31` of the 46 B plaintext is omitted on air (the lookup of `x` already says it is a report). The packet carries `c`, a 4 B (32-bit) commitment to the mailbox key of report `n` (section 4), and a full 8 B (64-bit) mac:

```
pt'   = report plaintext without byte 0                       # 45 B
kd    = HMAC(V_e(n), "LT3-r" || u32(n) || u8(j))
k_enc = kd[0:16], k_mac = kd[16:32]
x     = HMAC(V_e(n), "LT3-x" || u32(n) || u8(j))[0:4]
mac   = HMAC(k_mac, x || pt')[0:8]
ct    = AES-128-CTR(k_enc, IV = mac || 8×0x00, pt')
sk_n  = HMAC(C_e(n), "LT3-mb" || u32(n)) mod N               # N = order of secp256k1; 0 becomes 1
pk_n  = sk_n · G, x-only (BIP-340), 32 B
c     = SHA-256("LT3-mbc" || pk_n || x || ct || mac)[0:4]
P     = x || c || ct || mac                                   # 4 + 4 + 45 + 8 = 61 B (4 AES blocks!)
```

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | `x` |
| 4 | 4 | `c` (not under the mac: it is computed from it) |
| 8 | 45 | `ct`: plaintext bytes 1…45 |
| 53 | 8 | `mac` |

A report forged without `V_e(n)` passes the mac with chance 2⁻⁶⁴ per attempt. SIV still holds: the key is per `(n, j)`, so the IV only has to differ for different content under that one key. `c` is for bridges only (section 4): `sk_n` needs the command chain `C_e(n)`, so only the owner and a control share can sign for report `n`.

**Plain seal, every other packet (`j` = 2 to 8) and commands.** History records (`j` = 2, 3, never on air, 46 B pt → 58 B `P`), the Wi-Fi packet (`j` = 4, 33 B pt → 45 B `P` / 51 B stealth) and the BLE packets (`j` = 5…8, 129 B pt → 141 B `P` / 147 B stealth) keep their type byte and an 8 B mac:

```
kd    = HMAC(V_e(n), "LT3-r" || u32(n) || u8(j))
k_enc = kd[0:16], k_mac = kd[16:32]
mac   = HMAC(k_mac, x || pt)[0:8]
ct    = AES-128-CTR(k_enc, IV = mac || 8×0x00, pt)
P     = x || ct || mac
```

**Opening:** `x` in the table `x → (n, j)` (window `last_n − 256 … last_n + 2048`, `j ∈ {0, 1, 9, 10, 11}`, five tags per counter) → keys → decrypt with the IV from `mac` → recompute `mac` (constant-time comparison), putting the type byte `0x31` back in front. BLE and Wi-Fi packets (`j` 4…8) follow their report within seconds, so a second, small table covers only `n ∈ last_n − 8 … last_n + 64`. The length of `P` unambiguously distinguishes every kind: 61/67 B report, 45/51 B Wi-Fi, 141/147 B BLE.

### Report plaintext (46 B, LT3)

| Offset | Type | Field |
|---|---|---|
| 0 | u8 | type `0x31` (LT3 report; omitted on air) |
| 1 | u8 | `flags`: bit 0 `HAS_FIX`, bit 1 `CMD_ACK`, bit 2 `LOW_BATT`, bit 3 `NB_DISCOVER`, bit 4 `QUIET`, bit 5 `QUIET_OWNER`, bit 6 `BLE_SUM`, bit 7 `MUST_FLOOD` (tag WILL flood if this hello/routed copy is not ACKed; replaces 1-bit `SYNC`) |
| 2 | u8 | bits 0–1 `mode` (0 IDLE, 1 TRACK, 2 LISTEN, 3 LOST), bit 2 `BOOT`, bit 3 `PARKED`, bits 4–5 `link` (0 FAR, 1 NEAR, 2 ROUTED), bit 6 `PREV_ACTIVE` (previous grid still active), bit 7 `SCHED_MISMATCH` (active anchor grid differs from current `sched_cfg`) |
| 3 | u8 | battery % (255 = unknown: the tag could not measure it; such a report never has `LOW_BATT` and does not end LOST or TRACK) |
| 4 | u32 | fix time (Unix s, from GPS); without `HAS_FIX` the time of the **last** fix; 0 = no fix yet |
| 8 | i24 | latitude: `round(lat · 2²³ / 90)` (~1.2 m) |
| 11 | i24 | longitude: `round(lon · 2²³ / 180)` (~1.6 m at 48°) |
| 14 | u8 | horizontal accuracy in m (255 = unknown; never overloaded with `boot_info` in LT3) |
| 15 | u8 | bits 0–3 total repeaters (max 15), bits 4–6 number of entries below (0–5), bit 7 `WIFI` layout of bytes 16–30 (2.2) |
| 16 | 5 × 3 B | repeater: first 2 B of the public key, SNR × 4 (i8, dB). With `BLE_SUM` at most 4 entries and bytes 28–30 are BLE summary |
| 31 | u8 | `next_in`: 0 = not stated; 1…120 = v × 30 s; 121…255 = 1 h + (v − 120) × 15 min |
| 32 | u8 | energy: 0 = not counted, else `1 + mAh / 10` (255 = 2540 mAh or more) |
| 33 | u16 | `anchor_delta`: exact `n − n_a` immediately before report `n` is transmitted (`0` = no valid anchor, `1..65534` = exact delta, `65535` = `≥ 65535` stale) |
| 35 | u16 | `sched_cfg`: current tag IDLE config — bits 0–10 `interval_min` (`0..2047`), bits 11–15 `report_every` (`0..31`) |
| 37 | u8 | `cmd_seq`: the number of the last executed command (`1..255`, `0` = none yet; a serial number from firmware 0.12.0, 3) |
| 38 | u8 | `cmd_fp`: `SHA-256("LT3-cfp" \|\| cmd_pt)[0]`, fingerprint byte 0 of the 17 B command plaintext |
| 39 | u8 | `hold_left_q`: remaining `hold` time in 15-min units (`0..254` = 0..63.5 h; `255` = guarded / no hold / non-NEAR) |
| 40 | u8 | `check_s`: listening window setting (`0` = off, `1..180` = seconds, `255` = unknown) |
| 41 | u8 | `boot_info`: dedicated byte on `BOOT` reports (even with GPS fix): bits 0–2 reset cause, bits 3–7 resets in a row (`0` when not `BOOT`) |
| 42 | u8 | `radio_budget`: bits 0–3 remaining 24 h IDLE fallback floods (`0..8`), bits 4–5 current scope ladder level (`0..3`), bits 6–7 reserved (`0`) |
| 43 | u8 | `link_cfg`: bits 0–3 tag's current `hold` (`0..15` × 3 h), bits 4–5 `ack_patience` (`1` or `2`, `0` = unknown), bit 6 `CMD_REFUSED` (firmware 0.12.0: the command in `cmd_seq`/`cmd_fp` was taken but not run, 3), bit 7 reserved (`0`) |
| 44..45 | 2 B | `cmd_fp` bytes 1 and 2: `SHA-256("LT3-cfp" \|\| cmd_pt)[1..2]` (firmware 0.12.0). Firmware up to 0.11.x sends `0x00, 0x00`, and an app then compares byte 38 alone (3) |

- Repeaters are in every report (also with a fix: the place fingerprints are learned from them, SPEC 6.5). `NB_DISCOVER`: replies to a zero-hop `CTL_TYPE_NODE_DISCOVER_REQ`, where SNR is the one with which the repeater heard the **tracker**. Otherwise they are repeaters heard directly (the last hop of the flood), with the SNR with which the tracker heard them. Sorted from the strongest. The tracker sends the discover alongside the GPS search when its previous wake-up had no fix and its link is FAR or ROUTED (0.10.0; a NEAR tag sends one only for the moved-without-GPS test, SPEC 3.2). In LOST it also sends one after a search that ended without a fix, if none went out in that wake-up (0.7.1). A quiet tracker sends none.
- Position age = receive time − fix time; the tracker does not need a clock.
- **Boot report (0.9.4).** The first report the tracker transmits after a boot has `BOOT` (byte 2 bit 2), and so has its history record (`j = 2`). A wake-up that only writes a silent record (`j = 3`) does not use it up: the bit goes with the next transmitted report. Byte 41 (`boot_info`, LT3) carries the reset information in every report with `BOOT`, with or without a fix: bits 0–2 the cause, bits 3–7 the resets in a row at boot (`boot_resets`, capped at 31); it is 0 without `BOOT`. Byte 14 always keeps the accuracy. Cause codes are the words `status` prints as `last_reset=` (6.1): 0 `none` (no flag: the nRF52 reports power-on and brown-out alike that way), 1 `pin`, 2 `power`, 3 `soft`, 4 `debug`, 5 `brownout`, 6 `watchdog`, 7 `crash`. The firmware maps its `LT_RST_*` bits to one code in the same order as `last_reset=`: crash, watchdog, brown-out, then pin, debug, power, soft (`lt_boot_cause`, `lt_boot_info`). Vectors `boot_reports` in `lt2.json`.

### 2.1 Quiet (0.6) and checks (0.7)

**0.10.0:** quiet in a home zone or parked means **no flood**. The tag still sends its hello (copy 9) at every reporting wake-up, with `QUIET` and its reason, and floods only by the rules of SPEC 3.2 (the heartbeat is a flood only for a FAR or ROUTED tag, every 24 h). Quiet because of the owner stays fully silent between its heartbeats. Parked starts at the second report within `MOVE_M` (300 m, or 3 × the accuracy) of the first, with a 24 h heartbeat (`still 2 24`). The text below describes the wake decision, which is unchanged apart from those values.

Quiet means no report: the tracker wakes up, takes a fix, decides, and goes back to sleep without transmitting. Only the last report before a quiet stretch carries `QUIET` (with the reason: `QUIET_OWNER` for the owner, `PARKED` for parked, neither for a home zone), with `next_in` = the heartbeat; the app then waits for that report instead of raising "not responding" after 3 intervals.

The decision is one pure function, `lt_wake_decide` (`firmware/lt_core`), mirrored in `host/src/libretag/wake.py`; the vectors `wake` in `lt2.json` pin both (with the default settings in `wake.cfg`; a scenario with its own `cfg` overrides them), and `host/tests/test_wake.py` runs multi-day scenarios through the simulator (`sim.simulate_days`). At each wake-up, in this order:

1. Mode TRACK, LOST or LISTEN, or no reason below: **report** (normal). If the tracker was quiet, the stretch ends: `home_silent` goes back to "unknown" (the first report near a border goes to both networks), and if the stretch lasted 12 h or more, `n` jumps to the start of the next ratchet epoch (whoever reads the current key later cannot read back across the stretch; the app's 2048-ahead window absorbs the jump).
2. Reason **zone**: a fix inside a home zone (inside at `d < r`, still inside until `d > r + 50 m`). No fix is never a zone (fail-open: a jammer, a Faraday bag and a garage look the same). A tracker that scans Wi-Fi also has Wi-Fi zones: without a fix, a scan whose similarity to a zone's fingerprint is at least 40 (and at least 2 APs in common) is inside, and it stays inside while the similarity is at least 30 (`lt_wzone_match`, docs/design/fw-wifi-esp32.md). A scan that sees no usable AP is never a zone. A fix decides over Wi-Fi. Without a fix, parked (4. below) compares each scan with the first scan of the stretch instead of the 100 m radius.
3. Reason **owner**: one of the owner's Bluetooth anchors seen during this wake-up (works without a fix).
4. Reason **parked** (0.7): `still_after` IDLE wake-ups in a row (default 3) each had a fix within 100 m of the first of them. At hourly wake-ups the tracker goes quiet 2–3 h after it stopped. A fix outside the 100 m ends the stretch (a report at that wake-up, and the count starts again from that fix); a wake-up without a fix, or in another mode, resets the count, so no fix means a report (fail-open, as with zones). `still_after = 0` turns it off.
5. With a reason (zone wins over owner, owner over parked): the first wake-up of a stretch, or a change of reason, sends a report with `QUIET`. After that the tracker is silent until the heartbeat after its last report: 24 h zone, 8 h owner (the cap for a phone stolen with the car), 6 h parked; then it sends another `QUIET` report. A report forced from the console during quiet also carries `QUIET`.

Leaving a zone or a parking place, or the owner's phone going away, is reported at the next regular wake-up (no extra reports). The IDLE interval does not slow down while the tracker stands still (0.5 doubled it; 0.7 removed that, because checks need a fixed base). The Bluetooth scan for anchors runs alongside the GPS search and never extends it. With `anchor gps on` (default) the fix is still taken while the owner is near and kept in the history as a `j = 3` record; `anchor gps off` stops the GPS as soon as an anchor answers.

**Checks.** Every IDLE wake-up without a report is a **check** (a listening slot): the tracker listens for a command for a few seconds and transmits only if a command came. Since 0.10.0 the checks run on the grid of the schedule anchor (2.6), not on the last report: slot `k` of anchor `n_a` is at `t_k = t0 + Σ (base + jit_i)` with the jitter from the slot key `ks` (2.6, vectors `slots` in `quiet-mesh-v1.json`). The 0.7 derivation from `C_e(n)` and the vectors `checks` in `lt2.json` are obsolete. The jitter stays within ±10 %, so an observer still cannot read a period, but the app has the key and computes the same times. Outside quiet IDLE (normal reporting, TRACK, LOST) the interval keeps a random jitter and every wake-up reports anyway.

**Window.** At check `k` the receiver is on from `t_k − g_k` to `t_k + check_s + g_k`, where `g_k = 2 s + (t_k − t0) × 100 ppm` (clock drift; 24 h → 10.6 s; `lt_check_guard_ms`) and `check_s` is the listening time, 30 s by default since 0.7.3 (0–180; 0 = no listening, the tracker still wakes at `t_k`; 0.7.2 had 60 s, 0.7.0 and 0.7.1 took 0–60 with 20 by default). Senders transmit at `t_k + 1 s` (not `t_k − g_k`, so clock skew or flood-delayed `t0` cannot fire before the receiver opens); custom values `1 ≤ check_s < 15` disable the 12 s fallback flood on timed entries (`["fb", "0"]`), and values below 5 s leave little margin for bridge wake-up or multi-hop latency. The receiver runs alongside the GPS search and the Bluetooth scan, and if they last longer than the window it stays on until they end and still takes a command (0.7.2), so a command that crosses many repeaters still gets in while the tracker looks for a fix.

**Window by preset (0.7.3).** `check_s` is meant for SF7 / BW 62.5 kHz / CR 4/5 (Slovakia, Hungary, Czechia, the Netherlands). On a slower preset a flood takes longer per hop, but less than the airtime alone suggests: on SF8 / CR 4/8 networks (Germany, Poland, Saarland) the measured delay per hop was ×1.5–1.7 at the median and about ×2.0 at p90 against SF7 / CR 4/5 (median 1.0 s per hop), while the airtime is ×2.7 (`docs/research/flood-latency.md`, "Slower presets"). So the tracker listens `check_s × (0.4 + 0.6 r)`, rounded up, where `r = A(preset) / A(SF7/62.5/CR5)` and `A` is the LoRa time on air of a 35 B command packet (explicit header, CRC, preamble 16); never less than `check_s`, at most 180 s (`lt_check_window_s`, `wake.check_window_s`, vectors `check_window`; 0.7.4, 0.7.3 used `r` alone). 30 s becomes 59 s on SF8 / CR 4/8 (EU/UK Narrow, Switzerland), 42 s on SF9 / 125 kHz, 67 s on SF11 / 250 kHz. The preset is the one the tracker listens on (its home network). Senders do not need to know: they transmit at `t_k + 1 s` (0.10.0; `t_k + 3 s` before).

**Report every n-th wake-up (0.7.3).** With `report_every = R` (1–24, default 3 since 0.10.0; console `report every <n>`, `SET_IDLE` byte 8) the tracker in IDLE still wakes every `interval`, but after report `n` its wake-ups follow the keyed schedule above also outside quiet, and only wake-ups `k` with `k mod R = 0` look (GPS, Bluetooth scan) and decide (`lt_wake_reports`). The others only open the check window: no GPS, no transmission, and since 0.9.3 only a 1.5 s Bluetooth scan for the owner's command advert (3.1), alongside the window. A command there (sealed for slot `k` of the anchor, 2.6) is answered by the rule of 3.5. A normal report's `next_in` is then `t_R − t0` (`lt_check_offset(C_e(n), n, R, base)`), so the app knows the next report and the checks before it. While quiet the same rule holds: wake-ups that do not look only listen, so leaving a zone or a parking spot is noticed at the next wake-up that looks; the heartbeat is unchanged. The app knows `R` from its own settings (or the backup's `report_every`). With `check_s = 0` the wake-ups that would only listen are skipped. Vectors `report_every`. The wake decision waits until both the window and the search are over, or a command arrives, so a report caused by a change goes out at most `max(check_s + 2 g_k, search)` after the wake-up. Senders transmit at `t_k + 1 s`. The app takes `t0` from the anchor report's receive time (`created_at` of its event, or the own node's receive time); flood latency of a few seconds is inside the guard. The tracker's clock runs on its 32.768 kHz crystal (±20–50 ppm), at most half of the allowance.

The app knows `interval_min` because it set it (over USB or with `SET_IDLE`). With an interval the app does not know it shows only the heartbeat. Changing the interval over USB during quiet makes the next wake-up a report, so the schedule restarts on the new interval.

### 2.2 Wi-Fi layout of the report (0.6, `WIFI` = byte 15 bit 7)

For trackers with a Wi-Fi scanner (docs/design/wifi-positioning.md). The Heltec ESP32-S3 boards scan with their own radio (`CONFIG_LIBRETAG_WIFI`, `lt_wifi_scan()` in `lt_wifi_esp32.c`, docs/design/fw-wifi-esp32.md); other boards have only the hook. The selection is `lt_wifi_select`. Bytes 16–30:

| Offset | Size | Field |
|---|---|---|
| 16 | 3 B | at most 1 repeater (entries in byte 15 bits 4–6), or a second tail (below) |
| 19 | 6 B | seed: a full BSSID, as written (`aa:bb:…`, first byte first), the strongest globally administered one |
| 25 | u8 | bits 0–4 RSSI q (dBm = −95 + 2q), bits 5–7 APs in the scan (7 = 7 or more) |
| 26 | 3 B | tail: last 3 bytes of another BSSID; rotates over the next 7 best with `n` (with a second tail: `2n`, see below) |
| 29 | u8 | bits 0–4 RSSI q, bit 7 tail present |
| 30 | u8 | 0, or with a second tail: bits 0–4 its RSSI q, bit 7 set |

**Second tail in the repeater's slot.** When the scan gives at least two tail candidates (the usable APs after the seed and, below, the second seed: so at least 3 usable APs, 4 with a second seed), bytes 16–18 carry a second tail instead of the repeater, byte 30 its RSSI q with bit 7 set, and byte 15 bits 4–6 say 0 entries (bits 0–3 still count the repeaters heard). The two tails take turns over the same list of the next 7 best: tail `rest[2n mod k]`, second tail `rest[(2n + 1) mod k]`, so the app still collects all of them over a few reports. A decoder reads bytes 16–18 as a tail when `WIFI` is set and byte 30 bit 7 is set. An older decoder sees no repeater entry and ignores byte 30, which older firmware always sent as 0. With fewer candidates the layout is the one above (one tail, the repeater stays). Vectors `wifi`, `wifi_nofix` (two tails) and `wifi_few` (one tail and the repeater).

`BLE_SUM` is not used together with this layout. SSIDs ending in `_nomap` or containing `_optout` are never sent; locally administered MACs (hotspots) are never a seed. The app asks a position service for the seed and matches the tails against the neighbours it returns.

**Second seed without a fix time.** A tracker that never had a fix (fix time 0, e.g. an ESP32 board without GPS, `docs/design/fw-wifi-esp32.md`) has nothing to say in bytes 8–14. With the `WIFI` layout and fix time 0 they carry a second full BSSID: bytes 8–13 the BSSID as written (the second-strongest globally administered one), byte 14 bits 0–4 its RSSI q, bit 7 set. The tail then rotates over the APs after both seeds. A decoder takes bytes 8–13 as a BSSID when `WIFI` is set, the fix time is 0 and the bytes are not all zero; older decoders ignore them, because with fix time 0 there is no position. Two full BSSIDs per report are what BeaconDB needs at minimum.

### 2.3 BLE packet (0.6, type `0x23`, `j = 5 + k`)

After a `BLE_SCAN` command, and in LOST after every `lostble`-th report, the tracker sends what Bluetooth heard as up to 4 packets, sealed like report `n` copy `j = 5 + k`. Plaintext 129 B (`P` 141 B, channel datagram 3 + 144 = 147 B; stealth: 135 B plaintext with 6 zero bytes, `P` 147 B). Every packet is readable alone.

| Offset | Size | Field |
|---|---|---|
| 0 | u8 | type `0x23` |
| 1 | u8 | bits 0–1 k, bits 2–3 packets − 1, bit 4 active scan, bit 5 truncated (devices left out) |
| 2 | u8 | scan seconds |
| 3 | u8 | devices seen |
| 4 | u8 | of them with a stable address (public or random static) |
| 5 | u8 | with a rotating address (RPA, NRPA) |
| 6 | u8 | rotating with Apple maker data (`0x004C`) |
| 7 | u8 | rotating with Microsoft maker data (`0x0006`) |
| 8 | … | records until a length byte 0 or the end |

Record: `u8 len` (bytes that follow), address 6 B as written, `u8 info` (bits 0–1 kind: 0 public, 1 random static, 2 RPA, 3 NRPA; bit 2 connectable, bit 3 a scan response was seen, bit 4 one of the owner's anchors), `i8` strongest RSSI, `u8` adverts heard, then AD structures exactly as on air (`len`, `type`, data): complete or shortened name (full string), manufacturer data (company id + data), 16-bit service data, appearance, 16-bit UUIDs, TX power, the first 128-bit UUID. Order of records: the owner's devices, stable addresses, named rotating ones, the rest; louder first. A record never spans two packets; when a record does not fit, trailing AD structures are dropped only in the last packet.

The next report after a `BLE_SCAN` (in LOST the same report) carries the summary in bytes 28–30 (`BLE_SUM`).

### 2.4 Wi-Fi packet (0.6, type `0x24`, `j = 4`)

33 B like a report: type `0x24`, u8 APs in the scan, a second seed BSSID (6 B), its RSSI q, then 6 × (3 B tail + u8 meta: bits 0–4 q, bit 7 present). Sent in LOST after the report, by boards with a Wi-Fi scanner.

### 2.5 Transmit limits (0.7.6)

These change when the tracker transmits, not what it sends. Details and constants: `docs/design/fw-0.7.6.md` 2 and 3, `lt_core` (`lt_txcap_*`, `lt_base_interval_s`, `lt_lost_interval_s`), Python mirror `host/src/libretag/policy.py`.

- TRACK and LOST report at most every 120 s (`LT_TRACK_MIN_S`). A `SET_MODE` interval, the console `track` and a saved mode resumed at boot are raised to 120 s.
- At most 200 floods in a rolling 24 h (`LT_FLOOD_CAP_24H`, 24 hourly buckets in RAM, a reboot starts from zero). Every flooded packet counts: copies 0, 1 and 10, BLE and Wi-Fi packets sent as floods, DMs. Zero-hop and routed copies, ACKs and the discover do not. The retransmission of the same bytes 8 s after a report is gone (0.10.0): copy 10 replaces it. Over the cap the next interval in every mode is `max(IDLE interval, 1 h)` and `next_in` says so. In IDLE on the keyed schedule a wake-up that would report only listens, and the heartbeat still reports. The answer to a command (report `n + 1` with `CMD_ACK`, `BLE_SCAN` packets), console `report`/`test` and the low-battery report still go out.
- **IDLE fallback floods (0.10.0):** at most 8 in a rolling 24 h (held in RAM, so a reboot starts from zero; events and command answers are excluded). Over it the tag sends hellos only, and `next_in` of the last flood says when the budget frees. Unscoped floods in IDLE at most once in 24 h (2.7).
- LOST doubles its interval after 2 h while each fix stays within 100 m of the first fix of that stretch. A fix outside sets a new reference and the interval drops back at once. An app should use `next_in` in LOST instead of assuming 10 min.
- No transmission below 3250 mV (again from 3350 mV or on USB). The first report after a boot comes after 30 s, after resets in a row after 2, 4, 8 … min, at most 1 h. Resets in a row count only boots the owner did not cause (firmware 0.9.1): brown-out, watchdog, crash, an unannounced software reset. Reset button, power-on, the USB-serial chip's reset, `reboot` and `dfu` set the count to 1.

### Transport

**Channel `#libretag`** (default): a MeshCore channel with key `SHA-256("#libretag")[0:16]`, `data_type 0xFF4C`, datagram content = `P` (61 B). The MeshCore plaintext `data_type || len || P` is 64 B (4 exact AES blocks, zero padding waste), the `GRP_DATA` payload 1 + 2 + 64 = 67 B. Header `0x19` (flood), with a region `0x18` + 4 B transport codes (2.7), `path_len` with the network's hash size (SPEC 6.4).

**Route of each copy.** Copy 9: header `0x1A` (DIRECT), `path_len` = hash size bits with count 0, no transport codes. Copy 11: header `0x1A` with the stored path in send order (tag to bridge). Copies 0 and 1: floods as above at the tag's level. Copy 10: like copy 0, one level wider. ACKs and commands: 3.3, 3.4. A command's fallback send uses `data_type 0xFF6C`. A receiver tells the payload by the datagram length: **61 B report**, **45 B Wi-Fi packet**, **141 B BLE packet**, **29 B command**, **13 B near ACK**, **15 to 23 B routed ACK**. Vectors `copies` in `quiet-mesh-v1.json`.

**Stealth** (optional): `GRP_DATA` without the channel envelope, plaintext 52 B (46 B + 6 zero bytes; `pt'` is 45 + 6 = 51 B and `c` covers all of `P` except bytes 4…7), `P` 67 B, matching the `#libretag` channel payload length (1 + 2 + 64). The first byte (`x[0]`) serves as the "channel hash". A tag in stealth takes ACKs but no commands over LoRa. Commands reach it by Bluetooth advertising (3.1) and over the consoles (6). No app sets this mode, only the console (`transport stealth`, whose answer says it).

BLE packets (2.3) use the same two transports: on the channel `P` is 141 B and the `GRP_DATA` payload 1 + 2 + 144 = 147 B; in stealth `P` is 147 B. The Python bridge (`nostrmesh`) publishes 141 B datagrams as kind 4243 like reports (0.6).

### 2.6 Schedule anchor and listening slots (0.10.0)

Commands and late ACKs reach an IDLE tag at its listening slots ("checks"). A sender has to know when the tag listens and what to seal for that moment. Both come from the tag's **schedule anchor** `n_a`, a report the app is known to have. A hello that nobody confirmed does not change the schedule. Reference: `host/src/libretag/quietmesh.py` (`slot_key`, `slot_offsets`, `TagSchedule`, `AppAnchor`). Vectors: `slots`, `tag_schedule`, `app_anchor` in `docs/vectors/quiet-mesh-v1.json`.

**When the anchor moves.** Only in two cases:

1. A flood copy (`j` = 0, 1 or 10) of report `n` goes out. The anchor becomes `n`, with `t0` = the transmission of the first flood copy of `n`. Copy 10 or copy 1 of the same report does not move it again.
2. An ACK for `(n, 0)` arrives in the listen window of report `n` (3.3). If `KEEP_ANCHOR` (bit 6, firmware 0.10.7) is **not** set — or the tag has no valid anchor yet — and the anchor is not `n` yet (a hello or a routed copy), it becomes `n` with `t0` = the first transmission of `n`. If `KEEP_ANCHOR` is set, the tag already holds a valid anchor whose grid matches its `interval_min` and `report_every` (no `SCHED_MISMATCH`), and the tag is in IDLE, the ACK confirms the link and resets `hold` without moving the anchor; otherwise the anchor moves to `n`. The tag predicts which case applies when it computes `next_in` of a hello or routed copy, with the app's rule of 3.3 bit 6. If a flood of `n` already moved it, the anchor stays as the flood set it, with its interval, also when `interval_min` or `report_every` changed after the flood: `SCHED_MISMATCH` tells the app, and the next move takes the new values.

An ACK at a slot, a hello without an ACK, and a command change nothing. After a reboot there is no anchor until the boot report goes out (the time base is the uptime). TRACK and LOST have no slots (each report has its own listen window), but the anchor rules still run, so the grid is right when the tag returns to IDLE.

**The previous grid.** When the anchor moves, the tag keeps listening at the next 3 slots of the previous grid (the first 3 whose `t_k` is later than the move) and takes commands sealed for it. After a flood the app may have missed the report, because a flood is never confirmed. After an ACK (firmware 0.12.0) the app that made the ACK has the report, but another controller of the same tag (a control share, or the web app next to the phone) may not. An ACK for the report a flood already moved the anchor to changes nothing, and the previous grid keeps its remaining slots. Firmware before 0.12.0 dropped the previous grid at once after an ACK. The cost is up to 3 more listening windows after a re-anchoring ACK. An app that sees another controller's "ack sent" note (4.3) for a report newer than the newest it has shows no exact schedule until that report or a later one arrives; it keeps sending on the grids it holds. Two limits. The tag keeps one previous grid: a second anchor move within those 3 slots replaces it, and the grid before is dropped early. A controller that is offline for longer than the 3 slots holds a grid the tag no longer listens on, until it sees a newer report. It does not show that grid as the schedule: by the time the 3 slots have passed, the report its newest report announced is overdue by more than half an interval, so the overdue rule below hides the exact schedule. Its timed entries for that grid reach nothing until the next report. The exception is a move at an unscheduled report (an event flood, a command answer) that came before the announced one: until the announced report is overdue, the app still shows the dead grid (see "What `anchor_delta` does not cover").

**Slot key.** At the moment the anchor moves the tag derives

```
ks = HMAC(C_e(n_a), "LT3-slot" || u32(n_a))
```

and keeps it until the next anchor (and, for 3 slots, the previous grid's `ks`), so the grid survives the ratchet moving on.

**Slot times.** Slot `k = 1, 2, …` of the grid lies at

```
t_k   = t0 + Σ_{i=1..k} (base + jit_i)
base  = interval_min × 60                     (the IDLE interval)
span  = floor(base / 5)
jit_i = (u16_le(HMAC(ks, "LT3-w" || u16(i))[0:2]) mod span) − floor(span / 2)      (span 0 → 0)
```

The jitter comes from `ks`, not from `C_e(n)` as in 0.7, so the tag needs no older epoch key. Wake-ups `k` with `k mod report_every = 0` look (GPS, Bluetooth) and may report; the others only listen.

**Window.** At slot `k` the receiver is on from `t_k − g_k − e` to `t_k + W + g_k`. `g_k = 2 s + (t_k − t0) × 100 ppm`. `W` is the check window of 2.1 (30 s on SF7, scaled by preset). `e` is 0, except for a grid set by a flood that followed a hello or a routed copy of the same report in the same wake-up: then `e` is the wait between the first copy and the flood, rounded up to whole seconds (12 s after a hello, 13 or 14 s after a routed copy on SF7/62.5/CR5; longer on slower presets, 3.4). A sender that only had the first copy counts from it and still lands in the window, and a bridge that only had the flood counts from the flood.

**Senders** transmit at `t_k + 1 s` (`at` of a timed entry), never earlier. The fallback flood of 3.4 leaves 12 s later, inside the window.

**What a slot accepts.** At slot `k` of the grid of `n_a`: a command sealed for `(n_a, k)` from `ks` (section 3), under either channel data type, and an ACK `Pa(n, k)` for the tag's last report `n` with that same slot number (3.3). In the listen window right after report `n`: a command for `(n, 0)` and an ACK `Pa(n, 0)`. There is one slot numbering, the anchor's.

**`anchor_delta` (LT3, replaces 1-bit `SYNC`).** Bytes 33–34 of report `n` carry `anchor_delta = n − n_a` immediately before report `n` is transmitted (`0` = no valid anchor, `1..65534` = exact delta, `65535` = stale). Bytes 35–36 carry `sched_cfg` (`interval_min`, `report_every`), and byte 2 bit 7 (`SCHED_MISMATCH`) is set when the active anchor grid differs from `sched_cfg`. The app keeps one confirmed grid `A`, at most one candidate (while awaiting the next report after a re-anchoring live ACK), and the exact receive time `seen[k]` of the last 64 reports:

| Report `n` | The app does |
|---|---|
| a flood copy (`j ∈ {0, 1, 10}`) | `A = n` (its time and `sched_cfg`), candidate dropped, `known = true` |
| hello or routed copy with `SCHED_MISMATCH` or `anchor_delta ∈ {0, 65535}` | `A = none`, candidate dropped, `known = false` |
| hello or routed copy with `1 ≤ anchor_delta ≤ 65534` | `n_a = n − anchor_delta`; if `n_a` is in `A`, candidate, or `seen`, `A = Grid(n_a, t0, sched_cfg)`, candidate dropped, `known = true`; else `A = none`, `known = false` |
| live ACK sent **without** `KEEP_ANCHOR` for hello/routed `n` | `n` becomes the single candidate (UI hides exact time until report `n + 1` reports exact `anchor_delta`) |
| hello/routed `n` with `MUST_FLOOD`, whether the app ACKs it or not | `n` becomes the single candidate: the tag moves its anchor to `n` by the ACK (which never keeps the anchor then) or by its flood, which the app may miss |
| live ACK sent **with** `KEEP_ANCHOR` for hello/routed `n` | no candidate added; refreshes `viaN = n, vias = [x_n]` on `A`; UI stays known |
| older than `last_n` | history only |

A confirmed command also settles the grids immediately. The UI shows `A` as the exact schedule only while `known`, with no candidate, and until the report the newest one announced (`next_in`) is overdue by more than half an interval: a scheduled flood the app missed entirely may have moved the anchor, and the old grid then lives for at most 3 slots. Sends may still use the grids.

**What `anchor_delta` does not cover.** A moved NEAR tag whose hello `n` gets no ACK at the next check floods report `n + 1`; `MUST_FLOOD` on `n` does not announce that flood, only `n + 1` carries it. If the app misses `n + 1` entirely, only the overdue rule above protects it. The same holds for the time between a reboot and its `BOOT` report, unscheduled event or command-answer floods the app never sees, and observations that arrive late. Another controller's re-anchoring ACK for a report this app did not ACK itself is covered only by its "ack sent" note (4.3): an untimed note from a known bridge whose `y` is a copy of the newest report `n` and whose `e` is not one of this app's entries makes `n` the candidate, at the time of its first copy. The same limit holds for a report the app has when its own ACK had `KEEP_ANCHOR`: if the note of the other controller's ACK is lost, the app shows the old grid until the next report. The formal model (`formal/`) checks these limits: `lt3_schedule_sound` holds under them, and counterexamples show each one. `KEEP_ANCHOR` (bit 6 of `Pa`) is supported unconditionally by all LT3 tags (no firmware version gating): clients set it on steady IDLE hellos when `MUST_FLOOD` is 0, `SCHED_MISMATCH` is 0, not `BOOT`/`CMD_ACK`, `A` is known with valid `vias`, age `< 6 h`, and `age + next_in < 20 h`.

**Sends over several grids.** A command for a NEAR or ROUTED tag is published for every grid the app holds. Only the latest of the slots keeps the flood fallback; the others carry `["fb", "0"]`, so a miss on the wrong grid causes no flood. Lost and Track keep the fallback on every slot.

### 2.7 Flood scope: bridge areas and the ladder (0.10.0)

A flood is scoped as narrowly as the tag can justify. Levels, narrow to wide:

| Level | Scope | When |
|---|---|---|
| L1 | the scope of a bridge area, else the region inside the country (`sk-ba` … `sk-ke` in Slovakia, `cz-pha` … `cz-msk` in Czechia) | the tag's last fix (any age) is inside an area row whose network is the tag's home network; without a row, the home network has regions and the fix is in one of them |
| L2 | the macro-region above the kraj (`sk-zapad`, `sk-stred`, `sk-vychod` in Slovakia) | the home network's region catalogue defines a macro-region for the kraj at the fix (duplicate scopes are skipped) |
| L3 | the country's region (`sk` in Slovakia, `cz` in Czechia) | the country row has one; since 0.11.2 also near a border with a neighbour on the same radio (below) |
| L3b | the region of a neighbour on the same radio (0.11.2) | a country with a region and the tag's radio settings is within 3 km of the last fix (kept while within 6 km); with all five levels L2 is dropped, the list holds 4 at most |
| L4 | unscoped | always last; only ever sent as copy 10 (never as copy 0 while the list has more than one level), at most once in 24 h minus 10 min (below) |

**Areas.** A row is a centre, a radius in km, a scope name and the network (country row and radio preset) it belongs to. The state file holds four rows, set by the console (6.1) or by `SET_AREA` (section 3). Distance is the great-circle distance; the vectors keep their points at least 1 km from any edge. Vectors `areas` use synthetic rows.

**Regions (0.10.3, macro-regions 0.10.5).** Without an area row, L1 is the region the fix is in. Slovakia has eight kraje grouped into three macro-regions (oblasti) in MeshCore Slovakia's region catalogue: `sk-ba` (Bratislavský), `sk-tt` (Trnavský), `sk-tn` (Trenčiansky) and `sk-nr` (Nitriansky) under `sk-zapad`; `sk-za` (Žilinský) and `sk-bb` (Banskobystrický) under `sk-stred`; `sk-po` (Prešovský) and `sk-ke` (Košický) under `sk-vychod`, all under the country region `sk`. Czechia (0.10.4) has fourteen kraje with the codes of the Czech community's catalogue (meshcore.cz, "Regiony"): `cz-pha` (Praha), `cz-stc` (Středočeský), `cz-jhc` (Jihočeský), `cz-plz` (Plzeňský), `cz-kvk` (Karlovarský), `cz-ulk` (Ústecký), `cz-lbk` (Liberecký), `cz-hkk` (Královéhradecký), `cz-pak` (Pardubický), `cz-vys` (Vysočina), `cz-jmk` (Jihomoravský), `cz-olk` (Olomoucký), `cz-zlk` (Zlínský), `cz-msk` (Moravskoslezský), directly under `cz` (the Czech catalogue defines no intermediate macro-regions, so its ladder has three levels). Neither country uses district (okres) scopes. **0.11.1:** Austria has the nine Bundesländer with meshcore.at's names (`at-w`, `at-noe`, `at-bgld` under `at-ost`; `at-ktn`, `at-stmk` under `at-sued`; `at-ooe`, `at-sbg`, `at-t`, `at-vbg` under `at-west`), Germany the sixteen Länder as ISO 3166-2 in lower case (`de-bw` … `de-th`, directly under `de`; the overlapping zones `de-nord` … are not used), the Netherlands the twelve provinces (`nl-dr` … `nl-zh`, under `nl`). Hungary (`hu`), Switzerland (`ch`) and Poland (`pl`) have a country level only: Hungary uses one flat region, the Swiss language areas `ch-de/fr/it` have no published boundary, and Poland has no national catalogue. The rasters (geoBoundaries ADM1) pack the region index in 5 bits (up to 31 regions a country; 4 bits before 0.11.1). The region raster is chosen by the tag's home network; another network has none. The firmware looks the kraj up in a raster (`lt_subregion_grid.c`, cells of 0.005°, about 560 × 370 m; Slovakia from OpenStreetMap boundaries, Czechia from the Czech Office for Surveying, Mapping and Cadastre): a cell takes the kraj that holds its centre, so within about 350 m of a kraj border the answer can be the neighbour. Cells up to 5 km outside the country take the nearest kraj, so every fix the country raster calls Slovakia or Czechia has one; beyond that there is none. A tag that has a kraj keeps it while the fix, or a point 500 m or 250 m from it in one of 8 directions, is still in that kraj (`LT_SUBREGION_MARGIN_M`). It changes kraj only once the fix is about 500 m inside the new one, so GPS noise on a border does not flip the scope. The kraj lives in RAM; after a reboot the first fix picks it again. A change of kraj counts as entering or leaving an area. Only the tag uses the raster: a bridge answers in the scope of the report it heard.

**Same-radio borders (0.11.2).** Near a border with a neighbour on the same radio settings the tag sends one copy, not one per country: a repeater marks a payload as seen before its region check, so a second scoped copy with the same payload would be dropped (SPEC 6.4). Since 0.11.2 that copy keeps the own country's region and the ladder keeps its country level (Basel and Genève send `ch`, Komárno sends `sk`). Before, the copy went unscoped and the country level was skipped, and repeaters that deny unscoped floods (`region denyf *`, as Swiss and Dutch operators are told to set) dropped it. The neighbour's repeaters are reached by level L3b, after the home levels, and by the unscoped level; where they deny unscoped floods only L3b reaches them (Chiasso from Italy: `ch`, unscoped; Kreuzlingen from Germany: `de-bw`, `de`, `ch`, unscoped).

**Ladder (0.11.1, reworked in 0.11.2).** The tag keeps `lvl`, the level of its next flood, starting at the narrowest available one. After flood copy 0 at `lvl`, evidence that the level works is an ACK for that flood (near or routed, a routed ACK over 3 repeaters included) or a command over the mesh. A repeater heard repeating the packet is not evidence (0.11.1; before it was): repeaters carry every scope they know, for data and text packets alike, so a repeat only says the packet reached the mesh, not that a bridge heard it.

**The copy 10 wait** is `lt_scale_ms(12 s)`, counted from the end of copy 0: 12 s × (0.4 + 0.6 r), where `r` is the airtime of a 35 B packet on the tag's preset divided by its airtime on SF7/62.5/CR5, at least 12 s and at most 24 s. That gives 12 s on SF7/62.5/CR5 and 23.5 s on SF8/62.5/CR8. Python mirror: `wake.scale_ms`. Before 0.11.2 it was a flat 12 s from the start of copy 0 (8 s before 0.11.1). Without evidence within the wait, the tag applies these rules in order:

- **A proven level.** A level that got evidence is *proven*: `lvl` stays and the probe clock starts when the level is first proven. Evidence at a level that is already proven keeps that clock, so the probes at 24 h, 48 h, 96 h and 7 days still fire. One unanswered flood at a proven level changes nothing and sends no copy 10 (most likely the ACK was lost). The second unanswered flood in a row climbs.
- **Climbing.** The next flood goes one level wider. A flood that matters (moved, `hold` ran out, heartbeat, boot, command answer, low battery, every TRACK and LOST report) also sends **copy 10** at the wider level, once, in the same wake-up. A repeated flood of a tag without a fix (the 3, 6, 12, 24 h backoff) sends nothing more.
- **Back round.** Unscoped is only ever sent as copy 10 (copy 0 is never unscoped when the list has more than one level), at most once in 24 h minus 10 min (`LT_UNSCOPED_GAP_S`, 23 h 50 min), in every mode (before 0.11.1 only in IDLE). When the next level is unscoped, copy 10 goes out unscoped if the allowance is free, whatever the flood and whether the ladder is quiet or not; after it, or when it is not allowed, the ladder goes back round to the narrowest level: a tag that gets no evidence cycles through its scoped levels (for example `sk-ke`, `sk-vychod`, `sk`, `sk-ke`, ...). A one-level list is not gated. The listen window stays open while copy 10 waits for a free channel (listen-before-talk, at most 30 tries); an unscoped copy 10 that never went on air does not use up the allowance (0.11.3).
- **Quiet.** Two climbs in a row that started at the narrowest level and went round without evidence make the ladder quiet (`LT_QUIET_ROUNDS` = 2; leaving level 0 starts such a climb, and a climb resumed after a reboot at level 0 counts too). A quiet ladder still steps one level per flood, but sends no copy 10 (except in LOST) other than the unscoped one above. Quiet ends with evidence, an answer that cannot be attributed (below), a command heard at a check slot, a near ACK or an area change.
- **Probes.** A proven level above the narrowest tries one level narrower 24 h after it was first proven or last probed. With evidence the narrower level is proven and the wait is 24 h again. Without it, copy 10 goes out at the proven level at once, whatever the flood (unless that level is unscoped and unscoped is not allowed now), the tag returns to that level, and the next probe waits twice as long: 48 h, 96 h, then 192 h capped at 7 days.
- **Late or unattributable answers.** An ACK or a command in the report window proves copy 0's level only when copy 10 was not on air and the answer cannot belong to copy 11 (a command when copy 11 went out, or a routed ACK along copy 11's path). Otherwise it counts as *delivered*: quiet ends and the miss count clears, but no level is proven and `lvl` does not change. A late ACK therefore never proves copy 10's level (before 0.11.2 it did). A command heard at a check slot is delivered too. Of several ACKs in one window the best rank counts: near, then routed with a path (at most 2 repeaters), then a 3-repeater routed ACK.

A near ACK and entering or leaving an area or kraj start a fresh climb from the narrowest level (not quiet, probe wait 24 h). Time alone never resets a climb. In 0.11.1 `lvl` went back to the narrowest level 24 h after it last widened, and a 24 h heartbeat or a 24 h no-fix backoff hit that reset before every flood, so with four levels the tag never got to the third. Only `lvl` is saved. After a reboot the tag starts at the saved level with the rest of the state cleared (not quiet, not proven, climb counted from level 0 when the saved level is 0). After a clean boot the unscoped allowance is free; after a reset loop (more than one boot reset in a row) it counts as spent, so a crashing tag does not flood unscoped on every start. An unscoped level whose allowance was already spent is saved as the narrowest.

A flood heard over 3 hops gets a routed ACK since 0.11.2 (3.3), which counts as evidence. A flood heard over 4 or more hops gets no ACK (4.3), so a tag that far from every bridge goes quiet after two climbs. Copy 1 (the neighbour or previous network) goes out only together with a flood copy 0. Each step of the ladder is another copy, because a repeater that dropped one payload for a scope it does not carry also drops the same payload in a wider scope. Reference: `quietmesh.Ladder`, `ladder_after_flood`, `ladder_evidence`, `ladder_reset`, `ladder_tick`; C `lt_ladder_*` in `lt_core.c`. Vectors `areas.ladder`.

**The hold flood (R29).** When the flood sent because `hold` ran out is neither ACKed nor heard repeated, the next report floods once more (`again`). Here a repeat still counts, because the question is whether the flood reached the mesh at all.

**Transport code.** `key = SHA-256("#" + name)[0:16]` (a name that starts with `#` is not prefixed twice); `code[0] = HMAC-SHA256(key, payload_type || payload)[0:2]` as a little-endian u16, 0 becomes 1 and 0xFFFF becomes 0xFFFE; `code[1] = 0`. Vectors `transport`.

## 3. Command (app → tracker)

A command answers report `n` in its listen window (`k = 0`; `listen`, 60 s) or slot `k ≥ 1` of the tag's schedule anchor `n_a` (2.6).

```
kd    = HMAC(C_e(n), "LT3-c" || u32(n))
k_enc = kd[0:16], k_mac = kd[16:32]
xc    = HMAC(C_e(n), "LT3-cx" || u32(n))[0:4]
mac   = HMAC(k_mac, xc || pt)[0:8]
ct    = AES-128-CTR(k_enc, IV = mac || 8×0x00, pt)
Pc    = xc || ct || mac          # 29 B
```

In the `#libretag` channel: datagram 29 B → MeshCore plaintext 32 B → payload 35 B. As direct (along the reversed path of the report), zero-hop or flood (LOST only), see SPEC 6.2.

**At a slot (0.10.0).** A command for slot `k ≥ 1` of anchor `n_a` is derived from the slot key `ks` (2.6):

```
kd = HMAC(ks, "LT3-c"  || u16(k))
xc = HMAC(ks, "LT3-cx" || u16(k))[0:4]
```

`k = 0`, the window right after a report, keeps the derivation above with `C_e(n)` of that report. The plaintext (17 B), `Pc` (29 B) and the `cmd_seq` rules are the same. At each slot the tracker computes `xc` for its own `(n_a, k)` (and for the previous grid while it is kept) and ignores everything else, so a command for a slot that has passed cannot be replayed at a later one. Vectors: `slots.commands` in `quiet-mesh-v1.json`. The 0.7 derivation from `C_e(n) || u32(n) || u16(k)` is gone; `check_commands` in `lt2.json` is obsolete. The channel data type is `0xFF4C` for the first send and `0xFF6C` for a fallback send (3.4); the tag accepts both.

After executing a command at a slot or in a listen window, the tracker sends its answer, report `n + 1` with `CMD_ACK` (and `QUIET` if the stretch goes on), at the time 3.5 gives. A mode change (TRACK, LOST) ends the quiet stretch as before. `BLE_SCAN` runs in the window after report `n + 1`, and its packets are copies `j = 5…` of `n + 1`.

Route (0.10.0): the cheapest way from where the sender heard the tag, 3.4 and 4.3: zero-hop for a report heard directly, along the reversed path for one heard over 1 or 2 repeaters, else a flood in the report's scope; after a send along a path (and after a zero-hop send with `both`) a fallback flood with data type `0xFF6C` when no answer comes within 12 s. The sender transmits at `t_k + 1 s`: the app over MeshCore Open's Local API if it runs then, bridges from the mailbox (`at`, section 4). A check that the command misses is not the end: the next check has its own entry, and the plain entries wait for the next reports.

### Command plaintext (17 B)

| Offset | Type | Field |
|---|---|---|
| 0 | u8 | type `0x32` (LT3 command) |
| 1 | u8 | `cmd_seq` |
| 2 | u8 | opcode |
| 3..16 | | arguments (unused = 0) |

| Opcode | Name | Arguments |
|---|---|---|
| `0x01` | `SET_MODE` | u8 mode, u16 interval_s, u16 duration_min (0 = default). Since 0.7.6 the tracker raises a TRACK or LOST interval below 120 s to 120 s (2.5) |
| `0x03` | `SET_IDLE` | u16 interval_min, u16 listen_s, u8 check_s (0.7, offset 7: 1…180 s; `0xFF` = no listening at checks), u8 report_every (0.7.3, offset 8: 1…24, from the next report on), u8 ack_patience (0.10.0, offset 9: 1 = an IDLE tag that moved waits for the next check before it floods, the default; 2 = it decides 12 s after the hello, "report at once when it moves"). 0 keeps a value. With offset 9 set the command has no Bluetooth form |
| `0x04` | `BUZZ` | u8 seconds |
| `0x05` | `BLE_SCAN` (0.6) | u8 seconds (0 = 8, max 20), u8 options (bit 0 active scan: names in scan responses, but the tracker becomes visible), u8 packets (0 = 2, max 4) |
| `0x06` | `BLE_CONSOLE` (0.9.2) | u8 window in units of 10 s (0 = 180 s; the tracker clamps to 30…600 s). Opens the console over Bluetooth (6.2) at the wake-up that takes the command |
| `0x07` | `SET_AREA` (0.10.0) | u8 slot (0…3; bit 7 set = delete that row), i24 lat, i24 lon (the report encoding), u8 radius km, 6 B scope name, zero padded. A row of the state-file area table (2.7). The tag refuses a slot above 3, and for a row that is not deleted a radius of 0 or a scope name that is not 1 to 6 of `a-z 0-9 - _` followed only by zero bytes; the app refuses to build the same. Non-zero bytes after offset 8, so no Bluetooth form |

`BLE_CONSOLE` opens the Bluetooth console window at once, as after a boot (6.2): only on a locked tracker above the transmit floor; `blecon boot off` and the resets in a row do not apply (the owner asked); after 5 failed handshakes since boot it stays closed. It is acknowledged like every command (`CMD_ACK` in report `n + 1`): the report also tells bridges to drop the remaining timed entries, so it is worth its airtime. Its arguments end before offset 8, so it has a Bluetooth advert form (3.1). **Routes (app 0.11.2):** the command is for a tag next to the owner, so the app never floods it from its own radio. It goes, in this order, by the phone's command advert (3.1) when the tag's next listening wake-up also scans Bluetooth (firmware 0.9.3: every wake-up does; before, only one with known devices that is not listen-only, 2.1) and the phone is near the tag (app 0.11.3: the tag has known devices, or its last report was quiet because of one), by the owner's node zero-hop when the Local API server offers `tx_path_data` (`"path": ""`; our MeshCore Open fork offers it, and an upstream pull request carries it; a server without it is skipped, never turned into a flood), and only when neither reaches the next listening wake-up, through the mailbox (4), where bridges zero-hop or flood as for any entry. A command sent only by a local way that is still not acknowledged in a report received more than 60 s after the wake-up it was meant for goes to the mailbox from that report on (app 0.11.3). **Firmware 0.9.5, app 0.13.1:** for the Bluetooth route of a console request the app sends the console wake advert (3.2), which needs no `n`, so it still works when the phone missed reports or the tag moved into a new epoch. The command form still goes by the routes above. Vectors: `commands`, `ble_commands` and `ble_console_cmd` in `lt2.json`.

`BLE_SCAN` is executed at once, in the RX window: the tracker scans, sends the BLE packets (2.3) as copies `j = 5…` of the report the command answered, and sleeps without a new window. The app finds them within a minute.

After executing, the tracker answers by 3.5: `CMD_ACK` and `cmd_seq` in report `n + 1`, and the flag stays set until a report carrying it was ACKed, at most three reports. It does not execute the same `cmd_seq` a second time (it only acknowledges again). A copy that arrives in the wake-up whose answer already went out (the bridge's entry for report `n + 1`, the fallback data type, the phone's advert) sends no new report; the flag rides on the next ones (firmware 0.10.6; before, every copy sent a report and each new report drew the next copy). Since firmware 0.11.4 the same holds for a copy in the listen window of a report that already carried `CMD_ACK` for this command: Lost and Track answer after the GPS search, as the mode's first report, and their copy for `n + 1` came into a new window. A command is bound to `(n, k)` or `(n_a, k)`, so an old one cannot be replayed. **`cmd_seq` and `cmd_fp` (LT3; order from firmware 0.12.0).** `cmd_seq` is a serial number from 1 to 255; 0 means "no command yet". The tag remembers the pair `(cmd_seq, cmd_fp)` of the last command it executed and reports it in bytes 37, 38, 44 and 45. `cmd_fp` is `SHA-256("LT3-cfp" || pt)[0..2]` of the 17 B plaintext: byte 0 in report byte 38, bytes 1 and 2 in report bytes 44 and 45. Two fingerprints name the same command when their byte 0 matches and, if both have bytes 1 and 2 other than `0, 0`, those match as well (a tag up to 0.11.x reports only byte 0, and a pair it saved keeps only byte 0 after the upgrade). With `d = (cmd_seq − last) mod 255` against the last executed number, the tag treats a command as:

- **new** when it has executed nothing yet (`last = 0`) or `1 ≤ d ≤ 127`: it executes it, records the pair, sets `CMD_ACK` and answers (3.5). An opcode the tag does not know (a newer app, or a Bluetooth command on a build without Bluetooth) is taken the same way but not run, and the report sets `CMD_REFUSED` (byte 43 bit 6) for as long as that pair is the last one, also after a reboot. Before 0.12.0 such a command was never answered, and the bridges sent it at every report until its entries expired;
- a **repeat** when `d = 0` and the fingerprint is the same: it acknowledges again and never executes a second time (the rules for copies below stay);
- **stale** otherwise (an older number, or the same number with another fingerprint, or `cmd_seq = 0`): no execution, no `CMD_ACK`, no report, the pair stays. A stale command over the mesh still shows the mesh reaches the tag (the ladder of 2.7 counts it like any command).

So the commands a tag executes run in increasing `cmd_seq` order: none runs twice, and none runs after a newer one, whatever relays, bridges or a second controller still hold. An app picks `cmd_seq = next(newer(the cmd_seq in the tag's newest report, its own last number))`, where `next(255) = 1`; a replacement is therefore always newer than the command it replaces. Limit: more than 127 executed commands within the 48 h an entry can live would make an old entry look new. A local command from the console (`track`, 6) executes without touching the pair or `CMD_ACK`. Vectors: `docs/vectors/command-order-v1.json` (tag rule, the 0.11.x rule, `next_seq`, app decisions, fingerprints).

**Confirmed and superseded.** A pending command is confirmed by any report with a counter above the tag's newest one when the command was queued that shows the command's `cmd_seq` and fingerprint, whether `CMD_ACK` is set or not (another controller may have ACKed the report that carried it, or the tag rebooted), and whether it is the newest report or a late one. It is superseded when the newest report above that counter shows the same or a newer `cmd_seq` with another fingerprint: another device's command reached the tag first, and from firmware 0.12.0 the tag will never run this one. The app deletes its entries. It queues the command once more with the next number and says so only when it saw every report from the one after the command was queued up to the superseding one: had the tag run the command, one of those reports would show its pair. With a report missing, the command may have run and its answer may be the report that never arrived (a bridge heard it, but it never reached the relays). The app then does not send it by itself: it tells the owner the command may or may not have run and offers to send it again (Android app 0.18.0, web app 0.7.0; vectors `superseded`). If the command queued again is superseded as well, the app tells the owner it was not carried out. Two controllers that pick the same number for different commands no longer confirm each other's command; with a tag up to 0.11.x (byte 0 only) one tie in 256 still looks confirmed. When the report that shows the pair also has `CMD_REFUSED`, the app deletes the entries as for a confirmed command but changes nothing in its view of the tag and tells the owner that this tag does not support the command (Android app 0.18.0, web app 0.7.0). An older app reads it as confirmed.

**Compatibility.** A tag up to 0.11.x executes any pair other than its last one. An app's `next(newer(…))` never equals the tag's own number, so a new app commands an old tag as before, and confirmation by the pair works with it too. An old app picked a random number, which a 0.12.0 tag refuses as stale about half of the time: update the apps (Android app 0.18.0, web app 0.7.0) before the tag firmware. The Android app ships the firmware, so its update comes first by itself. What a tag up to 0.11.x cannot do is refuse an older command: if the deletion of a replaced command reaches a bridge only after the new command ran, the bridge can still send the old one, and the tag runs it. The apps then say that the ended command was carried out after all. To make this rarer, an app that cannot tell the tag runs 0.12.0 or later (the newest report shows a pair with fingerprint bytes 1 and 2 at `0, 0`, or shows no command and the firmware read over USB is older or unknown; vectors `old_order`) publishes a replacement only after the relays answered the deletions of the command it replaces, waiting at most 15 s. A bridge that gets the new entries from a relay then has the deletions from that relay already. Nothing on the wire changes. It does not help with a relay that never got the deletion, or with a bridge that read the old entry from a relay it does not get deletions from.

### 3.1 Command over Bluetooth advertising (0.7.7)

When the owner's phone is near the tag, a waiting command can reach it without the mesh. While a command is pending, the app puts it in the phone's Bluetooth advertising. The tag picks it up during a Bluetooth scan it already runs at a wake-up. The mesh path and the mailbox keep working unchanged, and whichever path arrives first wins.

**Payload.** It is a legacy advert, non-connectable and non-scannable, with one AD structure: manufacturer specific data (`0xFF`), company id `0xFFFF` (little endian `ff ff`), then 21 B:

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | `0x32` (the command type, in clear) |
| 1 | 4 | `xc`, the command tag of section 3 for `(n, k)` |
| 5 | 8 | bytes 1…8 of the command ciphertext (`cmd_seq`, opcode, arguments 0…5) |
| 13 | 8 | `mac` |

These are the bytes of the sealed command `Pc` (section 3) for the same `(n, k)`, minus two parts. Plaintext byte 0 is always `0x32`, and bytes 9…16 are zero for every current opcode (`SET_IDLE` ends at offset 8). The tag rebuilds the full 29 B `Pc`: it derives `k_enc` for `(n, k)`, computes the keystream `AES-128-CTR(k_enc, IV = mac || 0⁸)`, sets ciphertext byte 0 to `0x32 ⊕ ks[0]` and bytes 9…16 to `ks[9…16]`. Then it opens `Pc` exactly like a command from the mesh: the same key `C_e(n)`, the same tag, the same MAC over the full plaintext. A command with a non-zero byte after offset 8 has no Bluetooth form and goes by mesh only. The AD structure is 25 B, so it fits a legacy advert (31 B) together with the flags that some stacks add. `lt_ble_command_seal/expand/open/find` (lt_core), `lt2.ble_command`, `ble_command_expand`, `open_ble_command` (Python), `BleCommand.payload` (Kotlin). Vectors: `ble_commands` in `lt2.json` (with the full `p` and the `ad` structure).

**Which `(n, k)`.** For a slot `k ≥ 1` the advert carries the bytes of the slot command for `(n_a, k)` (2.6, derived from `ks`), the same `Pc` the mesh window of that wake-up accepts, and the tag rebuilds it with `ks`. Any other wake-up uses `k = 0xFFFF` ("the next wake-up after report `n`"): normal reporting, the heartbeat of a quiet stretch, LOST. `0xFFFF` is keyed with `C_e(n)` of the tag's last report `n`, as `u16(k)` after `u32(n)` (`LT3-c || u32(n) || ff ff`). Checks never reach 4096, so a mesh command can never carry it. At a slot of the previous grid (2.6) the tag takes that grid's `(n_a, k)` as well, with that grid's `ks`; if the anchor's grid has no slot at the same wake-up, it also takes `0xFFFF`. The window right after a report (`k = 0`) has no Bluetooth scan, so `k = 0` is never advertised.

**Addressing and privacy.** Every device nearby receives the advert, and only its tag can use it. The 4 B `xc` is the cheap filter. A tag computes the `xc` it would accept at the start of its scan (one, or two when the previous grid has a slot at this wake-up), and for every advert it walks the AD structures and compares 4 bytes. It does no cryptography unless the tag matches. `xc` changes with every check and every report, and only holders of `C_e(n)` can compute it, so an observer cannot link the adverts of one tag or one command across checks. Within one check interval the payload is constant. The tag matches on `xc` only and never looks at the advertiser's address, so delivery does not depend on it. Which address type Android uses for this non-connectable set is not yet checked on a phone (the app cannot choose it). We assume a random address that rotates, and the company id `0xFFFF` says only "LibreTag-like". The ciphertext reveals nothing without `C_e(n)` and the MAC stops forgery. A copy replayed later is bound to its `(n, k)` like a mesh command. It is useless after that check, and inside it the `cmd_seq` rule makes it a repeat.

**Tag side.** Since 0.9.3 every wake-up looks for the advert. A wake-up that has a presence scan (IDLE with known devices, anchors) or a LOST scan uses it, as before. Any other wake-up runs a **command scan**: passive, 100 % duty, 1.5 s, started with the wake-up, so alongside the LoRa check window of a listen-only wake-up between reports (2.1) or alongside the GPS search of a wake-up that looks (a check or a report without known devices, TRACK, LOST without a scan due). It keeps no device table and only compares the 4 B tag; a wake-up does not get longer (on a board without GPS the decision waits for those 1.5 s). On the ESP32 the SoC does not light-sleep during it, and a listen-only wake-up has no Wi-Fi scan, so the two radios do not meet; at a wake-up that looks the Wi-Fi scan comes first, as for the presence scan. Why 1.5 s: the phone advertises every 250 ms (+0…10 ms), so 1.5 s holds 5 or 6 advertising events; on the bench a Wio Tracker L1 heard 79 % of a neighbour's advertising events with this scan, so the chance of missing all of them is below 0.1 %. Before 0.9.3 the tag looked only in the presence and LOST scans, so not at listen-only wake-ups and never without known devices.

The presence scan itself gained radio time in 0.7.7 in two cases:

- When an anchor answers, the presence scan used to stop at once. It now runs at most 2 s longer, unless a command was already taken, because the anchor's advert may come before the phone's command advert. With `anchor gps off` the decision waits the same 2 s.
- Boards without GPS (the ESP32 tracker) have no search for the scan to run alongside. The presence scan now gets 3 s of its own after the Wi-Fi scan, only when the tag has anchors. Before this the scan stopped as soon as the Wi-Fi scan ended, so presence detection was unreliable there as well.

A command taken from an advert is handled like one taken at a check. The tag executes it (`BLE_SCAN` runs in the window after report `n + 1` and ends a presence, LOST or command scan that is still on), closes the check window and sends report `n + 1` with `CMD_ACK` when the search ends. At a listen-only wake-up it first looks (GPS, Wi-Fi, Bluetooth presence), as for a mesh command there. The same `cmd_seq` arriving later from the mesh (a timed or plain mailbox entry, the app's own radio) is only acknowledged again. The reverse holds as well. Console: `blecmd` prints `BLECMD n=<n> k=<k> tag=<xc> scan=presence|lost|check seen=<adverts with our tag> taken=<commands> scans=<command scans since boot> first_ms=<scan start to the last taken advert, -1 none>` for the next wake-up (0.9.3; `none` before). `blecmd adv <42 hex>` feeds a payload to the next wake-up's scan through the same filter (unlocked console, for bench tests).

**Phone side (app).** A tag qualifies when the app can command it (the app needs firmware 0.9.5 or newer). The app then advertises the pending command for the next wake-up that scans:

- With a known grid (2.6), slot `k` is advertised from the end of slot `k − 1`'s scan until `t_k + g_k + 45 s`, for each grid the app holds. The 45 s cover a 30 s presence scan, the 2 s grace and the flood delay of report `n`. After the last check it is `0xFFFF` while quiet, or `R` (`report_every`, the wake-up that reports) between reports.
- Without a plan (normal reporting, LOST, an approximate report time), `0xFFFF`.

It uses one advertising set per tag, legacy, 250 ms interval, medium TX power. With more tags than the phone has sets, they take turns every 8 s. The switch to the next check is woken by an alarm (`setAndAllowWhileIdle`), so Doze does not leave an old sealing on air. The app stops when `CMD_ACK` with the command's `cmd_seq` and `cmd_fp` arrives, when the command is cancelled or replaced, when its mailbox lifetime ends (1 h for a beep, 48 h for LOST and the interval, 12 h for the rest), when Bluetooth is off, and when Android 12+ has not granted "Nearby devices" (`BLUETOOTH_ADVERTISE`). The app asks for that once, after a command is queued for a qualifying tag. If the phone does not know report `n` (it missed it), its sealing is for an older `n` and the tag ignores it. The mesh mailbox delivers the command as before. **App 0.12:** while the tag is late (its expected report has passed), the app also advertises the same command sealed for `n + 1`, in case report `n + 1` went out and was lost (typically the one `QUIET` report before a long stretch near the owner): `k = 0xFFFF`, and with a known interval the checks of `n + 1` around now, counted from `t0` = the expected time of `n + 1` with the owner heartbeat (the current check and its two neighbours). That is up to four more sets per tag; with more sets than the phone runs at once, a late tag's sets take turns every 2 s instead of 8 s (`BleBeaconPlan.ahead`, docs/design/tag-diagnosis.md 4.1). Nothing changes on the tag. Not yet checked on the bench: how many sets the test phones run and whether the 2 s turns reach the tag's 1.5 s scan.

**Why legacy, compact.** The sealed command is 29 B, and a legacy advert has 31 B. A 16-bit service data or manufacturer AD leaves 27 B for content, and the flags take 3 more on connectable adverts. So the full `Pc` does not fit, but the two bytes the receiver can rebuild are free to leave out. Extended advertising (BLE 5) would carry `Pc` whole. Both the nRF52840 and the ESP32-S3 can scan it, but the tag would need `CONFIG_BT_EXT_ADV` (RAM and flash on the nRF), and not every Android phone advertises extended PDUs. Legacy adverts are also what the tag's existing passive scan already receives. A short "command waiting" beacon that makes the tag connect or listen longer would cost the tag more radio time and add a GATT server, and it would still need a key-derived identifier. The compact form uses no extra radio time, needs no connection and keeps the mesh command's security unchanged.

### 3.2 Console wake advert (0.9.5)

The owner stands next to the tag and wants its Bluetooth console (6.2). A `BLE_CONSOLE` command advert (3.1) does not always get there. It is sealed for `(n, k)`, where `n` is the last report the phone heard. If the tag was out of mesh range for a while, its `n` has moved on, often into a new epoch whose old `C_e` it has erased, and its `xc` filter never matches. The wake advert is keyed with `usb_key`, which the tag keeps as long as it is paired, so it works whatever `n` the tag has reached.

**Payload.** A legacy, non-connectable advert from the phone with one AD structure: manufacturer specific data (`0xFF`), company id `0xFFFF` (little endian `ff ff`), then 14 B (LT3):

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | `0x36` |
| 1 | 1 | `op`: `0` open console, `1` ping "here" |
| 2 | 6 | `wake_salt`: 6 random bytes chosen by the phone, new for every advertising session |
| 8 | 6 | `HMAC-SHA256(usb_key, "LT3-bcon-wake" ‖ op ‖ wake_salt)[0:6]` |

The AD structure is 18 B (`11 ff ff ff 36 …`). `lt_bcon_wake`, `lt_bcon_wake_match`, `lt_bcon_wake_find` (lt_core), `lt2.bcon_wake`, `bcon_wake_match`, `bcon_wake_find` (Python). Vectors: `bcon_wake` in `lt2.json`: `valid` (salt, tag, payload and AD structure for four salts), `invalid` (payloads that must not match: another key, a changed salt or tag, type `0x35`, 13 and 15 B, an `op` other than 0 or 1, the console advert's tag) and `find` (AD bytes and the payload the finder returns, or `null`).

**Tag side.** Every scan that looks for a command advert (presence, LOST and the command scan of 0.9.3, so every wake-up) also looks for a wake advert. A paired tag runs the command scan for it before its first report since a boot too, when there is no `(n, k)` for a command yet. The scan callback walks the AD structures and compares company id, length and type byte. It keeps no device table and does no cryptography there. The main loop drops a candidate whose salt it took before in this boot (it keeps the last 8) and otherwise computes one HMAC, at most 16 per scan. A match opens the console window for 180 s under the rules of a `BLE_CONSOLE` command: a locked tag, above the transmit floor, not closed after 5 failed handshakes; `blecon boot off` and the resets in a row do not apply, because the owner asked. If the window is already open, the advert is ignored. It sends no report, needs no `n` and gets no acknowledgement: the app sees the tag's console advert (6.2) instead. The window opens at the tag's next wake-up, so the owner may wait up to one wake-up interval. The command path of 3.1 is unchanged. Console: `blecmd` adds `wake_seen=<wake adverts checked> wake_taken=<windows opened>`, and `blecmd adv <28 hex>` feeds a wake payload to the next scan (unlocked console, for bench tests).

**Privacy and replay.** The salt is new for every session, so adverts of two sessions cannot be linked without `usb_key`. An observer learns that a LibreTag-like phone wants a console here, not for which tag. A copy replayed in the same boot is refused by the salt ring. After a reboot a replay can open a window, but the window still needs the `usb_key` handshake (6.2). The most it costs the tag is 180 s of advertising.

### 3.3 ACK (0.10.0)

The owner's app confirms a report with a 13 B ACK sealed with the command chain. Only a holder of `C_e(n)` can make one: the owner and a control share. A view share cannot, and neither can a bridge. An ACK says "a device holding the command key opened report `n`"; the app makes it only after the report's mac checked out.

```
ka  = HMAC(C_e(n), "LT3-a"  || u32(n) || u16(k))
xa  = HMAC(C_e(n), "LT3-ax" || u32(n) || u16(k))[0:4]
ct  = info XOR ka[0]                             # 1 B
mac = HMAC(ka[16:32], xa || ct)[0:8]
Pa  = xa || ct || mac                            # 4 + 1 + 8 = 13 B
```

`u16(k)` is always appended, also for `k = 0`. `k = 0` is the listen window right after report `n`; `k ≥ 1` is slot `k` of the tag's grid (2.6), and the ACK is still for the tag's last report `n`.

| `info` bits | Field |
|---|---|
| 0–3 | `hold`: how long the tag may go without the next ACK before a report has to arrive, in units of 3 h. 0: every report has to arrive (a guarded tag). The app writes 4 (12 h) by default and offers 0, 2, 4, 8 (0, 6, 12, 24 h). A tag never uses less than one report period plus 5 minutes for a non-zero `hold` |
| 4 | `MORE`: a command follows, keep the window open (no early sleep). At a slot that only listens, a tag that takes an ACK without `MORE` keeps its receiver on 1 s more and then sleeps, so a command a bridge sends 300 ms behind the ACK still lands. The app sets `MORE` while a command waits; timed ACK entries it published before a command was queued are deleted and published again with `MORE` for the slots still ahead (4.3) |
| 5 | `ROUTED`: the routed form, followed by a path (below). 0 = the near form |
| 6 | `KEEP_ANCHOR` (LT3, unconditional): when 1 and the tag already holds a valid IDLE schedule anchor matching its current `interval_min` and `report_every`, the ACK confirms the link and resets `hold` without moving the anchor to `n` (2.6). If `interval_min` or `report_every` changed (`SCHED_MISMATCH`) or the tag is not in IDLE, the tag ignores `KEEP_ANCHOR` and re-anchors on `n`. Apps set bit 6 on steady IDLE hellos whenever `MUST_FLOOD = 0`, `SCHED_MISMATCH = 0`, not `BOOT`/`CMD_ACK`, `A` is known with valid `vias`, age `< 6 h`, and `age + next_in < 20 h` |
| 7 | 0 (reserved). A tag refuses an ACK with bit 7 set |

**The tag's check.** It computes the one `xa` it would accept in the current window (its last report `n`, the current `k`) and compares 4 bytes before any other work, then the mac, then the reserved bits. A second copy in the same window changes nothing. After the window an ACK matches nothing. A forgery passes with chance 2⁻⁶⁴ per try.

**Near form.** `Pa` alone, `ROUTED` 0, always sent zero-hop. On `#libretag`: datagram 13 B, MeshCore plaintext 16 B (one block), `GRP_DATA` payload 19 B, packet 21 B (header `0x1A`, `path_len` with count 0), 162 ms. Stealth: `Pa` followed by 6 random bytes, 19 B, the same length.

**Routed form.** `ROUTED` 1 and the bridge appends the path the tag should use:

```
datagram = Pa || pl || path        # 13 + 1 + (1 to 3) × hash size = 15 to 23 B
pl       = (hash_size − 1) << 6 | count       # MeshCore's path length byte; count 1 to 3 (1 or 2 before 0.11.2)
path     = repeater hashes in the order tag to bridge
```

MeshCore plaintext 32 B, packet 37 B plus the path left in the header, about 215 ms per transmission. The bridge sends it DIRECT along the reversed path (bridge to tag), so the last repeater delivers it with an empty path. Stealth: padded with random bytes to 35 B, the length of a command's payload; the tag reads `pl` to find the end. The `ROUTED` bit is under the mac, so nobody turns a routed ACK into a near one or back. The appended path is not: the app does not know it, and a path never goes through Nostr. The tag refuses a routed form without a path, a path after a near form, 0 or 4 and more entries, a reserved hash size, and a length that does not match `pl`. It takes a routed ACK only when the packet came on a DIRECT route with an empty path. Vectors `acks`, `acks_routed`; `quietmesh.ack_seal`, `ack_open`, `ack_routed`.

**What the tag does with it** (SPEC 3.2): a near ACK sets the link to NEAR, a routed ACK with 1 or 2 entries to ROUTED and stores the path (at most 2 hashes of at most 3 B, with the hash size and the fix where it was learned). A routed ACK with 3 entries (0.11.2) is evidence only: the report arrived and the flood level works (2.7), but the tag stores no path, the link stays as it was and the tag keeps flooding, because copy 11 and commands along a path stay at 2 repeaters (3.4). If the tag already took a near ACK for this report it ignores a routed one; a near ACK after a routed one drops the path. The `hold` bits of a routed ACK are not used.

**What a malicious bridge can do.** It cannot make an ACK. It can drop the report or the ACK (the tag floods: more airtime, not less visibility), replay an ACK in range inside the same window (true anyway), relay hello and ACK over a long link (then the report really was delivered), jam the ACK (bounded by the IDLE flood budget), or resend a routed ACK it heard with a wrong path in the same window: the tag stores a path that leads nowhere, its next routed copy gets no ACK, and it floods and forgets the path. One late report. Stripping the path to fake a near ACK does not work, because `ROUTED` is sealed.

No Bluetooth form in this version.

### 3.4 Routes per packet and direct routing (0.10.0)

Order of preference, by the number of repeaters that transmit: zero-hop (none), along a known path of 1 or 2 repeaters, a flood in an area scope, the country scope, unscoped. Rules:

- **Zero-hop** is DIRECT with an empty path (header `0x1A`, `path_len` = hash size bits and count 0). No repeater forwards it; every node in range processes it. DIRECT packets carry no transport codes and are never region filtered.
- **Along a path** is DIRECT with the path in the header in send order. Each repeater whose hash is the first entry removes it and retransmits; the last one sends the packet with an empty path, which every node in its range processes. Nothing reports a broken path, so every send along a path needs a confirmation and a flood fallback.
- **The hop count of a DIRECT packet is unknown to a receiver.** A zero-hop packet and a packet that came along a path both arrive with an empty path. Only a flood with an empty path has 0 hops. "Heard directly" means: arrived on a DIRECT route, or as a flood with 0 hops. Route types are `flood`, `tflood` (scoped flood), `direct`, `tdirect`; a receiver accepts all four.
- **Every second try is other bytes.** Repeaters mark a payload as seen before they decide to forward it, whatever the route. A report's second try is another copy `j`. A command's fallback send uses channel data type **`0xFF6C`** instead of `0xFF4C`; the tag accepts a command under either (vectors `retry`). In stealth the random padding already differs.

| Packet | NEAR (a bridge or the owner's node in direct range) | ROUTED (path of 1 or 2 repeaters, tag standing) | FAR |
|---|---|---|---|
| routine report | copy 9 | copy 9 (finds a bridge or node that came into range) | copy 9 |
| report that has to arrive | copy 9; without ACK a flood (copy 0, then copy 10) | copy 11 along the path; without routed ACK a flood | flood copy 0, then copy 10 |
| report from a new place | copy 9, then a flood at the next check (IDLE) or after 12 s | flood; the path is forgotten | flood |
| Wi-Fi and BLE packets, low-battery DM | zero-hop when their report was ACKed so | along the path when their report was ACKed so | flood |
| discover | zero-hop | zero-hop | zero-hop |
| ACK from a bridge | zero-hop, near form | along the reversed path, routed form | a flood heard over 3 hops: routed form along the reversed path, evidence only (0.11.2); over 4 or more hops none |
| ACK from the owner's node | zero-hop | not sent | not sent |
| command from a bridge | zero-hop; with `both` a fallback flood 12 s later | along the reversed path; fallback flood 12 s later | flood in the report's scope |
| command from the owner's node | zero-hop | at a timed slot zero-hop, else not sent (the mailbox carries it) | at a timed slot zero-hop, else not sent |
| blind LOST command (4.3) | | | flood from a named bridge, country scope or unscoped |

**Paths.** A path is the list of repeater hashes a flood copy collected on its way to a bridge, `[R1, R2]` with `R1` the repeater that heard the tag. The tag sends copy 11 along `[R1, R2]`, the bridge sends along `[R2, R1]`. At most `direct_max_hops` entries (2; 0 turns direct routing off in a bridge). A routed ACK may go back over 3 repeaters (0.11.2, `ACK_PATH_MAX_HOPS`), but the tag stores no 3-entry path, so copy 11 and commands along a path stay at 2 repeaters and a command for a tag farther away goes as a flood. A path lives in the bridge's ledger and in the tag, never in a Nostr event. The owner's node never routes: a route that ends at a phone is wrong as soon as the phone moves. A moving tag never uses an old path. Since app 0.14.3 it does get one: the app offers the routed form for every flood copy, moved or not, because the bridge sends the ACK back along the path that flood took seconds earlier. The tag keeps where it learned the path and drops it once it is `MOVE_M` from there (below), so a moving tag floods at its next report instead of trying a stale path. Before 0.14.3 a moved flood got the near form only, and its ACK was lost whenever no bridge heard the tag directly.

**The tag** forgets its path when it moved (a fix farther than `MOVE_M` from where it learned it), when one routed copy was not confirmed, when a near ACK arrived, and when the home network changed. Without a fix it keeps it and lets the confirmation decide. A routed copy is not a flood: it does not count in `floods_24h` or the IDLE budget, does not move `lvl` and is not followed by copy 10. A ROUTED tag still sends its zero-hop hello every report period, because a node that comes into range does not process a packet that still has path entries.

**Waits.** After the cheap copy, where the decision is immediate (TRACK, LOST, events, command answers, a guarded tag): 12 s after a hello, 12 s plus 1.5 s per hop after a routed copy (a field walk measured 0.6–1.2 s added per repeater hop; 1 s per hop before). These are the times on SF7/62.5/CR5; since 0.11.2 the tag scales them to its preset like the copy 10 wait (2.7, `lt_scale_ms`, at most twice the time). In IDLE for a moved tag or a heartbeat, the next check. A bridge's fallback after a zero-hop send with `both` or a send along a path: 12 s without a report that answers it (4.3). At a slot the first send is at `t_k + 1 s` and the fallback at `t_k + 13 s`.

Reference: `quietmesh.plan` (the bridge's choice per entry), `quietmesh.arrival` (what a receiver may conclude). Vectors `plan`, `copies`.

### 3.5 The answer to a command (0.10.0)

`CMD_ACK` is a flag in a report, not a packet. A command gets exactly one report with `CMD_ACK` and the command's `cmd_seq`, and the flag stays set in the following reports until a report carrying it was ACKed, at most three reports. The flag asks for an ACK and tells bridges the command arrived; apps confirm by the pair (3), not by the flag. When the answer goes out:

| Command | Arrived on a DIRECT route (zero-hop, or the last hop of a path), or needs no position | Arrived as a flood |
|---|---|---|
| Beep, Bluetooth console, Normal (`SET_MODE` idle), settings, `SET_AREA`, `BLE_SCAN` | within 2 s, the last position (no `HAS_FIX`), no GPS search, by the link state | the same |
| Lost, Track | within 2 s as on the left, then the mode's first report with a fresh fix | no quick answer: the mode's first report after the GPS search carries `CMD_ACK` |

A quick answer also leaves while a GPS search of the same wake-up runs; the search goes on and is neither stopped nor restarted for it. The answer goes by the link state like any report that has to arrive: zero-hop first in NEAR, the path first in ROUTED, a flood in FAR.

A command never changes the link state, `t_ack` or the path. A command along a path arrives exactly like a zero-hop command, so it says nothing about range. Only an ACK does.

## 4. Nostr (bridges and app)

Bridges publish what they catch in the `#libretag` channel (SPEC 6.2, variant B). They decrypt nothing and do not know `K0`.

**Report:** kind `4243`, tags `["y", hex(x)]`, `["expiration", "<now + 14 d>"]`, `content = base64(P)`. Signed with a **random key for each event**. `created_at` is the time the bridge's radio heard the packet (not the time after the random delay below): apps anchor a quiet tracker's check schedule (2.1) on it. Before publishing, the bridge waits a random 2 to 5 s (0.10.0: 0.3 to 0.8 s for a report heard directly or over 1 or 2 hops with a path, when no untimed command entry waits for its `x`; since 0.11.2 over 1 to 3 hops, because a 3-hop flood gets a routed ACK; 4 or more hops wait 2 to 5 s), and if in the meantime it sees an event on the relays with the same `y` and the same content, it does not publish (the ZephCore bridge does not read reports from the relays, so it always publishes). The app queries with the filter `{"kinds": [4243], "#y": [window tags]}`. **Approximate time (bridge 0.3.1; Android bridge 0.6.0, Python bridge 0.7.0: every frame whose receive time is more than 20 s old, or that the node marks `queued`):** a frame that a companion node queued while no bridge was reading it (the first drain after a connect or reconnect) was heard at an unknown time. The bridge still publishes it. `created_at` is the latest possible time, when the bridge drained it, and an extra tag `["approx", "<unix s>"]` carries the earliest: the last time the bridge saw the node's queue empty, or `created_at` if it never did. Apps subscribe with `since` and relays apply that filter to live events too, so a `created_at` in the past would never reach a live subscription. An app takes the report's time as the range from the `approx` value to `created_at`. It must not anchor a check schedule on such a report, and an exact copy of the same report replaces it. The frame never triggers a command. Bridge 0.3.0 had the two values swapped, so apps use the smaller one as the start of the range.

**Command mailbox:** kind `4244`, tags `["y", hex(x of the report)]` for each copy `j` (five since 0.10.0), `["route", "near" | "direct" | "flood" | "both"]` (4.3), `["expiration", "<now + 48 h>"]`, `content = base64(Pc)`. Published by the app in advance for several following `n`, signed with the mailbox key `sk_n` of the report it answers (4.2), with `["v", "3"]` and the targeting tags of 4.1. The bridge keeps the tags of pending commands, and when it catches a report with the same `x` on the radio, it transmits `Pc` once, by the plan of 4.3 (zero-hop, along a path, or a flood in the report's scope, with the fallback of 4.3). It transmits a command it knew **before** catching the report, on the **first** hearing of that `x` on its radio (a later copy of the same report does not trigger), or a late entry from the locked key (4.2). Only entries from a key the report locked count (4.2). When several entries of one locked key match, it transmits the **newest** (highest `created_at`; of equal ones, the one it saw first). An old command whose deletion got lost, or that a second phone left behind, never goes out before the command that replaced it (vectors: `pick` in `mailbox-v2.json`). A replaced command is deleted by the app (NIP-09), so the old entry does not linger. The bridges agree over Nostr on who transmits (ephemeral kind `24244`, tag `y`, fewer hops wins, then the smaller `SHA-256(pubkey || x)`; since 2026-11-18 only claims from known bridges count, see "Claims" below).

**Timed mailbox entries.** A command for slot `k` of the anchor `n_a` (2.6) carries two more tags: `["at", "<unix s of t_k + 1>"]` and `["via", hex(x of a copy of n_a)]`, one `via` per copy of the anchor the app has. A bridge that caught a `via` keeps its hop count, path and scope for 48 h from the last use (4.3); at `at` it transmits `Pc` by the plan of 4.3. A bridge that did not catch report `x` sends nothing: it has no sign that it is near the tracker. `at` is when the command should arrive; a sender may transmit somewhat earlier by its own estimate of the flood delay, but the tracker's window opens only `g_k` before `t_k`, so too early misses it as surely as too late. Coordination over `24244` as above. An entry without `at` keeps the 0.6 behaviour (send when the report with `y` is caught). The app publishes entries for the next 3 slots, then every 3rd slot until the command's lifetime ends (LOST: every slot for the first 6 h), for every grid it holds (2.6), each sealed for its own `(n_a, k)`, and lets them expire shortly after their `at`.

**Cancelling a mailbox command.** Every `4244` event for report `n` is signed with `sk_n` (4.2), which the app derives again when it needs it, so it stores no keys. To cancel, it publishes a NIP-09 deletion for every event of the command (plain and timed entries), signed by that event's own key (`sk_n` of its report): kind `5`, tags `["e", <id of the 4244 event>]`, `["k", "4244"]`, `["expiration", <the same as the 4244 event>]`, empty content, to the same relays. The expiration lets relays drop the deletion together with the event it removes. A bridge subscribes to `{"kinds": [5], "#k": ["4244"], "since": <now − 48 h>}`, accepts a deletion only when its pubkey equals the pubkey of the `4244` event, drops the entry if it has not transmitted it yet and publishes no claim for it. It remembers the deletion, so a `4244` event that arrives after its deletion is not added. That memory has bounds. A deletion of an entry the bridge holds becomes a mark on the entry. A deletion of an entry it has not seen yet is kept for 48 h in a store of fixed size: up to `mailbox_cap` deletions in the Python bridge and both Android bridges, and a ring of 16 in the ZephCore bridge, which keeps the first 8 bytes of the event id and of the author. When the entry arrives, the stored deletion drops it only if the authors match. A bridge can still miss a deletion: it was off when the app published it, or a flood of deletions pushed it out of the store. So after a start, until it has read the deletions of the last 48 h (it repeats that load every minute until the load is complete), and from the moment its store overflows, a bridge sends no command entry before it has asked the relays for deletions of that one event by its own key (`{"kinds": [5], "authors": [<pubkey of the 4244 event>], "#e": [<id of the 4244 event>], "since": <now − 48 h>}`; without `authors` a stranger could fill the answer with deletions that do not count). Both queries are complete when every connected relay that answers queries has sent EOSE, and at least one has. A relay that refused a query (`CLOSED`), or gave no answer to three in a row, is left out until it sends an EOSE again, so one such relay cannot block the commands for good. The price: a deletion that only this relay holds is missed, and the tag may get a cancelled command. The bridge asks as soon as the entry arrives, so the send rarely waits for the answer. The ZephCore bridge subscribes to at most 50 deletions, so it never knows that it has them all: it checks every command entry this way. Without an answer from the relays the command does not go out, and the bridge asks again later; a timed entry still unchecked at `at + 20 s` is given up with a "miss" note `blocked` (4.3). An entry the bridge in the app got from the app itself (4.1, "The owner's own node") needs no answer from a relay: the app hands over its deletions too. A command already transmitted stays transmitted. The app subscribes to claims (`24244`) with the `y` tags of its pending events. A claim means a bridge is about to transmit: the app shows "a bridge is sending it" and asks before it cancels. The command counts as sent only after a bridge's "command sent" note for one of its entries (4.1) or its own radio sent it. Bridges older than the note (before Python bridge 0.9.0 and Android bridge 0.8.0, and the ZephCore bridge) never publish one, so with them the app stays at "a bridge is sending it" until the report confirms the command. The app also sends these deletions by itself. Once the command is confirmed or superseded (3), it deletes every remaining entry; left in place, they would repeat the command on air at the next reports and check times. When a newer report `n` arrives while the command waits, it deletes the entries sealed for earlier reports. An untimed one waits for a report that has already passed (a reboot or a long quiet stretch makes the counter jump). A timed one is signed by the anchor report of its grid (2.6), which is older than `n` while the tag keeps that anchor, so it goes only when the app no longer holds that grid. The app does not publish an entry again while a relay still holds a live copy of it (the same `y`). A command the app ended (cancelled, replaced, expired) may still have been transmitted before its deletion arrived: the app remembers it for 48 h, and a later report that shows its `cmd_seq` and `cmd_fp` tells the owner that the tag carried it out. The entries for `n` stay: a bridge may be transmitting one in that report's window, and a deletion that arrives during its claim would stop it.

**No proof of work (2026-11-18).** Entries carried NIP-13 work from 2026-11-17 until the signed mailbox (4.2) replaced it: a GPU did the 16 to 28 bits in microseconds, so work never priced anything, and a signature with the key the report commits to tells the owner from a stranger, which work cannot. An entry with `created_at` more than 60 s in the future is refused (`future_max_s`).

**Limits on timed entries and on the mailbox.** A bridge applies, with configurable defaults:

1. `at` must not be in the past (beyond the 60 s tolerance above) and, when the bridge has heard report `via`, it must lie between that report's receive time and `heard_at(via) + 25 h` (the longest heartbeat, 24 h, plus 1 h). Checked when the entry arrives and again before sending, so an entry that came before its report is still bounded. A bridge that never heard `via` sends nothing. Untimed entries (the ones for upcoming reports that answer a tracker coming back) are not affected.
2. At most **12** unsent timed entries per `via`. Over that, those seen first stay. Once report `via` locked its keys (4.2), an entry from any other key is refused on arrival.
3. At most **one** timed transmission per `via` per **10 min**, and at most **20** timed transmissions per rolling hour in all. The 10-minute gap does not apply to an ACK, nor to the second entry of a multi-grid send (2.6).
4. `#libretag` has its own receive limit (new packets per minute; copies of a packet already heard do not count) and its own airtime budget, separate from the budget for DMs and Roadbeacon, so a flood on `#libretag` cannot silence the other channels. The Python bridge keeps both budgets in its ledger, so a restart does not reset them.
5. A full mailbox evicts the oldest inserted entries first (not the ones expiring first, which would let long-lived spam push out a 1 h Beep). The relay an entry first came from holds at most about a third of the mailbox.
6. An identical `Pc` goes on air once, whatever event carries it (a copy of the owner's command under a stranger's key, time and `via` is never sent a second time). A `Pc` heard on air counts as sent.

**Command groups and "done" (bridges from 2026-11-17).** All `4244` entries of one command (the plain ones and the timed ones) carry the same `["g", "<16 lowercase hex>"]`, random per command. A malformed `g` makes the event invalid. Timed entries are bound to report `n`: as soon as the tracker sends report `n + 1` (with `CMD_ACK` after executing the command, or for any other reason), every remaining timed entry of the group is useless, but without the owner's app nobody stops the bridges from flooding them at their checks. A bridge therefore drops the unsent timed entries of group `g` (plain entries stay: the plain entry for `n + 1` still goes out, and a tracker that already executed the command only acknowledges it again) when one of these holds:

- **Next report (0.10.0).** It hears, live (not a stale queued frame), a 61 B report whose `x` is a `y` of another untimed entry of group `g` than the one `via` belongs to, on any route and with any hop count. Only the owner can compute that `x`, so the report is the tracker's own. A `y` of the same entry as `via` (a sibling copy of the same report) counts only 120 s or more after `via`.

The bridge then remembers `g` as done (a timed entry of `g` that arrives later is not added) and publishes a **done claim**, ephemeral kind `24244` without `y`/`hops`: tags `["g", g]`, `["done", hex(x of that report)]`, signed with the bridge key (a bridge without one uses a random key), empty content. Older bridges ignore it (no `y`). A bridge that receives a done claim (valid signature, `created_at` within 30 s) drops the unsent timed entries of `g` only with its own evidence of report `x`: heard on its radio, or a verified kind `4243` with `y = x` on its relays, and `x` is a `y` of an untimed entry of `g` (seen before the claim), not a `via` of the group and not heard more than 15 s before its timed entries were made. It does not need to have sent `g` itself: the claimant did. A done claim ends only the fallbacks that `x` answers (4.3). The ZephCore bridge accepts only its own radio as evidence for a done claim. It therefore drops fewer timed entries; at worst it makes one timed send the tag no longer needs. The app may subscribe to `{"kinds": [24244], "#g": [g]}` to learn the same.

What a forged done claim can do: someone who reads `g` and the plain `y` tags from the relays and also publishes a fake `4243` for one of those `y` makes the bridges drop the remaining timed entries of that command. The plain entries still deliver at the next report, and the app sees the claim, so the cost is a later delivery and the command is not lost. Someone who owns a tracker could likewise add a plain entry with the victim's `g` and their own tracker's next `x`. Both are cheaper to do than to defend against without the tracker key; the rules above keep an honest bridge from dropping a group on a coincidence (another tracker reporting nearby).

### 4.1 Bridge keys, announcements, receipts and targeted entries (2026-11-18)

Background and the attacks this answers: `docs/design/bridge-market.md` (A.5, B). Kind numbers `4245` and `38244` were checked against the NIP list on 2026-11-18 and are not taken. Vectors: `host/tests/vectors/mailbox-v2.json` (copied to `android-bridge` and the app), made by `uv run python -m nostrmesh.market vectors`.

**Bridge key.** A bridge may have one stable Nostr key (Python `[bridge] key`, a file with a hex key or nsec, mode 600; `nostrmesh bridge-key` makes one). It signs the bridge's claims, done claims, receipts and announcements. Reports (kind `4243`) keep a fresh random key per event, as before. A bridge without a key works as before, but its claims count nowhere (below) and it publishes no receipts and no announcement.

**Ephemeral bridge keys (app 0.16.0).** A bridge that moves with its owner (the LibreTag app on a phone) has no stable key: a stable key in receipts would let every tag owner who reads them follow the phone from tag to tag. It signs every receipt with a fresh key and adds `["ephemeral", "1"]`, and it signs every announcement with a fresh key too, with `["ephemeral", "1"]` and an expiration of 3 h instead of 7 days. Every key it used stays its own for 50 h after the last use, so an entry that names an older key in `p` still reaches it. A claim, an "ack sent" note or a "miss" note for an entry is signed with the key the entry names in `p` when it names one of the bridge's keys, else with the bridge's current announcement key. Nothing on the relays links two of its keys. For the readers:

- The app names the key of an ephemeral receipt in `p` like an announced bridge, without asking for an announcement, and leaves `r` out when that is the only bridge that heard. It counts a claim or a note from such a key as a bridge's for as long as the receipt lives (plus 2 h). It never infers "bridge offline" while an ephemeral receipt is among the recent ones, because such a bridge publishes no lasting state.
- Bridges need no change. A rival claim on an untimed entry already counts when its key is named in `p` or has an announcement (below), and the ephemeral bridge signs with one of the two. The Python bridge counts them that way, and so does the ESP32 bridge in its routed ACK claim round (since 0.11.2) and its command claim round (ZephCore patch 0091, below). The PWA reads announcements and, since 0.7.0, the receipts for its tags' reports, to know which keys count for claims and notes.

**Announcement**, kind `38244` (addressable), author = the bridge key, one per network the bridge serves:

```
["d", "<network>"]          e.g. "sk"; "" when the operator names none
["k", "4244"]               service: the LibreTag mailbox
["v", "3"]                  LT3 wire protocol version (required by bridges and apps)
["region", "<scope>"]       repeated, narrow first: the MeshCore scopes it listens in and floods in (0.10.0); absent = the node's default scope
["radio", "up" | "down", "<unix s since>"]   0.10.0: the state of the radio itself (SPEC 3.2), not of the software
["preset", "<freq Hz>", "<bw Hz>", "<sf>", "<cr>"]   when the node reports it
["relay", "<url>"]          each relay it reads entries from
["signed", "<anchor_lead_s>", "<late_max_s>"]   the signed mailbox of 4.2 and its two times, e.g. "60", "60"
["open", "1" | "0"]         it serves open entries (no "p")
["receipts", "1" | "0"]     it publishes receipts
["expiration", "<now + 7 d>"]
content: JSON {"name": "...", "version": "...", "adapter": "...", "zero_hop": bool, "direct": bool}
```

Published at start, every hour (0.10.0; every 24 h before) and within a minute of a change of the radio state, so the app can tell "the bridge is offline" (an announcement older than 2 h, or `radio down`) from "the tag is silent". A bridge that stops disappears within 7 days. A relay with a kind allowlist has to accept `38244` and `4245` (and `24244`, `4243`, `4244`, `5`) for this to work through it. It carries no position. Everything in it is the bridge's own claim. A network name is `[a-z0-9-]{1,32}`.

**Receipt**, kind `4245`, author = the bridge key, when the bridge hears a 61 B report live (not a queued frame) for the first time **and heard it directly** (0.10.0): on a DIRECT route (`["route", "direct"]`, no hop count, because the bridge does not know it) or as a flood with 0 hops (`["hops", "0"]`). Also `["y", hex(x)]`, `["expiration", "<heard + 48 h>"]`, `created_at` = the time the radio heard it, empty content. No receipt for a flood heard over one or more hops. It goes out together with the report event, at most 120 an hour, on by default (`receipts`). The app uses it to address the ACK and the commands for a NEAR tag to that bridge (`p`). The app asks `{"kinds": [4245], "#y": [x of its tag's recent reports]}` and learns which bridges hear the tag and how near. The tag transmits nothing more for this: a receipt only says that some report with this `x` reached this bridge directly, and `x` changes with every report and links to nothing for anyone without the view key. A receipt is not proof: a fake bridge can copy `x` from the relays.

**Targeted entries (format 3, LT3).** Every entry carries `["v", "3"]`, and then:

- `["route", ...]` is binding: the table and the plan in 4.3. An entry its route does not allow is not sent and its `y` is left for a nearer bridge.
- `["p", <bridge pubkey hex>]`, 0 to 4 of them: only these bridges may transmit it, in order of preference. A bridge not named does not store the entry.
- `["r", <network>]`, at most one: the network the tag is in. A bridge that names its networks stores only entries for those networks (or without `r`). The app takes `r` from the announcements of the bridges that heard the tag and leaves it out when they disagree or when none are known.
- No `p`: an **open** entry. Any bridge that hears the tag may send it, if it serves open entries (`accept_open`, on by default).

An entry without `["v", "3"]` is refused (LT2 entries and the older formats are gone). Every bridge subscribes to all `4244` and drops on arrival what is not for it. A bridge that serves no open entries keeps those that name it in `p` or its networks in `r`, the ACK entries (4.3) and the anchors (4.2). It cannot ask the relays for less: an anchor carries no tag a filter could select, and without the anchors no key locks, so no ACK entry could ever go out from it.

**Claims (kind `24244`).** A bridge with a key signs its claims with it. A claim for an untimed entry also carries `["proof", hex(SHA-256(P || pubkey))]`, where `P` is the report packet the bridge heard (61 B) and `pubkey` its 32 B key. `P` reaches the relays only 2 to 5 s after the report (the publish delay floor is above the 1.5 s claim wait), so only a bridge that heard the report on its radio can make the proof in time. A bridge counts a rival claim when:

- it comes from a configured peer (`peers`, keys the operator trusts), or
- the entry is untimed, the claim's key has an announcement (or is named in the entry's `p`), and its `proof` matches the `P` this bridge heard.

Every other claim is ignored. That includes claims from random keys (bridges before 2026-11-18) and, for timed entries, claims from anyone but a peer: a timed entry has no secret to prove hearing with. The worst case of an ignored claim is a second transmission of the same `Pc`, and repeaters merge identical packets. Among counted claims the winner is the one with the lowest `(index in p, hops, SHA-256(pubkey || x))`; for an open entry the index is 0 for everyone. **Routed-ACK claims (0.11.2).** A claim for a routed ACK (4.3) carries `["y", x]`, `["hops", h]` and `["a", "1"]`, and no `proof`: the ACK entry is open to every bridge that heard the copy, so there is nothing to prove. Claims are compared only with claims of the same kind, so an ACK claim and a command claim for the same `y` never meet in one election. An ACK claim, and an "ack sent" note, counts from a configured peer, a bridge that has an announcement, or a key named in the entry's `p`. Rank is `(index in p, hops, SHA-256(pubkey || x))`, lowest wins. A bridge reserves its slot of the hourly ACK budget before the claim round (one at the cap does not claim) and the slot is charged only when the ACK went on air. The runner-up (place 1 of the counted claims) takes over: if no counting "ack sent" note for `y` arrived 3 s after the round (`ack_takeover_s`) and it heard the copy at most 20 s ago (`ack_live_window_s`), it sends the ACK itself, since the winner failed or went silent. Third place and below never send. The app ignores claims with `["a", "1"]` when it decides whether a command was sent.

**"Command sent" note and the runner-up (Python bridge 0.9.0, Android bridge 0.8.0).** A claim says that a bridge is about to send, not that it did: the winner's radio may refuse the frame, or the bridge may stop. After a bridge's radio took a command frame it publishes an ephemeral kind `24244` note, signed like its claims: `["y", x]` (the report the send was for; for a timed entry its `via`), `["cmd", "1"]` (`"2"` for the fallback flood 0xFF6C, 4.3), `["e", id of the entry]` and, for an entry of a group, `["g", g]`. Tags in that order. For the app the note counts from a bridge with an announcement or a receipt, or a key named in the entry's `p`. Between bridges a **trusted** note, from a configured peer or a key named in the entry's `p`, settles the entry. A note from a key that is only announced is a **hint** (below): anyone can announce a key, and the note proves nothing. With it:

- The app shows the command as sent, for the report in `y`. A later report without the answer makes it "not confirmed". A note whose `e` is not one of the pending command's entries, or whose key counts as no bridge, changes nothing.
- After a trusted note the losers of the round stay silent, and so does a bridge still in its own round, also when it would win. The report counts as answered for that key, so a later copy of the same report gets no second send. Without the note the runner-up (place 1 of the counted claims) sends the command itself 4 s after the round (`cmd_takeover_s`), if the report is at most `late_max_s` (40 s) old and the entry is still there. Third place and below never send. When the runner-up knows a send of the entry's group for another report, the winner may be in its answer wait (4.3, "The tag's answer"): then the 4 s count from the end of that wait, so the runner-up decides only when the report is `answer_wait_s` + `cmd_takeover_s` (12 s) old. A lost note costs one second transmission of the same `Pc`, which the tag takes as a repeat (3).
- A bridge with an armed fallback for the entry drops it on a trusted `"2"` note: another bridge flooded it already.
- A hint only delays. One that came before this bridge heard the report is worth nothing, since no bridge can have sent for the report then. Otherwise the winner waits until 8 s after the first hint and the runner-up until 12 s after it (8 s and `cmd_takeover_s`, so that it sees the winner's send). Then the bridge sends, unless a trusted note or a deletion came, the bridge heard the tag's answer on its own radio (a report whose `x` is a `y` of another untimed entry of the group), or the report is more than `late_max_s` old. The tag answers a command within about 2 s, so an honest hint is confirmed in time when the bridge hears the answer. A kind `4243` from a relay does not confirm a hint: the `y` tags are public, so whoever wrote a false hint can also publish a report with a matching `x` and random bytes. The 60 s listen window holds the wait: the app sets `MORE` in every ACK while a command waits. A late entry (4.2) can follow an ACK without `MORE`, after which the tag may listen for only 5 s more, so it has no delayed send: with a hint its winner sends at once and its runner-up not at all.
- A hint does count as a known send of the group for the wait of 4.3 ("The tag's answer"), which delays an entry and never drops it.

What is left: someone who hears the tag's report on a radio can announce two keys and claim the first two places with valid proofs. Then no honest bridge sends for that copy of the report, and the command waits for the tag's next report or slot. Naming bridges in `p` prevents it, because a named bridge ranks before every other.

A bridge marks the report answered only once the frame went out, a trusted note arrived or the tag's answer confirmed a hint; a frame the radio refused, and a lost round, leave it open for the next copy. Just before the radio a bridge looks once more whether a newer entry of the same key for this report arrived, or whether the report was answered for this key meanwhile. In both cases the owner replaced the command and only its deletion is missing: the bridge drops the older entry, and the newer one goes (or went) out by its own delivery. A trusted note counts whenever it came: before the bridge's own round, during it, and before the entry reached the bridge. A bridge therefore keeps notes for entries it does not hold yet (a few minutes, a bounded store keyed by the entry id; the ZephCore bridge keeps the last 8 for 120 s), and an entry that arrives after another bridge sent it (a late entry, a slower relay) is not sent again when the note is trusted. The ZephCore bridge (patch 0091) runs the same round for untimed entries, with the proof over the report it heard, and publishes the note of either form once its radio sent the frame. It has no peers, so it sends a timed entry without a claim round; its note follows as for any other send. The decisions are `market.cmd_claim_counts` and `market.cmd_round_step` in Python and `lt_bridge_cmd_claim_counts` and `lt_bridge_cmd_round_step` in C, checked against the `cmd_round` vectors in `mailbox-v2.json`. Mesh frames do not change.

A bridge publishes its claims without waiting for a relay to accept them. The claim round before an untimed send is 1.5 s; before the first routed ACK of a flood copy it is 2 s (4.3). A timed ACK and an ACK for a copy heard on a DIRECT route go without a claim round. Done claims keep their own evidence rules and are signed with the bridge key too. The app takes a claim (whose key has an announcement or a receipt, and without `["a", "1"]`) as "a bridge is sending it", and only the "command sent" note above as sent.

**Airtime order.** Inside the `#libretag` budget (0.1 % of an hour), timed transmissions may use at most half (`timed_airtime_share`), so the rest stays for commands that answer a report. Floods of open entries are capped at 6 per rolling hour (`open_floods_per_hour`); zero-hop and entries that name this bridge do not count, a fallback flood of an open entry does. The cap is checked before the claim round; otherwise a bridge that may not send could win the round and keep the others from sending. The ZephCore bridge has this cap too; it forgets the count at a restart.

**The owner's own node.** The app also sends a waiting command and the ACK from the owner's own radio through MeshCore Open's Local API (section 3, "Route"; the Local API protocol is defined in [MeshCore Local API](https://github.com/jooray/meshcore-local-api)). Since app 0.16.0 it does so through the bridge built into the app, on the app's one Local API session, whether "Bridge for other tags" is on or off: the app hands every mailbox event it signs (anchors, entries, ACK entries, deletions) to that bridge before publishing it, and also hands it entries the relays never see (the near ACK for a copy its node heard, and the entries of a command meant only for local ways). The bridge checks them like any entry, signed mailbox included (4.2), so the node sends exactly what a bridge would, once, and never next to the app's own send. One rule differs for these local entries: unless the entry names one of the bridge's keys in `p`, the owner's node sends only zero-hop, and only to a tag it heard directly (3.4, "ACK from the owner's node" and "command from the owner's node"). The exception is a timed command entry (one with `at` and `via`): the node sends it zero-hop at `at` even when it never heard report `via`, since the tag listens at that slot wherever its report went and one zero-hop packet is cheap; a bridge that heard `via` sends the same entry its own way, and the tag takes the first copy (the second is a repeat by `cmd_seq`). Timed ACK entries keep the rule, because their form follows the report's path. Only the bridge in the app has local entries: the Python bridge, the standalone Android bridge and the ZephCore bridge node have no owner's app and need no change. A flood or a path from a phone is left to the bridges near the tag. With the switch off the bridge publishes nothing: no receipts, no announcements, no claims, no report events of other tags.

**Mailbox size.** A bridge keeps up to 200,000 tags (was 10,000). A relay that carries LibreTag should rate-limit kind `4244` per source: burst 120, then 60 a minute, with anchors (empty content) and ACK entries counted apart from commands. `host/deploy/strfry-mailbox-policy.py` is a reference strfry write policy that does this and accepts everything else unchanged (it can also demand NIP-13 work, off by default since 4.2). A relay that allows only listed kinds must allow `4243`, `4244`, `4245`, `24244` (ephemeral) and `38244`, and should accept the expirations these events carry: up to 15 days for `4243`, 51 hours for `4244`, 49 hours for `4245` and 8 days for `38244`.

**Region.** Every bridge sets the scopes it serves (`[radio] regions`, narrow first, the names from the node's region catalogue, e.g. the area scope and `sk` in Slovakia). It replies to a report in that report's scope (4.3) and, for a flood that answers a DIRECT arrival, the scope stored with the path it came by, else the narrowest. A Local API bridge checks the name against the node's `regions.list` at start; an unknown name is dropped with a warning (the node would refuse every send), and a bridge without a region says at start that it floods in the node's default scope.

### 4.2 Signed mailbox (firmware 0.9.0, app 0.11.0, bridges 0.5.0; 2026-11-18)

Background: `docs/design/signed-mailbox.md`. A bridge has no key of the tag, so before this it could not tell the owner's entry from a stranger's copy of the owner's public `y` tags. Now every report commits to a key that only holders of the command chain can sign with, and a bridge transmits only entries signed by that key. The commitment rides in the report itself (section 2): 4 B of the 61 B `P`.

**Keys.** `sk_n = HMAC(C_e(n), "LT3-mb" || u32(n)) mod N` (0 becomes 1), `pk_n = sk_n · G` x-only. Every `4244` event for report `n` is signed with `sk_n`: anchors and untimed entries naming `y = x(n, j)`, timed entries with `via = x(n, 0)`, late entries, and the NIP-09 deletions of all of them. Keys of two reports are unrelated HMAC outputs and link nothing that `y`, `via` and `g` do not link already. Owner and control share (it holds `C_e`) derive the same key; a view share (only `V_e`) cannot. The report carries `c = SHA-256("LT3-mbc" || pk_n || x || ct || mac)[0:4]` at `P[4:8]`. Vectors: `mailbox_keys` and `reports[].pk` in `lt2.json`; `lock` and `events` in `mailbox-v2.json`.

**Anchor.** A `4244` event with empty content that names the next reports' tags, so the bridge knows the key before the report:

```
kind 4244, pubkey pk_n, content ""
tags: ["v", "3"], ["y", hex(x(n, j))] for j = 0, 1, 9, 10, 11, ["expiration", "<covering the counters ahead, up to 50 h>"]
      plus the "p" / "r" targeting tags of 4.1 (no "route", "g", "at" or "via")
```

An untimed command entry is an anchor too. The app keeps anchors published, whether a command waits or not, for the counters of 4.3 (16 ahead in IDLE, 24 in TRACK and LOST, the two checkpoint counters a reboot lands on, the start of the next epoch). It publishes the missing ones and renews those that run out whenever a report arrives or it syncs. It also publishes the anchors ahead again when a bridge with a stable key now hears the tag and the anchors do not name it, and open when no bridge hears it any more (app 0.16.2): a bridge drops an anchor that names only others, so it could not lock until the anchors ran out. A new ephemeral key alone does not count. It spreads their `created_at` and does not delete superseded ones (they expire).

**Lock.** When a bridge first hears `P` (61 B, live, on its own radio) at `t` (or earlier, when a kind `4243` with this `y` reached it from a relay first, by that event's `created_at`), it takes every key that named `y = P[0:4]` in an anchor or an untimed entry it knew at `t − anchor_lead_s` or earlier (default 60 s), and checks `SHA-256("LT3-mbc" || pubkey || P[0:4] || P[8:61])[0:4] == P[4:8]`. Every key that passes is **locked** for `x`. A key cannot be chosen to fit `c` in advance (it depends on `ct` and `mac`), so each event a stranger stored before the report is one guess with chance 2⁻³². After the report a fitting key takes about 2³² trials, minutes on a GPU, but it was not there `anchor_lead_s` earlier. A copy of `P` with another `c` (someone re-sending it to fit his own pre-posted key) is checked the same way: it can add his key, never remove the owner's, and each locked key gets at most one transmission per report.

**What goes out.** Only entries from a locked key, and nothing at all for a report without a lock (strict, from the start: there is no fallback to unsigned entries):

- **Untimed:** known before the report was heard, from a locked key, sent on the first hearing (4, "Command mailbox"); one per key and report.
- **Late entry:** an untimed entry from a locked key that arrives after the report. The bridge sends it at once while the report is at most `late_max_s` old (default 40 s since 0.10.0; the tag listens 60 s). The app publishes one only while the tag's listen window is open, for a command queued right after a report.
- **Timed:** only from the key report `via` locked (checked when due). Once `via` is heard, a timed entry from another key is refused on arrival.
- After a report locked its keys, a new entry for it from a key that could never lock (not locked, not known `anchor_lead_s` before) is refused, and stored ones from such keys are dropped.

A bridge keeps at most `keys_per_y` keys (default 8) per tag in anchors and untimed entries; the first seen stay. The owner's anchor names a `y` before anyone else can know it, because only holders of `V_e` can compute `x`.

**What it does not fix.** Claim jamming (bridge keys and proofs of 4.1 answer it), a flood that evicts anchors from a full mailbox (bridge-market.md gap 4: caps, relay limits and targeting answer it), and a stolen tag, which holds the current `C_e` and can sign for its own future reports. A view share that can guess a stationary tag's next plaintext can fit a key to a guessed `c`: each guess is one event, the prize one junk packet the tag rejects.

### 4.3 Quiet mesh entries and notes (0.10.0)

**ACK entry.** Kind `4244`, signed like every entry for the report it names (4.2), `["v", "3"]`, `["a", "1"]`, content `base64` of the ACK bytes:

| Entry | Tags | Content |
|---|---|---|
| live, for a hello (copy 9), or a flood copy of a tag that moved | `["y", x of the copy opened]`, `["route", "near"]`, `["expiration", now + 600]` | near form, 13 B |
| live, for a flood copy of a standing tag | `["y", x]`, `["route", "direct"]`, expiration as above | near form then routed form, 26 B |
| live, for a routed copy (copy 11) | `["y", x of copy 11]`, `["route", "direct"]`, `["via", x of the path record]`, `["p", the bridge that sent the previous routed ACK]` | routed form, 13 B |
| timed, for a report the app opened late | `["at", t_k + 1]` of slot `k` on the anchor's grid, one `["via", x]` per copy of the anchor it has, `["route", ...]` as above, `["expiration", at + 120]` | `Pa(n, k)` in the form of the rows above |

A live entry is signed with `sk_n` of the report it ACKs. A timed entry is bound to its `via`, so it is signed with `sk` of the anchor report, like every timed entry. `["p", bridge]` goes on the entry when a receipt named the bridge that heard the copy within 500 ms; the app does not wait longer. Timed ACKs: at most 2 slots for the near form, 1 for the routed form, and the app deletes them once a newer report arrived. A command queued after timed ACKs without `MORE` went out makes the app delete them and publish them again with `MORE` for the slots still ahead (the PWA too while it is open). Vectors `ack_entries`.

**A bridge and ACK entries.** An ACK entry passes a bridge that serves no open entries (`accept_open` off) and needs no `p`, because it can never cause a flood. It is stored only when its key can lock (4.2), and it is sent from the persisted lock and path store, so it works across a restart. The bridge plans the send as `quietmesh.plan` does (vectors `plan`):

- **Near form**: only zero-hop, only from a bridge that heard that copy directly (a flood with 0 hops, or a DIRECT arrival when the entry says `near`). No claim. The bridge waits a random 100 to 600 ms and skips the send if it heard the same `Pa` on air meanwhile.
- **Routed form**: along the reversed path of a flood copy heard over 1 to 3 repeaters (1 or 2 before 0.11.2), or along the path stored for `via`. A 3-entry ACK is evidence only for the tag (3.3). For the first live routed ACK of a flood copy the bridges run a claim round of 2 s (kind `24244` with `["y"]`, `["hops"]` and `["a", "1"]`, no proof; fewer hops wins, then the lower `SHA-256(pubkey || x)`, 4.1), and a bridge skips its send when it sees an "ack sent" note for the same `y` in that time. The runner-up sends 3 s after the round when no counting note came and the copy is at most 20 s old (4.1). A timed ACK goes at its slot and an ACK for a DIRECT copy 11 reached this bridge alone, so neither has a claim round. The path (at most 2 entries, the ones the tag stores) is then stored under the new `x` with the scope of the flood it came from; a DIRECT copy 11 answered along the path of an earlier flood takes that path and that scope as its own (Python, Android and ZephCore bridges, 0.11.2), and the use restarts the 48 h lifetime of the `via` record and of its key lock. The ESP32 bridge node publishes these claims and yields to them like the other bridges since 0.11.2.
- **Never a flood.** In every other case the entry is dropped.
- **Sibling ACKs**: a flood copy 10 of a report already ACKed gets its own live ACK entry (an entry names one copy's `x`, and a bridge that heard only copy 10 cannot use copy 0's), until an "ack sent" note has settled one of the report's entries; then no more. Notes are matched to entries by `e`.
- **Budget**: one live ACK per locked key and report, one per timed slot, at most 120 an hour, apart from the command budget; the slot is reserved before the claim round and charged only when the ACK went on air. The hourly count is of ACKs that went on air: one skipped because the same `Pa` was heard, a claim was lost or the radio refused it costs nothing, and its entry is released so it can still answer a later copy. With a command for the same report and window, the ACK goes first and the command 300 ms later (the app set `MORE`).

**"Ack sent" note.** After a bridge with a key transmitted an ACK: ephemeral kind `24244`, signed with the bridge key, `["y", x of the copy answered]` (for a timed entry its `y`, the `xa`), `["ack", "1"]` (near) or `["ack", "2"]` (routed), `["e", id of the entry]`, for a routed one `["hops", "<n>"]` (the path entries in the ACK, 1 to 3, since 0.11.2) and, when `n` ≤ 2, `["via", x of the path record whose path it used]` (the flood copy it answered, or the record a copy 11 or a timed entry named), and for a timed one `["at", at]`. Tags in that order: `y`, `ack`, `e`, `hops`, `via`, `at`. Relays do not store it. The app uses it for its latency log and the "heard but gets no answers" notice; the author of an `["ack", "2"]` note with `n` ≤ 2 is the `p` of the following routed entries, and its `via` is their `via`. A note with `n` > 2 is evidence only: the tag stored no path, so the app sets no routed bridge or `via` from it, keeps the link FAR and shows no "heard but gets no answers" notice for it. A routed note without `hops` (bridges before 0.11.2) counts as 1. When several notes answer the same ACK, the fewest hops count. A note says a bridge transmitted, not that the tag received: the `link` bits of the tag's next report replace whatever the notes said. When one report got both a near note and a routed note with `n` ≤ 2, the app shows NEAR but sends the next commands with route `both` and that note's `via`, and routed notes from two bridges with the same `via` put both bridges in `p` of the next routed entries. Nothing waits for it.

**"Miss" note.** When a timed entry falls due and is not sent: ephemeral kind `24244`, bridge key, `["e", id of the entry]`, `["g", g]` when it has one, `["at", at]`, `["miss", reason]` with reason `radio` (the radio is down or refused the frame until `at + 20 s`), `blocked` (a limit of 4.1, or the relays did not answer whether the entry was deleted, 4), `late` (the bridge was down at `at`) or `no_path`. `no_path` (the route of the entry does not allow a send from where this bridge heard `via`) comes only from a bridge the entry names in `p`: many bridges hold a copy of an open entry, and the one that cannot reach the tag says nothing about the slot. The app shows the slot as "not sent". A timed entry counts as sent only after the radio took the frame; on a radio error the bridge retries every 2 s until `at + 20 s`.

**Command entries.** `["route", ...]` is binding:

| `route` | The bridge sends |
|---|---|
| `near` | zero-hop only, when it heard the report directly |
| `direct` | zero-hop, or along a path of 1 or 2 repeaters; never a flood |
| `flood` | the cheapest way from where it heard the tag: zero-hop for a copy heard directly, along the path for a copy heard over 1 or 2 repeaters or for a `via` with a stored path, else a flood in the report's scope. After a path send, a fallback flood (below) |
| `both` | as `flood`, and a fallback flood after a zero-hop send too. The app uses it for Lost and Track, and for any command that was not confirmed at the previous slot |

The app asks for `flood` by default and `both` for Lost and Track. For a tag the app holds as ROUTED, every command entry names the path record in `["via", x]`, the untimed ones too; a bridge that hears such a tag's report on a DIRECT route sends along that path, not zero-hop. Untimed entries of a command reach at least 10 counters ahead.

**Fallback flood.** After a zero-hop send with `both`, or any send along a path, the bridge waits 12 s for an answer: a live first hearing of a report whose `x` is a `y` of another untimed entry of the same group `g` (a later counter than the one the send was for), on any route and with any hop count. None heard: it sends the same `Pc` once more as a flood in the report's scope (for a DIRECT arrival, which has no scope: the scope stored with its path record, else its narrowest configured region; see "Reply scope"), with channel data type `0xFF6C`. An entry without `g` gets no fallback: nothing could tell its answer, and a fallback that always fires is a flood on every send. The wait ends without a flood when the entry's key deletes it (the app saw the answer, or withdrew the command), and in the Python and Android bridges also when a kind `4243` copy of the answer reaches the bridge from a relay before its own radio hears it. A known limit: such a `4243` can be forged from the public `y` tags, so a stranger can cancel an armed fallback flood; the first send has gone out by then, and floods must stay rare. The ZephCore bridge does not subscribe to report events: for it only the deletion and its own hearing count. `["fb", "0"]` on an entry turns the fallback off for it; the app puts it on every slot of a multi-grid send except the latest, never for Lost and Track (2.6). After a flood send there is no second send in that slot.

**Group done.** The same answer (a report whose `x` is a `y` of another untimed entry of the group, heard live, any route) closes the group: the bridge drops the group's remaining timed entries and publishes the done claim of 4. The 120 s guard of 4 applies only to a `y` of the same entry as `via` (a sibling copy of the same report). The "heard the same way after its own transmission" rule is gone: an answer along a path arrives DIRECT and would never match it.

**The tag's answer (Python bridge 0.8.3, Android bridge 0.7.2, ZephCore patch 0083).** A bridge that sent a group's command for report `n` also holds the group's entry for `n + 1`. When the tag executed the command, `n + 1` is its answer and carries `CMD_ACK`; the same command again only makes the tag acknowledge once more. When the command did not arrive, the entry for `n + 1` is the retry. The bridge cannot tell the two apart from timing: the interval runs from wake-up to wake-up and the next wake-up is only the listen window after the report, so a regular report can follow the one before by about 60 s (formal/lean, section 8). Instead, an untimed entry of a group whose command already went out for another report, and not for a copy of this report, waits `answer_wait_s` (8 s) after its report was heard, after the claim round. Every transmission of the group's `Pc` that the bridge knows of counts: its own untimed, timed, own-slot, blind or fallback send, and another bridge's "command sent" note of either form (4.1). A timed send counts for its `via`. A bridge keeps this in memory only and does not know after a start what it sent before: an entry created before the start waits the same way until the bridge knows of a send of its group. Until then each of its deliveries is 8 s later; none is dropped. When the owner's app sees the command confirmed it deletes the group's remaining entries (NIP-09, above), usually within a few seconds, and the bridge sends nothing. Without a deletion (the app offline, or the command not confirmed) it sends as before. The wait never drops a retry: only the entry's own key can delete it, and the app deletes a command's entries only when the command is confirmed, superseded or ended (cancelled, replaced, expired), or for reports that have passed. In the 60 s listen window the wait still leaves over 50 s for the trip. The same knowledge holds back the runner-up of the claim round (4.1): while a known send of the group puts the winner inside this wait, no takeover. It decides 4 s after the wait ended, so the winner's send and its "command sent" note come first, and the retry is not transmitted twice. A runner-up that does not know of the earlier send (it missed the note) cannot tell, and may still send a second copy, which the tag takes as a repeat.

**Blind LOST entry.** A timed entry with `["blind", "1"]` that names this bridge in `p`, for a command the app could not place: the bridge floods it at `at` in the country scope (or unscoped where there is none) without having heard `via`. If this bridge *did* hear `via`, the entry must still pass the `via` key lock (never bypassing the signed mailbox); private bridges (`accept_open` off) refuse unverified blind entries from strangers. Open bridges cap blind floods strictly at 3 per `via`, 3 per signing key, and 6 total across all tags in 24 h (since per-counter signing keys are unlinkable across reports).

**Reply scope.** A flood a bridge sends in answer to a report uses that report's scope. The bridge finds it by testing its configured regions (`[radio] regions`, narrow first) against the report's `code[0]`, or takes the name the node resolved (Local API capabilities `rx_scope`, `scope`). A scoped report whose scope it cannot name (no region matches `code[0]`, or the node gave no code) gets a reply in the narrowest configured region, which loads the mesh least. An unscoped report gets an unscoped reply. Timed entries use the scope of `via`, kept with its hop count and path. A copy 11 heard on a DIRECT route carries no scope. Since 0.11.2 a flood or fallback flood for it uses the scope of the flood its path was learned from: the bridge stores that scope with the path when it learns it (the `via` record) and takes it from there. Only a DIRECT arrival without such a record gets the narrowest configured region.

**Path record.** Per `x` the bridge keeps the hop count, the path and its hash size of the copy heard with the fewest hops, 48 h from the **last use**. A use for an ACK or a command restarts the 48 h of the record and of its key lock.

**Anchors** name five `y` per counter (copies 0, 1, 9, 10, 11). The app keeps them published for the next 16 counters in IDLE and 24 in TRACK and LOST, plus the two counters a reboot can land on (the next two multiples of 16 above the last counter used) and the start of the next epoch, with an expiration that covers them (up to 50 h). It publishes ACKs and commands first, then anchors, 150 ms apart, and backs off 20 s on `rate-limited:`.

## 5. DM on low battery

- **Below 25 %** (the report has `LOW_BATT`): the app sends the owner a DM over the internet, signed with the tracker's `dm_sk` (NIP-04, kind 4). Nothing extra in the mesh.
- **Below 10 %** (the app is probably not running): the tracker sends one report (even while quiet, and over the flood cap; it is a report that has to arrive, SPEC 3.2) and, once, unless that report was ACKed (0.10.0: the DM is decided at the ACK decision point, not queued with the report), sends a NIP-04 DM signed with `dm_sk` through the `#nostr` channel (`data_type 0xFF4E`, docs/nostr-mesh-bridge.md); any bridge publishes it. Since 0.6 the frame is `dm4x.full` (profile `0x12`, 165 B): full keys, so any bridge can rebuild and publish it, text at most 15 B ASCII (`batt 9%`), and the signed event has the tags `[["p", <owner hex>], ["expiration", "<created_at + 1209600>"]]`, so relays drop it after 14 days (NIP-40; nothing extra on air).
- Since 0.7.6 this happens once per crossing: both flags (report sent, DM sent) are kept in the state file, so a reboot does not repeat them, and they are armed again only by a reading of at least 20 % that is not taken on USB power. A failed ADC reading (0 mV) neither sends nor arms. Bridges publish the < 10 % report like any other, so an app or a watcher can notify from it without the DM.
- At pairing the app sends a welcome DM from `dm_sk`, so that the owner adds the contact among the known ones.

## 6. USB console

While the tracker is not locked, `status` prints `LIBRETAG KEY <K0>`. After pairing the app sends `lock`: the tracker deletes `K0`, from then on prints only `LIBRETAG ID <id>` and `locked`, and refuses settings (`ERR locked`). Unlocking for one connection:

```
> challenge
CHALLENGE <16 B hex>
> auth <hex(HMAC(usb_key, "LT2-auth" || challenge)[0:16])>
OK unlocked
```

`track <interval_s> <duration_min>` starts Track mode from the cable. From firmware 0.12.0 it leaves the last command's pair and `CMD_ACK` alone (3); before, it wrote `cmd_seq = 0`. `unpair` deletes all keys and generates a new `K0` (factory reset of pairing) and sets the pair to 0. It is used when the phone is lost; whoever has the tracker in hand can reset it, but cannot read the original owner's past or future reports.

The new key leaves the console unlocked, so `unpair` first deletes what the earlier pairing left on the tag: the field log, the history, zones, known devices (`anchor`), Wi-Fi zones, bridge areas, the last fix, the learned path, the owner's npub and a running LOST or TRACK. Only then does it write the new key page. A power cut in between leaves the tag locked with its old keys, one after it leaves nothing to read. Radio, network with its region, intervals and thresholds stay. If the data cannot be deleted the answer is `ERR erase failed, keys unchanged`, and if the key page cannot be written `ERR key page`; both leave the tag paired and locked. A tag that finds no valid key page at a boot deletes the same data before it makes a new key; while that fails, commands that need an unlocked console answer `ERR erase failed`. `newkey` and `key <hex>` need an unlocked console: they clear the history and keep zones, known devices and the rest. `lock`, `newkey` and `key <hex>` answer `ERR key page` and change nothing when the key page cannot be written.

The unlock lasts while the port stays open: a DTR drop (the app or terminal closes the port, the cable is pulled) ends it, and it ends after 10 minutes in any case (0.6). A locked console answers only `help`, `status` (id, lock, version, battery), `version`, `selftest`, `challenge`, `auth`, `unpair`, `buzz`. `selftest` (0.7.8, also the second line of `version`) prints `selftest nostr=ok|failed(aes256)|failed(bip340)|off gps=yes|none nmea=<sentences> [wifi=<n> scan(s) first=<n>AP empty_retried=<n>] owner=set|none uptime=<s>s`: no keys, no position, and only whether an owner is stored.

`dfu [serial|ble|uf2]` (0.7.6, unlocked) answers `dfu: rebooting to <mode>`, then saves the state, detaches USB and resets into the bootloader: serial DFU (default, GPREGRET0 `0x4E`), BLE OTA (`0xA8`) or the UF2 drive (`0x57`). Anything else gives `ERR dfu serial|ble|uf2`. In the bootloader the device has the bootloader's USB VID/PID, so the app asks for USB permission again (`docs/design/fw-0.7.6.md` 4, `docs/design/dfu.md`).

`status` (0.7.6) has one more line after `energy used since full`: `txcap floods_24h=<n> cap=200 over=yes|no low_alert=armed|reported|sent resets=<n> boot_delay=<s>s tx_floor=<mV>mV tx=ok|low_voltage`, in LOST followed by ` lost=fast|slow`.

Lines end with `\r\n`. Listings end with `END` (with a count where stated); errors start with `ERR`.

### 6.1 Commands for the app (0.6 and 0.7, unlocked)

| Command | Answer |
|---|---|
| `history [from_n]` | sealed records with `n ≥ from_n`, oldest first: `H <seq> <n> <j> <flags> <hex P>`, then `END <count>`. `seq` numbers the records (dedupe on it; it restarts after `unpair`/`key`/`newkey`; 0 in records written by 0.5). Open `P` like report `n` copy `j` (`j = 2` a sent report, `j = 3` a wake-up without a report, `n` = the next counter). `flags` low byte: 1 fix, 2 relayed (a repeater repeated it), 4 retransmitted, 8 dropped (never sent), 16 a command arrived, 32 copy `j = 1` (border or previous network), 64 repeaters from discover, 128 low battery; high byte: 1 quiet, 2 owner, 4 zone, 8 epoch skip, 16 BLE packets sent, 32 Wi-Fi, 64 parked (0.7), 128 sent after a command at a check (0.7). Up to 512 records (two append-only segments of 256) |
| `log [count]` | the same records without ciphertext, for people: `L <seq> <n> <j> <uptime_s> <search_s> <batt> <mode> <repeaters> <words>` |
| `zone add <lat> <lon> <r_m>` | `OK zone <i>`; at most 8, radius 20–5000 m |
| `zone list` | `ZONE <i> <lat> <lon> <r_m>` lines, `END <count>` |
| `zone del <i>`, `zone clear` | `OK` |
| `anchor add addr <aa:bb:cc:dd:ee:ff>` | a public or random static address |
| `anchor add name <text>` | an exact advertised name (spaces allowed) |
| `anchor add mfg <company hex> [prefix hex]`, `anchor add svc <uuid16 hex> [prefix hex]` | maker data or 16-bit service data starting with the prefix (e.g. ASHA `fdf0` + HiSyncId) |
| `anchor add irk <32 hex> [identity]` | a phone's identity resolving key: its private addresses resolve (also set by `blepair`) |
| `anchor list` | `ANCHOR <i> <kind> <value>` lines, `END <count> gps=on|off scan=passive|active` |
| `anchor del <i>`, `anchor clear`, `anchor gps on|off`, `anchor scan passive|active` | `OK` |
| `wzone snap <name> [scans]` | Wi-Fi trackers (`docs/design/fw-wifi-esp32.md`): takes `scans` Wi-Fi scans (1…20, default 5) here and keeps the place as a home zone: `SNAP <k> <APs> AP <usable> for zones` per scan, then `WZONE <i> <name> <n> AP from <scans> scan(s)` and `  <hash> <dBm> dBm seen <s>/<scans> spread <dB>` lines, `OK wzone <i>`. At most 8; the same name replaces that zone. The tracker keeps keyed 32-bit hashes of the BSSIDs, not the BSSIDs |
| `wzone list`, `wzone show <i>` | `WZONE <i> <name> <n> AP from <scans> scan(s)` lines (`show`: with the entries), `END <count>` |
| `wzone del <i>`, `wzone clear` | `OK` |
| `wzone test [scans]` | scans now and matches like a wake-up: `TEST <k> <APs> AP <usable> for zones: zone <i> score <0..100> (was <i>)`, `SCORE <k> <i> <name> <score> matched <m> of <n>` per zone, `END` |
| `wzone thr <enter> <stay> [min_match]` | thresholds of the match (default 40, 30, 2): `OK enter <e> stay <s> min_match <m>` |
| `wifiscan [count] [gap_s]`, `wifi passive\|active` | raw scans for diagnostics: `SCAN <k> <ms> ms <APs> AP <usable> for zones`, `AP <k> <bssid> <dBm> [laa] <ssid>` lines, `SCORE` lines, `END`; `wifi passive` scans without probe requests (about 5 s instead of 2.4 s) |
| `sleep [on\|off]` | ESP32: light sleep between wake-ups; `off` keeps the serial console awake (until reboot). `SLEEP on\|off asleep <%> sleeps <n>/<n> wake t<n> g<n> w<n> o<n> …` |
| `quiet` | `QUIET none, …` or `QUIET zone|owner|parked since <s>, last report <s> ago, next report in <s>, zone <i>, check <k> in <s> s, listen <s> s` (0.7; `check none` when the next wake-up is the heartbeat report). `check <k> in <s>` counts to `t_k` (the receiver starts `g_k` earlier) |
| `interval <min>` | IDLE interval 1…1440 (the app offers 15, 30, 60, 120, 180, 360). During quiet the next wake-up reports, so the check schedule restarts on the new interval |
| `check <s>` | 0.7: listening at checks, 0…180 s (default 30 since 0.7.3, 60 in 0.7.2; 0 = no listening). `OK check <s> (window <w> s on this preset)`: the window scaled to the radio preset (2.1) |
| `report every <n>` | 0.7.3: report at every n-th IDLE wake-up (1…24, default 1), only listen for commands at the others. A change while the schedule is keyed makes the next wake-up report. `OK report every <n>`. `status` and `quiet` show `report_every` and the window |
| `still <after> <heartbeat_h>`, `still off` | 0.7: parked quiet after `after` wake-ups at the same place (1…20, default 3), then one report every `heartbeat_h` hours (1…24, default 6); `off` (or `still 0`) turns it off. `OK still <after> <h>` / `OK still off`. Replaces the 0.5 `still <max_min>` |
| `heartbeat zone <h>`, `heartbeat owner <h>` | 0.7: quiet heartbeat in a home zone (1…34 h, default 24) and near the owner (1…8 h, default 8). `OK heartbeat zone|owner <h>` |
| `lostble <every> [packets]` | LOST: BLE packets after every k-th report (default 5, 1 packet; 0 off) |
| `blescan [s] [passive]` | `D <addr> <kind> rssi=min/avg/max n=… [co=… m=…] [u16=…] [sd=…] [nameC="…"] [OWNER] fp=…` lines, `END`; pick anchors from these |
| `blepkt [s] [packets] [active]` | what `BLE_SCAN` would send, without the radio: `B <n> <j> <hex of the whole flood packet>`, `END <count>` |
| `blecmd`, `blecmd adv <hex>` | 0.7.7: the command advert the next wake-up takes (3.1): `BLECMD n=<n> k=<k> tag=<hex> scan=presence\|lost\|none seen=<n> taken=<n>`; `adv` feeds a 21 B payload to the next wake-up's scan |
| `blecon`, `blecon boot on\|off`, `blecon open [s]`, `blecon close` | 0.8.0: the Bluetooth console (6.2): `BLECON boot=on\|off state=closed\|open <s>s\|connecting\|session <s>s fails=<n> sessions=<n>`; `boot off` keeps the tracker silent on Bluetooth after a boot (kept in the state); `open` (30 to 600 s, default 180) answers `OK blecon open <s>`; `close` ends the window and any session. `status` has the same line as `blecon boot=…` |
| `blepair [s]` | experiment: for `s` seconds (default 120) the tracker advertises as "LibreTag", connectable and bondable (Just Works). When a phone bonds, its IRK becomes an anchor: `PAIR bonded with <identity>, anchor <i> = irk <hex>`, `END`. Outside the window the tracker neither advertises nor accepts connections; the bond itself is forgotten at once |

**0.10.0 console.** `area add <lat> <lon> <r_km> <scope>`, `area list` (`AREA <i> <lat> <lon> <r_km> <scope> state <net>` lines; 0.10.3: then `REGION <scope>|none`, the kraj at the last fix; `END <count>` of rows), `area del <i>`, `area clear` (state-file rows only, at most 4; 2.7). `link` prints the line that `status` adds: `link near|routed <hops>|far ack <s> ago hold <h>h lvl <scope>|none floods_idle_24h=<n> anchor=<n_a> prev_slots=<n>`. `scopetest` sends one flood per level of the current position (each its own payload, 10 s apart) and prints, per level, whether a repeater was heard repeating it and its hash: `SCOPE <level> <scope>|none repeated=yes|no by=<hash>`, `END`. `ackpatience 1|2` as `SET_IDLE` offset 9. The history flags gain `near` (copy 9 sent), `routed` (copy 11 sent), `acked`, `wide` (copy 10 sent) and the level; events `link` and `lvl` on every change. The field log fields are in `docs/design/quiet-mesh.md`.

`status` (unlocked) prints the settings in two lines: `n=<n> mode=<m> interval=<min>min listen=<s>s fixto=<s>s transport=channel|stealth check=<s>s` and (0.7) `still=<after> still_hb=<h>h zone_hb=<h>h owner_hb=<h>h` (`still=0` = off). `log` adds the words `parked` and `check` for the 0.7 history bits. Settings live in the state file (v7 since 0.7; an older state migrates with the defaults).

Anchors are kept in plain form in the tracker, like zones. Only identities the device itself keeps stable work (its address, name, maker or service data, or an IRK); whatever is stable for the tracker is stable for everyone, so a static address or a name can be cloned. Never "some phone nearby": thieves carry phones too.

### 6.2 Console over Bluetooth (0.8.0)

After a boot a paired (locked) tracker listens on Bluetooth for 180 s. The owner's app connects and runs the same console as over USB: same commands, same answers, same parsers. Design and reasons: `docs/design/ble-console.md`.

**When.** At boot, if the tracker is locked, `blecon boot` is on (default), the battery is above the transmit floor (2.5) and there were at most 3 resets in a row. (Since 0.9.1 deliberate resets do not count, 2.5.) An unpaired tracker never listens. `blecon open [s]` on an unlocked console opens a window without a reboot (30 to 600 s), and so do the mesh command `BLE_CONSOLE` (section 3, 0.9.2) and the phone's console wake advert (3.2, 0.9.5, always 180 s; the boot switch and the reset count do not apply to either). After 5 failed handshakes or bad frames the window closes until the next boot. A successful handshake sets the resets in a row to 1 (the owner is there).

**Advert (LT3).** Connectable, legacy, 100 to 150 ms, from a resolvable private address (never the identity address; the IRK is random per boot and never leaves the tracker). Flags and one manufacturer specific AD, company `0xFFFF`, 15 B:

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | `0x35` |
| 1 | 1 | `flags`: bits 0–1 `reason` (`0` = boot, `1` = `BLE_CONSOLE` command, `2` = wake advert `0x36`, `3` = USB/local); bits 2–7 reserved (`0`) |
| 2 | 1 | `left`: seconds until the window closes / 2, rounded up; 255 = more than 508 s. Authenticated under the MAC |
| 3 | 6 | `salt`, random per window |
| 9 | 6 | `HMAC(usb_key, "LT3-bcon-adv" ‖ flags ‖ left ‖ salt [‖ wake_salt])[0:6]` (`wake_salt` appended when `reason == 2`, cryptographically binding the advert to the phone's `0x36` challenge) |

No name, no service UUID. The app recognises its tags by computing the 6 B tag from the salt with each tag's `usb_key`.

**GATT.** Service `4C540001-7A1E-4B0C-9D2F-6C6962726574`, RX `4C540002-…` (write, write without response), TX `4C540003-…` (notify). No link encryption and no bonding. One written value or one notification is one frame; byte 0 is the type. A frame is at most `ATT_MTU − 3` B; the app asks for MTU 247, and the tracker drops a connection whose MTU is below 64 when AUTH arrives.

| Type | Direction | Body |
|---|---|---|
| `0x01` HELLO | tag → app | `ver` (`0x01`), `tag_nonce` (16 B, fresh per connection), sent when the app enables notifications |
| `0x02` AUTH | app → tag | `app_nonce` (16 B), `proof_a` (16 B) |
| `0x03` READY | tag → app | `proof_t` (16 B) |
| `0x10` DATA | both | `ct` (1 to 235 B at MTU 247), `mac` (8 B) |

```
proof_a = HMAC(usb_key, "LT3-bcon-a" ‖ tag_nonce ‖ app_nonce)[0:16]
proof_t = HMAC(usb_key, "LT3-bcon-t" ‖ tag_nonce ‖ app_nonce)[0:16]
ks      = HMAC(usb_key, "LT3-bcon-k" ‖ tag_nonce ‖ app_nonce)
kd_a    = HMAC(ks, "LT3-bcon-a2t")   # app → tag: [0:16] AES key, [16:32] MAC key
kd_t    = HMAC(ks, "LT3-bcon-t2a")   # tag → app
DATA frame c (u32 per direction, from 0):
ct  = AES-128-CTR(kd[0:16], u32le(c) ‖ 0^4 ‖ 0^8, plaintext)
mac = HMAC(kd[16:32], u32le(c) ‖ ct)[0:8]
```

The app checks `proof_t` (a decoy cannot collect its commands). A wrong proof, a bad MAC (which covers a dropped, repeated or reordered frame) or a malformed DATA frame ends the connection and counts as a failure. Writes before AUTH that are not AUTH are ignored. The plaintext is the console byte stream as on USB, with two differences: no echo, and a line buffer of its own. An empty line runs no command (the app's keepalive). Vectors: `ble_console` in `host/tests/vectors/lt2.json`.

**Limits.** AUTH within 10 s of connecting. One AUTH per connection. A session ends on disconnect, after 120 s without a frame from the app (`BLECON closing idle`), after 30 minutes (`BLECON closing max`, the window closes) or when the keys change on USB (`BLECON closing keys`). While a session is open the window stays open. After a clean disconnect the tracker advertises for what is left of the 180 s; after a session lost its link (supervision timeout) for at least 30 s more.

**Rights.** Before AUTH: nothing, not even `status`. After AUTH: an unlocked USB console minus `dfu`, `key <hex>`, `newkey`, `lock`, `unpair`, `challenge`, `auth` and `blepair`, which answer `ERR ble: use the cable`. Firmware update, first activation, re-key and reset of the pairing stay on the cable. `blepair` on USB closes the Bluetooth window first.

## 7. What a network observer sees

- hello (0.10.0): a 53 B DIRECT packet on `#libretag` with an empty path every few hours from a standing tag, answered within seconds by a 21 B DIRECT packet (the ACK) from a bridge or a phone in range, which nobody forwards;
- routed copy (0.10.0): the same report as a DIRECT packet with one or two repeater hashes in the header. A listener next to the tag sees the whole path in the first transmission and so the neighbourhood of the bridge (bridges announce themselves anyway). The routed ACK carries the same path under the public channel key. A standing tag that uses one path every time is linkable by it, as it is today by the first repeater of its floods;
- report: `GRP_DATA` flood, 67 B payload; in channel mode the hash of the `#libretag` channel (it is visible that this is LibreTag), in stealth a random one; both the content and the tag `x` change with every report;
- command: 35 B, rare, shortly after a report or at a slot; a fallback flood 12 s after a cheap send has other bytes (data type `0xFF6C`);
- BLE packets (0.6): 147 B, 1–4 right after a report or a command, only on `BLE_SCAN` and in LOST; the length tells an observer that a LibreTag sent its surroundings;
- quiet (0.6): a tracker in a home zone, near its owner or parked (0.7) sends nothing between heartbeats; checks only receive;
- command at a check (0.7): 35 B at a time that looks random, followed seconds later by a report;
- the flood path reveals the area of the transmitter (a MeshCore property); `discover` (8 B zero-hop) reveals that someone here is looking for repeaters;
- command over Bluetooth (0.7.7, 3.1): near the owner's phone, while a command waits, a non-connectable advert with manufacturer data `0xFFFF` and 21 B starting `0x32`, from the phone's rotating address; its content changes at every check of the tag, and the tag's acknowledging report follows at its next wake-up;
- console wake advert (0.9.5, 3.2): near the owner's phone, while the app waits for a tag's console, a non-connectable advert with manufacturer data `0xFFFF` and 14 B starting `0x36`; the salt changes with every session, so sessions cannot be linked without `usb_key`, and the advert names no tag;
- console over Bluetooth (0.8.0, 6.2): for up to 3 minutes after a reboot (unless `blecon boot off`) a connectable advert with manufacturer data `0xFFFF` and 15 B starting `0x35`, from a private address; salt and tag change with every window, so two windows cannot be linked without `usb_key`. It says "a LibreTag-like device just restarted here", not which one. After connecting a stranger sees the GAP name "LibreTag" and the console service; before the handshake the tracker sends only HELLO (a random nonce). An owner's session shows frame sizes and timing, not content;
- regularity: the interval has ±10 % jitter; at checks it comes from `C_e(n)`, so only the key holders can predict it.
