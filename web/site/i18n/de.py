# German copy. Translated from the EN source in content.py and content_bridge.py, same terms as the app
# (values-de): Tracker, Brücke, Flood, Modus Verloren, Verfolgen, Piepen. Informal "du".
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "de_DE",
    "title": "LibreTag: ein offener GPS-Tracker im MeshCore-Mesh",
    "desc": "Ein offener GPS-Tracker, der über Nostr-Brücken meldet, die jeder betreiben kann. Er braucht weder SIM-Karte noch Konto, und kein Firmenserver sitzt dazwischen. Nur deine Schlüssel können die Positionen lesen.",
    "og_alt": "LibreTag: ein GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann. Nur du kannst lesen, wo er ist.",
    "skip": "Zum Inhalt springen",
    "nav_label": "Hauptmenü",
    "nav_how": "So funktioniert es", "nav_privacy": "Privatsphäre", "nav_features": "Funktionen", "nav_hw": "Hardware", "nav_news": "Neuigkeiten", "nav_get": "Herunterladen", "nav_bridge": "Eine Brücke betreiben",
    "news_h": "Neues aus dem Projekt",
    "news_p": "Neue Versionen und Notizen aus den Tests, veröffentlicht auf dem Nostr-Konto des Projekts.",

    "h1": "Ein GPS-Tracker auf einer Infrastruktur, die jeder betreiben kann. Nur du kannst lesen, wo er ist.",
    "lede": "LibreTag spricht meist mit der nächsten Nostr-Brücke, einem kleinen Funkknoten mit einem Programm, das jeder überall betreiben kann. Es braucht weder SIM-Karte noch Konto, und kein Firmenserver sitzt dazwischen. Nur die Schlüssel des Besitzers können die Positionen lesen. Die Funkstrecke ist MeshCore LoRa, und der Tracker geht erst ins weitere Mesh, wenn in der Nähe niemand antwortet. Hat er keinen GPS-Fix, zeigt die App das Gebiet, in dem er wahrscheinlich ist.",
    "cta_get": "App herunterladen", "cta_how": "So funktioniert es",
    "status": "Stand: ein funktionierender Prototyp. Der Tracker läuft auf echter Hardware. App und Brücken sind noch am Anfang.",
    "hero_alt": "Ein Birkenstamm mit einer rot-weißen Wegmarkierung und einem kleinen Gepäckanhänger an einem Ast, vor nebligen Hügeln.",
    "plates_label": "Beispiel für zwei Tracker in der App",
    "plates_cap": "Zwei Tracker, wie die App sie zeigt (Beispiel)",
    "p1_name": "Auto", "p1_kind": "Gegenstand", "p1_st": "Empfangen vor 12&nbsp;Min. · nächste ~14:31", "p1_age": "12&nbsp;Min.",
    "p1_ticket": "Piepen · geht ~14:31 raus",
    "p2_name": "Rucksack", "p2_kind": "Gegenstand", "p2_st": "Empfangen vor 41&nbsp;Min. · nächste ~14:50",
    "p2_pos": "Kein GPS · Gebiet ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;Min.",

    "start_h": "Hier anfangen",
    "start1_h": "Besorg dir eine Platine", "start1_p": "LibreTag läuft auf kleinen LoRa-Platinen mit GPS. Auf dem Wio Tracker L1 Pro testen wir, der MeshTracker X1 ist so groß wie eine Karte.", "start1_a": "Platinen ansehen",
    "start2_h": "Steck sie ans Handy", "start2_p": "Installiere die Android-App und verbinde die Platine mit einem USB-C-Kabel. Die App spielt die Firmware auf die Platine und koppelt sie mit deinem Handy.", "start2_a": "App herunterladen",
    "start3_h": "Eine Brücke in der Nähe", "start3_p": "Eine Brücke in Funkreichweite des Trackers gibt seine Meldungen über das Internet an deine App weiter. Betreibt dort niemand eine, reicht ein Android-Handy oder ein kleiner Computer mit einem MeshCore-Knoten.", "start3_a": "Eine Brücke betreiben",

    "what_h": "Was es ist",
    "what_p": "LibreTag ist ein kleiner Tracker für ein Auto, eine Tasche oder den Rucksack eines Kindes. Er schläft fast die ganze Zeit, wacht zum Melden seiner Position auf und lauscht auf deine Befehle, bevor er wieder einschläft.",
    "what1_h": "Funk statt Mobilfunknetz",
    "what1_p": "Der Tracker spricht per LoRa mit dem MeshCore-Protokoll. Du kaufst keine SIM-Karte und zahlst keinen Datentarif. Meist braucht er nur eine Brücke oder deinen eigenen Knoten in Reichweite.",
    "what2_h": "Keine Firma in der Mitte",
    "what2_p": "Zwischen Tracker und Handy liegen Brücken und Nostr-Relays, und jeder kann sie überall betreiben. Kein Firmenserver speichert deine Positionen, und du legst kein Konto an. Die Meldungen sind verschlüsselt, also können nur die Schlüssel des Besitzers sie lesen.",
    "what3_h": "Koppeln per Kabel",
    "what3_p": "Du koppelst den Tracker mit einem USB-C-Kabel. Spätere Änderungen laufen per Kabel oder über Bluetooth.",

    "how_h": "So funktioniert es",
    "how_p": "Der Tracker schläft die meiste Zeit, um Akku zu sparen. Ein Aufwachen mit Meldung folgt diesem Ablauf.",
    "c1_h": "Schlafen", "c1_p": "Die meiste Zeit. Der Weckzeitpunkt schwankt ein wenig, damit niemand daraus ein Muster ablesen kann.",
    "c2_h": "GPS suchen", "c2_p": "Er wartet kurz auf einen Fix und merkt sich die Repeater, die er hört.",
    "c3_h": "Melden", "c3_p": "Ein versiegeltes Paket geht raus, zuerst als leises Hallo, das nur Funkgeräte in Reichweite hören. Sonst wird nichts gesendet.",
    "c4_h": "Lauschen", "c4_p": "Ein kurzes Fenster. Hier kommt die Bestätigung deiner App an und auch ein Befehl von dir, übers Mesh oder, wenn dein Handy in der Nähe ist, über Bluetooth.",
    "c5_h": "Wieder schlafen", "c5_p": "Ein Befehl, falls einer ankam, wird jetzt ausgeführt. Hat niemand das Hallo bestätigt und der Tracker hat sich bewegt oder wurde lange nicht bestätigt, geht die Meldung zuerst noch ins weitere Netz.",
    "mesh_h": "Übers Mesh",
    "mesh_p": "Das erste Paket ist ein Zero-Hop-Hallo: Funkgeräte in Reichweite hören es, Repeater leiten es nicht weiter. Deine App antwortet über deinen eigenen Knoten oder eine Brücke mit einer kurzen Bestätigung, die nur die Schlüssel des Besitzers erzeugen können.",
    "nostr_h": "Über Nostr-Brücken",
    "nostr_p": "Eine Brücke ist ein MeshCore-Knoten plus ein kleines Programm, das auf Nostr-Relays veröffentlicht, was der Knoten hört. So findet die App den Tracker auch in einer anderen Stadt oder einem anderen Land. Die Brücke entschlüsselt nichts, und jeder kann eine betreiben. <a href=\"bridge/\">Betreibe deine eigene Brücke</a>.",
    "more": "Mehr",
    "mesh_more": "Bestätigt niemand das Hallo oder passiert etwas Wichtiges, schickt der Tracker die Meldung weiter über die Repeater, zuerst in der engsten Region, in der eine Brücke lauscht. Das ist ein Notweg: Ein Tracker, der in der Nähe einer Brücke oder deines Knotens bleibt, braucht ihn meist nicht. Ein Handy an deinem eigenen Knoten hört das Hallo direkt, und der Knoten kann einen Befehl direkt an einen Tracker in seiner Reichweite senden. Das braucht vorerst MeshCore Hub, siehe <a href=\"#own-node\">Dein eigener Knoten</a>.",
    "nostr_more": "Eine Brücke signiert jede Meldung mit einem zufälligen Schlüssel. Bestätigungen und Befehle laufen denselben Weg: Die App legt einen Befehl in einem Nostr-Postfach ab, und eine Brücke, die den Tracker gehört hat, sendet ihn, wenn der Tracker lauscht. Brücken kündigen sich auf Nostr an, damit die App einen Befehl an die richten kann, die deinen Tracker gehört haben. Je mehr Brücken es gibt, desto widerstandsfähiger ist das Netz und desto ruhiger das Mesh.",
    "cmd_more": "Der Modus Verloren lässt den Tracker sich für begrenzte Zeit öfter melden. Verfolgen tut dasselbe in einem Intervall deiner Wahl. Beides lässt sich vorzeitig beenden. „Bluetooth aus der Ferne öffnen“ bittet den Tracker, per Bluetooth zu lauschen. Die App zeigt auch, wie weit ein Befehl gekommen ist: „Piepen · geht ~14:31 raus“, dann „bestätigt“, sobald der Tracker antwortet. Ist dein Handy neben dem Tracker, geht der Befehl über Bluetooth, sonst von deinem eigenen Knoten, wenn der Tracker in dessen Reichweite ist, und über die Brücken, wenn ihn beides nicht erreicht.",
    "shot_tag_alt": "Die LibreTag-App mit einem geöffneten Tracker: seine letzte Position auf der Karte und ein Befehl, der auf das nächste Aufwachen des Trackers wartet.",
    "shot_tag_cap": "Ein Befehl wartet, bis der Tracker aufwacht.",
    "shot_map_alt": "Die LibreTag-App zeigt einen Tracker ohne GPS als zwei Kreise auf der Karte, für 68 und 95 Prozent.",
    "shot_map_cap": "Ohne GPS zeichnet die App eine Fläche.",
    "how_note": "Ohne eigenen Knoten arbeitet die App über das USB-Kabel oder Bluetooth (Koppeln und Einstellungen) und über Nostr. Meldungen und Befehle laufen dann über Brücken zwischen MeshCore und Nostr, also muss eine Brücke in Reichweite des Trackers sein, in seinem Land oder Gebiet. Ist keine Brücke in der Nähe, kommen über Nostr keine Meldungen an.",
    "cmd_h": "Befehle",
    "cmd_p": "Du kannst den Modus Verloren einschalten, den Tracker eine Weile verfolgen, ihn piepen lassen oder die Bluetooth-Geräte in seiner Umgebung scannen. Der Tracker schläft, also geht ein Befehl raus, wenn er das nächste Mal lauscht, und die App sagt dir, wann das ist.",

    "nogps_h": "Ohne GPS bekommst du ein Gebiet und wie sicher es ist",
    "nogps_p1": "In einer Garage oder unter dichter Abdeckung hat der Tracker womöglich keinen Fix. Jede Meldung enthält außerdem bis zu fünf MeshCore-Repeater, die der Tracker gehört hat, und seinen letzten GPS-Fix mit Zeit.",
    "nogps_p2": "Die App gleicht diese Repeater mit einer öffentlichen Repeater-Karte ab (etwa 55.000 Repeater, einmal geladen und nach 30&nbsp;Tagen aktualisiert) und zeichnet zwei Gebiete, eines bei 68&nbsp;% und eines bei 95&nbsp;%. Wird ein Repeater-Code von mehreren Repeatern geteilt, sagt die App, dass sie es nicht unterscheiden kann, statt zu raten.",
    "nogps_p3": "Mit echten Daten lag die Schätzung etwa 1 bis 1,4&nbsp;km daneben. Nimm sie als Stelle, an der du mit der Suche anfängst. Deine Positionen gehen nie an einen Geocoder.",
    "map_title": "Karte mit einem geschätzten Gebiet", "map_desc": "Eine Karte mit vier Repeatern, einer Tracker-Markierung in der Mitte und zwei gestrichelten Kreisen, der innere für 68 Prozent und der äußere für 95 Prozent.",
    "map_cap": "Illustration mit synthetischen Daten. Quadrate sind Repeater, die der Tracker gehört hat.",

    "priv_h": "Nur der Besitzer kann es lesen",
    "priv_p": "Jede Funktion wird daran gemessen, was ein Dieb mit dem Gerät, ein Relay-Betreiber oder jemand mit einem Funkgerät daraus lernen kann. Die technischen Details stehen in <a href=\"https://github.com/jooray/libretag/blob/main/PROTOCOL.md\" rel=\"noopener\" target=\"_blank\">PROTOCOL.md</a>.",
    "priv1_h": "Versiegelte Meldungen",
    "priv1_p": "Meldungen sind so verschlüsselt, dass sich von einer zur nächsten kein Muster zeigt.",
    "priv2_h": "Jedes Mal ein neues Kennzeichen",
    "priv2_p": "Jede Meldung trägt ein Kennzeichen, das ständig wechselt, statt einer festen Identität. Nur du kannst sagen, zu welchem Tracker ein Paket gehört.",
    "priv3_h": "Eine Schlüssel-Ratsche",
    "priv3_p": "Die Schlüssel rücken weiter, während der Tracker meldet, und die alten werden auf dem Tracker überschrieben. Wer ihn stiehlt und ausliest, kann ältere Meldungen nicht lesen.",
    "priv4_h": "Ein gesperrter USB-Port",
    "priv4_p": "Nach dem Koppeln verlässt der Schlüssel den Tracker, und seine USB-Konsole sperrt sich. Nur deine App kann sie entsperren.",
    "honest_h": "Was ein Beobachter per Funk noch sieht",
    "honest_p": "Dass eine LibreTag-Meldung gesendet wurde, und ungefähr wo, vom ersten Repeater auf ihrem Weg aus. Er sieht nicht, welcher Tracker es war und was die Meldung sagt. Der Kanal #libretag selbst ist öffentlich. Lauscht der Tracker per Bluetooth, sieht ein Handy in der Nähe ein Gerät, das von einer privaten Adresse aus sendet, aber nicht, welcher Tracker es ist, und ohne deinen Schlüssel antwortet der Tracker auf nichts.",
    "priv5_h": "Signierte Befehle",
    "priv5_p": "Jede Meldung verweist auf einen Schlüssel, mit dem nur du und die Personen signieren können, denen du die Steuerung des Trackers gegeben hast. Brücken senden nur Befehle, die damit signiert sind, also kann ein Fremder keine Brücke dazu bringen, etwas an deinen Tracker zu senden.",

    "feat_h": "Was heute funktioniert",
    "features": [
        ("Ruhige Orte und ruhige Geräte", "Markiere, wo der Tracker normalerweise liegt, etwa zu Hause oder in der Garage, und er bleibt dort ruhig: Funkgeräte in der Nähe hören ein kurzes Hallo, und sobald er den Ort verlässt, meldet er sich. Du wählst, ob die App dir sagt, wenn er geht und wenn er ankommt. Ein geparktes Auto wird genauso ruhig. Der Tracker kann auch ruhig bleiben, solange ein Gerät in der Nähe ist, das du bei dir trägst und das eine feste Bluetooth-Identität hat, etwa ein Ring, eine Uhr oder ein Hörgerät. Für den Fall, dass dieses Gerät mitgestohlen wurde, sendet er selten ein Lebenszeichen. Ein Handy wechselt seine Bluetooth-Adresse und taugt dafür selten."),
        ("Modus Verloren und Verfolgen", "Im Modus Verloren meldet der Tracker für begrenzte Zeit öfter, auch über einen Neustart hinweg. Verfolgen meldet in einem Intervall deiner Wahl, ebenfalls für begrenzte Zeit. In der Nähe einer Brücke oder deines Knotens bleiben die Meldungen lokal, weiter weg laufen sie über die Repeater. Der Modus Verloren beansprucht das Mesh am meisten, schalte ihn also nur bei Bedarf ein. Im Normalbetrieb wählst du, wie oft der Tracker meldet, und er kann auch öfter aufwachen, als er meldet, nur um auf Befehle zu lauschen, was Akku spart. Ein Bluetooth-Scan auf Befehl sagt dir, welche Geräte um den Tracker sind, und der Modus Verloren fügt ihn von selbst hinzu."),
        ("Rücksicht aufs Mesh", "Meist sendet der Tracker nichts, was Repeater weitertragen. Eine Meldung ist ein Zero-Hop-Hallo, das kein Repeater weiterleitet, also belastet ein Tracker nahe einer Brücke oder deines Knotens das Netz nicht. Über Repeater sendet er nur ausnahmsweise weiter, und je mehr Brücken es gibt, desto seltener. Der Tracker begrenzt, was er sendet, auch beim Verfolgen und im Modus Verloren, antwortet weiter auf deine Befehle und schweigt, wenn der Akku zu schwach ist."),
        ("Verlauf und Zeitleiste", "Verbinde den Tracker per Kabel oder Bluetooth, und die App kopiert den auf ihm gespeicherten Verlauf, verschlüsselt. Du blätterst ihn nach Tagen mit einem Schieberegler über die Meldungen durch, und Karte und Status folgen dem Regler."),
        ("Einstellungen über Bluetooth", "Nach einem Neustart lauscht der Tracker einige Minuten per Bluetooth. Die App verbindet sich ohne Kabel und kann alles, was das Kabel kann, außer einem Firmware-Update, einem neuen Schlüssel und dem Zurücksetzen der Kopplung. Den Neustart kannst du auch sparen: „Bluetooth aus der Ferne öffnen“ bittet den Tracker, bei seiner nächsten Prüfung zu lauschen, und die App zeigt, wann das ist. Dafür brauchst du Android 12 oder neuer."),
        ("Akku", "Hat die App genug Daten, schätzt sie die Restlaufzeit. Diese Schätzung haben wir noch nicht mit einer Messung auf dem Prüfstand abgeglichen. Bei schwachem Akku schickt dir die App eine Nostr-Direktnachricht vom eigenen Schlüssel des Trackers, und ein fast leerer Tracker sendet sie selbst übers Mesh, durch jede Brücke."),
        ("Warnungen", "Bewache einen Ort, und die App schlägt Alarm, wenn sich der Tracker mehr als 300&nbsp;m bewegt. Das ist der einzige Alarm. Einen stillen Tracker zeigt die App sofort an und benachrichtigt dich nach der Zeit, die du für diesen Tracker wählst. Sie sagt dir auch, wenn der Akku schwach ist."),
    ],

    "next_h": "Im Test",
    "next_plan_label": "Gebaut, wartet auf Feldtests",
    "next_plan": [
        ("Ein Tracker ohne GPS, der Orte an WLANs erkennt", "Eine kleine ESP32-S3-Platine (Heltec Wireless Stick Lite V3) führt die Firmware auf dem Prüfstand aus. Sie hat kein GPS. Du erfasst einen Ort mit dem Tracker am Kabel, und von da an erkennt er den Ort an den WLANs, die er hört, und bleibt dort ruhig. Das funktioniert auf dem Prüfstand. Das Verlassen eines Ortes wurde nur simuliert, und niemand hat die Platine bisher mit Akku betrieben. Der X1 und der Wio Tracker L1 Pro haben kein WLAN."),
        ("Position aus WLAN", "Eine Meldung dieser Platine listet die WLANs, die sie gehört hat. Die App kann daraus über BeaconDB, einen GrapheneOS-Proxy oder Apple eine Position machen: nur wenn du tippst, im Modus Verloren oder bei jeder Meldung ohne GPS. Jede Abfrage verrät dem Dienst, welche Netze in der Nähe des Trackers sind, deshalb ist sie aus, bis du einen Dienst wählst."),
        ("Befehle über Bluetooth", "Ist dein Handy in der Nähe des Trackers, kann es einen wartenden Befehl über Bluetooth übergeben, sodass der Befehl bei der nächsten Prüfung ankommt, ohne das Mesh zu queren. Die App hat auf diesem Weg einen Befehl an einen MeshTracker X1 zugestellt. Andere Tracker und Handys müssen noch getestet werden."),
    ],

    "uses_h": "Gegenstände und Menschen",
    "uses_p": "Derselbe Tracker, in der App anders eingerichtet.",
    "things_h": "Gegenstände: ein Auto, eine Tasche, Schlüssel",
    "things_ul": "<li>Der Tracker bleibt ruhig, solange ein Gerät, das du trägst, in der Nähe ist, weil ihr zusammen seid. Deine Uhr trägt ein Dieb nicht.</li><li>Ein seltenes Lebenszeichen deckt den Fall ab, dass dieses Gerät mit dem Auto gestohlen wurde.</li><li>„Ruhig beim Parken“ verhindert, dass ein geparktes Auto „noch da“ über die Repeater sendet. Orte halten ihn zu Hause ruhig.</li>",
    "things_limit": "Es verhindert keinen Diebstahl. Es sagt dir, wo der Gegenstand bei der letzten Meldung war, und wo er jetzt ist, falls er noch meldet. Findet ein Dieb den Tracker und entfernt ihn, endet die Spur.",
    "people_h": "Menschen: ein Kind, oder du",
    "people_ul": "<li>Dein Handy macht den Tracker nicht still, denn jemand könnte das Handy mitnehmen. Er ist nur in seinen Orten ruhig.</li><li>„Ruhig beim Parken“ ist aus.</li><li>Im Normalmodus meldet er im eingestellten Intervall. Ist jemand spät dran oder in den Bergen verloren, wechsle zu Verfolgen mit kurzem Intervall.</li>",
    "people_limit": "LibreTag ist kein zertifiziertes Sicherheitsgerät, und wir versprechen nicht, dass es jemanden vor Schaden schützt. Sag es der Person, die ihn trägt. Ein Tracker an einem Erwachsenen braucht dessen Zustimmung.",

    "cta_video": "Video ansehen (9 Min., auf Englisch)",
    "video_h": "Das Erklärvideo ansehen (9 Minuten, auf Englisch)",
    "video_p": "Die Idee hinter LibreTag und wie eine Meldung zu deinem Handy findet. Das Video ist auf Englisch.",
    "video_label": "LibreTag-Erklärvideo, auf Englisch",
    "video_fallback": "Dein Browser kann dieses Video nicht abspielen.",

    "hw_h": "Hardware",
    "hw_p": "Die LibreTag-Firmware ist ein Satz Patches auf ZephCore. Zum Installieren brauchst du keinen Computer: Schließ die Platine mit einem USB-C-Kabel an ein Android-Handy an, und die LibreTag-App spielt die Firmware darauf.",
    "x1_role": "Läuft, noch im Test",
    "x1_p": "Ein Tracker im Kartenformat mit Dualband-GNSS, USB-C und einem IP66-Gehäuse. Um diese Platine herum ist LibreTag entworfen. Die LibreTag-Firmware läuft darauf: Die App hat die Platine gekoppelt, ihre Meldungen empfangen und ihr Befehle geschickt. Wie lange sie mit einer Ladung durchhält und wie gut ihr GPS im Feld arbeitet, muss noch länger getestet werden. Das Seeed-Angebot nennt Meshtastic, weil das die mitgelieferte Firmware ist.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 und ein LR2021-Funkmodul</dd><dt>Akku</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>WLAN</dt><dd>keins</dd>",
    "l1_role": "Getestet",
    "l1_p": "Die Platine, auf der LibreTag entwickelt und getestet wird. Sie ist größer als der X1 und hat ein Display, passt also besser in ein Auto oder eine Tasche als in die Hosentasche. Neben der App kannst du die Firmware auch von einem Computer installieren: Drücke zweimal Reset und kopiere die .uf2-Datei auf das USB-Laufwerk, das erscheint.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 und ein SX1262-Funkmodul, L76K-GPS</dd><dt>Akku</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>WLAN</dt><dd>keins</dd>",
    "m3_note": "Versuchsweise läuft die Firmware auch auf dem <b>Elecrow ThinkNode M3</b>. Auf unserem Tisch war sein Funk schwächer als der des Wio, und seinen GPS-Fix, den Schlafstrom und die Reichweite haben wir noch nicht gemessen.",
    "hw_buy": "Bei Seeed ansehen",
    "hw_disclose": "Beide Seeed-Links sind Affiliate-Links. Kaufst du darüber, kann das Projekt eine Provision erhalten, ohne dass es dich mehr kostet. Seeed-Gutscheincode: <span class=\"coupon\">56BZ8WER</span> (prüfe an der Kasse, was er abdeckt). Der Link zum L1 Pro führt zur MeshCore-Version der Platine.",

    "get_h": "Herunterladen",
    "get1_h": "Android-App", "get1_p": "Bei <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, das sie aktuell hält, oder als signierte APK. Läuft auf Handys ohne Google-Dienste, etwa mit GrapheneOS. Um deinen eigenen MeshCore-Knoten zu nutzen, brauchst du MeshCore Hub (<a href=\"#own-node\">weiter unten</a>).", "get1_btn": "APK herunterladen",
    "get1b_h": "Webversion", "get1b_p": "Läuft im Browser über Nostr, für den Fall, dass du dein Handy nicht hast. Sie braucht eine Brücke in der Nähe des Trackers.", "get1b_btn": "Webversion öffnen",
    "get2_h": "Quellcode", "get2_p": "Open Source unter der MIT-Lizenz. Das Repository ist noch nicht öffentlich.", "get2_p_rel": "Open Source unter der MIT-Lizenz: Firmware, App, Brücken und diese Website.", "get2_btn": "Quellcode",
    "get3_h": "Eine Brücke betreiben", "get3_p": "Eine Brücke kann ein Android-Handy sein, auf dem die LibreTag-App mit deinem MeshCore-Knoten verbunden ist, ein Knoten am USB-Anschluss eines Computers mit einem kleinen Programm oder eine eigenständige Heltec-Platine. Über Nostr hört die App einen Tracker nur dort, wo eine Brücke in seiner Reichweite ist, also bedeuten mehr Brücken mehr Orte, an denen ein Tracker zu finden ist.", "get3_btn": "Anleitung zur Brücke",
    "get4_h": "Das Projekt unterstützen", "get4_p": "LibreTag ist kostenlos. Wenn es dir nützt, kannst du die Entwicklung unterstützen.", "get4_btn": "LibreTag unterstützen",
    "soon": "bald",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=de&amp;ref=web",
    "foot_support": "Das Projekt unterstützen",

    "own_h": "Dein eigener Knoten: MeshCore Hub",
    "own_p": "LibreTag kann dein eigenes MeshCore-Companion-Funkgerät nutzen. Die App hört dann die Meldungen des Trackers direkt und sendet Befehle von deinem Knoten. Dafür braucht sie die <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, über die andere Apps auf dem Handy das Funkgerät mitnutzen können. Das offizielle MeshCore Open hat sie noch nicht. <a href=\"https://cypherpunk.today/meshcorehub/de/\" rel=\"noopener\">MeshCore Hub</a> ist MeshCore Open mit dieser einen kleinen Änderung: dieselbe App, gebaut aus <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">einem Pull Request an MeshCore Open</a>, unter eigenem Namen und Icon. Sobald die Änderung übernommen ist, kann die offizielle App dasselbe.",
    "own_steps": "<li>Installiere MeshCore Hub von <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, das es aktuell hält, oder als APK von <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Das SHA-256 seines Signaturzertifikats ist <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Es wird neben dem offiziellen MeshCore Open installiert. Nur eines von beiden kann zur selben Zeit mit deinem Funkgerät verbunden sein, trenne also das andere. Kanäle und Kontakte liegen auf dem Knoten und bleiben dort.</li>"
                     "<li>Verbinde dich in MeshCore Hub mit deinem Companion-Knoten und schalte in den Einstellungen <i>Im Hintergrund verbunden bleiben</i> ein. Die Local API ist von Anfang an an.</li>"
                     "<li>Öffne LibreTag und erlaube den Zugriff, wenn MeshCore Hub fragt.</li>",
    "own_note": "Das ist optional. Ohne laufen Meldungen und Befehle über Nostr-Brücken und Einstellungen über Kabel oder Bluetooth.",

    "nostr_sec_h": "Finde es auf Nostr",
    "nostr_sec_p": "Neuigkeiten und Fragen laufen über das Nostr-Konto des Projekts.",
    "copy": "Kopieren", "copied": "Kopiert",

    "foot_1": "LibreTag stammt von jooray. MIT-Lizenz.",
    "foot_2": "Diese Seite verfolgt dich nicht: Sie setzt keine Cookies und nutzt keine Analyse. Schriften und Bilder liegen auf dieser Website, außer im Nachrichten-Feed: Scrollst du dorthin, laden Beiträge und ihre Bilder von Nostr-Relays und Bild-Hosts.",
    "foot_license": "Hardware, Firmware und Protokoll sind offen.",
}

B = {
    "b_title": "Betreibe deine eigene LibreTag-Brücke",
    "b_desc": "Eine LibreTag-Brücke gibt verschlüsselte Tracker-Meldungen vom MeshCore-Mesh an Nostr-Relays weiter und sendet die Antworten des Besitzers an den Tracker zurück. Richte eine auf einem Android-Handy, einem kleinen Computer oder einer eigenständigen ESP32-S3-Platine ein.",
    "b_og_alt": "Betreibe deine eigene LibreTag-Brücke: ein MeshCore-Knoten und ein kleines Programm.",
    "b_nav_what": "Was sie tut", "b_nav_why": "Warum", "b_nav_phone": "Handy", "b_nav_pc": "Computer", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Prüfen", "b_nav_tell": "Sag uns Bescheid", "b_nav_agents": "KI-Agenten",
    "b_back": "Zurück zu LibreTag",

    "b_h1": "Betreibe deine eigene Brücke",
    "b_lede": "Eine Brücke ist ein MeshCore-Funkknoten und ein kleines Programm, oder eine eigenständige ESP32-S3-Platine, die beides ausführt. Sie trägt LibreTag-Meldungen vom Mesh zu Nostr-Relays und bringt die Bestätigungen und Befehle des Besitzers zum Tracker zurück. Jeder kann eine betreiben, und jede neue Brücke macht das Netz widerstandsfähiger und das gemeinsame Mesh ruhiger.",
    "b_cta_phone": "Auf einem Handy einrichten",
    "b_cta_pc": "Auf einem Computer einrichten",
    "b_cta_esp": "Eigenständiger ESP32-S3",
    "b_status": "Aktuelle Versionen: Nostr-Brücken-App 0.8.2 und Python-Brücke 0.9.2 (beide Vorschau) sowie die experimentelle Firmware 0.20.0 für eigenständige Heltec-Platinen. Die LibreTag-App ist seit Version 0.15.0 eine Brücke.",

    "b_what_h": "Was eine Brücke tut",
    "b_what_p": "Sie sitzt zwischen dem MeshCore-LoRa-Mesh und den Nostr-Relays im Internet und reicht den Verkehr in beide Richtungen weiter.",
    "b_what1_h": "Lauscht auf dem Mesh",
    "b_what1_p": "Sie lauscht auf dem Kanal <code>#libretag</code>. Die Meldungen sind für den Besitzer des Trackers verschlüsselt, die Brücke kann sie also nicht lesen. Sie veröffentlicht jede auf Nostr-Relays, signiert mit einem neuen zufälligen Schlüssel.",
    "b_what2_h": "Reicht Antworten zurück",
    "b_what2_p": "Bestätigt die App des Besitzers eine Meldung, sendet die Brücke, die sie gehört hat, die Bestätigung per Zero-Hop zurück, sodass kein Repeater sie weiterleitet. Bei einem Tracker, der ein paar Repeater entfernt ist, antwortet sie auf diesem kurzen Weg. Befehle warten in einem Nostr-Postfach und gehen raus, wenn der Tracker lauscht.",
    "b_what3_h": "Prüft, was sie sendet",
    "b_what3_p": "Sie sendet nur Befehle, die mit dem Schlüssel signiert sind, auf den die Meldung des Trackers selbst verweist, also kann ein Fremder deine Brücke nicht benutzen, um mit dem Tracker von jemand anderem zu sprechen. Sie hält eigene Sendezeitgrenzen ein. Hören mehrere Brücken dieselbe Meldung, antwortet eine davon: Vor dem Senden lauscht jede kurz auf dieselbe Antwort in der Luft.",

    "b_why_h": "Warum eine betreiben",
    "b_why_p": "Meist sendet ein Tracker nichts, was Repeater weitertragen. Seine Meldung ist ein leises Zero-Hop-Hallo, das nur Funkgeräte in Reichweite hören. Ist eine Brücke oder der eigene Knoten des Besitzers in Reichweite, kommt die Bestätigung auf demselben Weg zurück, und der Tracker schläft wieder ein. Der Tracker flutet eine Meldung nur dann über die Repeater, wenn niemand sie bestätigt hat, und das soll der seltene Notweg bleiben.",
    "b_why": [
        ("Ein ruhigeres Mesh", "Jede Brücke ist ein weiterer Ort, an dem ein Tracker seine Antwort bekommt, ohne die Meldung über die Repeater weiterzuschicken. Je mehr Brücken es gibt, desto weniger Verkehr legen Tracker auf das Community-Mesh, das alle bei MeshCore teilen."),
        ("Tracker lassen sich finden", "Über Nostr hört die App einen Tracker nur dort, wo ihn irgendeine Brücke hört. Eine Brücke in deiner Stadt bedeutet, dass die Tracker in deiner Stadt ihre Besitzer erreichen, wo auch immer die Besitzer sind."),
        ("Keine Anmeldung", "Die Brücke hält keine Schlüssel von Trackern und entschlüsselt nichts. Ihre einzige Identität ist ein Brückenschlüssel, den sie für sich erzeugt, um sich auf Nostr anzukündigen und mit anderen Brücken abzustimmen, wer sendet."),
        ("Jeder kann eine betreiben", "Keine Firma betreibt die Brücken. Sie kündigen sich auf Nostr an, und die App richtet Befehle an die, die einen Tracker gehört haben. Hast du einen MeshCore-Knoten und ein Handy oder einen Computer, die an bleiben, kannst du eine hinzufügen."),
    ],

    "b_need_h": "Wähle eine Variante",
    "b_need_p": "Alle drei folgen denselben Brückenregeln. Ein Handy ist schneller eingerichtet. Auf einem Computer läuft die Brücke als Dienst, der nach einem Fehler von selbst neu startet. Eine eigenständige ESP32-S3-Platine braucht keinen Host-Computer und kein Handy und ist noch experimentell.",
    "b_need_phone_role": "Variante A",
    "b_need_phone_h": "Android-Handy",
    "b_need_phone_p": "Ein MeshCore-Companion-Knoten über Bluetooth und ein Android-Handy in seiner Nähe, mit MeshCore Hub und der LibreTag-App. Einen eigenen Tracker brauchst du nicht. Das Funkgerät bleibt in MeshCore Hub, du kannst also weiter chatten.",
    "b_need_pc_role": "Variante B",
    "b_need_pc_h": "Computer",
    "b_need_pc_p": "Ein MeshCore-Companion-Knoten per USB und ein Computer, der an bleibt: ein Raspberry Pi, ein Heimserver oder ein Mac. Die Python-Brücke läuft als Dienst, der sich selbst neu startet.",
    "b_need_esp_role": "Variante C · Experimentell",
    "b_need_esp_h": "Eigenständiger ESP32-S3",
    "b_need_esp_p": "Eine einzelne Heltec-ESP32-S3-LoRa-Platine (V4.3 oder V3 / Wireless Stick Lite V3), auf der ZephCore direkt über WLAN läuft. Einen Raspberry Pi oder ein Handy braucht sie nicht.",
    "b_need_btn": "Schritte",

    "b_fw_h": "Zuerst: der Companion-Knoten",
    "b_fw_p": "Die Varianten A und B brauchen einen MeshCore-Knoten mit <b>Companion</b>-Firmware, nicht mit Repeater-Firmware. Für ein Handy flashst du den Bluetooth-Companion-Build (BLE) für deine Platine. Für einen Computer flashst du den USB-Companion-Build. Du kannst auch die Companion-Rolle von <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore auf Zephyr) nehmen, auf dem LibreTag selbst aufbaut. Variante C überspringt diesen Schritt und flasht direkt ihre eigene ZephCore-Brückenfirmware.",
    "b_fw_list": "<li>MeshCore flasht man am einfachsten mit dem <a href=\"https://meshcore.io/flasher\" " + A + ">MeshCore Web Flasher</a> in einem Browser mit Web Serial, etwa Chrome. Wähle deine Platine und die Companion-Firmware (USB oder BLE).</li>"
                     "<li>Stelle das Funkgerät des Knotens auf das Preset ein, das dein lokales Netz nutzt. In der Slowakei und in Ungarn ist das 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Tschechien nutzt 869,432&nbsp;MHz mit demselben SF7 / 62,5&nbsp;kHz / CR5. Anderswo frag deine lokale MeshCore-Community.</li>"
                     "<li>Eine Brücke auf einem Computer braucht einen eigenen Knoten. Die Python-Brücke liest die gesamte Nachrichtenwarteschlange des Knotens, deshalb kann sie sich den Knoten nicht mit dem Handy teilen, auf dem du chattest.</li>",

    "b_phone_h": "Variante A: eine Brücke auf einem Android-Handy",
    "b_phone_p": "Die LibreTag-App ist ebenfalls eine Brücke. Solange sie mit deinem Knoten verbunden ist, gibt sie die Meldungen aller Tracker weiter, die der Knoten hört, nicht nur deiner. Zum Knoten kommt sie über die <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> von MeshCore Hub. MeshCore Hub ist MeshCore Open mit dieser einen kleinen Änderung, gebaut aus <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">einem Pull Request an MeshCore Open</a>.",
    "b_phone_steps": "<li>Installiere MeshCore Hub von <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, das es aktuell hält, oder als APK von <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Es wird neben MeshCore Open installiert, aber nur eines von beiden kann zur selben Zeit mit dem Funkgerät verbunden sein.</li>"
                     "<li>Verbinde dich in MeshCore Hub mit deinem Companion-Knoten. Öffne dann <i>Einstellungen</i> &gt; <i>App-Einstellungen</i> und schalte <i>Im Hintergrund verbunden bleiben</i> ein. Die Local API ist von Anfang an an.</li>"
                     "<li>Installiere LibreTag aus <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> oder als APK vom <a href=\"" + REPO + "/releases/latest\" " + A + ">neuesten Release</a>. Beide Apps sind mit demselben Zertifikat signiert, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Öffne LibreTag und erlaube ihm, im Hintergrund zu laufen. Wenn MeshCore Hub fragt, erlaube LibreTag und lass es den Kanal <code>#libretag</code> anlegen. Siehst du die Frage nicht, wechsle zu MeshCore Hub.</li>"
                     "<li>Prüfe es. Oben in LibreTag sollte <i>Mesh</i> stehen, und der Menüpunkt <i>Brücke für fremde Tracker</i> sollte anzeigen, dass sie an ist und wie viel sie schon gesendet hat. Die Brücke ist standardmäßig an, du kannst sie dort ausschalten.</li>",
    "b_phone_note": "Die Brücke arbeitet, solange das Handy online und die App mit deinem Knoten verbunden ist. Bricht diese Verbindung ab, hält sie nach 15 Minuten an und startet wieder, sobald der Knoten zurück ist. Sie signiert alles mit neuen Schlüsseln und hat deshalb keinen eigenen npub.",
    "b_phone_alt_h": "Die separate Nostr-Brücken-App",
    "b_phone_alt": "Die Nostr-Brücken-App erledigt dieselbe Aufgabe ohne LibreTag. Sie transportiert auch Nachrichten anderer Geräte auf <code>#nostr</code>, und ihre Flood-Region stellst du selbst ein. Installiere <code>nostrmesh-bridge-&lt;version&gt;.apk</code> vom <a href=\"" + REPO + "/releases/latest\" " + A + ">neuesten Release</a>, schalte ihren Schalter ein und erlaube sie in MeshCore Hub. Erlaube ab Android 12 auch <i>Alarms &amp; reminders</i> (Einstellungen &gt; Apps &gt; Spezieller App-Zugriff), sonst gehen Befehle zu einer festen Uhrzeit womöglich spät raus. Läuft LibreTag auf demselben Handy, schalte die Brücke in einer der beiden Apps aus: Zwei Brücken an einem Knoten senden dieselben Pakete doppelt.",

    "b_pc_h": "Variante B: eine Brücke auf einem Computer",
    "b_pc_p": "Die Python-Brücke <code>nostrmesh</code> läuft unter Linux und macOS. Sie braucht <code>git</code> und <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> und kann den Knoten auf drei Wegen erreichen:",
    "b_pc_adapters": "<li><b>companion_serial</b>: ein Companion-Knoten per USB. Die einfachste Wahl. Sie antwortet Trackern per Zero-Hop, kann aber nicht entlang eines Pfades antworten, weil der Companion ihr den Pfad dessen, was er gehört hat, nicht mitteilt. Wenn sie über Repeater sendet, geschieht das im Scope, den der Knoten eingestellt hat.</li>"
                     "<li><b>kiss</b>: ein Knoten mit KISS-Modem-Firmware. Die Brücke sieht dann jedes Paket im Originalzustand, kann entlang eines kurzen Pfades antworten und legt den Scope ihrer Floods selbst fest.</li>"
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
    "b_pc_s6_p": "<code>host/deploy/</code> hat zwei Vorlagen, installiert werden sie nicht für dich. Die systemd-Unit startet die Brücke nach einem Fehler neu und gibt nie auf. Unter Linux:",
    "b_pc_s6_mac": "Unter macOS mit launchd (es löst <code>~</code> nicht auf, schreibe also den vollen Pfad):",
    "b_pc_adb_h": "Über MeshCore Hub auf einem Handy",
    "b_pc_adb_p": "Stecke das Handy an den Computer und leite den Port der Local API weiter. MeshCore Hub fragt, ob die Brücke erlaubt sein soll, und zeigt einen Fingerabdruck; <code>nostrmesh pairing</code> gibt denselben aus.",

    "b_esp_h": "Variante C: eigenständige ESP32-S3-Platine (experimentell)",
    "b_esp_p": "Diese experimentelle Variante führt die Brücke direkt auf einer ESP32-S3-+-SX1262-LoRa-Platine aus, mit der Rolle <code>nostr_bridge</code> in <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Die Platine braucht nur USB-Strom und WLAN.",
    "b_esp_facts": "<li>Sie läuft auf dem Heltec WiFi LoRa 32 V4.3 (mit 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 und Heltec Wireless Stick Lite V3.</li>"
                   "<li>Die Platine verbindet sich selbst mit deinem WLAN und über <code>wss://</code> mit den Nostr-Relays.</li>"
                   "<li>Sie überträgt <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) und <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Die Firmware flashen",
    "b_esp_s1_p": "Ein Heltec WiFi LoRa 32 V3 braucht keinen Computer. Stecke ihn mit einem USB-Kabel an ein Android-Handy, öffne LibreTag und wähle eine Brücke, wenn die App fragt, was die Platine werden soll. Für die anderen Platinen oder von einem Computer aus lade das Bridge-Image vom <a href=\"" + REPO + "/releases/latest\" " + A + ">neuesten Release</a> herunter und schreibe es per USB mit <code>esptool</code> auf die Platine: die Datei <code>heltec_wifi_lora32_v43</code> für das V4.3, die Datei <code>heltec_wifi_lora32_v3</code> für das Heltec WiFi LoRa 32 V3 und das Wireless Stick Lite V3. Die <code>west</code>-Befehle sind zum Selbstbauen.",
    "b_esp_s2_h": "WLAN, Funk und Regionen per USB einstellen",
    "b_esp_s2_p": "Am einfachsten geht es mit der LibreTag-App. Stecke die Platine ans Handy, und die App öffnet den Brücken-Bildschirm: Wähle das WLAN (nur 2,4 GHz) und gib das Passwort ein, dann wähle unter <i>Gebiet und Funk</i> Land und Region. Von einem Computer aus nimmst du wie oben <code>nostrmesh hw</code> in <code>~/libre-tag/host</code>. Danach ziehst du die Platine ab und versorgst sie mit einem beliebigen USB-Ladegerät.",
    "b_esp_note": "Diese Firmware ist experimentell. Rechne mit kleineren Fehlern und weiteren Updates.",

    "b_check_h": "Prüfen, ob es funktioniert",
    "b_check_p": "Beim Start sollte das Log der Brücke den Knoten, die Relays und die Ankündigung zeigen:",
    "b_check_list": "<li><b>Das Funkgerät.</b> <code>companion ready, channels</code> mit <code>#libretag</code> in der Liste. Mit der Local API siehst du stattdessen das Preset und die Regionen, die im Katalog des Knotens gefunden wurden.</li><li><b>Die Relays.</b> <code>connected wss://…</code> für jedes.</li><li><b>Die Ankündigung.</b> <code>announcement … accepted by N relay(s)</code>. Das ist ein Nostr-Event (Kind 38244), signiert mit dem Brückenschlüssel, mit deinen Regionen und dem Funkstatus. Die Brücke sendet es beim Start, regelmäßig und sofort, wenn das Funkgerät ausfällt oder zurückkommt. Die App liest es, um einem Besitzer zu sagen, dass die Brücke in der Nähe seines Trackers offline ist, bevor sie Alarm schlägt.</li><li><b>Warnungen.</b> <code>the node runs SF… but [airtime] says …</code> heißt, die Konfiguration passt nicht zum Preset des Knotens. <code>radio down (…)</code> heißt, die Brücke hat den Knoten verloren. Sie läuft weiter, sagt es in ihrer Ankündigung und versucht, den Knoten zurückzuholen.</li>",
    "b_check_status": "Die Brücke schreibt regelmäßig ein Lebenszeichen: was sie gehört und veröffentlicht hat, die genutzte Sendezeit und den Funkstatus. Das hier gibt es aus und endet mit 1, wenn es veraltet ist, sodass ein Cronjob dich warnen kann:",
    "b_check_android": "Unter Android öffne im LibreTag-Menü <i>Brücke für fremde Tracker</i>: Dort siehst du, ob die Brücke an ist und wie viel sie gesendet hat. Die Nostr-Brücken-App zeigt auf ihrem Hauptbildschirm den Status von MeshCore Hub und der Relays, Statistiken und eine Aktivitätsliste. Stecke einen eigenständigen Heltec ans Handy, dann zeigt LibreTag seinen Zustand, oder führe auf einem Computer <code>uv run nostrmesh hw status</code> aus.",

    "b_tell_h": "Sag uns, dass du eine betreibst",
    "b_tell_p": "Läuft deine Brücke, gib uns Bescheid. Wir wollen wissen, welche Gebiete eine Brücke abdeckt und wo noch eine fehlt, damit wir den Leuten sagen können, was sie erwartet, und dort um Hilfe bitten, wo die Abdeckung dünn ist. Schicke den Regions-Scope, den sie bedient, und den npub der Brücke, falls sie einen hat. Die Region genügt, schicke keine genaue Adresse.",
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
