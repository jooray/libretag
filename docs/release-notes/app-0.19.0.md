# LibreTag 0.19.0: fewer missed reports and alerts, safer keys

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

A review of the whole project found bugs in the Android app, the web app and the bridges. This release fixes them.

| Part | Version |
|---|---|
| Android app, with the bridge inside it | 0.19.0 |
| Web app | 0.8.1 |
| Nostr bridge app for Android | 0.8.1 |
| Python bridge | 0.9.1 |
| Tracker firmware in the app | 0.12.0, unchanged |

## Android app

- **The notification about a silent tag comes when it should.** Settings that still waited for the cable held it back, and so did a phone clock that looked wrong because of one odd message on a relay.
- **After a lost report the app keeps watching the tag.** It used to stop waking up for it after the first missed one.
- **A new key keeps the tag's history.** Before, new reports could be taken for old ones and disappear. The app also stores the new key before the tag forgets it, and pairing goes on when you rotate the phone.
- **A phone you remove from the known devices is removed from the tag too.**
- **A share link made later finds the tag it belongs to**, instead of adding it a second time.
- **Bluetooth search starts again after you switch Bluetooth off and on.**
- **An interrupted update of a Heltec board can go on** with "Continue the update".
- **A crash is gone.** "While my devices are near" in the tag's settings closed the app when the tag was not on the cable. It had done so since 0.10.0.
- **A lost tag keeps saying so.** When the phone was offline or the tag was late, the red plate dropped the word "Lost". The reason is now only on the card below it.
- **A quiet tag shows its last report after midnight** instead of "No position yet".
- **Adding a place works on every screen.** The button stays in view, the circle fills the map, and a rotation keeps what you drew.
- **Large text and German fit.** Rows no longer break after every syllable, long names take two lines, and the buttons are easier to hit.
- Map labels stay clear of the buttons, and an app without a tag shows all the ways to start.

## Web app

- **New reports show up as soon as a bridge publishes them.** The relays had refused the page's live subscription, so it only learned of a report when it asked again.
- **Two open tabs no longer overwrite each other**, and signing out signs out both.
- **A cancelled command is really gone.** One cancelled at the wrong moment, or while offline, could stay on a relay and still reach the tag up to two days later.
- **A tag you added by its key stays in the backup.** A backup the app could not read is never written over.
- **A lost tag keeps saying so** while the page is offline, as in the Android app.
- Reports that a bridge published late are shown, and an approximate time is marked with "~".
- The app now speaks Czech, German, Spanish and Dutch too. Map buttons no longer cover the menus and dialogs.

## Bridges

- **A stranger can no longer stop your command** by claiming that another bridge has sent it.
- **An old command never goes out after the one that replaced it**, and a replaced command no longer costs the new one its turn.
- **One relay that refuses queries no longer holds commands back.**
- The phone's own node sends commands without internet again.

## Upgrading

Install the APK over the old one or update from Zapstore. The web app updates itself. If you run the Nostr bridge app or the Python bridge, update it as well; old and new bridges work side by side. Tags need no update.

Fixes for the tag firmware and for standalone Heltec bridges are in the source, but we have not tried them on real hardware yet, so this release does not install them.
