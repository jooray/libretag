# Standalone Nostr Bridge Firmware on Heltec WiFi LoRa 32 V4.3 (ZephCore)

Status: 2026-12-01. Draft design. No code written yet.

Target hardware: off-the-shelf **Heltec WiFi LoRa 32 V4.3** (`heltec_wifi_lora32_v43/esp32s3/procpu` — ESP32-S3R2, 16 MB Flash, 2 MB QSPI PSRAM, SX1262 + KCT8103L PA/FEM, SSD1306 128×64 OLED, native USB-Serial/JTAG).

Goal: a self-contained, plug-and-play MeshCore ↔ Nostr hardware bridge with no Raspberry Pi or companion PC. It bridges **`#libretag`** (LT2 Quiet Mesh, 0.10.0), **`#roadstr`** (`0x0150`, kinds 1315/1316), and optionally **`#nostr`** (`0xFF4E`, `dm4x.full` low-battery DMs). Configuration (Wi-Fi credentials, relays, radio preset, regions, geofence) works over USB from both the **LibreTag Android app** (USB-OTG) and a **Python CLI utility**.

---

## 1. Why ZephCore (and what we already have)

ZephCore already provides almost every hardware and networking building block needed for this role:

| Building block | Already in `firmware/zephcore/` |
|---|---|
| Board definition | `boards/esp32/heltec_wifi_lora32_v43/` (SX1262 + KCT8103L FEM on GPIO5, reg `0x8B5` RX patch, 16 MB Flash, 2 MB PSRAM, OLED, button) |
| Wi-Fi STA + DHCP + SNTP | `adapters/wifi/ZephyrWiFiStation.c/.h` (`zc_wifi_station_start`, `WIFI_READY_BIT`, `zc_wifi_station_reconnect`) |
| TLS + DNS + IPv4 config | `boards/common/observer.conf` (mbedTLS, SNI, ECDHE+AES128-GCM, P-384/SHA-384, SNTP) |
| Direct MeshCore radio | `src/Mesh.cpp`, `src/Dispatcher.cpp`, `src/Packet.cpp` (full raw packet access: zero-hop, direct path, scoped flood, SNR/RSSI — equivalent to KISS) |
| Crypto & LT2 core | `firmware/lt_core/` (`lt_core.c`, `lt_nostr.c`, `lt_secp_libsecp256k1.c` — BIP-340 Schnorr sign/verify, HMAC, AES-CTR, transport codes) |
| Wi-Fi OTA | `adapters/ota/wifi_ota.c/.h` (`boards/common/wifi_ota.conf`) |

The bridge is implemented as a new ZephCore role (`CONFIG_ZEPHCORE_ROLE_NOSTR_BRIDGE`), following the same structure as the existing `observer` role (`app/main_observer.cpp`, `boards/common/observer.conf`) and maintained as commits on our `libretag` branch exported to `firmware/zephcore-patches/`.

### Build command

```sh
cd firmware/zephcore
west build -b heltec_wifi_lora32_v43/esp32s3/procpu zephcore -d build-esp-bridge -- \
  -DEXTRA_CONF_FILE="boards/common/nostr_bridge.conf"
west flash -d build-esp-bridge --esp-device /dev/cu.usbmodem*
```

### Hardware notes (Heltec V4.3)

- **TX power & EU868 compliance:** `heltec_wifi_lora32_v43/board.conf` sets `CONFIG_ZEPHCORE_DEFAULT_TX_POWER_DBM=12` (SX1262 drive into KCT8103L PA → ~22 dBm radiated; drive 18 → ~27 dBm ERP, the EU868 869.4–869.65 MHz ceiling). Keep 12 dBm as default and cap CLI `radio txpower` at 18 dBm (never 22 dBm, which only saturates the PA and heats the board).
- **USB interface:** Heltec V4.3 uses ESP32-S3 native USB-Serial/JTAG (**VID `0x303A`**, PID `0x1001`), not the CP2102 (`0x10C4`) used on V3. Both the LibreTag Android app (`usb_device_filter.xml`) and `host/src/libretag/console.py` (`TAG_VIDS`) must include `0x303A`.
- **BLE disabled:** `CONFIG_BT=n` (as in `observer.conf`). Saves ~100 KB RAM and avoids Wi-Fi/BLE 2.4 GHz radio coexistence issues.
- **No light sleep:** The bridge is wall-powered (USB-C) and must listen continuously on LoRa and keep WebSocket connections open.

---

## 2. Kconfig & Memory Architecture

The Heltec V4.3 has **512 KB internal SRAM** (~399 KB usable DRAM) and **2 MB QSPI PSRAM**. Internal SRAM is reserved for Wi-Fi DMA, LoRa SPI/ISR, kernel stacks, and `libsecp256k1`. All bulk networking and bridge state goes into PSRAM (`CONFIG_SPIRAM=y`, `CONFIG_ESP32_WIFI_NET_ALLOC_SPIRAM=y`, custom `K_HEAP` in `.ext_ram.bss` or `CONFIG_SHARED_MULTI_HEAP`).

### `boards/common/nostr_bridge.conf` (key options)

```kconfig
CONFIG_ZEPHCORE_ROLE_NOSTR_BRIDGE=y
CONFIG_LIBRETAG_NOSTR=y
CONFIG_BT=n
CONFIG_ENTROPY_GENERATOR=y

# Networking (from observer.conf + WebSockets)
CONFIG_NETWORKING=y
CONFIG_NET_IPV4=y
CONFIG_NET_IPV6=n
CONFIG_NET_TCP=y
CONFIG_NET_UDP=y
CONFIG_NET_SOCKETS=y
CONFIG_NET_SOCKETS_SOCKOPT_TLS=y
CONFIG_NET_MAX_CONTEXTS=10
CONFIG_DNS_RESOLVER=y
CONFIG_WIFI=y
CONFIG_NET_L2_WIFI_MGMT=y
CONFIG_NET_L2_ETHERNET=y
CONFIG_NET_DHCPV4=y
CONFIG_SNTP=y
CONFIG_WEBSOCKET_CLIENT=y
CONFIG_HTTP_CLIENT=y

# mbedTLS (up to 3 concurrent wss:// relays + 1 short-lived inbox relay)
CONFIG_MBEDTLS=y
CONFIG_MBEDTLS_BUILTIN=y
CONFIG_MBEDTLS_ENABLE_HEAP=y
CONFIG_MBEDTLS_HEAP_SIZE=196608
CONFIG_MBEDTLS_SSL_MAX_CONTENT_LEN=8192
CONFIG_MBEDTLS_SSL_SERVER_NAME_INDICATION=y
CONFIG_MBEDTLS_CIPHERSUITE_TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256=y
CONFIG_MBEDTLS_CIPHERSUITE_TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256=y
CONFIG_PSA_WANT_ALG_SHA_384=y
CONFIG_PSA_WANT_ECC_SECP_R1_384=y

# JSON & watchdog
CONFIG_JSON_LIBRARY=y
CONFIG_WATCHDOG=y
CONFIG_TASK_WDT=y
```

### TLS certificate verification

Unlike `observer.conf` (which disables verification because Zephyr has no system CA bundle), a bridge distributed to users should verify relay certificates by default. We embed a small DER root CA bundle (~15 KB in 16 MB flash) covering ISRG Root X1/X2 (Let's Encrypt), Google Trust Services Root R1/R4, DigiCert Global Root G2, and Sectigo, registered via `tls_credential_add()`. A CLI escape hatch (`tls verify off`) remains available for self-hosted LAN relays.

### Threading model (4 threads total)

```
┌──────────────────┐   rx_q    ┌─────────────────────┐   pub_q   ┌──────────────────────┐
│ SX1262 ISR /     │──────────►│ Main Bridge Thread  │──────────►│ Nostr Pool Thread    │
│ BridgeMesh       │◄──────────│ (k_event loop)      │◄──────────│ (1 poll() loop for   │
└──────────────────┘  tx_req   │ - LT2 (lt2svc)      │  sub_q    │  up to 3 wss://      │
                               │ - Roadstr (0x0150)  │           │  relays + reconnect) │
┌──────────────────┐  cli_rx   │ - dm4x.full         │           └──────────────────────┘
│ USB-Serial CLI   │──────────►│ - Airtime & limits  │
└──────────────────┘           │ - OLED status tick  │           ┌──────────────────────┐
                               └─────────────────────┘           │ ZephyrWiFiStation    │
                                                                 │ (DHCP + SNTP + recon)│
                                                                 └──────────────────────┘
```

1. **Main Bridge Thread (`main_bridge.cpp`, stack 8 KB):** Event-driven `k_event` loop (`LORA_RX`, `NOSTR_IN`, `CLI_RX`, `TICK_250MS`, `WIFI_STATE`). Owns the radio (`BridgeMesh`), protocol state, mailbox, ledger, airtime budgets, and LittleFS writes. Zero locks needed on protocol state because only this thread touches it.
2. **Nostr Pool Thread (`nostr_pool.cpp`, stack 8 KB):** Single `zsock_poll()` loop managing up to **3 persistent `wss://` relay connections** (plus optional short-lived inbox publish for `dm4x.full`). Handles TLS handshake, WebSocket framing, ping/pong keepalive (30 s), reconnect backoff (5 s → 30 s → 2 min → 5 min), `OK`/`NOTICE`/`EOSE`/`CLOSED`, and optional NIP-42 `AUTH`.
3. **Wi-Fi Station (`ZephyrWiFiStation.c`):** Existing ZephCore thread/workqueue handling WPA2-PSK association, DHCPv4, SNTP sync, and auto-reconnect.
4. **Zephyr system workqueue:** Button input, OLED refresh, hardware watchdog feed.

### PSRAM state budget (no SQLite)

Fixed-size tables in PSRAM avoid heap fragmentation and flash wear:

| Structure | Capacity | Entry size | RAM (PSRAM) | Persisted in `/lfs/bridge/` |
|---|---|---|---|---|
| Event dedup ledger (ring/hash) | 4,096 | 40 B | 164 KB | No (rebuilds on boot; `approx` protects replays) |
| LT2 report dedup (`SHA-256(P)`) | 1,024 | 40 B | 41 KB | No |
| LT2 signed mailbox (4244) | 256 | 320 B | 82 KB | Yes (`mailbox.bin`, debounced 5 s) |
| Key locks & path store | 128 | 96 B | 12 KB | Yes (`locks.bin`) |
| NIP-09 deletions (kind 5) | 256 | 36 B | 9 KB | Yes (`deleted.bin`) |
| Outbox (unpublished Nostr events) | 64 | 640 B | 41 KB | Yes (`outbox.bin`, TTL 14 d) |
| Active claims / fallbacks / groups | 64 | 128 B | 8 KB | No |
| mbedTLS heap (3–4 TLS sockets) | — | — | 192 KB | No |
| **Total** | | | **~550 KB** | **< 160 KB LittleFS** |

Leaves >1.4 MB of PSRAM free.

---

## 3. Protocol Scope & Vector Compliance

All wire-format and decision logic lives in portable C under `firmware/lt_core/` so it is unit-tested on the host against the exact same JSON test vectors as Python and Kotlin.

### 3.1 `#libretag` (`0xFF4C` and `0xFF6C`) — full LT2 Quiet Mesh (0.10.0)

Matches `docs/nostr-mesh-bridge.md` §8.9 and `docs/design/quiet-mesh.md`:

- **Radio reception (`BridgeMesh`):** Subscribes to `#libretag` (`SHA-256("#libretag")[0:16]`), `data_type ∈ {0xFF4C, 0xFF6C}`. Direct radio access gives exact `route_type` (`flood`, `tflood`, `direct`, `tdirect`), `path` + `path_hash_size`, `transport_code`, `snr`, `rssi`.
- **Uplink (mesh → relays):**
  - 45 B reports and 141 B BLE packets → kind `4243` (`["y", hex(P[0:4])]`, `["expiration", now + 14 d]`, `content = base64(P)`), signed with a fresh ephemeral key per report (`lt_secp_libsecp256k1.c`).
  - Wait 0.3–0.8 s for direct or 1–2 hop with path (when no untimed command waits), else 2–5 s. Skip if already seen on `dedup_min_relays` relays.
  - Written to outbox on hearing; retried every 15 min → 30 min → 1 h until accepted or expired.
  - Kind `4245` receipt (`["route", "direct"]` or `["hops", "0"]`) published alongside kind `4243` for direct hearings only.
- **Downlink (relays → mesh):**
  - Subscribe `{"kinds":[4244],"since":now-48h}`, `{"kinds":[5],"#k":["4244"],"since":now-48h}`, `{"kinds":[24244],"since":now-60s}`.
  - Verify BIP-340 signature on every incoming 4244/5/24244 event.
  - Signed mailbox (`v=2`), anchors (5 `y` tags, `anchor_lead_s`), key lock against commitment `c`, late entries (`late_max_s = 40 s`), NIP-09 cancellation.
  - Send planner ported to `firmware/lt_core/lt_bridge_plan.c` and checked against `docs/vectors/quiet-mesh-v1.json` (`plan`, `acks`, `acks_routed`, `ack_entries`, `retry`, `transport`).
  - Near ACKs (100–600 ms jitter, on-air dedup), routed ACKs (2 s claim round, reversed path appended), timed entries (`at`, `via`, retries every 2 s to `at + 20 s`, miss notes), groups & done claims, fallback flood (`0xFF6C` after 12 s), blind LOST entries.
  - Hourly announcement (kind `38244`) signed by the bridge's persistent `nsec`, with configured `region` tags and `["radio", "up"|"down", "<since>"]`.
  - Own `#libretag` airtime budget (`0.1 %` sliding hour) and abuse limits (`lt_spam_*`, 120 ACKs/h, 30 rx/min, 10 rx/first-hop/min).

### 3.2 `#roadstr` (`0x0150`) — Roadbeacon / Roadstr (kinds 1315 & 1316)

New portable C module `firmware/lt_core/lt_road.c` + `lt_road.h`, tested on host against `road-events-v1.json` (valid, `decode_only`, `decode_invalid`, `encode_invalid`):

- **Uplink (mesh → relays, ON by default):**
  - Listens on `#roadstr` (`SHA-256("#roadstr")[0:16]`), `data_type = 0x0150`.
  - **`road.report` (kind 1315, `117 + N` B, `N ≤ 48`):** parses `flags`, `pubkey[32]`, `created_at` (BE32), `lat_e6` (BE i32), `lon_e6` (BE i32), `type` (u8), `maxspeed` (u8), `comment` (UTF-8, no control chars), `sig[64]`. Computes geohashes (`p = 4, 5, 6`), builds canonical NIP-01 serialization, computes SHA-256 `id`, verifies BIP-340 signature.
  - **`road.vote` (kind 1316, `134` B):** parses `flags`, `pubkey[32]`, `created_at`, `report_id[32]`, `status` (`0 = no_longer_there`, `1 = still_there`), `sig[64]`, verifies BIP-340 signature.
  - Checks `created_at ≤ now + 300 s`, max age (category lifetime for reports, 30 d for votes), deduplicates in ledger by `event_id`, rate-limits (60/min global, 6/min and 60/h per pubkey), publishes to all configured relays.
- **Downlink (relays → mesh, OFF by default):**
  - Enabled only when operator sets `road downlink on` AND configures a geofence (`geo set <lat> <lon> [radius_km]`, default 40 km).
  - Computes covering precision-4 geohashes for the geofence and subscribes `{"kinds":[1315,1316],"#g":[...],"since":now}`.
  - Strictly canonical encoder (`event → frame → event'` roundtrip check; rejects non-canonical coordinates, control chars, comment > 46 B).
  - Random hold 3–15 s; drops if `event_id` heard on radio during hold.
  - Rate limits: 20/h global, 4/author/h, 20 s minimum gap, separate non-LibreTag airtime budget (`0.1 %` sliding hour).

### 3.3 `#nostr` (`0xFF4E`) — Low-battery DMs (`dm4x.full`)

- **Uplink (ON by default):** Decodes `0x12` (`dm4x.full`, 165 B, NIP-04 + implicit 14 d NIP-40 expiration), verifies BIP-340 signature, publishes to configured relays. This ensures a LibreTag tracker's low-battery DM reaches its owner through any standalone hardware bridge without needing a device registry.
- **Phase 2 (deferred):** `dm4.ref` device registry, `note`/`generic`, fragmentation (`0x3E`), and NIP-65/10050 inbox relay lookup.

---

## 4. Configuration & USB Console Protocol

Configuration works identically over USB from the **LibreTag Android app** (USB-C OTG) and from the **Python CLI** (`host/src/libretag/console.py` / `nostrmesh`).

### Serial & framing

- **Port:** ESP32-S3 native USB-Serial/JTAG (`115200 8N1`, VID `0x303A`, PID `0x1001`).
- **Framing:** Same line-based protocol as the tracker (`cmd\r` → response lines, terminated by `OK ...` or `ERR ...`, or `END <count>` for multi-line lists).
- **Identification:** `status` prints `LIBRETAG BRIDGE <id16>` (instead of the tracker's `LIBRETAG ID <id16>`). The LibreTag Android app inspects this line on USB attach and opens the **Bridge setup** flow automatically.

### Command set

| Command | Effect / Output |
|---|---|
| `status` | Prints `LIBRETAG BRIDGE <id16>`, `fw <ver>`, `npub <hex>`, `wifi <connected\|disconnected\|unconfigured> ssid=<...> ip=<...> rssi=<...>`, `clock <synced\|unsynced> <unix>`, `relays <up>/<total>`, `radio <preset> <freq> <bw> <sf> <cr> tx=<dBm>`, `regions <r1,r2,...>`, `road uplink=<on\|off> downlink=<on\|off>`, `geo <lat,lon,km\|off>`, `uptime <s >` |
| `version` | Firmware version, ZephCore commit, board (`heltec_wifi_lora32_v43`) |
| `wifi scan` | Scans 2.4 GHz APs and prints `AP <rssi> <sec> <ssid>` lines, ending with `END <n>` (used by the Android app's Wi-Fi picker) |
| `wifi set <ssid> [psk]` | Saves credentials to `/lfs/bridge/config.bin` and triggers `zc_wifi_station_reconnect()`. Quote or escape spaces; `psk` omitted = open network. **PSK is write-only** (never printed back). |
| `wifi clear` | Clears saved Wi-Fi credentials |
| `relay list` | Prints `RELAY <idx> <state> <url>` lines + `END <n>` |
| `relay add <wss://...>` | Adds a relay (max 4; public `wss://` or LAN IP when `tls verify off`) |
| `relay del <idx>` | Removes a relay |
| `relay reset` | Restores default LibreTag relay set |
| `radio preset <sk\|cz\|eu\|...>` | Sets MeshCore radio parameters from `lt_region` table |
| `radio txpower <2..18>` | Sets SX1262 drive power in dBm (default 12 ≈ 22 dBm radiated) |
| `region set <r1> [r2 ...]` | Sets up to 8 flood scopes (narrowest first, e.g. `region set sk-ba sk-tt sk-zapad sk`) |
| `road uplink <on\|off>` | Toggle `#roadstr` mesh → relays (default `on`) |
| `road downlink <on\|off>` | Toggle `#roadstr` relays → mesh (default `off`) |
| `geo set <lat> <lon> [km]` | Set geofence for `#roadstr` downlink (default radius 40 km) |
| `geo clear` | Clear geofence (also disables `road downlink`) |
| `lt2 open <on\|off>` | Accept open (non-ACK) `#libretag` command entries (default `on`) |
| `dm4x <on\|off>` | Toggle `dm4x.full` low-battery DM uplink (default `on`) |
| `tls verify <on\|off>` | Toggle TLS certificate verification (default `on`) |
| `stats` | Prints bridge counters (`lt_rx_*`, `lt_tx_*`, `road_rx`, `road_tx`, `mailbox`, `outbox`, `airtime_*`, `relay_reconnects`) |
| `reboot` | Soft reboot |
| `factory-reset` | Wipes `/lfs/bridge/` (config, mailbox, outbox; regenerates bridge `nsec`) |
| `dfu` | Reboots into ESP32-S3 ROM USB download mode (for flashing without holding BOOT) |

### LibreTag Android app (USB-OTG setup flow)

1. User plugs the Heltec V4.3 into their phone via USB-C cable (OTG).
2. Android matches VID `0x303A` in `usb_device_filter.xml` and opens LibreTag.
3. App sends `status`, sees `LIBRETAG BRIDGE <id16>`, opens **Bridge setup**:
   - **Wi-Fi:** App runs `wifi scan`, shows a list of nearby networks (plus manual SSID entry), user enters password → `wifi set <ssid> <psk>`. App polls `status` until `wifi connected ip=...` and `relays N/M` turn green.
   - **Area & Radio:** User picks country/kraj (e.g. Slovakia → Bratislava) → app sends `radio preset sk` + `region set sk-ba sk-tt sk-zapad sk`.
   - **Channels:** Toggle for `#roadstr` uplink (on by default) and optional `#roadstr` downlink (uses phone's current location for `geo set` if enabled).
   - **Relays (advanced):** Defaults pre-filled; editable.
4. User unplugs from phone and plugs Heltec V4.3 into any USB-C wall charger near a window.

### Python CLI utility

Extend `host/src/libretag/console.py` (`TAG_VIDS |= {0x303A}`) and add `nostrmesh hw` subcommands:

- `uv run nostrmesh hw status [--port ...]`
- `uv run nostrmesh hw wifi <ssid> [psk]` (or interactive prompt for PSK so it stays out of shell history)
- `uv run nostrmesh hw setup --preset sk --regions sk-ba,sk-tt,sk-zapad,sk [--road-downlink 48.70,21.25,40]`
- `uv run nostrmesh hw stats`

---

## 5. OLED Display & Physical Button

The Heltec V4.3 has a built-in SSD1306 128×64 OLED and a user button (GPIO0). To prevent OLED burn-in on an always-on bridge, the screen dims/sleeps after 5 minutes and wakes for 60 s on a button press or an error state.

- **Page 1 (Status):** Wi-Fi SSID/IP (or `NO WIFI`), `WSS 2/3`, Radio `SK 869.618`, Regions `sk-ba,sk`.
- **Page 2 (Counters):** `LT2 rx/tx`, `ACKs`, `Road rx/tx`, `Mbox / Outbox`, `Airtime %`.
- **Page 3 (Identity):** Bridge `id16`, short `npub`, firmware version, uptime.
- **Short press:** wake / next page. **Long press (5 s):** reboot.

---

## 6. Phased Implementation Plan

1. **Phase 1 — Portable C core (`firmware/lt_core/`):**
   - `lt_road.c/.h` (`0x0150` decode/encode + geohash) tested against `road-events-v1.json`.
   - `lt_bridge_plan.c/.h` (`quietmesh.plan`, routed ACK builder, transport scope match) tested against `docs/vectors/quiet-mesh-v1.json`.
   - `lt_nostr_json.c/.h` (canonical NIP-01 event serialization, `EVENT`/`REQ`/`OK` framing, `dm4x.full` decode).
2. **Phase 2 — ZephCore role & networking (`heltec_wifi_lora32_v43`):**
   - `boards/common/nostr_bridge.conf`, `src/main_bridge.cpp`, USB CLI (`status`, `wifi scan/set`, `relay`, `radio`, `region`, `reboot`), `ZephyrWiFiStation` + SNTP, `nostr_pool.cpp` (3× `wss://` with embedded CA roots in PSRAM), OLED status page.
   - Bench check on Heltec V4.3: connects to Wi-Fi, syncs SNTP, holds 3 `wss://` relays for 24 h with zero heap leak.
3. **Phase 3 — Uplink (`#libretag` + `#roadstr` + `dm4x.full`):**
   - `BridgeMesh` RX for `#libretag` (`0xFF4C`/`0xFF6C`), `#roadstr` (`0x0150`), `#nostr` (`0xFF4E`), ledger dedup, outbox persistence, kind `4243` + `4245` + `1315`/`1316` + `4` publishing.
   - Bench check: Wio Tracker L1 sends a zero-hop report → Heltec V4.3 publishes kind `4243` + `4245` within 1 s; Roadbeacon test frame → kind `1315` published.
4. **Phase 4 — Downlink (Quiet Mesh + `#roadstr`):**
   - Kind `4244` signed mailbox, anchors, locks, NIP-09 cancels, near & routed ACKs, timed commands, claim rounds (`24244`), `0xFF6C` fallbacks, hourly `38244` announcement, `#roadstr` geofenced downlink.
   - Bench check: full Quiet Mesh walk test against the Heltec V4.3 instead of the Python bridge.
5. **Phase 5 — UX & distribution:**
   - Android LibreTag app USB Bridge Setup screen (`0x303A` filter + `wifi scan` picker).
   - `nostrmesh hw` CLI commands.
   - Optional Wi-Fi OTA (`wifi_ota.conf`) for field updates.
