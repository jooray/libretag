# LibreTag Android app 0.15.0 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## Your phone as a bridge for other tags

- While the app is connected to your MeshCore node, the phone also works as a Nostr bridge for everyone's tags. People who carry a node around now carry a bridge with it.
- It publishes the LibreTag reports your radio hears to Nostr relays. They are encrypted and the phone cannot read them. It also sends commands and ACKs that owners left in the Nostr mailbox to tags near you, as any other bridge does: the same airtime budget (0.1 % of an hour on `#libretag`), the same claim round with other bridges, receipts and an hourly announcement under the phone's own bridge key.
- It is on by default. Menu, **Bridge for other tags** shows what it has sent so far and has a **Turn off** button.
- The first time, MeshCore Open or MeshCore Hub asks you to allow a second client, **LibreTag bridge**. It listens on `#libretag`, and on `#nostr` and `#roadstr` only when the radio already has those channels; it never asks to add them.
- It runs only while the app's own connection to the node is up, and stops 15 minutes after the node disappears. A phone without a node uses no data for it.
- It uses the relays from the app's settings.

## For developers

The bridge code moved from `android-bridge/app` into the Android library module `android-bridge/bridge`. The standalone Nostr bridge app (unchanged behaviour, still 0.6.0) and LibreTag both build it. Its tests moved with it.

## Upgrading

Install over 0.14.7. Firmware stays at 0.10.5, bridges at Android 0.6.0 and Python 0.7.0. If you also run the standalone Nostr bridge app on the same phone, turn one of them off: two bridges on one node only send the same packets twice.
