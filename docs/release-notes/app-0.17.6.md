# LibreTag 0.17.6: no second command for the tag's answer

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

This release changes the tracker firmware (0.11.4), the Android app (0.17.6, which bundles the new firmware and the bridge built into the app), the Android bridge (0.7.2), the Python bridge (0.8.3) and the Heltec bridge image. The web app stays at 0.6.4.

## What changed

When a bridge sends a command, the tag runs it and confirms it in its next report. Twice in field tests, a bridge then sent the same command again for that confirming report, because the app had published the command for several reports ahead. The tag answered the repeat with one more report. For a tag far away, the repeat was a second flood across the country.

- **Bridges wait for your app before sending a command again.** When a bridge already sent a command for one report, it waits 8 seconds before sending it for a later report. If the tag ran the command, your app sees the confirmation and deletes the remaining copies, and the bridge sends nothing more. If the app is offline, or the tag did not get the command, the bridge sends it as before. A command that did not arrive is never dropped. The tag still has more than 50 seconds of its listening window left after the wait.
- **Tag: a repeat no longer makes an extra report.** If a command arrives again after the tag has already confirmed it, the tag does not run it or report again. The confirmation stays in its next reports.

We first tried a simpler rule: a report that comes within 110 seconds of the previous one is the tag's answer. The formal model in `formal/lean` (section 8) showed it was wrong. The tag counts its interval from one wake-up to the next, and a regular report can come about 60 seconds after the one before, so the time rule could have dropped a command the tag still needed.

## Upgrading

Install the APK over the old one or update from Zapstore. The web app needs no update. Update bridges to get the new rule: the Python bridge from the repository, the standalone Android bridge APK, and Heltec bridge nodes from the `.bin` images. Update tags over USB-C from the app (Service, Update firmware) or with the UF2 and DFU files below. Old and new parts work together. An old bridge or tag only wastes the one extra send it did before.
