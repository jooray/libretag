# LibreTag 0.18.4: you choose when a silent tag notifies you

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

Only the Android app changes (0.18.4). Everything else is as in 0.18.3.

## What changed

- **A silent tag notifies you after 3 days, and you can change that.** Until now the app sent a notification about two and a half hours after the last report of an hourly tag, and again after every later gap. Gaps like that are common on a shared mesh. In Tag settings, "When it goes silent" now has a choice for each tag: at once, 12 hours, 24 hours, 3 days or 7 days since its last report. The switch turns it off. In the app the tag still shows as silent as early as before.
- **A guarded tag doesn't wait.** If it goes silent while you guard it, you hear about it at once, as before, unless you turned the switch off.
- **Silent tags have their own notification channel, without sound.** You can mute it in Android's settings and keep the guard alarm. A guarded tag's silence stays with the alerts.
- **"Heard but does not get the answers" is no longer a notification.** It could come again with every report. The app still shows it in the tag's detail.

## Upgrading

Install the APK over the old one or update from Zapstore. Tags you already have get the 3 days too; where the notification was off, it stays off. For a car, a shorter time may suit you better. The choice is saved in the key backup. Tags and bridges need no update.
