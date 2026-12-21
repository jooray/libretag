# LibreTag 0.18.2: bridge regions for Austria, Germany and the Netherlands

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

Only the Android app changes (0.18.2). Everything else is as in 0.18.0.

## What changed

- **Bridge area picker: Austria, Germany and the Netherlands by region.** A tag there first reports in its Bundesland or province, then widens. 0.18.1 set a bridge in these countries to the country's region only, so it missed that first step. Now you pick the Bundesland or province, and the bridge listens there, in the neighbouring ones, in the Austrian macro-region (ost, süd, west) and in the country.
- **Borders on the same radio.** A bridge in a Bundesland next to Germany or Switzerland, or a German Land next to Austria, Switzerland or Poland, can also listen in the neighbour country's region, the same way as on the Slovak and Hungarian border.

0.18.1 brought the Bridge screen: set up a Heltec bridge over a USB cable (Wi-Fi from a list, area and radio, relays, counters, restart) and install the bridge firmware on a Heltec V3 from the app. See `app-0.18.1.md`.

## Upgrading

Install the APK over the old one or update from Zapstore. Nothing else needs an update.
