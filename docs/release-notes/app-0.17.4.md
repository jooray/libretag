# LibreTag 0.17.4: tracker firmware 0.11.3

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

The app bundles tracker firmware 0.11.3 and offers it under Service → Update firmware. Nothing else in the app changed. The web app (0.6.3), the Android bridge (0.7.1), the Python bridge (0.8.2) and the Heltec bridge image stay as they were in 0.17.3.

## Tracker firmware 0.11.3

- **The second copy of a report waits for a free channel.** When nobody answers a report, the tag sends a second copy one scope wider. Before sending, it listens to check that the channel is free. If the channel stayed busy for more than about 5 s, 0.11.2 went to sleep and the copy never went out. Now the tag keeps trying for up to 30 attempts.
- **The daily unscoped flood is not wasted.** An unscoped copy, which the tag sends at most once a day, counted as used even when it never went on air. Now the tag can try again at the next report.

## Upgrading

Update tags from Service → Update firmware in the app, or with the attached UF2 files and DFU zips (Wio Tracker L1, MeshTracker X1) and the Heltec tracker image. Settings and keys stay. Bridges need no update.
