# LibreTag Android app 0.16.0 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## One connection to your node

- The bridge for other tags now uses the app's own connection to MeshCore Open. The second client from 0.15.0, **LibreTag bridge**, is gone. You can remove it in MeshCore Open's list of allowed clients.

## Each packet once

- Your node used to get your own ACKs and commands twice: once from the app and once from the bridge part. Now the app hands them to the bridge, and only the bridge sends. It checks them like any mailbox entry and sends each one zero-hop, once, to a tag your node heard directly. Floods and routed sends stay with the bridges near the tag.
- This also works with **Bridge for other tags** off. Off, the bridge sends only your own tags' packets and publishes nothing to the relays for anyone else.

## No stable key for your phone

- A bridge that moves with you should not be followable. The phone now signs every receipt and every announcement with a new key. Owners of other tags cannot link two of them. Each key stays valid for 50 hours, so an owner whose app addressed an older one still reaches your phone.
- Your app now accepts such bridges: it names a bridge that left a one-off receipt in its entries without waiting for an announcement, counts its claims, and no longer reports "bridge offline" when one of them heard your tag.
- The Python, ESP32 and standalone Android bridges need no update. They already count a claim from a key that an entry names.

## Also new since 0.14.6

This is the first public build since 0.14.6, so it also brings what 0.14.7 and 0.15.0 added:

- **Your phone as a bridge for other tags (0.15.0).** While the app is connected to your MeshCore node, the phone also works as a Nostr bridge for everyone's tags: it publishes the reports your radio hears and sends commands and ACKs from the mailbox to tags near you, within the same airtime limits as any bridge. It is on by default. Menu, **Bridge for other tags** turns it off. It stops 15 minutes after your node disappears and uses the relays from the app's settings.
- **Seeed SenseCAP MeshTracker X1 (0.14.7).** The app carries tracker firmware 0.10.5 for the Wio Tracker L1 and the X1 and installs the right one over the cable. On an X1 the app has paired the tag, received its reports through a MeshCore node, confirmed them, and delivered a Track command over Bluetooth. The GPS fix in the field and the battery life on the X1 are not measured yet.

## Upgrading

Install over 0.14.6 or later. Firmware stays at 0.10.5, bridges at Android 0.6.0 and Python 0.7.0.
