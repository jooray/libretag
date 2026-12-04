# LibreTag Android app 0.16.1 (preview)

Signing certificate SHA-256: `79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d`. Android 8.0 or newer.

## Commands at check times from your own node

- A command waiting for the tag's next check time now goes out from your own node at that time even if your node did not hear the tag's last report. The tag listens at its check times wherever its report went, so if it is within reach of your node, it gets the command without a bridge. Your node sends it once, zero-hop. It never floods it.
- Before, your node sent a command at a check time only after hearing the report before it directly.

## Firmware 0.10.6

- The app carries tracker firmware 0.10.6 for the Wio Tracker L1 and the MeshTracker X1 (`firmware-0.10.6.md`). A tag now answers a command with one report, not one for every copy of the command that reaches it.

## Upgrading

Install over 0.16.0. The bridges stay at Android 0.6.0 and Python 0.7.0, and the web app at 0.5.1.
