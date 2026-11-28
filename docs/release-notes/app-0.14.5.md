# LibreTag Android app 0.14.5 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

Two fixes from a field test, and firmware 0.10.4.

## The tracking interval

When tracking was switched on outside the app, for example from the USB console or from another phone, the card said "Tracking every 5 min", the app's default, whatever the tag really did. Now the app works the interval out from the time between the last two tracking reports and rounds it to the nearest choice (2, 5, 10, 15 or 30 min). A lost report in between doesn't throw it off. Until there are two such reports the card says just "Tracking".

## Confirmations counted as refused

A report that reached the app from two relays at once made it send the same confirmation twice. The relay took it, but the app waited 15 seconds for an answer it had already received, counted the confirmation as refused and sent extra, later ones. The app now sends an event that is already on its way only once.

## Firmware

The app carries tracker firmware 0.10.4: kraj scopes in Czechia (`firmware-0.10.4.md`). It offers the update over the cable or Bluetooth.

## Upgrading

Install over 0.14.4. Bridges stay at Android 0.6.0 and Python 0.7.0.
