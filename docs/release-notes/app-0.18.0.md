# LibreTag 0.18.0: commands run in order, bridges say what they sent

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

This release changes the tracker firmware (0.12.0), the Android app (0.18.0, which bundles the new firmware and the bridge built into the app), the web app (0.7.0), the Android bridge (0.8.0), the Python bridge (0.9.0) and the Heltec bridge images.

**Update the apps before the tags.** A tag on 0.12.0 refuses a command number that an older app picks about half of the time. New apps work with tags on 0.11.x as before.

## What changed

When two devices sent commands to the same tag, the tag could run them out of order, and the app could not always tell whether a command had run. We modelled command delivery in TLA+ and Lean; this release fixes what the models found.

- **Commands run in order.** The tag runs a command only when it is newer than the last one it ran. When another device's command reached the tag first, your app sends yours once more, and tells you if it loses again.
- **"Not sure it ran."** If a report that may have carried the tag's answer went missing, the app no longer guesses. It says the command may or may not have run and offers "Send again".
- **"Sent" means sent.** A bridge that takes a command shows as "a bridge is sending it". The command counts as sent only after the bridge reports that its radio sent it. If that note does not come within 4 seconds, the next bridge sends the command.
- **Deleted commands stay deleted.** After a restart, and when its memory of deletions has overflowed, a bridge asks the relays whether a command was deleted before it sends it. The Heltec bridge node asks for every command.
- **Unknown commands get an answer.** A 0.12.0 tag acknowledges a command it does not know and says it did not run it. The app then tells you the tag does not support it, and bridges stop sending it. Before, it went out at every report until it expired.
- **A second phone can still reach the tag.** When a confirmation moves the tag's schedule, the tag keeps listening on the old schedule for 3 more slots.
- **The Heltec bridge node joins the claim round** that the other bridges use. To fit it, the bridge build gained about 10 KB of RAM, and 9.3 KB stay free.
- **The MeshTracker X1 keeps its charge.** Its radio stayed in receive between reports, so an X1 emptied its battery in about 3 days, even in Idle. The radio now sleeps between reports. If you have an X1, update it to 0.12.0. The Wio Tracker L1 was not affected.
- **No tag yet?** The empty start screen and the Add tag screen link to the hardware section of the website, which lists the boards LibreTag runs on.

The full list is in `CHANGELOG.md`.

## Upgrading

Install the APK over the old one or update from Zapstore. The web app updates itself. Then update bridges: the Python bridge from the repository, the standalone Android bridge APK, and Heltec bridge nodes from the `.bin` images. Update tags last, over USB-C from the app (Service, Update firmware) or with the UF2 and DFU files below.
