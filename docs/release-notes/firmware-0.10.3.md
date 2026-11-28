# LibreTag tracker firmware 0.10.3 (preview)

The tag now picks its flood scope from where it is, anywhere in Slovakia. Works with app 0.14.2 or newer, Android bridge 0.6.0 and Python bridge 0.7.0, the same as 0.10.2.

## The kraj as the narrowest scope

A flood still starts narrow and widens only when no repeater passed it on. The narrowest level used to be a fixed circle around Bratislava (`sk-ba`); everywhere else a flood started at the whole country (`sk`). Now the tag looks up the kraj it is in and starts there: `sk-ba`, `sk-tt`, `sk-tn`, `sk-nr`, `sk-za`, `sk-bb`, `sk-po` or `sk-ke`. Then `sk`, then no scope.

- An area you set for the home network (`area add` on the console or the `SET_AREA` command) still comes first where it covers the tag.
- The map is in the firmware (7.3 KB, cells of about 560 × 370 m), so it needs no connection. The tag changes kraj only about 500 m past a border, so it doesn't flip back and forth on a road along one.
- Bridges choose which scopes they listen to. A bridge should list its own kraj, the neighbouring kraje it hears tags from, and `sk` (`docs/nostr-mesh-bridge.md`).
- `area list` on the USB console ends with `REGION <scope>`, the kraj at the last fix.

The borders come from OpenStreetMap (through geoBoundaries) under the ODbL 1.0, see `THIRD_PARTY_NOTICES.md`.

## Field-test log

The log now records the scope each packet actually went out in. Before, it wrote the network's region (`sk`) for every packet, including the ones that went out in `sk-ba` or had no scope at all.

## Install

UF2 drag-and-drop or serial DFU for the Wio Tracker L1, esptool for the Heltec (`README.md`). The app 0.14.3 carries this firmware and offers the update over the cable or Bluetooth. Pairing, settings and zones survive the update.

## Known limits

- A change of kraj while driving hasn't been seen in the field yet.
- Battery life with the quiet mesh hasn't been measured yet.
- The Heltec build has no GPS and no watchdog; it's for the bench.

## Source

ZephCore commit `da3513aa6d08` (pinned in `firmware/zephcore.lock`) plus the 52 patches in `firmware/zephcore-patches/`.
