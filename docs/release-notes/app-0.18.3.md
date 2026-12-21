# LibreTag 0.18.3: no false "no answers" warning, the ThinkNode M3 as a tag

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

The Android app changes (0.18.3) and the tracker firmware 0.12.0 gets a build for one more board. Everything else is as in 0.18.0.

## What changed

- **No false "heard but gets no answers" warning with two controllers.** When the web app or a second phone with a control share was open too, it often ACKed a report a fraction of a second before this app. The bridge sends the first ACK it gets, and its "ack sent" note names that one, so the app took its own ACK as unanswered and warned after two reports. The tag got every answer. Now a bridge's note for another controller's ACK of the same report counts as an answer.
- **Elecrow ThinkNode M3 runs the tag firmware.** Tracker 0.12.0 now has a build for the ThinkNode M3 (nRF52840 with an LR1110 radio). In this build the LR1110 sleeps between reports and the always-on power LED is off. The app can install LibreTag on an M3 that runs Meshtastic, and update it later over USB (Service, Update firmware); the tag keeps its keys. The update was tried on the bench from a computer with the same transfer code; from a phone it is not tried yet. On the bench the M3 boots, reads GPS and talks to repeaters, but its built-in antenna hears about 8 to 11 dB less than a Wio Tracker L1 at the same desk. A GPS fix outdoors, battery life and range are not measured yet, so treat it as experimental.

## Upgrading

Install the APK over the old one or update from Zapstore. Tags on the Wio Tracker L1, the MeshTracker X1 and the Heltec V3 need no update: their firmware is the same 0.12.0. For the M3, `libretag-tracker-0.12.0-thinknode_m3-dfu.zip` is in the release; it has no `.uf2`, because its bootloader shows no drive.
