# LibreTag Android app 0.14.3 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

A small release after a field test: the app answers a tag on the move better, and it works with MeshCore Hub.

## Confirmations for a tag on the move

When the tag floods and a bridge hears it through one or two repeaters, the bridge can send your app's confirmation back along the same path. Until now the app asked for that only when the tag stood still. For a tag that had moved it sent a confirmation only a bridge right next to the tag could deliver, so the tag usually didn't get it and flooded once more.

Now every flood gets both kinds. The path is the one that flood took a few seconds earlier, so it is fresh. The tag forgets it on its own once it moves on.

## MeshCore Hub

The app now also finds MeshCore Hub, a build of MeshCore Open with the Local API, installed from Zapstore. It is only a small change on top of MeshCore Open. The app tries Hub first and MeshCore Open second, both for confirmations through your own node and for the Open button.

## Firmware

The app carries tracker firmware 0.10.3 and offers the update over the cable or Bluetooth. With it, the tag starts a flood in the kraj it is in, anywhere in Slovakia, instead of the whole country (`firmware-0.10.3.md`).

## Upgrading

Install over 0.14.2. Bridges stay at Android 0.6.0 and Python 0.7.0.
