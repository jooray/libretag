# Changelog

LibreTag has four parts with their own version numbers. The first public release is a preview of all of them at once. The development history before it is not public; the main steps are summarised below. Details per version: `firmware/README.md` for the firmware, `docs/release-notes/` for each component.

## 0.20.0 (2027-01-02): tracker firmware 0.13.0 on ZephCore 1.19.2

| Part | Version |
|---|---|
| Android app (with the in-app bridge) | 0.20.0 (bundles tracker firmware 0.13.0) |
| Tracker firmware | 0.13.0 on all boards |
| Standalone Heltec bridge | 0.20.0 (before: 0.18.0) |
| Nostr bridge app for Android | 0.8.2 |
| Python host and bridge | 0.9.2 |
| Web app | 0.8.2, unchanged |

- **Firmware base.** ZephCore 1.19.2 (138 commits, Zephyr `96283452d1fb`). No change of the protocol, the keys or the storage layout. The radio drivers upstream rest in standby; the `rx_off` patches put SX126x, LR11xx and LR20xx to sleep as before. Details: `firmware/README.md`.
- **Standalone Heltec bridge.** The first image with patch 0098: the command fixes of 0.19.0. A frame the radio did not send is retried by the bridge only, with its checks. Free DRAM of the V3 is 6116 B (0.18.0: 9356 B).
- **Android.** Both apps: compileSdk and targetSdk 36, AGP 8.13.2, Gradle 8.14.6.
- **Python console.** Opening the port no longer resets an ESP32 board (pull request #1 by mazhead).

Release notes: `docs/release-notes/app-0.20.0.md`.

## 0.19.1 (2026-12-24): tracker firmware 0.12.1

| Part | Version |
|---|---|
| Android app (with the in-app bridge) | 0.19.1 (bundles tracker firmware 0.12.1) |
| Web app | 0.8.2 |
| Tracker firmware | 0.12.1 on all boards (patches 0095 to 0097) |
| everything else | as in 0.19.0; bridge patch 0098 is still in the source only |

- **Tracker firmware 0.12.1.** `unpair` erases the field log, zones, known devices and the last position before the console unlocks. The log keeps the newest records when a segment is damaged. Fixes for the key page, the TX retry and commands sent after a lost answer. PROTOCOL.md 2, 2.6, 3.1, 3.2 and 6.
- **ThinkNode M3 and MeshTracker X1.** M3: battery divider corrected (it read about 14 % too high), GPS supply off between searches, buzzer supply. Both: a late radio interrupt no longer wakes a sleeping radio.
- **Hardware state.** Only the Wio Tracker L1 ran 0.12.1 before the release (updated from 0.11.3 over USB; receiving over LoRa not confirmed, no repeater was in range). X1, M3 and Heltec V3 are built and simulated, `unpair` is simulated only.
- **Android, firmware per board.** `BundledFirmware.latestFor(board)`: Service, Add tag, the update screen, diagnostics and the Why card offer the version bundled for the tag's own board. Before, one version stood for all boards; all of them are on 0.12.1 now. A Heltec image older than the source gets its version from `dist/VERSION_TRACKER_<board>`. The web app shows no firmware offers, the host and the bridges do not flash tags: nothing to change there.
- **Slovak wording.** One word each on the website, in the web app and in the Android app: "tag" and "repeater" (before: "lokátor" in the apps, "opakovač" on the website). The bridge apps have no Slovak texts of their own; Czech keeps "lokátor".
- **TLA+ models** follow the command protocol of 0.19.0 (`formal/tla/README.md`).

Release notes: `docs/release-notes/app-0.19.1.md`.

## 0.19.0 (2026-12-24): fewer missed reports and alerts, safer keys

| Part | Version |
|---|---|
| Android app (with the in-app bridge) | 0.19.0 (bundles tracker firmware 0.12.0, unchanged) |
| Web app | 0.8.1 |
| Nostr bridge app for Android | 0.8.1 |
| Python host and bridge | 0.9.1 |
| Tracker firmware, Heltec bridge image | unchanged; patches 0095 to 0098 are in the source, built and simulated, not yet run on hardware |

A review of all parts against PROTOCOL.md, the Lean proofs and the TLA+ models. No wire change.

- **Android, alerts.** A setting that still waits for the cable and a single report with an odd time no longer hold back the silent alert: only a live report of an own tag judges the phone's clock. After a missed report the wake-ups go on for 48 h, at least 15 minutes apart.
- **Android, keys.** A new key keeps the tag's history; pairing, "New key" and unpairing survive a rotation, and the key is stored before the tag is locked. A phone removed from the known devices leaves the tag. A share link of a later epoch finds the tag it belongs to. A tag list the app cannot read is kept as `trackers.bad` and never overwritten.
- **Android, transport.** Relays are paged one by one, a stopped Heltec update can go on, Bluetooth scans start again after Bluetooth was off.
- **Android, screens.** "While my devices are near" crashed without a cable since 0.10.0 (the page rendered before both console helpers existed). Lost and a guard alarm keep their own plate (`Diagnosis.onPlate`; the web app's `causeText` too), the cause is on the Why card. A quiet stretch that began before midnight shows its last report (`Timeline.shown`). The place editor has a fixed footer, lies beside the map in landscape and keeps its draft over a rotation. Rows, headers and touch targets fit German at a font scale of 1.5. Labels stay in the visible part of the map, the OpenStreetMap credit is shown.
- **Web app.** The live subscription sent an array as a filter, which relays refuse, so reports arrived only when the page asked. Two tabs merge what they store and sign out together. A cancelled command is deleted on every relay, also on one that was offline. A tag added by its key stays in the backup. Late reports of a bridge are shown. New: Czech, German, Spanish and Dutch.
- **Bridges (Python, both Android bridges, ZephCore patch 0098).** A "command sent" note from a key the bridge knows only by announcement delays a send (8 or 12 s) and no longer ends it; only the bridge's own radio confirms it. The newest command of a key is checked again just before the radio, so a replaced one never goes out after its replacement. A refused command keeps its report open. A relay that refuses queries blocks nothing. The phone's own node sends commands without a relay. PROTOCOL.md 2.6, 4 and 4.1.
- **Tag firmware, not released (patches 0095 to 0097).** `unpair` erases the field log, zones, known devices and the last position before the console unlocks. The log keeps the newest records when a segment is damaged. ThinkNode M3: battery divider corrected (it read about 14 % too high) and the GPS supply is really switched off.
- **Lean proofs.** Late reports, the confirm step, mailbox slots in flight and the claim round rule for unknown bridges, with vectors checked at build time.

Release notes: `docs/release-notes/app-0.19.0.md`.

## 0.18.5 (2026-12-22): the tag you tap is the tag you see on a large screen

Only the Android app (0.18.5); everything else as in 0.18.4.

- **List and detail side by side** (unfolded phone, tablet): a tap in the list changed only the lower part of the detail. The header, the map and the highlighted row stayed on the previous tag until the next refresh, up to 30 seconds. `MainActivity.open` set `selected` before it moved the pager, so `onPageSelected` saw no change; both paths now call `onTagSwitched`. Swiping and the arrows were right before.
- The PWA draws the list, header and map together from the route and needed nothing. The Python host, the bridges and the firmware have no such screen.

Release notes: `docs/release-notes/app-0.18.5.md`.

## 0.18.4 (2026-12-22): you choose when a silent tag notifies you

Only the Android app (0.18.4); everything else as in 0.18.3.

- **Silence and its notification are two things.** The app shows a silent tag as early as before. The notification waits until `AlertPrefs.silentAfterH` (0, 12, 24, 72 or 168 h, per tag, 72 by default) passed since the last report (`SilentNotify.dueAt`; the wake-up alarm uses the same time). A guarded tag does not wait. The value is in the key backup as `alerts.silent_after_h`.
- **Own channel without sound** (`silent`), so muting it keeps the guard alarm. A guarded tag's silence stays on the alerts channel.
- **"Heard but does not get the answers"** is shown in the app only; the notification could repeat with every report.
- The PWA has no notifications and keeps unknown backup fields; the Python host, the bridges and the firmware needed nothing.

Release notes: `docs/release-notes/app-0.18.4.md`.

## 0.18.3 (2026-12-21): no false "no answers" warning, the ThinkNode M3

| Part | Version |
|---|---|
| Android app | 0.18.3 (bundles tracker firmware 0.12.0, now also for the ThinkNode M3) |
| Tracker firmware | 0.12.0, new build for the Elecrow ThinkNode M3 (patch 0094); the other boards unchanged |
| everything else | as in 0.18.0 |

- **Another controller's ACK.** A second controller (the web app, a control share) that ACKs the same report first gets its entry sent, and the bridge's "ack sent" note names that entry. The app counted its own ACK as unanswered and warned "heard but gets no answers" after two reports. A foreign note for the report of the app's last ACK now marks it answered (`AckRec.foreignNoteAt`). Only the Android app has this warning; the PWA, the Python host and the bridges needed nothing.
- **ThinkNode M3 (nRF52840, LR1110).** ZephCore's `thinknode_m3` board builds the tracker unchanged. Patch 0094 puts the LR1110 to warm sleep when a reception is cancelled (it stayed in receive before, as the X1's LR20xx did until patch 0084) and turns the power LED off in the tracker role through a board `tracker.overlay`. Its bootloader carries S140 6.1.1, so the application starts at 0x26000; `dfu.py` and the app check the layout per board (`libretag.json` `app_start`), the app knows the M3 bootloader (`239a:00da`), bundles its package and no longer takes Meshtastic on the M3 (`239a:4405`) for a bootloader. Bench: boots, GPS NMEA, repeaters answer, about 8 to 11 dB weaker than a Wio at the same desk; `dfu serial` and an update with the keys kept. Not measured yet: GPS fix, sleep current, range.

Release notes: `docs/release-notes/app-0.18.3.md`.

## 0.18.2 (2026-12-21): bridge regions for Austria, Germany and the Netherlands

Only the Android app (0.18.2); everything else as in 0.18.0.

- **Länder and provinces.** The bridge's area picker now has the subregions the tracker firmware floods in first (`lt_subregion_grid.c`): Austria's 9 Bundesländer with the macro-regions `at-ost`, `at-sued`, `at-west`, Germany's 16 Länder and the Netherlands' 12 provinces, each with its neighbours. 0.18.1 offered only the country scope there, so a bridge missed a tag's narrowest level. The scope names are checked against the firmware's tables.
- **Border level per Land.** Same-radio neighbours now come from the Land or Bundesland: Vorarlberg and Tirol (DE, CH), Salzburg and Oberösterreich (DE); Baden-Württemberg (CH, AT), Bayern (AT), Mecklenburg-Vorpommern, Brandenburg and Sachsen (PL).

Release notes: `docs/release-notes/app-0.18.2.md`.

## 0.18.1 (2026-12-21): set up a Heltec bridge from the app

| Part | Version |
|---|---|
| Android app | 0.18.1 (bundles tracker firmware 0.12.0 and, new, the Heltec V3 bridge image of 0.18.0) |
| everything else | as in 0.18.0 |

- **Bridge screen.** The app recognises a standalone bridge by `LIBRETAG BRIDGE <id>` in `status` and opens a screen of its own: online state, Wi-Fi, relays up, clock, radio, regions, firmware, uptime, the bridge's npub. It reads `status` every 5 s while shown. The USB filter now also opens the app for a CP2102 (Heltec V3) and Espressif's own USB (Heltec V4.3).
- **Wi-Fi.** `wifi scan` (the strongest entry per network), then `wifi set` with the password; the app waits up to 30 s for Wi-Fi and a relay. "Forget Wi-Fi" sends `wifi clear`. A quotation mark in the name or password is refused, because the firmware's tokens cannot carry one.
- **Area and radio.** Country, then kraj: `radio preset` and `region set` with the kraj, its neighbouring kraje, the Slovak macro-region and the country (at most 8). Countries the firmware knows: SK, CZ, HU, AT (EU narrow), DE, PL, CH, NL. Near a border with a country on the same radio (SK and HU; AT, DE, PL, CH) the bridge can add the neighbour's scope after its own, the tag's border level (PROTOCOL.md 2.7).
- **Relays, counters, restart:** `relay list/add/del/reset`, `stats`, `reboot`.
- **Bridge firmware from the app.** A Heltec V3 with other firmware asks "bridge or tag"; the bridge image (`dist/libretag-bridge-<board>.bin`, pinned by SHA-256) goes over the CP2102 with the ROM loader the tag image uses. The bridge prints ZephCore's version, so the app checks the written image by MD5 and the board's `LIBRETAG BRIDGE` answer. The V4.3 (USB-JTAG) cannot be flashed from the app yet.
- Tag paths are unchanged: the bridge check comes before the tag probe, and a tag update clears the bridge mode. No protocol or bridge change; the PWA has no USB.

Release notes: `docs/release-notes/app-0.18.1.md`.

## 0.18.0 (2026-12-21): commands run in order, bridges say what they sent

Update the apps before the tags. A 0.12.0 tag refuses a command number an old app picked about half of the time; new apps work with 0.11.x tags as before.

| Part | Version |
|---|---|
| Tracker firmware | 0.12.0 (ZephCore patches 0084, 0086, 0088, 0090) |
| Android app | 0.18.0 (bundles firmware 0.12.0 and the in-app bridge) |
| Web app | 0.7.0 |
| Android bridge | 0.8.0 |
| Python bridge | 0.9.0 |
| ZephCore bridge node | patches 0085, 0087, 0089, 0091, 0092, 0093 |

- **Commands run only in order.** The tag executes a command only when its `cmd_seq` is newer than the last one it ran. Reports carry two more fingerprint bytes (44, 45). The apps confirm a command by the number and the fingerprint; when another device's command reached the tag first, the app sends its own once more and tells the owner if that one loses too.
- **"Not sure it ran."** An app sends a superseded command again by itself only when it saw every report since the command was queued. If a report is missing, that report may have carried the command's answer, so the app says the command may or may not have run and offers "Send again".
- **Tags on 0.11.x.** When the tag may still run an older command after a newer one, a replacement waits (at most 15 s) until the relays have answered the old command's deletions. A bridge then has the deletions before it can send the new command. Nothing on the wire changes; PROTOCOL.md 3 states the limit that remains.
- **"Sent" means sent.** A bridge's claim now shows as "a bridge is sending it". The command counts as sent after the bridge's "command sent" note, published once its radio took the frame. If the winning bridge sends no note within 4 s, the runner-up sends the command. The Python bridge marks a report answered only after the frame went out.
- **Deletions are checked.** After a start, and whenever its deletion memory overflowed, a bridge asks the relays whether an entry was deleted before it sends it. The ZephCore node asks for every command. The owner's deletion, or a relay copy of the tag's answer, also stops a pending fallback flood.
- **Newest entry wins.** Of one key's entries for the same report a bridge sends the newest.
- **The previous grid stays after an ACK too.** When an ACK moves the tag's schedule, the old grid keeps listening for 3 slots, so a second controller that missed the report can still reach the tag. An app that sees another controller's ACK for a report it does not have shows no exact time until that report arrives.
- **Any send counts for the answer wait.** A report that may be the tag's answer waits 8 s for the owner's deletion after any known send of the group: untimed, timed, fallback, or another bridge's "command sent" note. After a restart, an entry created before the start waits too. A done claim from a known bridge closes the group even if this bridge never sent it.
- **The tag's link bits decide.** The apps take the tag's link state from its next report, not from the bridges' notes. When one report got both a near and a routed answer, the next commands go both ways with the routed path, and two bridges routing over the same path are both named.
- **Unknown commands are answered.** A 0.12.0 tag takes a command it does not know, acknowledges it and says it did not run it (report byte 43 bit 6). The bridges stop sending it, and the app says the tag does not support it. Before, it went out at every report until its entries expired.
- **The ZephCore bridge node claims commands too.** It runs the same claim round as the other bridges (with the hearing proof, the runner-up takeover after 4 s) and publishes the "command sent" note once its radio sent the frame.
- **No takeover while the winner waits.** When the runner-up knows that the group already went out for another report, the winning bridge may be in its 8 s answer wait. The runner-up then decides 4 s after that wait, so the retry is not sent twice.
- **A note counts whenever it came.** Bridges keep "command sent" notes for entries they do not hold yet. An entry that reaches a second bridge after the first one sent it is not sent again.
- **Heltec V3 bridge node:** about 10 KB more DRAM (AES tables in ROM, no GNSS driver in the bridge build); 9.3 KB stay free with the claim round and the note memory.
- **Heltec V3 bridge image builds from a clean tree.** Its mbedTLS heap is 80 KB on boards without PSRAM and 96 KB with it, set in ZephCore's Kconfig (patch 0093). Every V3 bridge release so far ran with 80 KB, which came from the state of one build directory; a clean build took the 96 KB from `nostr_bridge.conf` and did not fit.
- **MeshTracker X1 battery.** The LR20xx radio driver now puts the chip to sleep when a reception is cancelled (patch 0084). Before, the X1 stayed in receive between reports and emptied its 1100 mAh battery in about 3 days, even in Idle. On a test X1 over 38 hours on battery, the voltage now falls more than 6 times slower. The Wio Tracker L1 was not affected.
- **Android: "No tag yet?"** The empty home screen and the Add tag wizard link to the Hardware section of the website (in the app's language), which lists the supported Seeed boards with the project's affiliate links and their disclosure. The app itself carries no shop link (`support/TagShop.kt`).

Release notes: `docs/release-notes/app-0.18.0.md`.

## 0.17.6 (2026-12-15): no second command for the tag's answer

| Part | Version |
|---|---|
| Tracker firmware | 0.11.4 (ZephCore patch 0083) |
| Android app | 0.17.6 (bundles firmware 0.11.4 and the in-app bridge with the new rule) |
| Android bridge | 0.7.2 |
| Python bridge | 0.8.3 |
| ZephCore bridge node | patch 0083 |
| Web app | unchanged (0.6.4): it publishes the entries and deletes them once the tag confirms, as before |

- **Bridges: no second command for the tag's answer.** A bridge that sent a group's command for one report waits 8 s before sending the group's entry for another report. If the tag executed the command, that report carries CMD_ACK, the owner's app deletes the remaining entries and the bridge sends nothing. Without a deletion it sends as before, so a command that did not arrive is never dropped. Seen in the field twice: a bridge sent the command again for the tag's answer, and the tag acknowledged the repeat with one more report. A first draft used a time limit (a report within 110 s of the last one is the answer). The Lean model (`formal/lean`, section 8) shows a regular report can follow the one before by about 60 s, so that rule could drop a needed retry.
- **Tracker: a repeated command in the window of a report that already acknowledged it sends no new report.** Lost and Track answer after the GPS search, so the 0.10.6 rule ("already answered in this wake-up") did not apply to them. CMD_ACK stays on the next reports.
- **Heltec V3 bridge node:** the `diag` ring holds 10 lines instead of 11 to stay within DRAM.

## 0.17.5 (2026-12-12): Track for days, honest command times

| Part | Version |
|---|---|
| Android app | 0.17.5 (bundles firmware 0.11.3) |
| Web app | 0.6.4 |
| Tracker firmware, Android bridge, Python bridge, ZephCore bridge node | unchanged (0.11.3, 0.7.1, 0.8.2, patch 0082): nothing on the wire changed |

- **Track: custom duration.** A "Custom…" choice after 24 h: a number and hours or days, up to 45 days (`duration_min` is u16; the firmware takes any value). A clock time a week or more ahead shows the date.
- **Command time never in the past.** Within the 30 min grace before a report counts as missed, the expected time has passed; the command line now rolls it forward by whole report periods (`Status.nextChance`, `nextChance` in `status.js`). The plate still says the report is late. Tag settings use the same time.
- **Android: node-off deadline.** "Your MeshCore node is off · wider mesh by …" is dropped once that time passed without a report (`QuietPlan.nodeOffBy`).
- **Field result:** a bridge 7 repeaters away flooded a Track command in scope `sk` 3.8 s after hearing the report; the tag confirmed it in the next report. Known waste, left for the next bridge version: the bridge also sent the command for report `n + 1` (the answer), and the tag answered that repeat with one more report.

## 0.17.4 (2026-12-10): tracker firmware 0.11.3, copy 10 waits for a free channel

| Part | Version |
|---|---|
| Tracker firmware | 0.11.3 |
| Android app | 0.17.4 (bundles firmware 0.11.3, nothing else changed) |
| Android bridge, Python bridge, web app, ZephCore bridge node | unchanged (0.7.1, 0.8.2, 0.6.3, patch 0081): the wire format and the protocol are the same |

- **Copy 10 and listen-before-talk:** when the channel is busy as copy 10 is due, the listen window stays open until copy 10 goes out or the tag gives up after 30 tries. Before, the window closed after about 5 s and the copy was lost. An unscoped copy 10 that never went on air no longer uses up the once-a-day unscoped allowance (ZephCore patch 0082).

## 0.17.3 (2026-12-10): tracker firmware 0.11.2, a ladder that remembers what worked

| Part | Version |
|---|---|
| Tracker firmware | 0.11.2 |
| Android app | 0.17.3 (bundles firmware 0.11.2; reads `hops` on "ack sent" notes) |
| Android bridge ("Nostr bridge") | 0.7.1 (routed ACKs over 3 repeaters, fast publish, reply scope) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.8.2 (the same bridge changes; the ladder and `scale_ms` reference) |
| Web app | 0.6.3 (ignores ACK claims for "command sent", sibling ACKs for copy 10, "ack sent" note settling) |
| ZephCore bridge node | patch 0081 (claim round, claims, ACK budget, reply scope) |

- **Scope ladder** (PROTOCOL 2.7): a level that got an ACK or a command is proven and survives one unanswered flood without copy 10. After 24 h it probes one level narrower; a failed probe sends copy 10 at the proven level and the next probe waits twice as long (up to 7 days). Evidence at an already proven level keeps the probe clock (probes at 24 h, 48 h, 96 h, 7 days). Two climbs in a row from the narrowest level that go round unanswered make the ladder quiet: no copy 10 except in LOST. Unscoped is only ever copy 10, at most once in 24 h minus 10 min; after a clean boot that allowance is free, after a reset loop it counts as spent. An answer that cannot be attributed to copy 0 counts as delivered but proves no level. Time no longer resets the ladder. This replaces the 0.11.1 reset 24 h after widening, which a 24 h heartbeat hit before every flood.
- **Copy 10 wait scales with the preset:** 12 s from the end of copy 0 on SF7/62.5/CR5, 23.5 s on SF8/62.5/CR8, at most 24 s. The decision point after a hello scales the same way.
- **Routed ACKs over 3 repeaters** (15 to 23 B). Such an ACK is evidence for the ladder only: the tag stores no path, keeps flooding and leaves the no-fix backoff unchanged. Copy 11 and commands along a path stay at 2 repeaters; a command for a tag farther away goes as a flood. Bridges publish a report heard over 1 to 3 hops after 0.3 to 0.8 s (4 or more hops: 2 to 5 s).
- **"Ack sent" note** for a routed ACK carries `["hops", n]`, and `["via", x]` only when `n` is at most 2. The Android app treats a note with more than 2 hops as evidence only: no routed bridge or `via`, the link stays FAR, and no "heard but does not get the answers" notice.
- **Reply scope for a DIRECT copy 11:** a bridge's flood or fallback flood for it uses the scope of the flood its path was learned from, stored with the path (Python, Android and Heltec bridges).
- **Heltec bridge node:** the 2 s claim round only for the first live routed ACK of a flood copy (not for timed ACKs or DIRECT arrivals), with `["y"]`, `["hops"]` and `["a", "1"]` claims (no proof) and the same yield rule as the other bridges; the runner-up takes over after 3 s; the budget slot is reserved before the round and charged when the ACK is on air (120 an hour); an ACK that did not go on air releases its entry. All three bridges (Python, Android, Heltec) also let a DIRECT copy 11 answered along an earlier flood's path take that path and scope.
- **Same-radio borders:** the one copy keeps the own country's region instead of going unscoped (Basel and Genève send `ch`, Komárno `sk`), and the neighbour's region is a ladder level after the home ones (Chiasso: `ch`, then unscoped).
- **Country map:** the coast spills about 5 km into the sea (it spilled about 17 km), and a sea cell an island's outline crosses belongs to that island's country. Borkum, Juist and Helgoland now plan on the German radio. Near a border on the same radio a tag keeps its country while that country is within 1.5 km, so GPS noise at a grid edge no longer flips the region.
- **GNSS indoors:** a search whose GSV lists show no satellite with an SNR ends after 25 s instead of 90 s, in IDLE only. Never twice in a row, never on a forced report or after a failed check, on the first fix after boot, in the first search of a new mode, after a fix, or when the last full search was a day ago.
- **Web app:** `isAckClaim` makes it ignore `["a", "1"]` claims when it watches for "command sent"; `siblingAckPlan` publishes a sibling ACK entry for copy 10; an "ack sent" note settles the ACK by `e`. It still parses no routed ACKs and sets no path from a note.

## 0.17.2: tracker firmware 0.11.1, flood regions in six more countries

| Part | Version |
|---|---|
| Tracker firmware | 0.11.1 |
| Android app | 0.17.2 (bundles firmware 0.11.1) |
| Android bridge ("Nostr bridge") | 0.7.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.8.1 (the ladder reference follows the firmware; the bridge is unchanged) |
| Web app | 0.6.2 (unchanged) |
| ZephCore bridge node | patch 0075 (unchanged) |

- **Ladder evidence is an ACK or a command** (PROTOCOL 2.7): a heard repeat no longer keeps the flood level. The scoped levels cycle, unscoped is used at most once in 24 h in every mode, copy 10 waits 12 s, a routed ACK keeps the level, and a near ACK, an area change or 24 h after widening reset it. R29 still counts a repeat.
- **Country regions** `at`, `de`, `nl`, `hu`, `ch`, `pl`, and sub-region rasters for the Austrian Bundesländer (with `at-ost/sued/west`), the German Länder and the Dutch provinces (geoBoundaries ADM1). Raster index 5 bits.
- **Phase watchdog** starts fresh at every wake-up; a listen-only wake-up after a check is no longer cut after 5 s as a stall.
- Formal model: ladder scenarios S22 to S27 and conformance with the Python reference; Lean section 5 proves the ladder reaches every level and that repeat evidence can get stuck.
- Bridges need nothing: they answer in the scope of the report they heard and never look up a region. The apps need nothing: they show the level index, not region names.

Release notes: `docs/release-notes/app-0.17.2.md`.

## 0.17.1: install LibreTag from the phone, sync after sleep

| Part | Version |
|---|---|
| Tracker firmware | 0.11.0 (unchanged) |
| Android app | 0.17.1 |
| Android bridge ("Nostr bridge") | 0.7.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.8.0 (unchanged) |
| Web app | 0.6.2 |
| ZephCore bridge node | patch 0075 (unchanged) |

- **Install from the phone:** the Add tag wizard installs LibreTag on a Wio Tracker L1 or MeshTracker X1 with other firmware (1200 baud touch into the bootloader, then the bundled serial DFU) and on a Heltec WiFi LoRa 32 V3 (ESP32 ROM loader over the CP2102, deflated write at 0x0, MD5 check). Service updates Heltec tags the same way. Images are bundled and pinned by SHA-256.
- **Report sync needs a real answer:** a catch-up moves the sync mark (web `syncedTo`, Android `reportSyncAt`) only when at least one relay sent EOSE for every page. nostr-tools fires `oneose` on its own timer too, so the web app now queries each relay itself. A relay that counts as connected but stays silent is closed and reconnected (web) or freshened (Android). A live report no longer moves the web app's mark.
- Bridges need nothing: they publish reports and do not page a report backlog with a sync mark.

Release notes: `docs/release-notes/app-0.17.1.md`.

## 0.17.0: LT3 wire format

| Part | Version |
|---|---|
| Tracker firmware | 0.11.0 |
| Android app | 0.17.0 |
| Android bridge ("Nostr bridge") | 0.7.0 |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.8.0 |
| Web app | 0.6.0 |
| ZephCore bridge node | patch 0075 |

A breaking release: every part has to be updated together. Paired tags keep their keys across the firmware update.

- **LT3 reports:** 61 B on air (four AES blocks), an 8 B MAC and a 4 B mailbox key commitment. History records (58 B), Wi-Fi packets (45 B) and Bluetooth packets (141 B) each have their own length. All wire labels are `LT3-*`; the root key labels stay, so keys and backups carry over.
- **Exact state in every report:** `anchor_delta`, the tag's `sched_cfg`, `SCHED_MISMATCH`, `MUST_FLOOD`, link, remaining hold, check time and flood budget. The apps take the schedule from `anchor_delta` instead of guessing from gaps, and sync interval, check time and hold from the report.
- **Commands:** the full 8-bit `cmd_seq` and a 1 B `cmd_fp` confirm a command; the tag deduplicates on both.
- **`KEEP_ANCHOR` without a firmware gate;** the tag predicts the app's rule when it announces its next report.
- **Bluetooth console:** console advert `0x35` with a reason and, after a wake request, bound to the phone's salt; wake advert `0x36` with an operation byte.
- **Nostr:** kinds 4244 and 38244 carry and require `["v", "3"]`. Bridges forward 61, 45 and 141 B packets and lock keys, send receipts and detect answers only for reports.
- **Formal model and proofs (`formal/`):** 21 scenarios, 512 fault histories and the Lean theorem `lt3_schedule_sound` (0 `sorry`). The model found three app gaps, fixed in the Android app and the web app: a report with `MUST_FLOOD` becomes the schedule candidate, the exact schedule is hidden once the announced report is half an interval overdue, and a second phone's ACK note makes the report a candidate.
- **No backward compatibility code:** bridges start with a fresh ledger or state, the Python bridge refuses retired config keys, old migrations and version branches are gone. The tracker keeps its state migrations, so pairing survives.

Release notes: `docs/release-notes/app-0.17.0.md`.

## 0.16.4: KEEP_ANCHOR bit, formal protocol verification, and cross-implementation parity

| Part | Version |
|---|---|
| Tracker firmware | 0.10.7 |
| Android app | 0.16.4 |
| Android bridge ("Nostr bridge") | 0.6.2 |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.2 |
| Web app | 0.5.5 |
| ZephCore bridge node | patch 0069 |

- **Formal verification suite (`formal/`):** added an adversarial Python state-machine model checker (13 scenarios plus 256 exhaustive fault histories) and Lean 4 machine-checked proofs (11 theorems, 0 `sorry`) covering the 24 h IDLE flood budget, steady-state NEAR zero floods, schedule honesty, bridge command lifecycle (P1.1 to P1.4), and Heltec priority eviction.
- **`KEEP_ANCHOR` ACK bit (`0x40`, firmware 0.10.7, patch 0070):** live ACKs for routine hellos on tags running 0.10.7+ set bit 6 so the tag keeps its valid schedule anchor without candidate churn (refreshed every 12 h, well inside the 25 h bridge `via` window). Inverted polarity (`0` = legacy re-anchor) preserves full wire compatibility with 0.10.0 to 0.10.6 tags. Bridges treat `Pa` as opaque and need no change for `KEEP_ANCHOR`.
- **Honest schedule display and BLE silence guard (Android app & PWA):** both clients hide slot times ("schedule not known") whenever unconfirmed candidate grids exist or after gaps of two or more unseen reports, while keeping all grids for sends. Android classifies fresh requested BLE console adverts as `WITH_YOU` and cancels active silent alerts immediately. Blind `LOST` entries include `via` and stay under 25 h; timed ACKs respect the 25 h cap. PWA adds `silentAt` parity (NEAR hold, ROUTED, view-only), `modeUntil` expiry fallback, `dueInGap` hold parity, `anchorOnConfirmed` settling, and untimed republish lifetime capping.
- **Bridge fixes (Android bridge 0.6.2, Python bridge 0.7.2, Heltec ZephCore bridge patch 0069):** Android bridge removes the unauthenticated legacy branch in `onDoneClaim`, authenticates `"ack"` notes from known peers or announced bridges, tightens `hops` claim freshness to 30 s, and caps anchor TTL at 51 h. Python bridge checks future `created_at` before capping anchor TTL at 51 h. Heltec ZephCore bridge adds multi-`via` (up to 3), priority FIFO mailbox eviction protecting locked authors, P2.11 `[-60 s, +25 h]` plausibility checks, ACK-before-command (+300 ms) delay threading across zero-hop, path, and flood routes, multi-`e` NIP-09 deletion, and non-PSRAM `DEDUP_CAP` tuning (DRAM 99.85 %).

Release notes: `docs/release-notes/app-0.16.4.md`.

## 0.16.3: USB history timestamps and direct USB console commands

| Part | Version |
|---|---|
| Android app | 0.16.3 |
| Everything else | unchanged (Android bridge 0.6.1, Python bridge 0.7.1, web app 0.5.4, tracker firmware 0.10.6) |

- **No false silence after USB history sync:** when merging history records read over USB, `fixTime` is now used as `receivedAt` only when `HAS_FIX` is set (without a fix, `fixTime` carries the stale timestamp of the previous GPS fix). Records without a fresh fix interpolate their time from neighbouring counters, and already stored stale USB records are repaired automatically on launch.
- **Instant commands over USB cable:** when a tag is connected over the USB (or BLE) console, **Track**, **Normal** (`idle`), and **Beep** (`buzz`) execute directly on the console instead of waiting for the next radio check slot, with automatic fallback to mesh/mailbox if the console command fails.

Release notes: `docs/release-notes/app-0.16.3.md`.

## 0.16.2: anchors follow bridges, command lifecycle and bridge reliability fixes

| Part | Version |
|---|---|
| Android app | 0.16.2 |
| Android bridge ("Nostr bridge") | 0.6.1 |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.1 |
| Web app | 0.5.4 |
| ZephCore bridge node | patch 0068 (receipts 48 h, dedupe/fallback/done-claim fixes) |
| Tracker firmware | 0.10.6 (unchanged) |

The app publishes anchors up to 50 h ahead and names in `p` the bridges whose receipts it saw at that moment. A bridge drops an anchor that names only other bridges, so a bridge that started hearing the tag later had no key and could not send the ACK, even when the ACK entry named it. The app now publishes the anchors ahead again when a bridge with a stable key is missing from them, and publishes them open when no bridge hears the tag any more. A new one-off key of a phone's bridge does not count, because that bridge keeps its older keys for 50 h. This costs a few relay events when the bridges around a tag change. Nothing more goes on air: the ACK and the commands still go only to the bridges the entries name.

Command delivery and bridge fixes across all implementations:

- **Command groups stay open until a send happens:** in Python, Android and ZephCore bridges, a routine report heard before any command of the group was sent no longer closes the group or drops remaining timed slots.
- **Zero-hop commands do not cancel bridge sends:** in Python, Android and ZephCore bridges, overhearing a DIRECT (zero-hop) command packet on air no longer marks the payload as globally delivered, so a bridge's routed or flooded send still goes out.
- **ZephCore bridge node (Heltec):** receipts expire 48 h after hearing and multi-`p` entries are matched properly; on-air deduplication is recorded only after the radio accepts the frame (so failed TX retries work); `done` claims require freshness and local report evidence; armed 12 s fallback floods are cancelled when the tag answers; entry expirations are capped at 48 h (51 h for empty anchors) and future `created_at` > 60 s is rejected.
- **Android app and PWA:** command confirmation checks report receive time against `queuedAt` (15 s skew); timed command entries stay within the bridges' 25 h plausibility window and never extend NIP-40 expiration past `expiresAt` on republish; Android disables fallback on custom short check windows (< 15 s); PWA populates missing `via` tags on timed ACKs promoted via `SYNC`.

Release notes: `docs/release-notes/app-0.16.2.md`.

## 0.16.1: commands at check slots from the owner's node, one answer per command

| Part | Version |
|---|---|
| Tracker firmware | 0.10.6 |
| Android app | 0.16.1 |
| Everything else | unchanged |

Firmware 0.10.6: a copy of a command the tag already answered in the same wake-up sends no new report (before, a Track command on an X1 drew five reports in 20 s, because each new report brought the next copy). The bridges need no change: the tag takes the copies as before and only stops answering each one.

The owner's node now sends a command zero-hop at the tag's check slot even when it did not hear the report the slot belongs to. Before, the node sent at a slot only after hearing that report directly, so a tag whose report reached only another bridge, or none, could get the command only from that bridge. Only the bridge built into the app changes: the Python bridge, the standalone Android bridge and the ZephCore bridge node have no owner's app, and the PWA has no radio.

## 0.16.0: one connection, one sender, new keys for every receipt

| Part | Version |
|---|---|
| Tracker firmware | 0.10.5 (unchanged) |
| Android app | 0.16.0 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged behaviour, built from the shared module) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged, compatible) |
| Web app | 0.5.1 (unchanged) |

The bridge inside the app now uses the app's own Local API session, so MeshCore Open has one LibreTag client again. The app no longer sends its own ACKs and commands to the radio itself: it hands its signed mailbox events, and the ACKs meant only for its own node, to that bridge, which sends each packet once (zero-hop, to a tag its node heard directly). This works with **Bridge for other tags** turned off as well; off, the bridge publishes nothing. The phone bridge signs every receipt and announcement with a new key and still answers to its older keys in `p` for 50 h (PROTOCOL.md 4.1, "Ephemeral bridge keys"). The app names such bridges without an announcement. Other bridges need no change. Release notes: `docs/release-notes/app-0.16.0.md`.

## 0.15.0: the app is a bridge for other tags

| Part | Version |
|---|---|
| Tracker firmware | 0.10.5 (unchanged) |
| Android app | 0.15.0 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged behaviour, built from the shared module) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.1 (unchanged) |

While the app is connected to your node, the phone now also works as a Nostr bridge for everyone's tags: it publishes the LibreTag reports its radio hears (kind 4243) and sends commands and ACKs from the mailbox to tags near it, with the same limits, receipts and announcements as the Android bridge. It is on by default and turned off in the menu, **Bridge for other tags**. The bridge code moved from `android-bridge/app` into the library module `android-bridge/bridge`, which the standalone bridge app and LibreTag both build. MeshCore Hub needs no change: the bridge is a second Local API client ("LibreTag bridge") that MeshCore Open asks to allow once. Release notes: `docs/release-notes/app-0.15.0.md`.

## 0.14.7: firmware for the MeshTracker X1 in the app

| Part | Version |
|---|---|
| Tracker firmware | 0.10.5 (new build for the X1) |
| Android app | 0.14.7 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.1 (unchanged) |

The tracker firmware now builds and runs on the Seeed SenseCAP MeshTracker X1 (`meshtracker_x1`). Boot, GPS NMEA, the QSPI log and the battery work, and the LR2021 radio heard repeaters and was heard by them. The app has a firmware package for each board (Wio Tracker L1 and X1) and installs the right one over the USB cable. Release notes: `docs/release-notes/app-0.14.7.md`.

## 0.14.6: interface and web app fixes

| Part | Version |
|---|---|
| Tracker firmware | 0.10.4 (unchanged) |
| Android app | 0.14.6 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.1 |

Guard alarms put Lost and Open in map first; replacing a waiting command and stopping Lost mode now ask first; already-sent commands can be cancelled to stop retries; Bluetooth scan is reachable from the tag menu and during Lost mode; Why card findings carry their action buttons; calm diagnoses suppress contradictory "reports missed" / "Overdue" lines and map warning rings; scanning a shared tag is reachable from the app menu and Add tag; notifications use full position summaries (including Wi-Fi fixes and repeater estimates); Connections updates reactively instead of rebuilding every 2 seconds. The web app (`pwa/` 0.5.1) catches up on both-form flood ACKs for moved tags (0.14.3), deliberate-boot filtering in restart detection (0.14.4), inferred Track intervals (0.14.5), and the command and guard-alarm fixes above. Release notes: `docs/release-notes/app-0.14.6.md`.

## 0.14.5: Czech kraje

| Part | Version |
|---|---|
| Tracker firmware | 0.10.4 |
| Android app | 0.14.5 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.0 (unchanged) |

In Czechia the tag starts a flood in its kraj (`cz-pha` ... `cz-msk`, the codes of meshcore.cz), then `cz`, then unscoped; the map comes from ČÚZK borders (CC BY 4.0) through geoBoundaries (PROTOCOL.md 2.7). The app works out a Track interval it did not set from the report spacing instead of showing its 5 min default, and sends an event that is already on its way to a relay only once (a report heard from two relays made a confirmation look refused). Release notes: `docs/release-notes/firmware-0.10.4.md`, `app-0.14.5.md`.

## 0.14.4: no false restart warning

| Part | Version |
|---|---|
| Tracker firmware | 0.10.3 (unchanged) |
| Android app | 0.14.4 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.0 (unchanged) |

The restart warning ignores boots the owner caused (reset button, power on, `reboot`, `dfu`, a firmware update) and needs three unexplained boots in 6 hours (two with a crash, watchdog or brown-out) or three Bluetooth console windows in an hour (`docs/design/tag-diagnosis.md`). Two firmware updates in a row used to raise it. Release notes: `docs/release-notes/app-0.14.4.md`.

## 0.14.3: the kraj as the flood scope

| Part | Version |
|---|---|
| Tracker firmware | 0.10.3 |
| Android app | 0.14.3 |
| Android bridge ("Nostr bridge") | 0.6.0 (unchanged) |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 (unchanged) |
| Web app | 0.5.0 (unchanged) |

The tag starts a flood in the scope of the Slovak kraj it is in (`sk-ba` ... `sk-ke`), looked up in a map in the firmware built from OpenStreetMap borders (ODbL), with 500 m of hysteresis; the fixed `sk-ba` circle is gone (PROTOCOL.md 2.7). The app sends both ACK forms for every flood copy, also when the tag moved, so a bridge can answer along the path that flood just took (SPEC 3.2, PROTOCOL.md 3.4). The app and the Android bridge also find MeshCore Hub (`today.cypherpunk.meshcorehub`) next to MeshCore Open. The tag's field log records the scope each packet went out in. Release notes: `docs/release-notes/firmware-0.10.3.md`, `app-0.14.3.md`.

## 0.14.2: the quiet mesh

| Part | Version |
|---|---|
| Tracker firmware | 0.10.2 (includes 0.9.7 and 0.9.8) |
| Android app | 0.14.2 |
| Android bridge ("Nostr bridge") | 0.6.0 |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.7.0 |
| Web app | 0.5.0 |

The tag relies on the community repeaters as little as it can. Its regular report is a zero-hop hello that your own node or a nearby Nostr bridge hears; your app confirms it with a short ACK that goes back zero-hop. A flood is the fallback, when a report has to arrive and nobody confirmed it, and it starts in the narrowest scope. Commands arrive in listening slots the app works out. Every part has to be updated together: none of them works with the 0.9 tags or the 0.13 apps (SPEC 3.2, PROTOCOL.md 2.6, 2.7, 3.3 to 3.5, 4.3, `docs/design/quiet-mesh.md`). Also: the app wakes before each expected report and reconnects relays that went quiet; the tag's Track interval runs from wake-up to wake-up; an expired Track or Lost says IDLE in its last report; the Python bridge no longer reboots the node for late answers by default; field-test logs on the tag, the bridges and the app (`libretag fieldlog`, `libretag fieldeval`). Release notes: `docs/release-notes/firmware-0.10.2.md`, `app-0.14.2.md`, `bridge-android-0.6.0.md`, `bridge-python-0.7.0.md`.

## Firmware 0.9.7: reset records, an event log and a watchdog (released with 0.14.2)

| Part | Version |
|---|---|
| Tracker firmware | 0.9.7 |

After a tag went silent for 14 hours with nothing on it to say why, the tracker now writes a record at every boot (raw RESETREAS, cause, n, battery, and the previous run's breadcrumb from RAM the boot keeps: phase, activity, uptime, n, flags; a recorded fatal error with PC, LR and thread) and an event log (quiet, mode, network, still and moving, transmit floor, flood cap, clock, console window, commands, an hourly alive record). An nRF WDT (240 s) is reloaded only until a deadline tied to the main loop's phase, so a tag stuck in one phase resets as `watchdog` instead of staying silent. Fix: a packet the radio gave up on no longer leaves the wake-up waiting in `PH_TX` for good. Console `boots`, `events`, new lines in `status` (`firmware/README.md` 0.9.7). No wire format change. Fix: a press of the user button or the joystick no longer crashes the tracker (the button UI's display redraw was scheduled without the UI ever being set up; `crash: reason=35 pc=0x00000000 thread=sysworkq`). Release notes: `docs/release-notes/firmware-0.9.7.md`.

## Firmware 0.9.6: back across a border without a fix

| Part | Version |
|---|---|
| Tracker firmware | 0.9.6 |

A tag that switched to a neighbouring country's network and came back without a GPS fix (in a bag, a car, indoors) used to stay on the foreign network. Now it remembers the network it was on before its last switch. When a report has no fix and the home network has been silent for 3 listen windows, the report also goes out as copy `j = 1` on that previous network, unless the network is set by hand or the tag is above its daily flood cap. `status` and `network` show the previous network (SPEC 6.4, `firmware/README.md` 0.9.6). Release notes: `docs/release-notes/firmware-0.9.6.md`.

## 0.13.3: share a tag with full access

| Part | Version |
|---|---|
| Android app | 0.13.3 |
| Tracker firmware | 0.9.5 or newer; bundles 0.9.6 |
| Web app | 0.4.0 |

**Share** has a third level, **Full access**, for your own devices. The link also carries the tracker's `usb_key` and `id` (`uk`, `id`; PROTOCOL.md 1), never `K0`, so the other device unlocks the USB console and opens the Bluetooth console like the owner's phone. The app warns before it shows the code: whoever has it can re-key or unpair the tag. On a laptop, `libretag share import` stores the keys in a mode 600 file and `libretag console` (USB) or `tools/blecon.py --tag` (Bluetooth) use them to unlock. Also: **Copy link** in the share sheet, the **Track** button without "1 h", and the firmware update screen translated. Release notes: `docs/release-notes/app-0.13.3.md`.

## 0.13.1: wake a nearby tag over Bluetooth

| Part | Version |
|---|---|
| Android app | 0.13.1 |
| Tracker firmware | 0.9.5 or newer (required) |

**Open Bluetooth remotely** now also sends a wake advert from the phone (manufacturer data 0xFFFF, type 0x26, salt and a tag from the usb_key). It doesn't depend on the report counter, so it reaches a tag whose reports the app missed. Firmware 0.9.5 looks for it in every wake-up scan and opens the console window for 180 s on a match; a salt already taken in this boot is refused (`firmware/README.md` 0.9.5, PROTOCOL.md 3.2). The phone waits for up to two report periods (at least 2 hours), then connects by itself when the tag's console advert shows up. Fixes: "Checking for missed reports…" shows only while the backfill runs, and a failed sync retries; the console scan no longer leaks after `SCAN_FAILED_ALREADY_STARTED`. The app needs tracker firmware 0.9.5 or newer and no longer has code for older firmware; an older tag shows "Update firmware". Release notes: `docs/release-notes/app-0.13.1.md`.

## 0.13.0: the shared MeshCore Local API client

| Part | Version |
|---|---|
| Android app | 0.13.0 |
| Android bridge ("Nostr bridge") | 0.5.0 |
| Python bridge (`nostrmesh`) | 0.6.0 |
| Tracker firmware | 0.9.4 (unchanged) |

All three Local API clients now use the [MeshCore Local API](https://github.com/jooray/meshcore-local-api) libraries (protocol 1). Pairing signs only `meshcore-local-api-pair-v1:<nonce>`, so they need MeshCore Open test build `localapi-test-10` or later, or a `meshcored` that sends the new prefix. Features are used only when `hello.capabilities` lists them. Release notes: `docs/release-notes/app-0.13.0.md`, `bridge-android-0.5.0.md`, `bridge-python-0.6.0.md`.

## First public release (preview)

| Part | Version |
|---|---|
| Tracker firmware (ZephCore `tracker` role) | 0.9.4 |
| Android app | 0.12.0 |
| Android bridge ("Nostr bridge") | 0.4.0 |
| Python bridge (`nostrmesh`) and tools (`libretag`) | 0.5.0 |
| Web app (already published) | 0.3.1 |
| Wire protocol | LT2, sealing v2 |

Release notes: `docs/release-notes/firmware-0.9.4.md`, `app-0.12.0.md`, `bridge-android-0.4.0.md`, `bridge-python-0.5.0.md`.

## Tracker firmware

- **0.9.6**: without a fix and with the home network silent, a second copy of the report goes to the network the tag was on before its last switch.
- **0.9.5**: the phone's console wake advert opens the Bluetooth console of a tag whose reports the phone missed.
- **0.9.4**: the first report after a boot is marked, and without a fix it also carries the reset cause and the number of resets in a row.
- **0.9.3**: every wake-up runs a 1.5 s Bluetooth scan for a command advertised by the owner's phone, also the listen-only wake-ups between reports.
- **0.9.2**: `BLE_CONSOLE` command opens the Bluetooth console window remotely.
- **0.9.1**: resets by the owner (button, power-on, USB serial, `reboot`, `dfu`) do not count as a reset loop.
- **0.9.0**: report sealing v2; reports commit to the mailbox key, so bridges only deliver commands signed for that report. Not compatible with apps before 0.11.0.
- **0.8.0**: the console is reachable over Bluetooth for 3 minutes after a boot (sealed frames, private address).
- **0.7.x**: checks (listening for commands between reports on a keyed schedule), report every n-th wake-up, quiet in home zones, near known Bluetooth devices and when parked, an airtime cap, the ESP32-S3 build without GPS with Wi-Fi places, commands over a Bluetooth advert, state written atomically.
- **0.6.x**: home zones, Bluetooth anchors, a report history ring, a BLE survey.
- **0.5.x**: LT2 reports, low battery at 25 %, the locked USB console.

## Android app

- **0.13.0**: MeshCore Local API through the shared `meshcore-local-api` library; needs MeshCore Open `localapi-test-10` or later. Pairing is kept.
- **0.12.0**: when a tag is late the app says why (update mode on the cable, restarts, the phone offline, a report a bridge heard but your relays never got, an empty battery, a schedule mismatch) and offers the action that settles it; one missed report is no longer "silent"; the background Bluetooth scan notices a tag restarting nearby; Track takes a duration as well as an interval; command buttons no longer break words.
- **0.11.x**: the signed mailbox, opening the tag's Bluetooth console remotely, command routing that prefers the phone's Bluetooth advert when the phone is near, map labels that never overlap.
- **0.10.0**: connect to a tag over Bluetooth after a restart.
- **0.9.x**: hourly command checks by default, mailbox entries removed after an acknowledgement.
- **0.8.x**: NIP-17 DMs, secrets wrapped with the Android Keystore, the 10 % battery alert, GPX and CSV export, Wi-Fi places for tags without GPS.
- **0.7.x**: checks and the next check in the UI, sharing a tag, the welcome DM and the tag's Nostr profile, translations (Slovak, Czech, German, Spanish, Dutch).
- **0.6.0**: the Trail Blaze interface: map with a signpost list, tag detail with a timeline, layouts for tablets and foldables.
- **0.5.x**: positions without GPS from heard repeaters, the key backup.

## Bridges

- **Android bridge 0.5.0, Python bridge 0.6.0**: the shared MeshCore Local API libraries, strict capabilities (LoRa preset only with `radio_stats`, region check only with `regions`); need MeshCore Open `localapi-test-10` or later. Pairing is kept.
- **Android bridge 0.4.0, Python bridge 0.5.0**: the signed mailbox (only entries signed for the tag's report are sent), proof of work removed.
- **Android bridge 0.3.x**: an outbox across restarts, a radio watchdog, a heartbeat file, a per-first-hop limit on `#libretag`.
- **Bridge 0.2.x**: LibreTag commands zero-hop when the tag was heard directly, timed entries for checks, parity between the Android and Python bridges.

## Web app

- **0.4.0**: parity with the Android app for everything that works over Nostr: share with full access (`uk`, `id`), share on from a shared tag, invite by Nostr DM, a Shared with list; a missed report is tolerated, leaving a place is an event, guard; why a tag is late with All checks; battery estimate; report interval sent as a command; units; mark in Edit; support ask. Area estimate and Wi-Fi lookup stay out: the services allow no requests from a browser.
- **0.3.1**: reads the boot flag in firmware 0.9.4 reports.
- **0.3.0**: the signed mailbox.
- **0.2.x**: NIP-17 welcome DM, the 10 % battery alert, GPX and CSV export, Wi-Fi reports.
- **0.1.x**: reports, map, commands and key backup over Nostr, sharing a tag, automatic updates.
