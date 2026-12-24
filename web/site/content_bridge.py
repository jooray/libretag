# Copy for the "Run your own bridge" subpage (bridge/index.html, sk/bridge/index.html).
# EN is the source; SK is translated by a Sonnet subagent. Both went through the humanizer pass.
# Facts come from docs/nostr-mesh-bridge.md 8.9 to 8.11, README.md (bridges), host/bridge.example.toml,
# host/deploy/, the bridge release notes and SPEC.md 3.2. No report cadences or flood counts here.
from content import NPUB

REPO = "https://github.com/jooray/libretag"
CERT = "79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d"

# Code blocks: raw text, HTML-escaped by build.py, the same in every language.
CODE = {
    "code_clone": """git clone https://github.com/jooray/libretag ~/libre-tag
cd ~/libre-tag/host
uv sync --frozen""",
    "code_port": """# macOS
ls /dev/cu.usbmodem*
# Linux
ls /dev/ttyACM* /dev/ttyUSB*

# what the node hears (Ctrl-C to stop); adds #libretag if it is missing
uv run nostrmesh listen -p /dev/ttyACM0 --add-channels""",
    "code_key": """mkdir -p ~/.config/nostrmesh
cp bridge.example.toml ~/.config/nostrmesh/bridge.toml
uv run nostrmesh bridge-key -o ~/.config/nostrmesh/bridge.key""",
    "code_toml": """[radio]
adapter = "companion_serial"    # or "kiss", or "local_api"
port = "/dev/ttyACM0"           # macOS: /dev/cu.usbmodem1101
add_channels = true
regions = ["sk-ke", "sk-vychod", "sk"]  # kraj, macro-region, country

[bridge]
key = "bridge.key"              # next to bridge.toml
name = "my bridge"

[relays]
publish = ["wss://nostr.cypherpunk.today", "wss://relay.primal.net"]

[airtime]                       # must match the node's radio preset
sf = 7
bw_hz = 62500
cr = 5""",
    "code_run": """uv run nostrmesh run -c ~/.config/nostrmesh/bridge.toml""",
    "code_systemd": """mkdir -p ~/.config/systemd/user
cp ~/libre-tag/host/deploy/nostrmesh.service ~/.config/systemd/user/
# check the uv path in ExecStart against: command -v uv
systemctl --user daemon-reload
systemctl --user enable --now nostrmesh
loginctl enable-linger "$USER"      # keep it running after you log out
journalctl --user -u nostrmesh -f   # the log""",
    "code_launchd": """cp ~/libre-tag/host/deploy/local.nostrmesh.plist ~/Library/LaunchAgents/
# replace /Users/YOU with your home directory, check the uv path (command -v uv)
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.nostrmesh.plist
launchctl print gui/$(id -u)/local.nostrmesh   # state, last exit code
tail -f ~/Library/Logs/nostrmesh.log            # the log""",
    "code_adb": """adb forward tcp:8787 tcp:8787
uv run nostrmesh pairing                      # the fingerprint MeshCore Hub will show
uv run nostrmesh listen --adapter local_api   # then adapter = "local_api" in bridge.toml""",
    "code_log": """companion ready, channels {...'#libretag': ...}
connected wss://nostr.cypherpunk.today
connected wss://relay.primal.net
bridge up: uplink on, downlink off, LT2 mailbox on, ...
bridge key npub1..., networks ..., receipts on, ...
announcement ... accepted by 2 relay(s)""",
    "code_status": """uv run nostrmesh status -c ~/.config/nostrmesh/bridge.toml""",
    "code_esp_flash": """# Image from the latest release (V4.3: /dev/cu.usbmodem*, V3: /dev/cu.usbserial-*)
pip install esptool
esptool --chip esp32s3 -p <port> write-flash 0x0 libretag-bridge-<version>-heltec_wifi_lora32_v43.bin
esptool --chip esp32s3 -p <port> write-flash 0x0 libretag-bridge-<version>-heltec_wifi_lora32_v3.bin

# Or build it yourself, in firmware/zephcore (setup: firmware/README.md)
# Heltec WiFi LoRa 32 V4.3 (2 MB PSRAM)
west build -p always -b heltec_wifi_lora32_v43/esp32s3/procpu zephcore -d build-esp-bridge-v43 -- -DEXTRA_CONF_FILE="boards/common/nostr_bridge.conf"
west flash -d build-esp-bridge-v43

# Heltec WiFi LoRa 32 V3 / Wireless Stick Lite V3
west build -p always -b heltec_wifi_lora32_v3/esp32s3/procpu zephcore -d build-esp-bridge-v3 -- -DEXTRA_CONF_FILE="boards/common/nostr_bridge.conf"
west flash -d build-esp-bridge-v3""",
    "code_esp_hw": """cd ~/libre-tag/host
uv run nostrmesh hw scan
uv run nostrmesh hw wifi
uv run nostrmesh hw setup --preset sk --regions sk-ba,sk-tt,sk-zapad,sk
uv run nostrmesh hw status""",
}

PROMPT = """Set up a LibreTag bridge (the "nostrmesh" Python bridge) on this computer. A MeshCore companion node with USB companion firmware is plugged in. Work step by step, show me each command before you run it, and stop and ask when something is unclear.

Rules:
- Use sudo only where a step really needs it, and ask me first with the reason. Never run "curl | bash" or any install script from the internet.
- Never print, cat or paste the contents of key files (bridge.key, *.nsec, ~/.config/nostrmesh/meshcore-open.json). Showing an npub is fine.
- Do not flash firmware or change the node's radio settings.
- Ask me only for what you cannot detect: the region scopes, the preset confirmation and a bridge name.

1. Prerequisites. Check "git --version" and "uv --version". If uv is missing, point me to https://docs.astral.sh/uv/getting-started/installation/ and wait until I have installed it.

2. Code. If ~/libre-tag does not exist: git clone https://github.com/jooray/libretag ~/libre-tag. If it exists: git -C ~/libre-tag pull. Then: cd ~/libre-tag/host && uv sync --frozen

3. Serial port. macOS: ls /dev/cu.usbmodem* /dev/cu.usbserial* 2>/dev/null. Linux: ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null, and ls -l /dev/serial/by-id/ if it exists. One candidate: use it. Several: ask me which one. On Linux, check that my user can open the port: compare the group in "ls -l <port>" with "id". If I am not in that group (usually dialout or uucp), tell me the command "sudo usermod -aG <group> $USER", explain that I have to log out and back in, and wait.

4. Node check. Run "uv run nostrmesh listen -p <port> --add-channels" for about a minute (use a timeout). The log should say "companion ready, channels" with #libretag in the list. If the port cannot be opened, stop and tell me: another program (a MeshCore app, a serial console) may hold it. The bridge needs a node of its own, not one a phone is connected to.

5. Config. mkdir -p ~/.config/nostrmesh. If ~/.config/nostrmesh/bridge.toml already exists, do not overwrite it: show me the changes you would make and ask. Otherwise copy ~/libre-tag/host/bridge.example.toml to ~/.config/nostrmesh/bridge.toml and set:
   - [radio] adapter = "companion_serial", port = the port from step 3, add_channels = true
   - [radio] regions: ask me for my area scopes and my country scope, narrow first, for example ["sk-ke", "sk-vychod", "sk"] or ["sk-ba", "sk-tt", "sk-zapad", "sk"]. Slovak kraj scopes are sk-ba, sk-tt, sk-tn, sk-nr (macro-region sk-zapad), sk-za, sk-bb (sk-stred), sk-ke, sk-po (sk-vychod); the country scope is sk. Czech kraj scopes are cz-pha, cz-stc, cz-jhc, cz-plz, cz-kvk, cz-ulk, cz-lbk, cz-hkk, cz-pak, cz-vys, cz-jmk, cz-olk, cz-zlk and cz-msk; the country scope is cz (no intermediate macro-regions).
   - [airtime] sf, bw_hz, cr: the example has SF7, 62.5 kHz, CR 4/5 (the preset in Slovakia, Czechia and Hungary; Czechia uses 869.432 MHz, Slovakia and Hungary 869.618 MHz). Ask me to confirm that my node uses it, or to give you the right values.
   - [bridge] key = "bridge.key" and name = a short name I choose (suggest one without my name or address).
   - Leave [relays] and every other section at the defaults.

6. Bridge key. If ~/.config/nostrmesh/bridge.key does not exist, run: uv run nostrmesh bridge-key -o ~/.config/nostrmesh/bridge.key. It prints only the npub; keep it for the summary. Check that the file mode is 600.

7. First run, in the foreground: uv run nostrmesh run -c ~/.config/nostrmesh/bridge.toml. Let it run for about two minutes (with a timeout, or in the background and stop it after), then check the log for:
   - "companion ready, channels" with #libretag
   - "connected wss://" for each relay
   - "bridge key npub1"
   - "announcement ... accepted by N relay(s)" with N of 1 or more
   Report every WARNING and ERROR line. "the node runs SF... but [airtime] says ..." means [airtime] must be changed to match the node. If no relay accepted the announcement, stop and show me the relay lines. Make sure this process has exited before step 8, so only one process holds the port.

8. Service.
   Linux (systemd): mkdir -p ~/.config/systemd/user, copy ~/libre-tag/host/deploy/nostrmesh.service there, and set the uv path in ExecStart to the output of "command -v uv" (the checkout path %h/libre-tag/host already fits). Then: systemctl --user daemon-reload && systemctl --user enable --now nostrmesh. Ask me before running loginctl enable-linger "$USER" (it keeps the bridge running when I am logged out). Check: journalctl --user -u nostrmesh -n 50
   macOS (launchd): copy ~/libre-tag/host/deploy/local.nostrmesh.plist to ~/Library/LaunchAgents/, replace /Users/YOU with my home directory and set the uv path to the output of "command -v uv". Then: launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.nostrmesh.plist. Check: launchctl print gui/$(id -u)/local.nostrmesh and tail -n 50 ~/Library/Logs/nostrmesh.log
   In the service log, look for the same lines as in step 7.

9. Summary. Tell me the bridge npub, the regions, the port, where the log is, how to stop the service, and that "uv run nostrmesh status -c ~/.config/nostrmesh/bridge.toml" shows the last heartbeat once the first one is written. Then remind me to tell the LibreTag project that this bridge runs, with its npub and region scope (no exact address): a Nostr message to npub17a09su3mlphlf264ztkh9tc7esmexmqvuw3akttp3rr5735jhcmqucwudu (https://njump.me/npub17a09su3mlphlf264ztkh9tc7esmexmqvuw3akttp3rr5735jhcmqucwudu) or an issue at https://github.com/jooray/libretag/issues."""

A = 'rel="noopener" target="_blank"'

B = {}

B["en"] = {
    "b_title": "Run your own LibreTag bridge",
    "b_desc": "A LibreTag bridge passes encrypted tag reports from the MeshCore mesh to Nostr relays and sends the owner's answers back to the tag. Set one up on an Android phone, a small computer or a standalone ESP32-S3 board.",
    "b_og_alt": "Run your own LibreTag bridge: a MeshCore node and a small program.",
    "b_canonical": "https://cypherpunk.today/libretag/bridge/",
    "b_lang_switch": '<span aria-current="true" lang="en">EN</span><a href="../sk/bridge/" hreflang="sk" lang="sk">SK</a>',
    "b_other_url": "../sk/bridge/", "b_home": "../",
    "b_nav_what": "What it does", "b_nav_why": "Why", "b_nav_phone": "Phone", "b_nav_pc": "Computer", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Check it", "b_nav_tell": "Tell us", "b_nav_agents": "AI agents",
    "b_back": "Back to LibreTag",

    "b_h1": "Run your own bridge",
    "b_lede": "A bridge is a MeshCore radio node and a small program, or a standalone ESP32-S3 board that runs both. It carries LibreTag reports from the mesh to Nostr relays and brings the owner's confirmations and commands back to the tag. Anyone can run one, and every new bridge makes the network sturdier and the shared mesh quieter.",
    "b_cta_phone": "Set up on a phone",
    "b_cta_pc": "Set up on a computer",
    "b_cta_esp": "Standalone ESP32-S3",
    "b_status": "Current versions: Nostr bridge app 0.8.1 and Python bridge 0.9.1 (both previews), and experimental firmware 0.18.0 for standalone Heltec boards. The LibreTag app has been a bridge since version 0.15.0.",

    "b_what_h": "What a bridge does",
    "b_what_p": "It sits between the MeshCore LoRa mesh and the Nostr relays on the internet, and it passes traffic both ways.",
    "b_what1_h": "Listens on the mesh",
    "b_what1_p": "It listens on the <code>#libretag</code> channel. Reports are encrypted for the tag's owner, so the bridge can't read them. It publishes each one to Nostr relays, signed with a new random key.",
    "b_what2_h": "Passes answers back",
    "b_what2_p": "When the owner's app confirms a report, the bridge that heard it sends the confirmation back zero-hop, so no repeater forwards it. For a tag a few repeaters away it answers along that short path. Commands wait in a Nostr mailbox and go out when the tag listens.",
    "b_what3_h": "Checks what it sends",
    "b_what3_p": "It sends only commands signed with the key the tag's own report points to, so a stranger can't use your bridge to talk to someone's tag. It keeps its own airtime limits. When several bridges hear the same report, one of them answers: before sending, each listens briefly for the same answer on air.",

    "b_why_h": "Why run one",
    "b_why_p": "Most of the time a tag sends nothing that repeaters carry. Its report is a quiet zero-hop hello that only radios in range hear. When a bridge or the owner's own node is in range, the confirmation comes back the same way and the tag goes back to sleep. The tag floods a report through the repeaters only when nobody confirmed it, and that is meant to stay the rare fallback.",
    "b_why": [
        ("A quieter mesh", "Every bridge is one more place where a tag gets its answer without sending the report further through the repeaters. The more bridges there are, the less traffic tags put on the community mesh that everyone on MeshCore shares."),
        ("Tags can be found", "Over Nostr the app hears a tag only where some bridge hears it. A bridge in your town means the tags in your town reach their owners, wherever the owners are."),
        ("Nothing to sign up for", "The bridge holds no tag's keys and decrypts nothing. Its only identity is a bridge key it makes for itself, used to announce itself on Nostr and to agree with other bridges on who sends."),
        ("Anyone can run one", "No company runs the bridges. They announce themselves on Nostr, and the app addresses commands to the ones that heard a tag. If you have a MeshCore node and a phone or computer that stays on, you can add one."),
    ],

    "b_need_h": "Pick a setup",
    "b_need_p": "All three follow the same bridge rules. A phone is quicker to set up. On a computer the bridge runs as a service that restarts itself after a failure. A standalone ESP32-S3 board needs no host computer or phone and is still experimental.",
    "b_need_phone_role": "Option A",
    "b_need_phone_h": "Android phone",
    "b_need_phone_p": "A MeshCore companion node over Bluetooth and an Android phone near it, with MeshCore Hub and the LibreTag app. You don't need a tag of your own. The radio stays in MeshCore Hub, so you can keep chatting.",
    "b_need_pc_role": "Option B",
    "b_need_pc_h": "Computer",
    "b_need_pc_p": "A MeshCore companion node on USB and a computer that stays on: a Raspberry Pi, a home server or a Mac. The Python bridge runs as a service that restarts itself.",
    "b_need_esp_role": "Option C · Experimental",
    "b_need_esp_h": "Standalone ESP32-S3",
    "b_need_esp_p": "A single Heltec ESP32-S3 LoRa board (V4.3 or V3 / Wireless Stick Lite V3) running ZephCore directly on Wi-Fi. It doesn't need a Raspberry Pi or a phone.",
    "b_need_btn": "Steps",

    "b_fw_h": "First: the companion node",
    "b_fw_p": "Options A and B need a MeshCore node with <b>companion</b> firmware, not repeater firmware. For a phone, flash the Bluetooth (BLE) companion build for your board. For a computer, flash the USB companion build. You can also use the companion role of <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore on Zephyr), which LibreTag itself is built on. Option C skips this step and flashes its own ZephCore bridge firmware directly.",
    "b_fw_list": "<li>The easiest way to flash MeshCore is the <a href=\"https://meshcore.io/flasher\" " + A + ">MeshCore web flasher</a>, in a browser that supports Web Serial, such as Chrome. Pick your board and the companion firmware (USB or BLE).</li>"
                     "<li>Set the node's radio to the preset your local network uses. In Slovakia and Hungary that is 869.618&nbsp;MHz, 62.5&nbsp;kHz, SF7, CR5; Czechia uses 869.432&nbsp;MHz with the same SF7 / 62.5&nbsp;kHz / CR5. Elsewhere, ask your local MeshCore community.</li>"
                     "<li>A bridge on a computer needs a node of its own. The Python bridge reads the node's whole message queue, so it can't share a node with the phone you chat on.</li>",

    "b_phone_h": "Option A: a bridge on an Android phone",
    "b_phone_p": "The LibreTag app is a bridge too. While it is connected to your node, it passes on the reports of every tag the node hears, not only yours. It reaches the node through the <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> of MeshCore Hub. MeshCore Hub is MeshCore Open with that one small change, built from <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">a pull request to MeshCore Open</a>.",
    "b_phone_steps": "<li>Install MeshCore Hub from <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, which keeps it updated, or as an APK from <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. It installs next to MeshCore Open, but only one of the two can be connected to the radio at a time.</li>"
                     "<li>In MeshCore Hub, connect to your companion node. Then open <i>Settings</i> &gt; <i>App Settings</i> and turn on <i>Keep connected in the background</i>. The Local API is on from the start.</li>"
                     "<li>Install LibreTag from <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> or as an APK from the <a href=\"" + REPO + "/releases/latest\" " + A + ">latest release</a>. Both apps are signed with the same certificate, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Open LibreTag and allow it to run in the background. When MeshCore Hub asks, allow LibreTag and let it add the <code>#libretag</code> channel. If you don't see the question, switch to MeshCore Hub.</li>"
                     "<li>Check it. The top of LibreTag should say <i>mesh</i>, and the menu item <i>Bridge for other tags</i> should say it is on and how much it has sent. The bridge is on by default, and you can turn it off there.</li>",
    "b_phone_note": "The bridge works while the phone is online and the app is connected to your node. It stops 15 minutes after that connection drops and starts again when the node is back. It signs everything with new keys, so it has no npub of its own.",
    "b_phone_alt_h": "The separate Nostr bridge app",
    "b_phone_alt": "The Nostr bridge app does the same job without LibreTag. It also carries messages of other devices on <code>#nostr</code>, and you can set its flood region yourself. Install <code>nostrmesh-bridge-&lt;version&gt;.apk</code> from the <a href=\"" + REPO + "/releases/latest\" " + A + ">latest release</a>, turn on its switch and allow it in MeshCore Hub. On Android 12 and newer also allow <i>Alarms &amp; reminders</i> (Settings &gt; Apps &gt; Special app access), or commands at a set time may go out late. If LibreTag is on the same phone, turn the bridge off in one of them: two bridges on one node send the same packets twice.",

    "b_pc_h": "Option B: a bridge on a computer",
    "b_pc_p": "The Python bridge, <code>nostrmesh</code>, runs on Linux and macOS. It needs <code>git</code> and <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a>, and it can reach the node in three ways:",
    "b_pc_adapters": "<li><b>companion_serial</b>: a companion node on USB. The simplest choice. It answers tags zero-hop, but it can't answer along a path, because the companion doesn't tell it the path of what it heard. Its floods go in the node's own scope.</li>"
                     "<li><b>kiss</b>: a node with KISS modem firmware. The bridge then sees every raw packet, can answer along a short path and scopes its floods itself.</li>"
                     "<li><b>local_api</b>: MeshCore Hub on an Android phone connected over USB, through <code>adb forward</code>. The radio stays in MeshCore Hub.</li>",
    "b_pc_s1_h": "Get the code",
    "b_pc_s1_p": "The service templates expect the checkout in <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Find the node's port",
    "b_pc_s2_p": "On Linux your user has to be in the group that owns the port, usually <code>dialout</code> or <code>uucp</code>. If it isn't, add it once with <code>sudo usermod -aG dialout $USER</code> and log in again. That is the only step that needs sudo.",
    "b_pc_s3_h": "Make the config and the bridge key",
    "b_pc_s3_p": "<code>bridge-key</code> writes the key with mode 600 and prints only its npub. Keep the key file to yourself.",
    "b_pc_s4_h": "Set the radio, the regions and the relays",
    "b_pc_s4_p": "Open <code>~/.config/nostrmesh/bridge.toml</code> and change these lines. <code>bridge.example.toml</code> explains every other setting, and the defaults are fine.",
    "b_pc_s4_list": "<li><code>regions</code> lists the flood scopes the bridge serves, narrow first: your kraj and neighbouring kraje, the macro-region if the country has one, then the country. In Slovakia the kraj scopes are <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (<code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>), and the country is <code>sk</code>. In Czechia they are <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> and <code>cz-msk</code>, and the country is <code>cz</code>. List your own kraj, neighbouring ones you hear tags from, your macro-region, and the country. The bridge lists them in its announcement and answers a report in that report's scope.</li>"
                    "<li><code>[airtime]</code> has to match the node's preset. The example is SF7 / 62.5&nbsp;kHz / CR&nbsp;4/5. With <code>local_api</code> the bridge reads the preset from the node and warns when the config differs.</li>"
                    "<li><code>[relays]</code>: the defaults are the same relays the app and the Android bridge use.</li>",
    "b_pc_s5_h": "Run it once by hand",
    "b_pc_s5_p": "Watch the log for a minute or two (what to look for is <a href=\"#check\">below</a>), then stop it with Ctrl-C.",
    "b_pc_s6_h": "Run it as a service",
    "b_pc_s6_p": "<code>host/deploy/</code> has two templates; nothing installs them for you. The systemd unit restarts the bridge after a failure and never gives up. On Linux:",
    "b_pc_s6_mac": "On macOS, with launchd (it doesn't expand <code>~</code>, so write the full path):",
    "b_pc_adb_h": "Through MeshCore Hub on a phone",
    "b_pc_adb_p": "Plug the phone into the computer and forward the Local API port. MeshCore Hub asks whether to allow the bridge and shows a fingerprint; <code>nostrmesh pairing</code> prints the same one.",

    "b_esp_h": "Option C: standalone ESP32-S3 board (experimental)",
    "b_esp_p": "This experimental option runs the bridge directly on an ESP32-S3 + SX1262 LoRa board using the <code>nostr_bridge</code> role in <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. The board needs only USB power and Wi-Fi.",
    "b_esp_facts": "<li>It runs on the Heltec WiFi LoRa 32 V4.3 (with 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 and Heltec Wireless Stick Lite V3.</li>"
                   "<li>The board joins your Wi-Fi and connects to the Nostr relays over <code>wss://</code> by itself.</li>"
                   "<li>It carries <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) and <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Flash the firmware",
    "b_esp_s1_p": "A Heltec WiFi LoRa 32 V3 doesn't need a computer. Plug it into an Android phone with a USB cable, open LibreTag, and when the app asks what the board should become, choose a bridge. For the other boards, or from a computer, download the bridge image from the <a href=\"" + REPO + "/releases/latest\" " + A + ">latest release</a> and write it over USB with <code>esptool</code>: the <code>heltec_wifi_lora32_v43</code> file for the V4.3, the <code>heltec_wifi_lora32_v3</code> file for the Heltec WiFi LoRa 32 V3 and Wireless Stick Lite V3. The <code>west</code> commands are for building it yourself.",
    "b_esp_s2_h": "Set the Wi-Fi, radio and regions over USB",
    "b_esp_s2_p": "The easiest way is the LibreTag app. Plug the board into the phone and the app opens the bridge screen: pick the Wi-Fi network (2.4 GHz only) and enter its password, then choose the country and region under <i>Area and radio</i>. From a computer, use <code>nostrmesh hw</code> in <code>~/libre-tag/host</code> as above. After that, unplug the board and power it from any USB charger.",
    "b_esp_note": "This firmware is experimental. Expect rough edges and more firmware updates.",

    "b_check_h": "Check that it works",
    "b_check_p": "When the bridge starts, its log should show the node, the relays and the announcement:",
    "b_check_list": "<li><b>The radio.</b> <code>companion ready, channels</code> with <code>#libretag</code> in the list. With the Local API you see the preset and the regions found in the node's catalogue instead.</li><li><b>The relays.</b> <code>connected wss://…</code> for each one.</li><li><b>The announcement.</b> <code>announcement … accepted by N relay(s)</code>. It is a Nostr event (kind 38244) signed by the bridge key, with your regions and the radio state. The bridge sends it at start, regularly and as soon as the radio goes down or comes back. The app reads it to tell an owner that the bridge near their tag is offline, before it raises an alarm.</li><li><b>Warnings.</b> <code>the node runs SF… but [airtime] says …</code> means the config doesn't match the node's preset. <code>radio down (…)</code> means the bridge lost the node. It keeps running, says so in its announcement and tries to bring the node back.</li>",
    "b_check_status": "The bridge writes a regular heartbeat: what it heard and published, airtime used and the radio state. This prints it, and exits with 1 when it is stale, so a cron job can alert you:",
    "b_check_android": "On Android, open <i>Bridge for other tags</i> in the LibreTag menu: it shows whether the bridge is on and how much it has sent. The Nostr bridge app shows the MeshCore Hub and relay status, statistics and an activity list on its main screen. Plug a standalone Heltec into the phone and LibreTag shows its state, or run <code>uv run nostrmesh hw status</code> on a computer.",

    "b_tell_h": "Tell us you run one",
    "b_tell_p": "Once your bridge runs, let us know. We want to know which areas a bridge covers and where one is still missing, so we can tell people what to expect and ask for help where coverage is thin. Send the region scope it serves, and the bridge's npub if it has one. The region is enough; don't send an exact address.",
    "b_tell_nostr": "Message the project on Nostr",
    "b_tell_issue": "Open a GitHub issue",

    "b_ai_h": "For AI agents",
    "b_ai_p": "If you use Claude Code or another coding agent, start it on the computer the node is plugged into and paste this prompt. It sets up the Python bridge with a USB companion node end to end, asks you only for what it can't detect and doesn't print secrets.",
    "b_ai_note": "",
    "b_ai_label": "Prompt for a coding agent",

    "b_more": "The full bridge reference, with every setting and the wire format, is in <a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

B["sk"] = {
    "b_title": "Prevádzkuj vlastný most LibreTag",
    "b_desc": "Most LibreTag posiela šifrované hlásenia tagov z mesh siete MeshCore na relaye Nostru a odpovede majiteľa vracia tagu. Spusti ho na telefóne s Androidom, na malom počítači alebo na samostatnej doske ESP32-S3.",
    "b_og_alt": "Prevádzkuj vlastný most LibreTag: uzol MeshCore a malý program.",
    "b_canonical": "https://cypherpunk.today/libretag/sk/bridge/",
    "b_lang_switch": '<a href="../../bridge/" hreflang="en" lang="en">EN</a><span aria-current="true" lang="sk">SK</span>',
    "b_other_url": "../../bridge/", "b_home": "../",
    "b_nav_what": "Čo robí", "b_nav_why": "Prečo", "b_nav_phone": "Telefón", "b_nav_pc": "Počítač", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Overenie", "b_nav_tell": "Daj vedieť", "b_nav_agents": "AI agenti",
    "b_back": "Späť na LibreTag",

    "b_h1": "Prevádzkuj vlastný most",
    "b_lede": "Most je rádiový uzol MeshCore a malý program, alebo samostatná doska ESP32-S3, ktorá zvládne oboje. Prenáša hlásenia LibreTagu z mesh siete na relaye Nostru a potvrdenia a príkazy majiteľa vracia tagu. Môže ho prevádzkovať ktokoľvek a každý ďalší most robí sieť odolnejšou a komunitný mesh tichším.",
    "b_cta_phone": "Nastaviť na telefóne",
    "b_cta_pc": "Nastaviť na počítači",
    "b_cta_esp": "Samostatné ESP32-S3",
    "b_status": "Aktuálne verzie: aplikácia Nostr most 0.8.1 a most v Pythone 0.9.1 (obe zatiaľ ukážkové) a experimentálny firmvér 0.18.0 pre samostatné dosky Heltec. Aplikácia LibreTag je mostom od verzie 0.15.0.",

    "b_what_h": "Čo most robí",
    "b_what_p": "Stojí medzi LoRa mesh sieťou MeshCore a relayami Nostru na internete a správy prenáša oboma smermi.",
    "b_what1_h": "Počúva mesh",
    "b_what1_p": "Počúva na kanáli <code>#libretag</code>. Hlásenia sú šifrované pre majiteľa tagu, takže ich most prečítať nevie. Každé publikuje na relayoch Nostru, podpísané novým náhodným kľúčom.",
    "b_what2_h": "Vracia odpovede",
    "b_what2_p": "Keď aplikácia majiteľa hlásenie potvrdí, most, ktorý ho počul, pošle potvrdenie späť bez skokov, takže ho žiadny opakovač neposiela ďalej. Tagu, ktorý je pár opakovačov ďaleko, odpovie po tej krátkej ceste. Príkazy čakajú v schránke na Nostri a odídu, keď tag počúva.",
    "b_what3_h": "Kontroluje, čo posiela",
    "b_what3_p": "Posiela len príkazy podpísané kľúčom, na ktorý odkazuje hlásenie samotného tagu, takže cez tvoj most nemôže cudzí človek hovoriť s cudzím tagom. Drží si vlastné limity vysielacieho času. Keď to isté hlásenie počuje viac mostov, odpovie jeden z nich: každý pred odoslaním krátko počúva, či tú istú odpoveď už nevysiela niekto iný.",

    "b_why_h": "Prečo ho prevádzkovať",
    "b_why_p": "Tag väčšinu času nevysiela nič, čo by opakovače prenášali. Hlásenie je tichý pozdrav bez skokov, ktorý počujú len rádiá v dosahu. Keď je v dosahu most alebo uzol majiteľa, potvrdenie sa vráti rovnakou cestou a tag zasa zaspí. Cez opakovače tag hlásenie rozosiela, len keď ho nikto nepotvrdil, a toto má zostať zriedkavá záložná cesta.",
    "b_why": [
        ("Tichší mesh", "Každý most je ďalšie miesto, kde tag dostane odpoveď bez toho, aby hlásenie posielal ďalej cez opakovače. Čím viac mostov, tým menej prevádzky tagy kladú na komunitný mesh, ktorý zdieľa každý používateľ MeshCore."),
        ("Tagy sa dajú nájsť", "Cez Nostr počuje aplikácia tag len tam, kde ho počuje nejaký most. Most v tvojom meste znamená, že tagy z tvojho mesta sa dostanú k majiteľom, nech sú kdekoľvek."),
        ("Bez registrácie", "Most nedrží kľúče žiadneho tagu a nič nedešifruje. Jeho jedinou identitou je kľúč mosta, ktorý si vytvorí sám. Ohlasuje ním seba na Nostri a dohaduje sa ním s ostatnými mostmi, kto odpovie."),
        ("Môže ho mať ktokoľvek", "Mosty nespravuje žiadna firma. Ohlasujú sa na Nostri a aplikácia adresuje príkazy tým, ktoré tag počuli. Ak máš uzol MeshCore a telefón či počítač, ktorý zostáva zapnutý, môžeš pridať ďalší."),
    ],

    "b_need_h": "Vyber si spôsob",
    "b_need_p": "Všetky tri sa riadia rovnakými pravidlami mostov. Telefón sa nastaví rýchlejšie. Na počítači beží most ako služba, ktorá sa po poruche sama reštartuje. Samostatná doska ESP32-S3 nepotrebuje počítač ani telefón a zatiaľ je experimentálna.",
    "b_need_phone_role": "Možnosť A",
    "b_need_phone_h": "Telefón s Androidom",
    "b_need_phone_p": "Uzol MeshCore (companion) cez Bluetooth a telefón s Androidom nablízku, s MeshCore Hub a aplikáciou LibreTag. Vlastný tag nepotrebuješ. Rádio zostáva v MeshCore Hub, takže môžeš ďalej chatovať.",
    "b_need_pc_role": "Možnosť B",
    "b_need_pc_h": "Počítač",
    "b_need_pc_p": "Uzol MeshCore (companion) na USB a počítač, ktorý zostáva zapnutý: Raspberry Pi, domáci server alebo Mac. Most v Pythone beží ako služba, ktorá sa sama reštartuje.",
    "b_need_esp_role": "Možnosť C · Experimentálne",
    "b_need_esp_h": "Samostatné ESP32-S3",
    "b_need_esp_p": "Jediná LoRa doska Heltec ESP32-S3 (V4.3 alebo V3 / Wireless Stick Lite V3) so ZephCore priamo na Wi-Fi. Raspberry Pi ani telefón k nej netreba.",
    "b_need_btn": "Postup",

    "b_fw_h": "Najprv: uzol companion",
    "b_fw_p": "Možnosti A a B potrebujú uzol MeshCore s firmvérom <b>companion</b>, nie s firmvérom opakovača. Pre telefón nahraj build companion pre Bluetooth (BLE) pre svoju dosku. Pre počítač nahraj build companion pre USB. Môžeš použiť aj rolu companion z <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore na Zephyri), na ktorom stojí aj samotný LibreTag. Možnosť C tento krok preskočí a nahrá priamo vlastný firmvér mosta zo ZephCore.",
    "b_fw_list": "<li>MeshCore sa najľahšie nahráva cez <a href=\"https://meshcore.io/flasher\" " + A + ">webový flasher MeshCore</a> v prehliadači s podporou Web Serial, napríklad v Chrome. Vyber svoju dosku a firmvér companion (USB alebo BLE).</li>"
                     "<li>Nastav rádio uzla na preset, ktorý používa miestna sieť. Na Slovensku a v Maďarsku je to 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Česko používa 869,432&nbsp;MHz a rovnaké SF7 / 62,5&nbsp;kHz / CR5. Inde sa opýtaj miestnej komunity MeshCore.</li>"
                     "<li>Most na počítači potrebuje vlastný uzol. Most v Pythone číta celú frontu správ uzla, takže sa o uzol nemôže deliť s telefónom, na ktorom chatuješ.</li>",

    "b_phone_h": "Možnosť A: most na telefóne s Androidom",
    "b_phone_p": "Aplikácia LibreTag je tiež most. Kým je pripojená k tvojmu uzlu, odovzdáva hlásenia všetkých tagov, ktoré uzol počuje, nielen tvojho. K uzlu sa dostane cez <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> v MeshCore Hub. MeshCore Hub je MeshCore Open s touto jednou malou zmenou, zostavený z <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">pull requestu do MeshCore Open</a>.",
    "b_phone_steps": "<li>Nainštaluj MeshCore Hub zo <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, ktorý ho aj aktualizuje, alebo ako APK z <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHubu</a>. Nainštaluje sa vedľa MeshCore Open, ale s rádiom môže byť naraz spojená len jedna z nich.</li>"
                     "<li>V MeshCore Hub sa pripoj k svojmu uzlu companion. Potom otvor <i>Nastavenia</i> &gt; <i>Nastavenia aplikácie</i> a zapni <i>Zostať pripojený na pozadí</i>. Local API je zapnuté od začiatku.</li>"
                     "<li>Nainštaluj LibreTag zo <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> alebo ako APK z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledného vydania</a>. Obe aplikácie sú podpísané rovnakým certifikátom, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Otvor LibreTag a povoľ mu bežať na pozadí. Keď sa MeshCore Hub spýta, povoľ LibreTag a nechaj ho pridať kanál <code>#libretag</code>. Ak otázku nevidíš, prepni sa do MeshCore Hub.</li>"
                     "<li>Over to. Hore v LibreTagu má byť <i>mesh</i> a položka menu <i>Most pre cudzie lokátory</i> má ukazovať, že most je zapnutý a koľko už odoslal. Most je predvolene zapnutý a môžeš ho tam vypnúť.</li>",
    "b_phone_note": "Most funguje, kým je telefón online a aplikácia je pripojená k tvojmu uzlu. Keď sa toto spojenie preruší, o 15 minút sa zastaví a po návrate uzla sa spustí znova. Všetko podpisuje novými kľúčmi, takže nemá vlastný npub.",
    "b_phone_alt_h": "Samostatná aplikácia Nostr most",
    "b_phone_alt": "Aplikácia Nostr most robí to isté bez LibreTagu. Prenáša aj správy iných zariadení na <code>#nostr</code> a oblasť zaplavenia sa nastavuje priamo v nej. Nainštaluj <code>nostrmesh-bridge-&lt;version&gt;.apk</code> z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledného vydania</a>, zapni jej prepínač a povoľ ju v MeshCore Hub. Na Androide 12 a novšom povoľ aj <i>Alarms &amp; reminders</i> (Nastavenia &gt; Aplikácie &gt; Špeciálny prístup aplikácií), inak môžu príkazy v nastavenom čase odísť neskoro. Ak je LibreTag na tom istom telefóne, vypni most v jednej z aplikácií: dva mosty na jednom uzle posielajú tie isté pakety dvakrát.",

    "b_pc_h": "Možnosť B: most na počítači",
    "b_pc_p": "Most v Pythone, <code>nostrmesh</code>, beží na Linuxe a macOS. Potrebuje <code>git</code> a <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> a k uzlu sa vie dostať tromi spôsobmi:",
    "b_pc_adapters": "<li><b>companion_serial</b>: uzol companion na USB. Najjednoduchšia voľba. Tagom odpovedá bez skokov, no po ceste odpovedať nevie, lebo mu companion cestu počutého paketu nepovie. Keď posiela cez opakovače, ide to v oblasti nastavenej v uzle.</li>"
                     "<li><b>kiss</b>: uzol s firmvérom modemu KISS. Most potom vidí každý paket v pôvodnej podobe, vie odpovedať po krátkej ceste a oblasť zaplavenia si nastavuje sám.</li>"
                     "<li><b>local_api</b>: MeshCore Hub na telefóne s Androidom pripojenom cez USB, cez <code>adb forward</code>. Rádio zostáva v MeshCore Hub.</li>",
    "b_pc_s1_h": "Stiahni kód",
    "b_pc_s1_p": "Šablóny služieb počítajú s tým, že repozitár je v <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Nájdi port uzla",
    "b_pc_s2_p": "Na Linuxe musí tvoj používateľ patriť do skupiny, ktorej port patrí, zvyčajne <code>dialout</code> alebo <code>uucp</code>. Ak nepatrí, pridaj ho raz príkazom <code>sudo usermod -aG dialout $USER</code> a prihlás sa znova. Je to jediný krok, ktorý potrebuje sudo.",
    "b_pc_s3_h": "Vytvor konfiguráciu a kľúč mosta",
    "b_pc_s3_p": "<code>bridge-key</code> zapíše kľúč s právami 600 a vypíše len jeho npub. Súbor s kľúčom nikomu nedávaj.",
    "b_pc_s4_h": "Nastav rádio, oblasti a relaye",
    "b_pc_s4_p": "Otvor <code>~/.config/nostrmesh/bridge.toml</code> a zmeň tieto riadky. Všetky ostatné nastavenia vysvetľuje <code>bridge.example.toml</code> a predvolené hodnoty stačia.",
    "b_pc_s4_list": "<li><code>regions</code> uvádza oblasti zaplavenia, ktoré most obsluhuje, od najužšej: najprv kraj a susedné kraje, potom oblasť (ak ju krajina má), nakoniec krajinu. Na Slovensku sú kraje <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (oblasť <code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>) a krajina je <code>sk</code>. V Česku sú to <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> a <code>cz-msk</code> a krajina je <code>cz</code>. Uveď svoj kraj, susedné, z ktorých počuješ tagy, svoju oblasť a krajinu. Most ich uvádza vo svojom ohlásení a na hlásenie odpovedá v jeho oblasti.</li>"
                    "<li><code>[airtime]</code> sa musí zhodovať s presetom uzla. Príklad má SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. S <code>local_api</code> si most preset prečíta z uzla a upozorní, keď sa konfigurácia líši.</li>"
                    "<li><code>[relays]</code>: predvolené sú tie isté relaye, ktoré používa aplikácia a most pre Android.</li>",
    "b_pc_s5_h": "Spusti ho raz ručne",
    "b_pc_s5_p": "Sleduj log minútu či dve (čo hľadať, je <a href=\"#check\">nižšie</a>) a potom ho zastav cez Ctrl-C.",
    "b_pc_s6_h": "Spusti ho ako službu",
    "b_pc_s6_p": "<code>host/deploy/</code> obsahuje dve šablóny. Nič ich za teba nenainštaluje. Jednotka systemd po poruche most reštartuje a nikdy to nevzdá. Na Linuxe:",
    "b_pc_s6_mac": "Na macOS cez launchd (ten nerozbaľuje <code>~</code>, takže napíš celú cestu):",
    "b_pc_adb_h": "Cez MeshCore Hub na telefóne",
    "b_pc_adb_p": "Pripoj telefón k počítaču a presmeruj port Local API. MeshCore Hub sa spýta, či povoliť most, a ukáže odtlačok. Ten istý vypíše <code>nostrmesh pairing</code>.",

    "b_esp_h": "Možnosť C: samostatná doska ESP32-S3 (experimentálne)",
    "b_esp_p": "Táto experimentálna možnosť spúšťa most priamo na doske ESP32-S3 + SX1262 LoRa s rolou <code>nostr_bridge</code> zo <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Dosku stačí napájať cez USB a pripojiť na Wi-Fi.",
    "b_esp_facts": "<li>Beží na doskách Heltec WiFi LoRa 32 V4.3 (s 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 a Heltec Wireless Stick Lite V3.</li>"
                   "<li>Na Wi-Fi a k relayom Nostru (cez <code>wss://</code>) sa doska pripája sama.</li>"
                   "<li>Prenáša <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) a <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Nahraj firmvér",
    "b_esp_s1_p": "Heltec WiFi LoRa 32 V3 nepotrebuje počítač. Pripoj ho k telefónu s Androidom káblom USB, otvor LibreTag a keď sa aplikácia spýta, čím sa má doska stať, vyber most. Pre ostatné dosky alebo z počítača stiahni obraz mosta z <a href=\"" + REPO + "/releases/latest\" " + A + ">posledného vydania</a> a nahraj ho cez USB nástrojom <code>esptool</code>: súbor <code>heltec_wifi_lora32_v43</code> pre V4.3, súbor <code>heltec_wifi_lora32_v3</code> pre Heltec WiFi LoRa 32 V3 a Wireless Stick Lite V3. Príkazy pre <code>west</code> potrebuješ, len ak si ho chceš zostaviť zo zdrojového kódu.",
    "b_esp_s2_h": "Nastav Wi-Fi, rádio a oblasti cez USB",
    "b_esp_s2_p": "Najjednoduchšie je to v aplikácii LibreTag. Pripoj dosku k telefónu a aplikácia otvorí obrazovku mosta: vyber sieť Wi-Fi (len 2,4 GHz) a zadaj jej heslo, potom v časti <i>Oblasť a rádio</i> vyber krajinu a oblasť. Z počítača použi <code>nostrmesh hw</code> v <code>~/libre-tag/host</code> ako vyššie. Potom dosku odpoj a napájaj z ľubovoľnej USB nabíjačky.",
    "b_esp_note": "Firmvér je experimentálny. Počítaj s nedorobkami a s ďalšími aktualizáciami.",

    "b_check_h": "Over, že funguje",
    "b_check_p": "Po spustení mosta by log mal ukázať uzol, relaye a ohlásenie:",
    "b_check_list": "<li><b>Rádio.</b> <code>companion ready, channels</code> a v zozname <code>#libretag</code>. S Local API uvidíš namiesto toho preset a oblasti nájdené v katalógu uzla.</li><li><b>Relaye.</b> <code>connected wss://…</code> pre každý z nich.</li><li><b>Ohlásenie.</b> <code>announcement … accepted by N relay(s)</code>. Je to udalosť Nostru (kind 38244) podpísaná kľúčom mosta, s oblasťami a stavom rádia. Most ju pošle pri štarte, pravidelne a hneď, ako rádio vypadne alebo sa vráti. Aplikácia z nej zistí, že most blízko tagu je offline, a povie to majiteľovi skôr, než spustí alarm.</li><li><b>Varovania.</b> <code>the node runs SF… but [airtime] says …</code> znamená, že konfigurácia nesedí s presetom uzla. <code>radio down (…)</code> znamená, že most uzol stratil. Beží ďalej, napíše to vo svojom ohlásení a snaží sa uzol obnoviť.</li>",
    "b_check_status": "Most pravidelne zapisuje kontrolný záznam: čo počul a publikoval, použitý vysielací čas a stav rádia. Tento príkaz ho vypíše a skončí s kódom 1, keď je záznam zastaraný, takže ťa môže upozorniť úloha v crone:",
    "b_check_android": "Na Androide otvor v menu LibreTagu položku <i>Most pre cudzie lokátory</i>: ukáže, či je most zapnutý a koľko už odoslal. Aplikácia Nostr most ukazuje na hlavnej obrazovke stav MeshCore Hub a relayov, štatistiky a zoznam udalostí. Samostatný Heltec pripoj k telefónu a LibreTag ukáže jeho stav, alebo na počítači spusti <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Daj nám vedieť, že ho prevádzkuješ",
    "b_tell_p": "Keď tvoj most beží, daj nám vedieť. Chceme vedieť, ktoré oblasti most pokrýva a kde ešte chýba, aby sme ľuďom vedeli povedať, čo čakať, a požiadať o pomoc tam, kde je pokrytie slabé. Pošli oblasť, ktorú obsluhuje, a npub mosta, ak ho má. Stačí oblasť, presnú adresu neposielaj.",
    "b_tell_nostr": "Napíš projektu na Nostri",
    "b_tell_issue": "Otvor issue na GitHube",

    "b_ai_h": "Pre AI agentov",
    "b_ai_p": "Ak používaš Claude Code alebo iného programovacieho agenta, spusti ho na počítači, do ktorého je uzol zapojený, a vlož mu tento prompt. Nastaví most v Pythone s uzlom companion na USB od začiatku do konca, opýta sa ťa len na to, čo sám nezistí, a tajné údaje nevypisuje.",
    "b_ai_note": "Prompt nižšie zostáva v angličtine, s programovacími agentmi funguje najlepšie. Vlož ho celý.",
    "b_ai_label": "Prompt pre programovacieho agenta",

    "b_more": "Úplný popis mosta, so všetkými nastaveniami a formátom správ, je v <a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}
