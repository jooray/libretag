# LibreTag 0.18.1: set up a Heltec bridge from the app

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

Only the Android app changes (0.18.1). The tracker firmware stays 0.12.0, and the bridges, the web app and the Heltec bridge images are the same as in 0.18.0.

## What changed

A Heltec board running the LibreTag bridge connects the mesh to the internet over Wi-Fi. Until now its Wi-Fi, radio and regions could only be set from a computer. The app does it now over a USB cable.

- **Bridge screen.** Plug a Heltec bridge into the phone and the app opens it. It shows whether the bridge is online, its Wi-Fi, how many Nostr relays it reaches, its radio and the regions it listens in.
- **Wi-Fi from a list.** The bridge scans the networks around it, you pick one and type the password. The app waits until the bridge is online. The bridge only uses 2.4 GHz networks.
- **Area and radio.** Pick the country, and in Slovakia or Czechia the kraj. The app sets the country's radio and the regions: the kraj, the neighbouring kraje, the Slovak macro-region and the country. Hungary, Austria, Germany, Poland, Switzerland and the Netherlands are there too. A bridge near a border with a country on the same radio (Slovakia and Hungary, or Austria, Germany, Poland and Switzerland) can listen in the neighbour's region as well, because a tag close to that border also reports there.
- **Relays, counters, restart.** Add or remove Nostr relays, go back to the defaults, read the bridge's counters, restart it.
- **Install the bridge from the app.** A Heltec WiFi LoRa 32 V3 with other firmware (or LibreTag tag firmware) now asks whether it should become a bridge (recommended) or a tag. A Heltec has no GPS, so as a tag it can only tell its place from Wi-Fi. The app carries bridge firmware 0.18.0 and installs it over the cable; an existing bridge keeps its settings and identity. The Heltec V4.3 can be set up from the app but not yet flashed from it.

The full list is in `CHANGELOG.md`.

## Upgrading

Install the APK over the old one or update from Zapstore. Nothing else needs an update.
