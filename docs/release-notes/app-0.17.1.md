# LibreTag 0.17.1: install LibreTag from the phone, report sync after sleep

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

Works with everything from 0.17.0: tracker firmware 0.11.0, Android bridge 0.7.0, Python bridge 0.8.0. The web app is now 0.6.2.

## Changes

- **Install LibreTag on a new tag from the phone.** The Add tag wizard now takes a Wio Tracker L1, MeshTracker X1 or Heltec WiFi LoRa 32 V3 that runs other firmware (Meshtastic, MeshCore) and installs LibreTag over USB-C once you pick the board. Service → Update firmware updates a Heltec tag the same way. The firmware ships inside the app and is checked against its SHA-256 before it is written.
- **Reports missed while a computer or phone slept are fetched again.** A connection to a relay can die without closing, for example when a laptop sleeps. Firefox in particular keeps such a socket open for a long time. The web app then took "no answer" for "no new reports", moved its sync mark forward and never asked for the missed reports again, not even after a reload. The Android app could do the same after doze. Now the sync mark moves only when at least one relay answers in full. Relays that refuse or time out are skipped, since one answer is enough. A relay that counts as connected but stays silent is reconnected.
- **A live report no longer moves the web app's sync mark.** Before, a fresh report could hide an older one that the last catch-up had missed.

## Upgrading

The tracker firmware is unchanged (0.11.0). UF2 files, DFU zips and the Heltec tracker and bridge images are attached again for web app and standalone users.
