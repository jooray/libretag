# LibreTag 0.17.0: LT3 wire format (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

This release breaks compatibility, so update all parts together: tags to firmware 0.11.0, the Android app to 0.17.0, the Android bridge to 0.7.0, the Python bridge to 0.8.0 and the web app to 0.6.0. The app cannot read reports from a tag still on 0.10.x, and an old bridge does not forward the reports of a tag on 0.11. Paired tags keep their keys: update them over USB-C (Service → Update firmware) and they stay paired.

## Changes

- **New report format (LT3).** A report is now 61 bytes, exactly four AES blocks, with an 8-byte MAC and the 4-byte key commitment that the signed mailbox checks. History records, Wi-Fi packets and Bluetooth packets each have their own length, so a receiver tells them apart by size.
- **State the app used to infer.** Every report carries the exact distance to the tag's schedule anchor, the tag's interval and reporting rhythm, whether its active schedule matches its settings, whether it will flood if nobody answers, its link state, the remaining hold, the check time and its flood budget. The app takes the schedule from the report instead of guessing from gaps, so it shows "schedule not known" only when the schedule really is unknown.
- **Exact command confirmation.** The report carries the full 8-bit command number and a 1-byte fingerprint of the command, so two phones that pick the same number no longer confirm each other's command.
- **KEEP_ANCHOR for every tag.** The firmware version check is gone. When the tag announces its next report, it applies the app's rule for whether the ACK will keep its schedule, so the announced time is right.
- **Bluetooth console adverts tied to the phone's request.** After the phone wakes the console, the tag's advert carries proof of the phone's random salt and cannot be replayed later.
- **Formal checks.** The model in `formal/` runs 21 scenarios and 512 fault histories, and the Lean proof `lt3_schedule_sound` shows that, under its stated assumptions, the app never claims a schedule the tag does not use. The model found three gaps in the apps, all fixed in this release: a report that must flood but gets no answer, a scheduled flood the app missed entirely, and an ACK sent by a second phone.
- **Old compatibility code removed.** After the update the bridges start with an empty ledger or state, and the Python bridge refuses retired config keys instead of ignoring them.

## Upgrading

This release bundles tracker firmware 0.11.0 for Wio Tracker L1 and MeshTracker X1. UF2 files, DFU zips and Heltec tracker and bridge images are attached for web app and standalone users. The standalone Android bridge is 0.7.0, the Python bridge 0.8.0 and the web app 0.6.0.
