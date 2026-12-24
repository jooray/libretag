# LibreTag 0.19.1: tag firmware 0.12.1

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

| Part | Version |
|---|---|
| Android app | 0.19.1 |
| Tracker firmware, all boards | 0.12.1 |
| Standalone Heltec bridge | 0.18.0, unchanged |
| Web app | 0.8.2 |

## Tag firmware 0.12.1

- **Unpairing erases your data first.** The position log, places, known devices and last position are gone before the tag opens for a new owner. If the tag cannot erase them, it stays locked with your keys.
- **History survives a damaged log.** After a bad restart the tag keeps the newest records. Before, it could drop them.
- **A command from a phone nearby gets through after a lost answer.** When an answer did not reach the tag, it and the phone could wait for each other at different times. The tag now accepts both.
- **"Lost" starts a new GPS search at once** and no longer waits for the one that was running.
- A battery the tag cannot measure for a moment is shown as unknown, not as empty.

Two boards get fixes of their own:

- **ThinkNode M3:** the GPS stayed powered between searches, now it is switched off. We expect a longer battery life but have not measured it yet. The battery level used to read about 14 % too high, so expect a lower number after the update. The buzzer gets its power.
- **MeshTracker X1 and ThinkNode M3:** the radio could wake up again right after it was put to sleep.

We updated a Wio Tracker L1 to this version. Its keys, places, settings and history stayed, and the Bluetooth console works. On the MeshTracker X1, ThinkNode M3 and Heltec V3 the firmware is built and simulated but has not run on a real tag yet, so update a tag you depend on later. The new unpairing has only been simulated, on the Wio too.

## Android app

- **The app looks up the newest firmware for each board on its own.** Boards can now get updates at different times.
- **Slovak:** the app now says "tag" and "repeater" everywhere, like the website.

## Upgrading

Install the APK over the old one or update from Zapstore. To update a tag, connect it to the phone by USB and open Service, Update firmware. It keeps its keys, places and history. On a Wio Tracker L1 you can also copy `libretag-tracker-0.12.1-wio_tracker_l1.uf2` to the tag's USB drive after a double tap on its reset button.
