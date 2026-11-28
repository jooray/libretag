# LibreTag Android app 0.14.4 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

A fix for a false warning. Two firmware updates in a row were enough for the app to say the tracker keeps restarting, although the tag was fine.

## The restart warning

The app no longer counts restarts you caused yourself: the reset button, switching the tag on, `reboot`, `dfu` and firmware updates. For restarts without a known cause it now wants three within 6 hours, or two if one of them was a crash, a watchdog reset or a brown-out. A tag stuck in a restart loop opens the Bluetooth console after every start, and the app now wants three of those within an hour instead of two. A real loop waits only a few minutes between restarts, so it still crosses that line quickly.

## Firmware

Unchanged: the app carries tracker firmware 0.10.3 (`firmware-0.10.3.md`).

## Upgrading

Install over 0.14.3. Bridges stay at Android 0.6.0 and Python 0.7.0.
