# LibreTag 0.17.5: Track for days, honest command times

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

This release changes the Android app (0.17.5) and the web app (0.6.4). Tracker firmware stays at 0.11.3 and is bundled as before. The Android bridge (0.7.1), the Python bridge (0.8.2) and the Heltec bridge image are unchanged.

## Android app 0.17.5 and web app 0.6.4

- **Track for longer than a day.** After "24 h" the Track dialog has a "Custom…" choice: a number and hours or days, up to 45 days. The tag already accepted any length; only the app capped it at a day. An end time a week or more away now shows the date, because the weekday alone would repeat.
- **The next try for a command is never in the past.** When a report was due a few minutes ago but has not arrived yet, the command line said "next try at 10:05" at 10:13. It now gives the next report time after that one. The status line still says the report is late. The tag settings screen uses the same time.
- **Android: no stale "your node is off" deadline.** When your MeshCore node is off, a tag that heard it reports over the wider mesh by a certain time. Once that time has passed without a report, the app no longer shows it ("by Fri 1:29" on a Saturday) and looks for another reason instead.

## Commands across the country

A field test confirmed what the protocol promises for a far tag. A bridge heard a tag on the other side of the country over 7 repeaters, flooded a Track command back in the report's scope within 4 s, and the tag confirmed it in its next report. Expect the command to go out with the first report a bridge hears, which for a tag far from every bridge can take one or two hours.

## Upgrading

Install the APK over the old one or update from Zapstore. The web app updates itself. Tags and bridges need no update.
