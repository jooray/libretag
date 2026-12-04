# German copy. Translated from the EN source in content.py and content_bridge.py, same terms as the app
# (values-de): Tracker, Brücke, Flood, Modus Verloren, Verfolgen, Piepen. Informal "du".
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "de_DE",
    "title": "LibreTag: ein offener GPS-Tracker im MeshCore-Mesh",
    "desc": "Ein offener GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann: Nostr-Brücken und kein Firmenserver dazwischen. Ohne SIM-Karte, ohne Cloud, ohne Konto. Nur deine Schlüssel können die Positionen lesen.",
    "og_alt": "LibreTag: ein GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann. Nur du kannst lesen, wo er ist.",
    "skip": "Zum Inhalt springen",
    "nav_label": "Hauptmenü",
    "nav_how": "So funktioniert es", "nav_privacy": "Privatsphäre", "nav_features": "Funktionen", "nav_hw": "Hardware", "nav_news": "Neuigkeiten", "nav_get": "Herunterladen", "nav_bridge": "Eine Brücke betreiben",
    "news_h": "Neues aus dem Projekt",
    "news_p": "Neue Versionen und Notizen aus den Tests, veröffentlicht auf dem Nostr-Konto des Projekts.",

    "h1": "Ein GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann. Nur du kannst lesen, wo er ist.",
    "lede": "LibreTag spricht meist mit der nächsten Nostr-Brücke, einem kleinen Funkknoten mit einem Programm, das jeder überall betreiben kann. Es funktioniert ohne SIM-Karte, Cloud und Konto, und kein Firmenserver sitzt dazwischen. Nur die Schlüssel des Besitzers können die Positionen lesen. Die Funkstrecke ist MeshCore LoRa, und der Tracker geht erst ins weitere Mesh, wenn in der Nähe niemand antwortet. Hat er keinen GPS-Fix, zeigt die App ein Gebiet statt eines erfundenen Punkts.",
    "cta_get": "App herunterladen", "cta_how": "So funktioniert es",
    "status": "Stand: ein funktionierender Prototyp. Der Tracker läuft auf echter Hardware. App und Brücken sind noch am Anfang.",
    "hero_alt": "Ein Birkenstamm mit einer rot-weißen Wegmarkierung und einem kleinen Gepäckanhänger an einem Ast, vor nebligen Hügeln.",
    "plates_label": "Beispiel für zwei Tracker in der App",
    "plates_cap": "Zwei Tracker, wie die App sie zeigt (Beispiel)",
    "p1_name": "Auto", "p1_kind": "Gegenstand", "p1_st": "Empfangen vor 12&nbsp;Min. · nächste ~14:31", "p1_age": "12&nbsp;Min.",
    "p1_ticket": "Piepen · geht ~14:31 raus",
    "p2_name": "Rucksack", "p2_kind": "Gegenstand", "p2_st": "Empfangen vor 41&nbsp;Min. · nächste ~14:50",
    "p2_pos": "Kein GPS · Gebiet ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;Min.",

    "what_h": "Was es ist",
    "what_p": "LibreTag ist ein kleiner Tracker für ein Auto, eine Tasche oder den Rucksack eines Kindes. Er schläft fast die ganze Zeit. Wacht er zum Melden auf, sucht er einen GPS-Fix und sendet ein verschlüsseltes Paket, zuerst als leises Hallo, das nur Funkgeräte in Reichweite hören. Deine App bestätigt es. Nur wenn niemand bestätigt oder etwas Wichtiges passiert, läuft die Meldung weiter durch das Mesh. Bei jeder Prüfung hört der Tracker auch auf deine Befehle und schläft dann wieder ein.",
    "what1_h": "Funk statt Mobilfunknetz",
    "what1_p": "Der Tracker spricht per LoRa mit dem MeshCore-Protokoll. Es gibt keine SIM-Karte zu kaufen und keinen Datentarif zu bezahlen. Meist braucht er nur eine Brücke oder deinen eigenen Knoten in Reichweite.",
    "what2_h": "Niemand in der Mitte",
    "what2_p": "Zwischen Tracker und Handy liegen Brücken und Nostr-Relays, und jeder kann jedes davon überall betreiben. Kein Firmenserver speichert deine Positionen. Du legst kein Konto an. Die Meldungen sind verschlüsselt, also können nur die Schlüssel des Besitzers sie lesen.",
    "what3_h": "Koppeln per Kabel",
    "what3_p": "Du koppelst den Tracker mit einem USB-C-Kabel. Das ist die ganze Einrichtung, und ein Konto legst du nie an. Spätere Änderungen laufen per Kabel oder über Bluetooth.",

    "how_h": "So funktioniert es",
    "how_p": "Der Tracker schläft die meiste Zeit, um Akku zu sparen. Ein Aufwachen mit Meldung folgt diesem Ablauf.",
    "c1_h": "Schlafen", "c1_p": "Die meiste Zeit. Der Weckzeitpunkt schwankt um etwa ±10&nbsp;%, damit niemand daraus einen Takt ablesen kann.",
    "c2_h": "GPS suchen", "c2_p": "Er wartet bis zu 90&nbsp;Sekunden auf einen Fix und merkt sich die Repeater, die er hört.",
    "c3_h": "Melden", "c3_p": "Ein versiegeltes Paket geht raus, zuerst als leises Hallo, das nur Funkgeräte in Reichweite hören. Sonst wird nichts gesendet.",
    "c4_h": "Lauschen", "c4_p": "Ein kurzes Fenster. Hier kommt die Bestätigung deiner App an und auch ein Befehl von dir, übers Mesh oder, wenn dein Handy in der Nähe ist, über Bluetooth.",
    "c5_h": "Wieder schlafen", "c5_p": "Ein Befehl, falls einer ankam, wird jetzt ausgeführt. Hat niemand das Hallo bestätigt und es ist wichtig, geht die Meldung zuerst weiter hinaus.",
    "mesh_h": "Übers Mesh",
    "mesh_p": "Das erste Paket ist ein Zero-Hop-Hallo: Repeater leiten es nicht weiter, es braucht also fast keine gemeinsame Sendezeit. Dein eigener MeshCore-Knoten oder eine Brücke in Reichweite hört es, und deine App antwortet mit einer kurzen Bestätigung, die nur die Schlüssel des Besitzers erzeugen können. Der Tracker flutet die Meldung nur dann über die Repeater, wenn niemand sie bestätigt hat und der Tracker sich bewegt hat oder zu lange still war, oder wenn etwas Wichtiges passiert: ein beantworteter Befehl, ein schwacher Akku, ein Neustart. Der Flood beginnt in der engsten MeshCore-Region, in der eine Brücke lauscht, dann folgt die Region des Landes, und ohne Scope erst als letzter Schritt. Hört man keinen Repeater, der ihn weitergibt, sendet der Tracker eine weitere Kopie. Das weitere Mesh ist ein Notweg, nicht der Normalfall: Ein Tracker in der Nähe einer Brücke oder deines Knotens flutet meist gar nicht. Ein Handy an deinem eigenen Knoten hört das Hallo direkt, und liegt der Tracker in der Reichweite dieses Knotens, geht ein Befehl direkt von ihm aus, nur an Funkgeräte in Reichweite. Das braucht vorerst unser angepasstes MeshCore Open, siehe <a href=\"#own-node\">Dein eigener Knoten</a>.",
    "nostr_h": "Über Nostr-Brücken",
    "nostr_p": "Eine Brücke ist ein MeshCore-Knoten plus ein kleines Programm, das veröffentlicht, was der Knoten hört, auf Nostr-Relays. Sie entschlüsselt nichts und signiert jede Meldung mit einem zufälligen Schlüssel. Jeder kann eine betreiben, überall, und je mehr Brücken es gibt, desto mehr Hallos werden ohne Flood bestätigt, und das Mesh bleibt ruhiger. Dank der Brücken findet die App den Tracker auch in einer anderen Stadt oder einem anderen Land. Bestätigt deine App ein Hallo über Nostr, sendet die Brücke, die den Tracker gehört hat, die Bestätigung. Befehle laufen genauso: Die App legt sie in einem Nostr-Postfach ab, und eine Brücke, die den Tracker gehört hat, sendet sie, wenn der Tracker lauscht. Der Tracker macht das leise bei den regelmäßigen Prüfungen und sendet nichts, während er lauscht. Brücken kündigen sich auf Nostr an, damit die App einen Befehl an die richten kann, die deinen Tracker gehört haben. <a href=\"bridge/\">Betreibe deine eigene Brücke</a>.",
    "how_note": "Ohne eigenen Knoten arbeitet die App über das USB-Kabel oder Bluetooth (Koppeln und Einstellungen) und über Nostr. Meldungen und Befehle laufen dann über Brücken zwischen MeshCore und Nostr, also muss eine Brücke in Reichweite des Trackers sein, in seinem Land oder Gebiet. Ist keine Brücke in der Nähe, kommen über Nostr keine Meldungen an.",
    "cmd_h": "Befehle",
    "cmd_p": "Modus Verloren (der Tracker meldet einen Tag lang oft), Verfolgen für eine begrenzte Zeit in einem Intervall deiner Wahl, Piepen, ein Bluetooth-Scan und „Bluetooth aus der Ferne öffnen“. Modus Verloren und Verfolgen lassen sich vorzeitig beenden. Der Tracker schläft, also geht ein Befehl raus, wenn er das nächste Mal lauscht, und die App sagt dir wann und auf welchem Weg: „Piepen · geht ~14:31 raus“, dann „bestätigt“, sobald der Tracker antwortet. Ist dein Handy neben dem Tracker, geht der Befehl über Bluetooth, sonst von deinem eigenen Knoten, wenn der Tracker in dessen Reichweite ist, und über die Brücken, wenn ihn beides nicht erreicht.",

    "nogps_h": "Kein GPS? Du bekommst ein Gebiet und wie sicher es ist",
    "nogps_p1": "In einer Garage oder unter dichter Abdeckung hat der Tracker womöglich keinen Fix. Jede Meldung enthält außerdem bis zu fünf MeshCore-Repeater, die der Tracker gehört hat, und seinen letzten GPS-Fix mit Zeit.",
    "nogps_p2": "Die App gleicht diese Repeater mit einer öffentlichen Repeater-Karte ab (etwa 55.000 Repeater, einmal geladen und nach 30&nbsp;Tagen aktualisiert) und zeichnet zwei Gebiete, eines bei 68&nbsp;% und eines bei 95&nbsp;%. Es ist ein Gebiet, kein Punkt. Wird ein Repeater-Code von mehreren Repeatern geteilt, sagt die App, dass sie es nicht unterscheiden kann, statt zu raten.",
    "nogps_p3": "Mit echten Daten lag die Schätzung etwa 1 bis 1,4&nbsp;km daneben. Nimm sie als Stelle, an der du mit der Suche anfängst. Deine Positionen gehen nie an einen Geocoder.",
    "map_title": "Karte mit einem geschätzten Gebiet", "map_desc": "Eine Karte mit vier Repeatern, einer Tracker-Markierung in der Mitte und zwei gestrichelten Kreisen, der innere für 68 Prozent und der äußere für 95 Prozent.",
    "map_cap": "Illustration mit synthetischen Daten. Quadrate sind Repeater, die der Tracker gehört hat.",

    "priv_h": "Nur der Besitzer kann es lesen",
    "priv_p": "Jede Funktion wird daran gemessen, was ein Dieb mit dem Gerät, ein Relay-Betreiber oder jemand mit einem Funkgerät daraus lernen kann.",
    "priv1_h": "Versiegelte Meldungen",
    "priv1_p": "Meldungen sind im SIV-Modus verschlüsselt, ein wiederholter Zähler verrät also nichts.",
    "priv2_h": "Jedes Mal ein neues Kennzeichen",
    "priv2_p": "Jede Meldung trägt ein wechselndes 4-Byte-Kennzeichen statt einer festen Identität. Nur du kannst sagen, zu welchem Tracker ein Paket gehört.",
    "priv3_h": "Eine Schlüssel-Ratsche",
    "priv3_p": "Die Schlüssel rücken alle 64&nbsp;Meldungen weiter, und die alten werden auf dem Tracker überschrieben. Wer ihn stiehlt und ausliest, kann ältere Meldungen nicht lesen.",
    "priv4_h": "Ein gesperrter USB-Port",
    "priv4_p": "Nach dem Koppeln verlässt der Schlüssel den Tracker, und seine USB-Konsole sperrt sich. Nur deine App kann sie entsperren.",
    "honest_h": "Was ein Beobachter per Funk noch sieht",
    "honest_p": "Dass eine LibreTag-Meldung gesendet wurde, und ungefähr wo, vom ersten Repeater auf ihrem Weg aus. Er sieht nicht, welcher Tracker es war und was die Meldung sagt. Der Kanal #libretag selbst ist öffentlich. Lauscht der Tracker per Bluetooth, sieht ein Handy in der Nähe ein Gerät, das von einer privaten Adresse aus sendet, aber nicht, welcher Tracker es ist, und ohne deinen Schlüssel antwortet der Tracker auf nichts.",
    "priv5_h": "Signierte Befehle",
    "priv5_p": "Jede Meldung verweist auf einen Schlüssel, mit dem nur du und die Personen signieren können, denen du die Steuerung des Trackers gegeben hast. Brücken senden nur Befehle, die damit signiert sind, also kann ein Fremder keine Brücke dazu bringen, etwas an deinen Tracker zu senden.",

    "feat_h": "Was heute funktioniert",
    "feat_p": "Diese Funktionen gibt es in der aktuellen App und Firmware.",
    "features": [
        ("Orte", "Tippe auf die Karte, wo der Tracker normalerweise liegt, zum Beispiel zu Hause oder in der Garage. In einem Ort bleibt der Tracker ruhig: Funkgeräte in der Nähe hören ein kurzes Hallo, und nur selten läuft ein Lebenszeichen weiter hinaus. Er meldet sich, wenn er den Ort verlässt. Für jeden Ort wählst du, ob die App dir sagt, wenn der Tracker geht und wenn er ankommt."),
        ("Ruhe in der Nähe deiner Bluetooth-Geräte", "Wähle Geräte, die du bei dir trägst und die eine feste Bluetooth-Identität haben, etwa einen Ring, eine Uhr oder ein Hörgerät. Ist eines davon in der Nähe, bleibt der Tracker ruhig, mit einem seltenen Lebenszeichen für den Fall, dass dieses Gerät mitgestohlen wurde. Ein Handy wechselt seine Bluetooth-Adresse und sendet in Ruhe meist nichts, deshalb taugt es selten als solches Gerät."),
        ("Verschlüsselter Verlauf", "Verbinde den Tracker per Kabel oder Bluetooth mit dem Handy, und die App kopiert den auf ihm gespeicherten Verlauf. Die Übertragung ist verschlüsselt."),
        ("Einstellungen über Bluetooth", "Nach einem Neustart lauscht der Tracker 3&nbsp;Minuten per Bluetooth. Die App verbindet sich ohne Kabel und kann alles, was das Kabel kann, außer einem Firmware-Update, einem neuen Schlüssel und dem Zurücksetzen der Kopplung. Den Neustart kannst du auch sparen: „Bluetooth aus der Ferne öffnen“ bittet den Tracker, bei seiner nächsten Prüfung zu lauschen, und die App zeigt, wann das ist. Dafür brauchst du Android 12 oder neuer."),
        ("Akkuschätzung", "Nach etwa zwei Wochen an Daten schätzt die App die Restlaufzeit. Es ist eine Schätzung. Wir haben sie noch nicht auf dem Prüfstand gemessen."),
        ("Nachricht bei schwachem Akku", "Bei 25&nbsp;% sendet dir die App eine Nostr-Direktnachricht vom eigenen Schlüssel des Trackers. Unter 10&nbsp;% sendet der Tracker sie selbst übers Mesh, durch jede Brücke. Die Nachricht verschwindet nach 14&nbsp;Tagen von den Relays."),
        ("Bluetooth-Scan auf Befehl", "Frag den Tracker, welche Bluetooth-Geräte um ihn sind, und er meldet sie. Im Modus Verloren fügt er sie von selbst hinzu."),
        ("Modus Verloren", "Der Tracker meldet einen Tag lang oft. Der Modus übersteht einen Neustart des Trackers. Bleibt der Tracker eine Weile an einer Stelle, meldet er seltener, bis er sich bewegt. Dieser Modus beansprucht das Mesh am meisten, schalte ihn also nur bei Bedarf ein. In der Nähe einer Brücke oder deines Knotens bleiben die Meldungen meist lokal."),
        ("Verfolgen", "Der Tracker meldet in einem Intervall deiner Wahl, für eine begrenzte Zeit. In der Nähe einer Brücke oder deines Knotens bleiben die Meldungen lokal. Weiter weg laufen sie über die Repeater."),
        ("Rücksicht aufs Mesh", "Meist sendet der Tracker nichts, was Repeater weitertragen. Eine Meldung ist ein Zero-Hop-Hallo, das kein Repeater weiterleitet, also belastet ein Tracker nahe einer Brücke oder deines Knotens das Netz nicht. Ein Flood ist die seltene Ausnahme: Der Tracker hat sich bewegt und niemand bestätigt, etwas Wichtiges ist passiert oder er war lange außer Reichweite. Je mehr Brücken es gibt, desto weniger Floods. Der Tracker hat eine feste Tagesgrenze für das, was er sendet, Verfolgen und Modus Verloren halten einen Mindestabstand zwischen Meldungen ein, und auf deine Befehle antwortet er trotzdem. Bei zu niedriger Akkuspannung sendet er nicht."),
        ("Verlauf", "Blättere den Verlauf eines Trackers nach Tagen durch (Heute, Gestern) mit einem Schieberegler über seine Meldungen. Karte und Status folgen dem Regler."),
        ("Prüfungen", "Ein ruhiger Tracker wacht trotzdem regelmäßig auf, sieht sich um und lauscht kurz leise, länger, solange das GPS sucht. Ein Befehl oder eine Bestätigung deiner App erreicht ihn, ohne auf sein nächstes Lebenszeichen zu warten. Er sendet nur, wenn sich etwas geändert hat."),
        ("Ruhig beim Parken", "Ein Auto, das sich nicht bewegt hat, wird nach dem Parken ruhig. Funkgeräte in der Nähe hören weiter ein kurzes Hallo, und ein seltenes Lebenszeichen geht raus. Sobald es sich bewegt, meldet es sich."),
        ("Eigene Intervalle", "Wähle, wie oft der Tracker meldet, von Minuten bis Stunden. Er kann auch öfter aufwachen, als er meldet, nur um auf Befehle zu lauschen. Das spart Akku und Mesh-Verkehr."),
        ("Webversion", "Für den Tag, an dem du dein Handy verlierst, oder wenn du einen größeren Bildschirm willst. Melde dich mit Nostr an oder stelle mit deiner Wiederherstellungsphrase wieder her, dann siehst du deine Tracker und ihre Positionen und kannst Befehle senden oder abbrechen. Sie arbeitet nur über Nostr, also muss eine Brücke in der Nähe des Trackers sein, und ohne GPS zeigt sie keine Gebietsschätzung. <a href=\"[[root]]app/\">Webversion öffnen</a>."),
        ("Warnungen", "Bewache einen Ort, und die App schlägt Alarm, wenn sich der Tracker mehr als 300&nbsp;m bewegt. Das ist der einzige Alarm. Die App sagt dir außerdem, wenn ein Tracker nicht wie erwartet zu hören ist und wenn sein Akku schwach ist. Beides stellst du pro Tracker ein."),
    ],

    "next_h": "Im Test",
    "next_plan_label": "Fertig, wird getestet",
    "next_plan_p": "Gebaut, wartet auf Tests im Feld.",
    "next_plan": [
        ("Ein Tracker ohne GPS, der Orte an WLANs erkennt", "Eine kleine ESP32-S3-Platine (Heltec Wireless Stick Lite V3) führt die Firmware auf dem Prüfstand aus. Sie hat kein GPS. Du erfasst einen Ort mit dem Tracker am Kabel, und von da an erkennt er den Ort an den WLANs, die er hört, und bleibt dort ruhig. Das funktioniert auf dem Prüfstand. Das Verlassen eines Ortes wurde nur simuliert, und niemand hat die Platine bisher mit Akku betrieben. Der X1 und der Wio Tracker L1 Pro haben kein WLAN."),
        ("Position aus WLAN", "Eine Meldung dieser Platine listet die WLANs, die sie gehört hat. Die App kann daraus über BeaconDB, einen GrapheneOS-Proxy oder Apple eine Position machen: nur wenn du tippst, im Modus Verloren oder bei jeder Meldung ohne GPS. Jede Abfrage verrät dem Dienst, welche Netze in der Nähe des Trackers sind, deshalb ist sie aus, bis du einen Dienst wählst."),
        ("Befehle über Bluetooth", "Ist dein Handy in der Nähe des Trackers, sendet es einen wartenden Befehl über Bluetooth, und der Tracker schaut bei jedem Aufwachen danach, sodass der Befehl bei der nächsten Prüfung ankommt, ohne das Mesh zu queren. Die Seite des Trackers funktioniert auf dem Prüfstand. Die Zustellung von einem echten Handy über die Luft ist noch nicht getestet."),
    ],

    "uses_h": "Gegenstände und Menschen",
    "uses_p": "Derselbe Tracker, in der App anders eingerichtet.",
    "things_h": "Gegenstände: ein Auto, eine Tasche, Schlüssel",
    "things_ul": "<li>Der Tracker bleibt ruhig, solange ein Gerät, das du trägst, in der Nähe ist, weil ihr zusammen seid. Deine Uhr trägt ein Dieb nicht.</li><li>Ein seltenes Lebenszeichen deckt den Fall ab, dass dieses Gerät mit dem Auto gestohlen wurde.</li><li>„Ruhig beim Parken“ verhindert, dass ein geparktes Auto „noch da“ über die Repeater sendet. Orte halten ihn zu Hause ruhig.</li>",
    "things_limit": "Es verhindert keinen Diebstahl. Es sagt dir, wo der Gegenstand bei der letzten Meldung war, und wo er jetzt ist, falls er noch meldet. Findet ein Dieb den Tracker und entfernt ihn, endet die Spur.",
    "people_h": "Menschen: ein Kind, oder du",
    "people_ul": "<li>Dein Handy macht den Tracker nicht still, denn jemand könnte das Handy mitnehmen. Er ist nur in seinen Orten ruhig.</li><li>„Ruhig beim Parken“ ist aus.</li><li>Im Normalmodus meldet er im eingestellten Intervall. Ist jemand spät dran oder in den Bergen verloren, wechsle zu Verfolgen mit kurzem Intervall.</li>",
    "people_limit": "LibreTag ist kein zertifiziertes Sicherheitsgerät, und wir versprechen nicht, dass es jemanden vor Schaden schützt. Sag es der Person, die ihn trägt. Ein Tracker an einem Erwachsenen braucht dessen Zustimmung.",

    "cta_video": "Video ansehen (8 Min., auf Englisch)",
    "video_h": "Das Erklärvideo ansehen (8 Minuten, auf Englisch)",
    "video_p": "Ein kurzes Erklärvideo zur Idee und dazu, wie eine Meldung zu deinem Handy findet. Es ist auf Englisch.",
    "video_label": "LibreTag-Erklärvideo, auf Englisch",
    "video_fallback": "Dein Browser kann dieses Video nicht abspielen.",

    "hw_h": "Hardware",
    "hw_p": "Die LibreTag-Firmware ist ein Satz Patches auf ZephCore. Zwei Seeed-Platinen sind wichtig.",
    "x1_role": "Läuft, Straßentests stehen aus",
    "x1_p": "Ein Tracker im Kartenformat mit Dualband-GNSS, USB-C und einem IP66-Gehäuse. Um diese Platine herum ist LibreTag entworfen. Die LibreTag-Firmware läuft inzwischen darauf: Sie startet, und das LR2021-Funkmodul spricht in beiden Richtungen mit MeshCore-Repeatern. Straßentests mit GPS-Fix und Akku stehen noch aus. Das Seeed-Angebot nennt Meshtastic, weil das die mitgelieferte Firmware ist.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 und ein LR2021-Funkmodul</dd><dt>Akku</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>WLAN</dt><dd>keins</dd>",
    "l1_role": "Getestet",
    "l1_p": "Die Platine, auf der LibreTag entwickelt und getestet wird. Die LibreTag-Firmware läuft heute darauf. Sie ist größer als der X1 und hat ein Display, passt also besser in ein Auto oder eine Tasche als in die Hosentasche. Du flashst die Firmware, indem du eine .uf2-Datei auf ein USB-Laufwerk kopierst, das erscheint.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 und ein SX1262-Funkmodul, L76K-GPS</dd><dt>Akku</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>WLAN</dt><dd>keins</dd>",
    "hw_buy": "Bei Seeed ansehen",
    "hw_disclose": "Beide Seeed-Links sind Affiliate-Links. Kaufst du darüber, kann das Projekt eine Provision erhalten, ohne dass es dich mehr kostet. Seeed-Gutscheincode: <span class=\"coupon\">56BZ8WER</span> (prüfe an der Kasse, was er abdeckt). Der Link zum L1 Pro führt zur MeshCore-Version der Platine.",

    "get_h": "Herunterladen",
    "get1_h": "Android-App", "get1_p": "Bei <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, das sie aktuell hält, oder als signierte APK. Läuft auf Handys ohne Google-Dienste, etwa mit GrapheneOS. Um deinen eigenen MeshCore-Knoten zu nutzen, brauchst du MeshCore Hub (<a href=\"#own-node\">weiter unten</a>).", "get1_btn": "APK herunterladen",
    "get1b_h": "Webversion", "get1b_p": "Läuft im Browser über Nostr, für den Fall, dass du dein Handy nicht hast. Sie braucht eine Brücke in der Nähe des Trackers.", "get1b_btn": "Webversion öffnen",
    "get2_h": "Quellcode", "get2_p": "Open Source unter der MIT-Lizenz. Das Repository ist noch nicht öffentlich.", "get2_p_rel": "Open Source unter der MIT-Lizenz: Firmware, App, Brücken und diese Website.", "get2_btn": "Quellcode",
    "get3_h": "Eine Brücke betreiben", "get3_p": "Eine Brücke ist ein MeshCore-Knoten an einem USB-Kabel und ein kleines Programm, oder die Nostr-Brücken-App auf einem Handy. Über Nostr hört die App einen Tracker nur dort, wo eine Brücke in seiner Reichweite ist, also bedeuten mehr Brücken mehr Orte, an denen ein Tracker zu finden ist.", "get3_btn": "Anleitung zur Brücke",
    "get4_h": "Das Projekt unterstützen", "get4_p": "LibreTag ist kostenlos. Wenn es dir nützt, kannst du die Entwicklung unterstützen.", "get4_btn": "LibreTag unterstützen",
    "soon": "bald",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=de&amp;ref=web",
    "foot_support": "Das Projekt unterstützen",

    "own_h": "Dein eigener Knoten: MeshCore Hub",
    "own_p": "LibreTag kann dein eigenes MeshCore-Companion-Funkgerät nutzen. Die App hört dann die Meldungen des Trackers direkt und sendet Befehle von deinem Knoten. Dafür braucht sie die <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, über die andere Apps auf dem Handy das Funkgerät mitnutzen können. Das offizielle MeshCore Open hat sie noch nicht. MeshCore Hub ist MeshCore Open mit dieser einen kleinen Änderung: dieselbe App, gebaut aus <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">einem Pull Request an MeshCore Open</a>, unter eigenem Namen und Icon. Sobald die Änderung übernommen ist, kann die offizielle App dasselbe.",
    "own_steps": "<li>Installiere MeshCore Hub von <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, das es aktuell hält, oder als APK von <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" rel=\"noopener\" target=\"_blank\">GitHub</a>. Das SHA-256 seines Signaturzertifikats ist <code class=\"fp\">79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d</code></li><li>Es wird neben dem offiziellen MeshCore Open installiert. Nur eines von beiden kann zur selben Zeit mit deinem Funkgerät verbunden sein, trenne also das andere. Kanäle und Kontakte liegen auf dem Knoten und bleiben dort.</li><li>Verbinde dich in MeshCore Hub mit deinem Companion-Knoten und schalte in den Einstellungen <i>Keep connected in the background</i> ein. Die Local API ist von Anfang an an.</li><li>Öffne LibreTag und erlaube den Zugriff, wenn MeshCore Hub fragt.</li>",
    "own_note": "Das musst du nicht tun. Ohne funktioniert LibreTag trotzdem: Meldungen und Befehle laufen über Nostr-Brücken, Einstellungen über Kabel oder Bluetooth.",

    "nostr_sec_h": "Finde es auf Nostr",
    "nostr_sec_p": "Neuigkeiten und Fragen laufen über das Nostr-Konto des Projekts.",
    "copy": "Kopieren", "copied": "Kopiert",

    "foot_1": "LibreTag stammt von jooray. MIT-Lizenz.",
    "foot_2": "Diese Seite hat keine Tracker, keine Cookies und keine Analyse. Schriften und Bilder liegen auf dieser Website.",
    "foot_license": "Offene Hardware, offene Firmware, offenes Protokoll.",
}

B = {
    "b_title": "Betreibe deine eigene LibreTag-Brücke",
    "b_desc": "Eine LibreTag-Brücke gibt verschlüsselte Tracker-Meldungen vom MeshCore-Mesh an Nostr-Relays weiter und sendet die Antworten des Besitzers an den Tracker zurück. Richte eine auf einem Android-Handy, einem kleinen Computer oder einer eigenständigen ESP32-S3-Platine ein.",
    "b_og_alt": "Betreibe deine eigene LibreTag-Brücke: ein MeshCore-Knoten und ein kleines Programm.",
    "b_nav_what": "Was sie tut", "b_nav_why": "Warum", "b_nav_phone": "Handy", "b_nav_pc": "Computer", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Prüfen", "b_nav_tell": "Sag uns Bescheid", "b_nav_agents": "KI-Agenten",
    "b_back": "Zurück zu LibreTag",

    "b_h1": "Betreibe deine eigene Brücke",
    "b_lede": "Eine Brücke ist ein MeshCore-Funkknoten und ein kleines Programm, oder eine eigenständige ESP32-S3-Platine, die beides ausführt. Sie trägt LibreTag-Meldungen vom Mesh zu Nostr-Relays und bringt die Bestätigungen und Befehle des Besitzers zum Tracker zurück. Jeder kann eine betreiben, und jede neue Brücke bedeutet weniger Floods im Community-Mesh.",
    "b_cta_phone": "Auf einem Handy einrichten",
    "b_cta_pc": "Auf einem Computer einrichten",
    "b_cta_esp": "Eigenständiger ESP32-S3",
    "b_status": "Aktuelle Versionen: Android-Brücke 0.6.0, Python-Brücke 0.7.0 (beide Vorschau) und eine experimentelle eigenständige ESP32-S3-Firmware.",

    "b_what_h": "Was eine Brücke tut",
    "b_what_p": "Sie sitzt zwischen dem MeshCore-LoRa-Mesh und den Nostr-Relays im Internet und reicht den Verkehr in beide Richtungen weiter.",
    "b_what1_h": "Lauscht auf dem Mesh",
    "b_what1_p": "Sie lauscht auf dem Kanal <code>#libretag</code>. Die Meldungen sind für den Besitzer des Trackers verschlüsselt, die Brücke kann sie also nicht lesen. Sie veröffentlicht jede auf Nostr-Relays, signiert mit einem neuen zufälligen Schlüssel.",
    "b_what2_h": "Reicht Antworten zurück",
    "b_what2_p": "Bestätigt die App des Besitzers eine Meldung, sendet die Brücke, die sie gehört hat, die Bestätigung per Zero-Hop zurück, sodass kein Repeater sie weiterleitet. Bei einem Tracker, der ein oder zwei Repeater entfernt ist, antwortet sie auf diesem kurzen Weg. Befehle warten in einem Nostr-Postfach und gehen raus, wenn der Tracker lauscht.",
    "b_what3_h": "Prüft, was sie sendet",
    "b_what3_p": "Sie sendet nur Befehle, die mit dem Schlüssel signiert sind, auf den die Meldung des Trackers selbst verweist, also kann ein Fremder deine Brücke nicht benutzen, um mit dem Tracker von jemand anderem zu sprechen. Sie hält eigene Sendezeitgrenzen ein. Hören mehrere Brücken dieselbe Meldung, antwortet eine davon: Vor dem Senden lauscht jede kurz auf dieselbe Antwort in der Luft.",

    "b_why_h": "Warum eine betreiben",
    "b_why_p": "Meist sendet ein Tracker nichts, was Repeater weitertragen. Seine Meldung ist ein leises Zero-Hop-Hallo, das nur Funkgeräte in Reichweite hören. Ist eine Brücke oder der eigene Knoten des Besitzers in Reichweite, kommt die Bestätigung auf demselben Weg zurück, und der Tracker schläft wieder ein. Der Tracker flutet eine Meldung nur dann über die Repeater, wenn niemand sie bestätigt hat, und das soll der seltene Notweg bleiben.",
    "b_why": [
        ("Weniger Floods", "Jede Brücke ist ein weiterer Ort, an dem ein Tracker seine Antwort ohne Flood bekommt. Je mehr Brücken es gibt, desto weniger Verkehr legen Tracker auf das Community-Mesh, das alle bei MeshCore teilen."),
        ("Tracker lassen sich finden", "Über Nostr hört die App einen Tracker nur dort, wo ihn irgendeine Brücke hört. Eine Brücke in deiner Stadt bedeutet, dass die Tracker in deiner Stadt ihre Besitzer erreichen, wo auch immer die Besitzer sind."),
        ("Keine Anmeldung", "Es gibt kein Konto anzulegen. Die Brücke hält keine Schlüssel von Trackern und entschlüsselt nichts. Ihre einzige Identität ist ein Brückenschlüssel, den sie für sich erzeugt, um sich auf Nostr anzukündigen und mit anderen Brücken abzustimmen, wer sendet."),
        ("Jeder kann eine betreiben", "Keine Firma betreibt die Brücken. Sie kündigen sich auf Nostr an, und die App richtet Befehle an die, die einen Tracker gehört haben. Hast du einen MeshCore-Knoten und ein Handy oder einen Computer, die an bleiben, kannst du eine hinzufügen."),
    ],

    "b_need_h": "Wähle eine Variante",
    "b_need_p": "Alle drei folgen denselben Brückenregeln. Ein Handy ist schneller eingerichtet. Auf einem Computer läuft die Brücke als Dienst, überwacht das Funkgerät und startet nach einem Fehler neu. Eine eigenständige ESP32-S3-Platine braucht keinen Host-Computer und kein Handy und ist derzeit experimentell.",
    "b_need_phone_role": "Variante A",
    "b_need_phone_h": "Android-Handy",
    "b_need_phone_p": "Ein MeshCore-Companion-Knoten über Bluetooth, ein Android-Handy, das in seiner Nähe an bleibt, MeshCore Hub und die Nostr-Brücken-App. Das Funkgerät bleibt in MeshCore Hub, du kannst also weiter chatten.",
    "b_need_pc_role": "Variante B",
    "b_need_pc_h": "Computer",
    "b_need_pc_p": "Ein MeshCore-Companion-Knoten per USB und ein Computer, der an bleibt: ein Raspberry Pi, ein Heimserver oder ein Mac. Die Python-Brücke läuft als Dienst, der sich selbst neu startet.",
    "b_need_esp_role": "Variante C · Experimentell",
    "b_need_esp_h": "Eigenständiger ESP32-S3",
    "b_need_esp_p": "Eine einzelne Heltec-ESP32-S3-LoRa-Platine (V4.3 oder V3 / Wireless Stick Lite V3), auf der ZephCore direkt über WLAN läuft. Kein Raspberry Pi und kein Handy nötig.",
    "b_need_btn": "Schritte",

    "b_fw_h": "Zuerst: der Companion-Knoten",
    "b_fw_p": "Die Varianten A und B brauchen einen MeshCore-Knoten mit <b>Companion</b>-Firmware, nicht mit Repeater-Firmware. Für ein Handy flashst du den Bluetooth-Companion-Build (BLE) für deine Platine. Für einen Computer flashst du den USB-Companion-Build. Du kannst auch die Companion-Rolle von <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore auf Zephyr) nehmen, auf dem LibreTag selbst aufbaut. Variante C überspringt diesen Schritt und flasht direkt ihre eigene ZephCore-Brückenfirmware.",
    "b_fw_list": "<li>MeshCore flasht man am einfachsten mit dem <a href=\"https://meshcore.io/flasher\" " + A + ">MeshCore Web Flasher</a> in einem Browser mit Web Serial, etwa Chrome. Wähle deine Platine und die Companion-Firmware (USB oder BLE).</li>"
                 "<li>Stelle das Funkgerät des Knotens auf das Preset ein, das dein lokales Netz nutzt. In der Slowakei und in Ungarn ist das 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Tschechien nutzt 869,432&nbsp;MHz mit demselben SF7 / 62,5&nbsp;kHz / CR5. Anderswo frag deine lokale MeshCore-Community.</li>"
                 "<li>Gib der Brücke einen eigenen Knoten. Die Python-Brücke liest die ganze Nachrichtenwarteschlange des Knotens, also kann sie sich keinen Knoten mit dem Handy teilen, auf dem du chattest.</li>",

    "b_phone_h": "Variante A: eine Brücke auf einem Android-Handy",
    "b_phone_p": "Die Nostr-Brücken-App spricht über die <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> von MeshCore Hub mit deinem Knoten. MeshCore Hub ist MeshCore Open mit der Local API, einer kleinen Änderung auf MeshCore Open, gebaut aus <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">einem Pull Request an MeshCore Open</a>.",
    "b_phone_steps": "<li>Installiere MeshCore Hub von <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, das es aktuell hält, oder als APK von <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Es wird neben MeshCore Open installiert, aber nur eines von beiden kann zur selben Zeit mit dem Funkgerät verbunden sein.</li>"
                     "<li>Verbinde dich in MeshCore Hub mit deinem Companion-Knoten und schalte in den Einstellungen <i>Keep connected in the background</i> ein.</li>"
                     "<li>Lade <code>nostrmesh-bridge-&lt;version&gt;.apk</code> vom <a href=\"" + REPO + "/releases/latest\" " + A + ">neuesten LibreTag-Release</a> herunter und installiere sie. Das SHA-256 ihres Signaturzertifikats ist dasselbe wie das der LibreTag-App: <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Öffne die Nostr-Brücke und schalte ihren Schalter ein. Fragt MeshCore Hub, erlaube die Brücke und lass sie die Kanäle hinzufügen, die sie braucht.</li>"
                     "<li>Erlaube die Ausnahme von der Akkuoptimierung, wenn die Brücke danach fragt. Erlaube ab Android 12 auch <i>Alarms &amp; reminders</i> (Einstellungen &gt; Apps &gt; Spezieller App-Zugriff), sonst gehen Befehle zu einer festen Zeit womöglich zu spät raus.</li>"
                     "<li>Trage in den Einstellungen der Brücke bei der Flood-Region die Scopes ein, die diese Brücke bedient, zuerst die engen, durch Kommas getrennt, zum Beispiel <code>sk-ke, sk</code>. Bleibt das Feld leer, nutzt die Brücke die Einstellung des Funkgeräts in MeshCore Hub.</li>",
    "b_phone_note": "Nach einem Neustart oder einem App-Update startet die Brücke von selbst wieder, wenn sie an war. Ihr Bildschirm zeigt den Status von MeshCore Hub und der Relays, Statistiken und die letzte Aktivität.",

    "b_pc_h": "Variante B: eine Brücke auf einem Computer",
    "b_pc_p": "Die Python-Brücke <code>nostrmesh</code> läuft unter Linux und macOS. Sie braucht <code>git</code> und <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> und kann den Knoten auf drei Wegen erreichen:",
    "b_pc_adapters": "<li><b>companion_serial</b>: ein Companion-Knoten per USB. Die einfachste Wahl. Sie antwortet Trackern per Zero-Hop, kann aber nicht entlang eines Pfades antworten, weil der Companion ihr den Pfad dessen, was er gehört hat, nicht mitteilt. Ihre Floods gehen im eigenen Scope des Knotens raus.</li>"
                     "<li><b>kiss</b>: ein Knoten mit KISS-Modem-Firmware. Die Brücke sieht dann jedes Rohpaket, kann entlang eines kurzen Pfades antworten und legt den Scope ihrer Floods selbst fest.</li>"
                     "<li><b>local_api</b>: MeshCore Hub auf einem Android-Handy, per USB verbunden, über <code>adb forward</code>. Das Funkgerät bleibt in MeshCore Hub.</li>",
    "b_pc_s1_h": "Den Code holen",
    "b_pc_s1_p": "Die Dienstvorlagen erwarten den Checkout in <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Den Port des Knotens finden",
    "b_pc_s2_p": "Unter Linux muss dein Benutzer in der Gruppe sein, der der Port gehört, meist <code>dialout</code> oder <code>uucp</code>. Ist er es nicht, füge ihn einmal mit <code>sudo usermod -aG dialout $USER</code> hinzu und melde dich neu an. Das ist der einzige Schritt, der sudo braucht.",
    "b_pc_s3_h": "Die Konfiguration und den Brückenschlüssel erzeugen",
    "b_pc_s3_p": "<code>bridge-key</code> schreibt den Schlüssel mit Modus 600 und gibt nur seinen npub aus. Behalte die Schlüsseldatei für dich.",
    "b_pc_s4_h": "Funk, Regionen und Relays einstellen",
    "b_pc_s4_p": "Öffne <code>~/.config/nostrmesh/bridge.toml</code> und ändere diese Zeilen. <code>bridge.example.toml</code> erklärt jede andere Einstellung, und die Voreinstellungen sind in Ordnung.",
    "b_pc_s4_list": "<li><code>regions</code> listet die Flood-Scopes, die die Brücke bedient, zuerst die engen: deinen Kraj und Nachbarkraje, ggf. die Großregion, dann das Land. In der Slowakei sind die Kraj-Scopes <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (<code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>), und das Land ist <code>sk</code>. In Tschechien sind es <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> und <code>cz-msk</code>, und das Land ist <code>cz</code>. Trage deinen eigenen Kraj, Nachbarn, Großregion und Land ein. Die Brücke listet sie in ihrer Ankündigung und antwortet auf eine Meldung in deren Scope.</li>"
                    "<li><code>[airtime]</code> muss zum Preset des Knotens passen. Das Beispiel ist SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. Mit <code>local_api</code> liest die Brücke das Preset vom Knoten und warnt, wenn die Konfiguration abweicht.</li>"
                    "<li><code>[relays]</code>: Die Voreinstellungen sind dieselben Relays, die die App und die Android-Brücke nutzen.</li>",
    "b_pc_s5_h": "Einmal von Hand starten",
    "b_pc_s5_p": "Beobachte das Log ein oder zwei Minuten (worauf du achten sollst, steht <a href=\"#check\">weiter unten</a>) und beende sie dann mit Strg-C.",
    "b_pc_s6_h": "Als Dienst starten",
    "b_pc_s6_p": "<code>host/deploy/</code> hat zwei Vorlagen, installiert werden sie nicht für dich. Die systemd-Unit startet die Brücke 30&nbsp;s nach einem Fehler neu und gibt nie auf. Unter Linux:",
    "b_pc_s6_mac": "Unter macOS mit launchd (es löst <code>~</code> nicht auf, schreibe also den vollen Pfad):",
    "b_pc_adb_h": "Über MeshCore Hub auf einem Handy",
    "b_pc_adb_p": "Stecke das Handy an den Computer und leite den Port der Local API weiter. MeshCore Hub fragt, ob die Brücke erlaubt sein soll, und zeigt einen Fingerabdruck; <code>nostrmesh pairing</code> gibt denselben aus.",

    "b_esp_h": "Variante C: eigenständige ESP32-S3-Platine (experimentell)",
    "b_esp_p": "Diese experimentelle Variante führt die Brücke direkt auf einer ESP32-S3-+-SX1262-LoRa-Platine aus, mit der Rolle <code>nostr_bridge</code> in <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Es braucht keinen Raspberry Pi, keinen Server und kein Handy: Versorge die Platine per USB mit Strom und gib ihr WLAN.",
    "b_esp_facts": "<li><b>Unterstützte Platinen.</b> Heltec WiFi LoRa 32 V4.3 (mit 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 und Heltec Wireless Stick Lite V3.</li>"
                   "<li><b>Direkt per WLAN zu Nostr.</b> Verbindet sich direkt mit deinem WLAN und über <code>wss://</code> mit Nostr-Relays, ohne Companion-Host oder Handy dazwischen.</li>"
                   "<li><b>Was sie überbrückt.</b> <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) und <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Die Firmware bauen und flashen",
    "b_esp_s1_p": "Baue das ZephCore-Image <code>nostr_bridge</code> mit <code>west</code> und flashe es per USB. Nimm das V4.3-Target für die Platine mit 2&nbsp;MB PSRAM oder das V3-Target für Heltec WiFi LoRa 32 V3 und Wireless Stick Lite V3.",
    "b_esp_s2_h": "WLAN, Preset und Regionen per USB einstellen",
    "b_esp_s2_p": "Richte die Platine einmal per USB-Seriell mit <code>nostrmesh hw</code> aus <code>~/libre-tag/host</code> ein: nach WLAN-Netzen suchen, deine WLAN-Zugangsdaten speichern, das Funk-Preset und die Flood-Regionen setzen, dann den Live-Status prüfen. Danach ziehst du sie ab und versorgst sie mit einem beliebigen USB-Ladegerät.",
    "b_esp_note": "Stand: experimentell. Rechne mit raueren Kanten und Firmware-Updates, solange diese Rolle reift. Die Einrichtung per USB-OTG direkt aus der LibreTag-Android-App ist geplant, dann brauchst du auch für die erste Einrichtung keinen Computer.",

    "b_check_h": "Prüfen, ob es funktioniert",
    "b_check_p": "Beim Start sollte das Log der Brücke den Knoten, die Relays und die Ankündigung zeigen:",
    "b_check_list": "<li><b>Das Funkgerät.</b> <code>companion ready, channels</code> mit <code>#libretag</code> in der Liste. Mit der Local API siehst du stattdessen das Preset und die Regionen, die im Katalog des Knotens gefunden wurden.</li>"
                    "<li><b>Die Relays.</b> <code>connected wss://…</code> für jedes.</li>"
                    "<li><b>Die Ankündigung.</b> <code>announcement … accepted by N relay(s)</code>. Das ist ein Nostr-Event (Kind 38244), signiert mit dem Brückenschlüssel, mit deinen Regionen und dem Funkstatus. Die Brücke sendet es beim Start, jede Stunde und sofort, wenn das Funkgerät ausfällt oder zurückkommt. Die App liest es, um einem Besitzer zu sagen, dass die Brücke in der Nähe seines Trackers offline ist, bevor sie Alarm schlägt.</li>"
                    "<li><b>Warnungen, die du lesen solltest.</b> <code>the node runs SF… but [airtime] says …</code> heißt, die Konfiguration passt nicht zum Preset des Knotens. <code>radio down (…)</code> heißt, die Brücke hat den Knoten verloren. Sie läuft weiter, sagt es in ihrer Ankündigung und versucht, den Knoten zurückzuholen.</li>",
    "b_check_status": "Jede Stunde schreibt die Brücke ein Lebenszeichen: was sie gehört und veröffentlicht hat, die genutzte Sendezeit und den Funkstatus. Das hier gibt es aus und endet mit 1, wenn es älter als zwei Stunden ist, sodass ein Cronjob dich warnen kann:",
    "b_check_android": "Unter Android zeigt die Brücken-App dasselbe auf ihrem Hauptbildschirm: Status von MeshCore Hub und der Relays, Statistiken und eine Aktivitätsliste. Bei einer eigenständigen ESP32-S3-Platine stecke sie an USB und führe <code>uv run nostrmesh hw status</code> aus.",

    "b_tell_h": "Sag uns, dass du eine betreibst",
    "b_tell_p": "Läuft deine Brücke, gib uns Bescheid. Wir wollen wissen, welche Gebiete eine Brücke abdeckt und wo noch eine fehlt, damit wir den Leuten sagen können, was sie erwartet, und dort um Hilfe bitten, wo die Abdeckung dünn ist. Schicke den npub der Brücke und den Regions-Scope, den sie bedient. Die Region genügt, schicke keine genaue Adresse.",
    "b_tell_nostr": "Dem Projekt auf Nostr schreiben",
    "b_tell_issue": "Ein GitHub-Issue öffnen",

    "b_ai_h": "Für KI-Agenten",
    "b_ai_p": "Wenn du Claude Code oder einen anderen Coding-Agenten nutzt, starte ihn auf dem Computer, an den der Knoten angeschlossen ist, und füge diesen Prompt ein. Er richtet die Python-Brücke mit einem USB-Companion-Knoten von Anfang bis Ende ein, fragt dich nur nach dem, was er nicht erkennen kann, und gibt keine Geheimnisse aus.",
    "b_ai_note": "",
    "b_ai_label": "Prompt für einen Coding-Agenten",

    "b_more": "Die vollständige Brückenreferenz mit jeder Einstellung und dem Wire-Format steht in <a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

OG = [
    "Ein GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann.",
    "Nur du kannst lesen, wo er ist. Nostr-Brücken, keine SIM-Karte, keine Cloud, kein Konto.",
    "Auto",
    "Empfangen vor 12 Min. · nächste ~14:31",
]
