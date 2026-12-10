# LibreTag 0.17.3: tracker firmware 0.11.2, a flood ladder that remembers what worked

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

The app bundles tracker firmware 0.11.2 and offers it under Service → Update firmware. This release also updates the web app (0.6.3), the Android bridge (0.7.1), the Python bridge and tools (0.8.2) and the Heltec bridge image.

## Tracker firmware 0.11.2

- **The tag remembers which flood scope worked.** When a bridge answers a report (an ACK or a command), the tag keeps that scope, and one unanswered report no longer moves it. Once a day at first, then every 2, 4 and at most 7 days, it tries one level narrower and goes back if nobody answers. 0.11.1 started from the narrowest scope again 24 hours after widening, so a tag that reports once a day widened again before every report.
- **Unscoped floods only as the second copy.** The first copy of a report always goes with a regional or country scope, and an unscoped copy goes out at most once a day. In Switzerland and the Netherlands, where repeaters drop unscoped floods, the daily report no longer gets lost.
- **A tag nobody answers goes quiet.** After two full rounds through the scopes without an answer, the tag stops sending second copies (except in Lost mode) and sends only one flood per report. The first answer ends it.
- **ACKs over three repeaters.** A bridge three repeaters away can now answer a report. The tag counts it as proof that its scope works, and keeps flooding.
- **Waiting for an answer scales with the radio.** On slower presets (Germany and the Netherlands use SF8) the tag waits up to 24 s for an ACK before it sends the second copy, instead of 12 s.
- **Border areas.** On a border where both countries use the same radio, the tag keeps its own country's scope and also tries the neighbour's (near Basel `ch` and `de`, near Komárno `sk` and `hu`). The country map is more accurate on coasts and islands: Borkum, Juist, Helgoland and Neuwerk are German.
- **Shorter GPS searches indoors.** In Idle, a search that sees no satellite signal at all stops after 25 s instead of 90 s. Track, Lost, a ping or a report after the tag moved always get the full search, and a short search never follows another one.

## Apps and bridges

- All bridges (Python, Android, Heltec) agree on who sends a routed ACK when several hear the same report, and the second bridge in line steps in after 3 s if the first one fails. A bridge reserves its hourly ACK budget before it claims a report, so it never wins a claim it cannot keep.
- The Android app and the web app no longer show a command as sent when a bridge only claimed an ACK.
- The Android app no longer warns that a tag three repeaters away "is heard but does not get the answers".
- The Heltec bridge resets itself if it hangs, and it syncs its clock every 6 hours, so it can run unattended for weeks.

## Upgrading

Update tags from Service → Update firmware in the app, or with the attached UF2 files and DFU zips (Wio Tracker L1, MeshTracker X1) and the Heltec tracker image. Settings and keys stay. Update Heltec bridges with the attached bridge images (V3 and V4.3). Bridges that are not updated still answer, but next to updated bridges they may send a second ACK for the same report.
