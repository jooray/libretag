# LibreTag Android app 0.16.2 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## Anchors follow the bridges that hear the tag

- When a new bridge with a stable key starts hearing your tag, the app publishes the upcoming anchors again naming it so it can lock the tag's key and answer with ACKs and commands. When no bridge hears the tag any more, anchors go out open.

## Reliable command delivery across bridges

- **Timed slots stay alive until a send happens:** a routine report between check slots no longer closes a pending command group prematurely on the in-app bridge, the standalone Android bridge (0.6.1), the Python bridge (0.7.1), or the ZephCore bridge node.
- **Zero-hop commands do not cancel bridge sends:** overhearing a zero-hop command from your own phone no longer stops a nearby bridge from delivering the command along its route or flood.
- **Tighter confirmation and lifetimes:** command confirmation rejects stale reports older than when the command was queued; timed entries stay within the 25 h bridge window and keep the original command expiration on republish; custom short check windows (< 15 s) skip the 12 s fallback.
- **ZephCore bridge node (Heltec):** receipts last 48 h, multi-bridge entries are matched properly, failed radio TX is retried instead of being marked duplicate, armed fallback floods cancel on the tag's answer, `done` claims require local report evidence, and entry expirations are capped.

## Upgrading

Install over 0.16.1. Tracker firmware stays at 0.10.6 (bundled for Wio Tracker L1 and MeshTracker X1). Standalone Android bridge is 0.6.1, Python bridge is 0.7.1, and the web app is 0.5.4.
