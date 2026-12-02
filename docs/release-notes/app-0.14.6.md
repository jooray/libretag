# LibreTag Android app 0.14.6 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

A round of interface and reliability fixes across the Android app and the web app (0.5.1).

## Commands and guard alarms

- A guard alarm now puts **Lost** and **Open in map** first under the red plate, while **Stop guarding** and **Guard new spot** sit beside them as quieter text actions so you cannot dismiss an alarm by accident.
- Sending a new command while another is still waiting now asks before replacing it, and **Stop Lost mode** asks for confirmation instead of ending Lost mode on a single tap.
- A command that was already sent or is retrying can still be cancelled from its slip (with a short warning when it went out recently), stopping further retries.
- **Bluetooth scan** is now reachable from the tag menu and from the detail screen during Lost mode.

## Diagnosis, sharing and notifications

- Actionable findings on the Why card (node down, no answers, counter ahead, firmware behind, restarting) now show their action buttons directly on the card.
- Calm diagnoses (for example when the tag is with you or on the cable) no longer contradict themselves with "reports missed", "Overdue" or a warning ring on the map.
- Scanning a shared tag is now available from the app menu and from the first step of Add tag even when you already have tags. Closing the share QR sheet no longer logs a phantom share, and **Stop sharing** explains that a key change over USB in Service is needed to revoke access.
- Notifications now include Wi-Fi fixes and repeater area estimates, skip blank trailing punctuation, and format past times cleanly.
- The Connections screen updates from live state instead of rebuilding every two seconds, and invalid relay URLs or owner npubs show an inline error instead of closing the dialog.

## Firmware

Unchanged: the app carries tracker firmware 0.10.4 (`firmware-0.10.4.md`).

## Upgrading

Install over 0.14.5. Bridges stay at Android 0.6.0 and Python 0.7.0. The web app is updated to 0.5.1 with the same protocol and command fixes.
