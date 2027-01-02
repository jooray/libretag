# LibreTag 0.20.0: tag firmware 0.13.0 on a newer ZephCore

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

| Part | Version |
|---|---|
| Android app | 0.20.0 |
| Tracker firmware, all boards | 0.13.0 |
| Standalone Heltec bridge | 0.20.0 |
| Nostr bridge app for Android | 0.8.2 |
| Python host and bridge | 0.9.2 |
| Web app | 0.8.2, unchanged |

## Tag firmware 0.13.0

The tag and the standalone bridge now build on ZephCore 1.19.2, the MeshCore firmware for Zephyr. We were 138 changes behind, many of them in the radio drivers. The way tags, bridges and the app talk to each other is the same, so you can update them in any order.

The newer radio drivers leave the radio in standby between transmissions, which would drain a tag's battery. LibreTag still puts it to sleep, on all boards.

## Standalone Heltec bridge

The last image was 0.18.0, so this one also brings the bridge fixes from LibreTag 0.19.0:

- A stranger can no longer stop your command by claiming that another bridge has sent it.
- An old command never goes out after the one that replaced it.
- One relay that refuses queries no longer holds commands back.

## Android and Python

- Both Android apps now target Android 16.
- The Python console no longer restarts an ESP32 board when it opens the serial port. Thanks to mazhead for the fix.

## Upgrading

Install the APK over the old one or update from Zapstore. To update a tag, connect it to the phone by USB and open Service, Update firmware. It keeps its keys, places and history. On a Wio Tracker L1 you can also copy `libretag-tracker-0.13.0-wio_tracker_l1.uf2` to the tag's USB drive after a double tap on its reset button.

On a Heltec bridge, write the new image over the old one with `esptool --chip esp32s3 write-flash 0x0 <image>`. Do not run `erase-flash` first: it deletes the bridge's key and settings.
