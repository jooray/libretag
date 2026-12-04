# LibreTag tracker firmware 0.10.6 (preview)

One fix for commands. Works with app 0.14.2 or newer, Android bridge 0.6.0 and Python bridge 0.7.0, the same as 0.10.5.

## One answer per command

A tag answers a command with a report that carries `CMD_ACK`. The same command often reaches the tag more than once in a few seconds: from the phone over Bluetooth, from a bridge, and again as the entry sealed for the tag's next report. Until now every copy made the tag send one more report, and each new report brought the next copy. On a MeshTracker X1 a Track command sent five reports in 20 seconds.

Now a copy of a command the tag has already answered in the same wake-up sends nothing. `CMD_ACK` stays set in the next reports, as before, until one of them is confirmed.

## Install

UF2 drag-and-drop or serial DFU for the Wio Tracker L1, serial DFU for the MeshTracker X1, esptool for the Heltec (`README.md`). App 0.16.1 carries this firmware for the Wio and the X1 and offers the update over the cable. Pairing, settings and zones survive the update.

## Known limits

- Battery life with the quiet mesh hasn't been measured yet, and the X1 still needs a GPS fix in the field.
- The Heltec build has no GPS and no watchdog; it's for the bench.

## Source

ZephCore commit `da3513aa6d08` (pinned in `firmware/zephcore.lock`) plus the 62 patches in `firmware/zephcore-patches/`.
