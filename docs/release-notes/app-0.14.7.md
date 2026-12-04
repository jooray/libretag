# LibreTag Android app 0.14.7 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## Firmware update for the MeshTracker X1

- The app now includes tracker firmware 0.10.5 for two boards: the Wio Tracker L1 and the Seeed SenseCAP MeshTracker X1. **Service > Update firmware** installs the one that matches the tag on the cable. If the tag is already in its bootloader, the app recognises it and continues with the right package for the X1 or the Wio.
- The X1 bootloader has its own USB IDs, and the app accepts them.
- If the app build has no package for the connected board, it points to the computer guide instead of offering an install.

## Firmware

0.10.5, now also built for the X1 (`firmware/README.md`). On the X1 the GPS fix in the field and the battery life are not measured yet.

## Upgrading

Install over 0.14.6. Bridges stay at Android 0.6.0 and Python 0.7.0.
