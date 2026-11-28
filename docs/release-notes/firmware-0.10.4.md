# LibreTag tracker firmware 0.10.4 (preview)

Czech kraje. Works with app 0.14.2 or newer, Android bridge 0.6.0 and Python bridge 0.7.0, the same as 0.10.3.

## Czechia gets kraj scopes

In Slovakia the tag already started a flood in the kraj it was in (0.10.3). Now it does the same in Czechia, with the codes the Czech MeshCore community uses (meshcore.cz): `cz-pha`, `cz-stc`, `cz-jhc`, `cz-plz`, `cz-kvk`, `cz-ulk`, `cz-lbk`, `cz-hkk`, `cz-pak`, `cz-vys`, `cz-jmk`, `cz-olk`, `cz-zlk` and `cz-msk`. Above them is the country scope `cz`, then no scope. Until now a flood in Czechia went out without any scope.

- As in Slovakia, the map is in the firmware and needs no connection, and the tag changes kraj only about 500 m past a border.
- Bridges in Czechia should list their own kraj, the neighbouring kraje they hear tags from, and `cz` (`docs/nostr-mesh-bridge.md`, and the "Run your own bridge" page).
- Nothing changes in Slovakia.

The Czech borders come from the Czech Office for Surveying, Mapping and Cadastre (ČÚZK) through geoBoundaries, under CC BY 4.0. See `THIRD_PARTY_NOTICES.md`.

## Install

UF2 drag-and-drop or serial DFU for the Wio Tracker L1, esptool for the Heltec (`README.md`). The app 0.14.5 carries this firmware and offers the update over the cable or Bluetooth. Pairing, settings and zones survive the update.

## Known limits

- A change of kraj while driving hasn't been seen in the field yet, and the Czech scopes haven't been tested on Czech repeaters.
- Battery life with the quiet mesh hasn't been measured yet.
- The Heltec build has no GPS and no watchdog; it's for the bench.

## Source

ZephCore commit `da3513aa6d08` (pinned in `firmware/zephcore.lock`) plus the 53 patches in `firmware/zephcore-patches/`.
