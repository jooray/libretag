# LibreTag 0.17.2: tracker firmware 0.11.1, flood regions in six more countries

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

The app bundles tracker firmware 0.11.1 and offers it under Service → Update firmware. The web app (0.6.2), Android bridge (0.7.0) and Python bridge stay as they were. The Python tools are 0.8.1, because their reference of the flood ladder follows the firmware.

## Tracker firmware 0.11.1

- **A report widens its flood scope until a bridge answers.** The tag starts with the narrowest scope it knows (kraj, Bundesland, province), and if no ACK or command comes back it tries the next level on the following report: the wider region, then the country. Before, a repeater that merely repeated the packet counted as success, so a tag could stay on a scope that repeaters carried but no bridge heard. When no ACK or command comes within 12 s, a report that matters (the tag moved, a heartbeat, every report in Track and Lost) sends one more copy a level wider in the same wake-up. Unscoped floods are used at most once in 24 hours. An ACK that came over a routed path keeps the level, an ACK from a nearby bridge, a move to another area, or 24 hours after widening start from the narrow end again.
- **Flood regions for Austria, Germany, the Netherlands, Hungary, Switzerland and Poland.** The tag now sends with the country region (`at`, `de`, `nl`, `hu`, `ch`, `pl`) instead of unscoped. Austria also has its nine Bundesländer under `at-ost`, `at-sued` and `at-west`, Germany its sixteen Länder (`de-by`, `de-be` and so on), and the Netherlands its twelve provinces. The names follow the regional MeshCore communities. Hungary, Switzerland and Poland have a country level only. Radio presets did not change.
- **Some repeaters do not forward unscoped floods.** The Swiss and Dutch guides tell operators to deny them, so the ladder cycles through the scoped levels and does not rely on an unscoped copy to get through.
- **Listening after a check no longer stops after 5 seconds.** The watchdog that guards each phase of a wake-up kept the phase from the previous wake-up and took the new listening window for a stall. It now starts fresh at every wake-up.

## Upgrading

Update tags from Service → Update firmware in the app, or with the attached UF2 files and DFU zips (Wio Tracker L1, MeshTracker X1) and the Heltec image. Settings and keys stay. Bridges need no update: they answer in the scope of the report they heard. The attached Heltec bridge image is the same as in 0.17.1.
