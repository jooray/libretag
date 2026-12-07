# LibreTag Android app 0.16.3 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## USB cable fixes

- **No false "silent" alerts after USB sync:** reading history over USB for a report without a GPS fix no longer copies the old fix timestamp as the report time, and already-stored stale USB records are repaired on startup.
- **Instant commands on the cable:** when your tag is connected over USB (or BLE) console, **Track**, **Normal**, and **Beep** now run directly over the console instead of waiting for the tag's next check slot.

## Upgrading

Install over 0.16.2. Tracker firmware stays at 0.10.6 (bundled for Wio Tracker L1 and MeshTracker X1, and attached for PWA users). Standalone Android bridge stays at 0.6.1, Python bridge at 0.7.1, and the web app at 0.5.4.
