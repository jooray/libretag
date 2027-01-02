# Dutch copy (nl). EN is the source (content.py, content_bridge.py). Terms follow the app's values-nl.
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "nl_NL",
    "title": "LibreTag: een open GPS-tracker op het MeshCore-mesh",
    "desc": "Een open GPS-tracker die meldt via Nostr-bruggen die iedereen kan draaien. Hij heeft geen simkaart of account nodig en er zit geen bedrijfsserver tussen. Alleen jouw sleutels kunnen de posities lezen.",
    "og_alt": "LibreTag: een GPS-tracker op infrastructuur die iedereen kan draaien. Alleen jij kunt lezen waar hij is.",
    "skip": "Naar de inhoud",
    "nav_label": "Hoofdmenu",
    "nav_how": "Hoe het werkt", "nav_privacy": "Privacy", "nav_features": "Functies", "nav_hw": "Hardware", "nav_news": "Nieuws", "nav_get": "Downloaden", "nav_bridge": "Draai een brug",
    "news_h": "Het laatste nieuws van het project",
    "news_p": "Nieuwe versies en testnotities, geplaatst op het Nostr-account van het project.",

    "h1": "Een GPS-tracker op infrastructuur die iedereen kan draaien. Alleen jij kunt lezen waar hij is.",
    "lede": "LibreTag praat meestal met de dichtstbijzijnde Nostr-brug: een kleine radionode met een programma dat iedereen overal kan draaien. Het heeft geen simkaart of account nodig en er zit geen bedrijfsserver tussen. Alleen de sleutels van de eigenaar kunnen de posities lezen. De radioverbinding is MeshCore LoRa, en de tracker gebruikt het bredere mesh pas als er in de buurt niets antwoordt. Heeft hij geen GPS-fix, dan toont de app het gebied waar hij waarschijnlijk is.",
    "cta_get": "Download de app", "cta_how": "Hoe het werkt",
    "status": "Status: een werkend prototype. De tracker draait op echte hardware. De app en de bruggen zijn nog in een vroeg stadium.",
    "hero_alt": "Een berkenstam met een rood-wit wandelmarkering en een klein bagagelabel aan een tak, boven mistige heuvels.",
    "plates_label": "Voorbeeld van twee trackers in de app",
    "plates_cap": "Twee trackers zoals de app ze toont (voorbeeld)",
    "p1_name": "Auto", "p1_kind": "ding", "p1_st": "Gehoord 12&nbsp;min geleden · volgende ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Piepen · gaat uit ~14:31",
    "p2_name": "Rugzak", "p2_kind": "ding", "p2_st": "Gehoord 41&nbsp;min geleden · volgende ~14:50",
    "p2_pos": "Geen GPS · gebied ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "start_h": "Begin hier",
    "start1_h": "Kies een bord", "start1_p": "LibreTag draait op kleine LoRa-borden met GPS. De Wio Tracker L1 Pro is het bord waarop we testen, de MeshTracker X1 is zo groot als een bankpas.", "start1_a": "Bekijk de borden",
    "start2_h": "Sluit het aan op je telefoon", "start2_p": "Installeer de Android-app en verbind het bord met een USB-C-kabel. De app zet de firmware op het bord en koppelt het aan je telefoon.", "start2_a": "Download de app",
    "start3_h": "Zorg voor een brug in de buurt", "start3_p": "Een brug binnen radiobereik van de tracker geeft zijn meldingen via internet door aan je app. Draait niemand er daar een, dan volstaat een Android-telefoon of een kleine computer met een MeshCore-node.", "start3_a": "Draai een brug",

    "what_h": "Wat het is",
    "what_p": "LibreTag is een kleine tracker voor een auto, een tas of de rugzak van een kind. Hij slaapt bijna de hele tijd, wordt wakker om te melden waar hij is en luistert naar je commando's voordat hij weer gaat slapen.",
    "what1_h": "Radio, geen mobiel netwerk",
    "what1_p": "De tracker praat via LoRa met het MeshCore-protocol. Je koopt geen simkaart en betaalt geen databundel. Meestal heeft hij alleen een brug of je eigen node binnen bereik nodig.",
    "what2_h": "Geen bedrijf ertussen",
    "what2_p": "Tussen de tracker en je telefoon staan bruggen en Nostr-relays, en iedereen kan ze overal draaien. Geen bedrijfsserver bewaart je posities, en je maakt geen account aan. Meldingen zijn versleuteld, dus alleen de sleutels van de eigenaar kunnen ze lezen.",
    "what3_h": "Koppelen met een kabel",
    "what3_p": "Je koppelt de tracker met een USB-C-kabel. Latere wijzigingen gaan via de kabel of via Bluetooth.",

    "how_h": "Hoe het werkt",
    "how_p": "De tracker slaapt het grootste deel van de tijd om de batterij te sparen. Een ontwaken waarbij hij meldt, verloopt zo.",
    "c1_h": "Slapen", "c1_p": "Het grootste deel van de tijd. Het moment van ontwaken verschuift een beetje, zodat niemand er een patroon uit kan aflezen.",
    "c2_h": "GPS zoeken", "c2_p": "Hij wacht even op een fix en noteert welke repeaters hij hoort.",
    "c3_h": "Melden", "c3_p": "Er gaat één verzegeld pakket uit, eerst als stille groet die alleen radio's binnen bereik horen. Er wordt verder niets verzonden.",
    "c4_h": "Luisteren", "c4_p": "Een kort venster. De bevestiging van je app komt hier binnen, en ook een commando van jou, via het mesh of, als je telefoon in de buurt is, via Bluetooth.",
    "c5_h": "Weer slapen", "c5_p": "Een commando, als er een kwam, wordt nu uitgevoerd. Heeft niemand de groet bevestigd en is de tracker verplaatst of lang niet bevestigd, dan gaat de melding eerst breder uit.",
    "mesh_h": "Over het mesh",
    "mesh_p": "Het eerste pakket is een zero-hop-groet: radio's binnen bereik horen hem en repeaters sturen hem niet door. Je app antwoordt via je eigen node of een brug met een korte bevestiging die alleen de sleutels van de eigenaar kunnen maken.",
    "nostr_h": "Via Nostr-bruggen",
    "nostr_p": "Een brug is een MeshCore-node plus een klein programma dat op Nostr-relays publiceert wat de node hoort, zodat de app de tracker vindt in een andere stad of een ander land. Hij ontsleutelt niets en iedereen kan er een draaien. <a href=\"bridge/\">Draai je eigen brug</a>.",
    "more": "Meer",
    "mesh_more": "Bevestigt niemand de groet, of gebeurt er iets belangrijks, dan stuurt de tracker de melding verder via de repeaters, eerst in de smalste regio waarin een brug luistert. Dat is een noodroute: een tracker die bij een brug of je node blijft, heeft hem meestal niet nodig. Een telefoon die met je eigen node verbonden is hoort de groet rechtstreeks, en de node kan een commando direct naar een tracker binnen zijn bereik sturen. Dat vraagt voorlopig om MeshCore Hub, zie <a href=\"#own-node\">Je eigen node</a>.",
    "nostr_more": "Een brug ondertekent elke melding met een willekeurige sleutel. Bevestigingen en commando's gaan dezelfde weg: de app laat een commando achter in een Nostr-postbus, en een brug die de tracker hoorde, stuurt het als de tracker luistert. Bruggen kondigen zichzelf aan op Nostr, zodat de app een commando kan richten aan de bruggen die jouw tracker hoorden. Hoe meer bruggen er zijn, hoe steviger het netwerk en hoe rustiger het mesh.",
    "cmd_more": "In de Verloren-modus meldt de tracker zich een beperkte tijd vaker. Volgen doet hetzelfde met een interval dat je kiest. Beide kun je eerder stoppen. Bluetooth op afstand openen vraagt de tracker via Bluetooth te luisteren. De app laat ook zien hoever een commando is gekomen: “Piepen · gaat uit ~14:31”, en daarna “bevestigd” zodra de tracker antwoordt. Ligt je telefoon naast de tracker, dan gaat het commando via Bluetooth. Anders gaat het vanaf je eigen node als de tracker binnen bereik is, en via de bruggen als geen van beide hem bereikt.",
    "shot_tag_alt": "De LibreTag-app met één tracker open: zijn laatste positie op de kaart en een commando dat wacht op het volgende ontwaken van de tracker.",
    "shot_tag_cap": "Een commando wacht tot de tracker wakker wordt.",
    "shot_map_alt": "De LibreTag-app toont een tracker zonder GPS als twee cirkels op de kaart, voor 68 en 95 procent.",
    "shot_map_cap": "Zonder GPS tekent de app een gebied.",
    "how_note": "Zonder eigen node werkt de app via de USB-kabel of Bluetooth (koppelen en instellingen) en via Nostr. Meldingen en commando's gaan dan via bruggen tussen MeshCore en Nostr, dus er moet een brug binnen bereik van de tracker zijn, in zijn land of regio. Is er geen brug in de buurt, dan komen er geen meldingen binnen via Nostr.",
    "cmd_h": "Commando's",
    "cmd_p": "Je kunt de Verloren-modus aanzetten, de tracker een tijdje Volgen, hem laten Piepen of de Bluetooth-apparaten in zijn buurt scannen. De tracker slaapt, dus een commando gaat uit als hij weer luistert, en de app zegt wanneer dat is.",

    "nogps_h": "Zonder GPS krijg je een gebied en hoe zeker dat is",
    "nogps_p1": "In een garage of onder dichte begroeiing heeft de tracker misschien geen fix. Elke melding bevat ook maximaal vijf MeshCore-repeaters die de tracker hoorde, en zijn laatste GPS-fix met de tijd.",
    "nogps_p2": "De app legt die repeaters naast een openbare repeaterkaart (ongeveer 55.000 repeaters, eenmalig gedownload en na 30&nbsp;dagen vernieuwd) en tekent twee gebieden, één van 68&nbsp;% en één van 95&nbsp;%. Als meerdere repeaters dezelfde code delen, zegt de app dat hij het niet kan bepalen en gaat hij niet gokken.",
    "nogps_p3": "Op echte data zat de schatting er ongeveer 1 tot 1,4&nbsp;km naast. Zie het als de plek waar je begint te zoeken. Je posities worden nooit naar een geocoder gestuurd.",
    "map_title": "Kaart met een geschat gebied", "map_desc": "Een kaart met vier repeaters, een trackermarkering in het midden en twee gestippelde cirkels, de binnenste voor 68 procent en de buitenste voor 95 procent.",
    "map_cap": "Illustratie met synthetische data. De vierkantjes zijn repeaters die de tracker hoorde.",

    "priv_h": "Alleen de eigenaar kan het lezen",
    "priv_p": "We beoordelen elke functie op wat een dief met het apparaat, een relay-beheerder of iemand met een radio ervan kan leren. De technische details staan in <a href=\"https://github.com/jooray/libretag/blob/main/PROTOCOL.md\" rel=\"noopener\" target=\"_blank\">PROTOCOL.md</a>.",
    "priv1_h": "Verzegelde meldingen",
    "priv1_p": "Meldingen zijn zo versleuteld dat er van de ene naar de andere geen patroon zichtbaar is.",
    "priv2_h": "Elke keer een nieuw label",
    "priv2_p": "Elke melding draagt een label dat steeds verandert, in plaats van een vaste identiteit. Alleen jij kunt zeggen bij welke tracker een pakket hoort.",
    "priv3_h": "Een ratchet",
    "priv3_p": "De sleutels schuiven op naarmate de tracker meldt, en de oude worden op de tracker overschreven. Wie hem steelt en uitleest, kan oudere meldingen niet lezen.",
    "priv4_h": "Een vergrendelde USB-poort",
    "priv4_p": "Na het koppelen verlaat de sleutel de tracker en gaat de USB-console op slot. Alleen jouw app kan hem ontgrendelen.",
    "honest_h": "Wat een radiowaarnemer nog wel ziet",
    "honest_p": "Dat er een LibreTag-melding is verzonden, en ongeveer waar, vanaf de eerste repeater op het pad. Welke tracker het was en wat er in de melding staat, ziet hij niet. Het kanaal #libretag zelf is openbaar. Terwijl de tracker via Bluetooth luistert, ziet een telefoon in de buurt een apparaat dat adverteert vanaf een privéadres, maar niet welke tracker het is, en zonder jouw sleutel antwoordt de tracker op niets.",
    "priv5_h": "Ondertekende commando's",
    "priv5_p": "Elke melding wijst naar een sleutel waarmee alleen jij en de mensen aan wie je de bediening van de tracker gaf kunnen ondertekenen. Bruggen sturen alleen commando's die daarmee zijn ondertekend, dus een vreemde kan een brug niets naar jouw tracker laten sturen.",

    "feat_h": "Wat nu werkt",
    "features": [
        ("Rustige plekken en rustige apparaten", "Markeer waar de tracker meestal ligt, zoals thuis of in de garage, en hij blijft daar rustig: radio's in de buurt horen een korte groet, en zodra hij weggaat, meldt hij zich. Je kiest of de app je vertelt wanneer hij weggaat en wanneer hij aankomt. Een geparkeerde auto wordt op dezelfde manier rustig. De tracker kan ook rustig blijven zolang een apparaat in de buurt is dat je bij je draagt en dat een vaste Bluetooth-identiteit houdt, zoals een ring, een horloge of een gehoorapparaat. Voor het geval dat apparaat samen met hem is gestolen, stuurt hij zelden een hartslag. Een telefoon wisselt van Bluetooth-adres, dus hij is hiervoor zelden geschikt."),
        ("Verloren-modus en Volgen", "In de Verloren-modus meldt de tracker voor een beperkte tijd vaker, ook na een herstart. Volgen meldt met een interval dat je kiest, eveneens voor een beperkte tijd. Bij een brug of je eigen node blijven de meldingen lokaal, verder weg gaan ze via de repeaters. De Verloren-modus gebruikt het mesh het meest, zet hem dus alleen aan als je hem nodig hebt. In de gewone modus kies je hoe vaak de tracker meldt, en hij kan ook vaker wakker worden dan hij meldt, alleen om naar commando's te luisteren, wat batterij spaart. Een Bluetooth-scan op commando vertelt je welke apparaten er rond de tracker zijn, en de Verloren-modus voegt hem zelf toe."),
        ("Eerlijk voor het mesh", "Meestal verzendt de tracker niets wat repeaters doorgeven. Een melding is een zero-hop-groet die geen repeater doorstuurt, dus een tracker bij een brug of je eigen node legt geen last op het netwerk. Via de repeaters verder zenden doet hij alleen bij uitzondering, en hoe meer bruggen, hoe zeldzamer. De tracker beperkt wat hij verzendt, ook bij Volgen en in de Verloren-modus, antwoordt nog steeds op je commando's en zwijgt als de batterij te zwak is."),
        ("Geschiedenis en tijdlijn", "Verbind de tracker met een kabel of via Bluetooth en de app kopieert de geschiedenis die erop staat, versleuteld. Je bladert er per dag doorheen met een schuifbalk over de meldingen, en de kaart en de status volgen de schuifbalk."),
        ("Instellingen via Bluetooth", "Na een herstart luistert de tracker een paar minuten via Bluetooth. De app verbindt zonder kabel en kan alles wat de kabel kan, behalve een firmware-update, een nieuwe sleutel en het opnieuw instellen van de koppeling. Je kunt de herstart ook overslaan: Bluetooth op afstand openen vraagt de tracker bij zijn volgende controle te luisteren, en de app laat zien wanneer dat is. Je hebt Android 12 of nieuwer nodig."),
        ("Batterij", "Heeft de app genoeg data, dan schat ze de resterende looptijd. Die schatting hebben we nog niet getoetst aan een meting op de werkbank. Bij een lage batterij stuurt de app je een Nostr-direct bericht vanaf de eigen sleutel van de tracker, en een bijna lege tracker stuurt het zelf over het mesh, via elke brug."),
        ("Waarschuwingen", "Bewaak een plek en de app slaat alarm als de tracker meer dan 300&nbsp;m verplaatst wordt. Dat is het enige alarm. Een stille tracker toont de app meteen, en je krijgt een melding na de tijd die je voor die tracker kiest. Ze laat het je ook weten als de batterij bijna leeg is."),
    ],

    "next_h": "In test",
    "next_plan_label": "Gebouwd, wacht op veldtests",
    "next_plan": [
        ("Een tracker zonder GPS die plekken herkent aan wifi", "Een klein ESP32-S3-bord (Heltec Wireless Stick Lite V3) draait de firmware op de werkbank. Het heeft geen GPS. Je legt een plek vast terwijl de tracker aan de kabel hangt, en daarna herkent hij de plek aan de wifi-netwerken die hij hoort en blijft hij er rustig. Op de werkbank werkt dat. Het verlaten van een plek is alleen gesimuleerd, en niemand heeft het bord al op een batterij laten draaien. De X1 en de Wio Tracker L1 Pro hebben geen wifi."),
        ("Positie uit wifi", "Een melding van dat bord bevat de wifi-netwerken die het hoorde. De app kan er een positie van maken via BeaconDB, een GrapheneOS-proxy of Apple: alleen als je tikt, in Verloren-modus, of bij elke melding zonder GPS. Elke opvraag vertelt de dienst welke netwerken er bij de tracker zijn, dus het staat uit tot je een dienst kiest."),
        ("Commando's via Bluetooth", "Is je telefoon bij de tracker, dan kan hij een wachtend commando via Bluetooth overdragen, zodat het commando bij de volgende controle aankomt zonder het mesh over te steken. De app heeft zo een commando afgeleverd bij een MeshTracker X1. Andere trackers en telefoons moeten nog getest worden."),
    ],

    "uses_h": "Dingen en mensen",
    "uses_p": "Dezelfde tracker, anders ingesteld in de app.",
    "things_h": "Dingen: een auto, een tas, sleutels",
    "things_ul": "<li>De tracker blijft rustig zolang een apparaat dat je bij je draagt in de buurt is, want jullie zijn samen. Een dief draagt je horloge niet.</li><li>Een zeldzame hartslag dekt het geval dat dat apparaat samen met de auto is gestolen.</li><li>Rustig na parkeren voorkomt dat een geparkeerde auto “nog hier” door de repeaters stuurt. Plekken houden hem thuis rustig.</li>",
    "things_limit": "Het voorkomt geen diefstal. Het vertelt je waar het ding was bij zijn laatste melding, en waar het nu is als hij nog meldt. Een dief die de tracker vindt en eruit haalt, maakt een einde aan het spoor.",
    "people_h": "Mensen: een kind, of jij",
    "people_ul": "<li>Je telefoon maakt de tracker niet rustig, want iemand kan de telefoon meenemen. Hij is alleen rustig op zijn plekken.</li><li>Rustig na parkeren staat uit.</li><li>In de normale modus meldt hij met het interval dat je instelt. Is iemand te laat of verdwaald in de bergen, schakel dan over op Volgen met een kort interval.</li>",
    "people_limit": "LibreTag is geen gecertificeerd veiligheidsmiddel en we beloven niet dat het iemand tegen schade beschermt. Vertel het aan de persoon die hem draagt. Een tracker op een volwassene vraagt om diens toestemming.",

    "cta_video": "Bekijk de video (9 min, Engels)",
    "video_h": "Bekijk de uitleg (9 minuten, in het Engels)",
    "video_p": "Het idee achter LibreTag, en hoe een melding bij je telefoon komt. De video is in het Engels.",
    "video_label": "LibreTag-uitlegvideo, in het Engels",
    "video_fallback": "Je browser kan deze video niet afspelen.",

    "hw_h": "Hardware",
    "hw_p": "De LibreTag-firmware is een set patches bovenop ZephCore. Je hebt geen computer nodig om hem te installeren: sluit het bord met een USB-C-kabel aan op een Android-telefoon, en de LibreTag-app zet de firmware erop.",
    "x1_role": "Draait, nog in test",
    "x1_p": "Een tracker ter grootte van een bankpas met GNSS op twee banden, USB-C en een IP66-behuizing. Dit is het bord waar LibreTag omheen is ontworpen. LibreTag-firmware draait erop: de app heeft het gekoppeld, zijn meldingen ontvangen en er commando's naartoe gestuurd. Hoe lang het meegaat op één lading en hoe goed de GPS het onderweg doet, moet nog langer getest worden. De Seeed-pagina noemt Meshtastic, omdat dat de firmware is waarmee het wordt geleverd.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 en een LR2021-radio</dd><dt>Batterij</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wifi</dt><dd>geen</dd>",
    "l1_role": "Getest",
    "l1_p": "Het bord waarop LibreTag wordt ontwikkeld en getest. Het is groter dan de X1 en heeft een display, dus het past beter bij een auto of een tas dan bij een broekzak. Naast de app kun je de firmware ook vanaf een computer installeren: druk twee keer op reset en kopieer het .uf2-bestand naar de USB-schijf die verschijnt.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 en een SX1262-radio, L76K-GPS</dd><dt>Batterij</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wifi</dt><dd>geen</dd>",
    "m3_note": "De <b>Elecrow ThinkNode M3</b> draait de firmware ook, als experiment. Op ons bureau was zijn radio zwakker dan die van de Wio, en zijn GPS-fix, slaapstroom en bereik hebben we nog niet gemeten.",
    "hw_buy": "Bekijk het bij Seeed",
    "hw_disclose": "Beide Seeed-links zijn affiliate-links. Koop je erdoor, dan kan het project een commissie ontvangen zonder extra kosten voor jou. Seeed-kortingscode: <span class=\"coupon\">56BZ8WER</span> (controleer bij het afrekenen waarvoor hij geldt). De L1 Pro-link gaat naar de MeshCore-versie van het bord.",

    "get_h": "Downloaden",
    "get1_h": "Android-app", "get1_p": "Op <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, dat hem bijwerkt, of als ondertekende APK. Werkt op telefoons zonder Google-diensten, zoals GrapheneOS. Voor je eigen MeshCore-node heb je MeshCore Hub nodig (<a href=\"#own-node\">hieronder</a>).", "get1_btn": "APK downloaden",
    "get1b_h": "Webversie", "get1b_p": "Draait in de browser via Nostr, voor als je je telefoon niet bij je hebt. Er moet een brug bij de tracker in de buurt zijn.", "get1b_btn": "Open de webversie",
    "get2_h": "Broncode", "get2_p": "Open source onder de MIT-licentie. De repository is nog niet openbaar.", "get2_p_rel": "Open source onder de MIT-licentie: firmware, app, bruggen en deze website.", "get2_btn": "Broncode",
    "get3_h": "Draai een brug", "get3_p": "Een brug kan een Android-telefoon zijn met de LibreTag-app verbonden met je MeshCore-node, een node aan de USB-poort van een computer met een klein programma, of een zelfstandig Heltec-bord. Via Nostr hoort de app een tracker alleen waar een brug binnen bereik is, dus meer bruggen betekent meer plekken waar een tracker te vinden is.", "get3_btn": "Brugpagina",
    "get4_h": "Steun het project", "get4_p": "LibreTag is gratis. Als het je bevalt, kun je de ontwikkeling steunen.", "get4_btn": "Steun LibreTag",
    "soon": "binnenkort",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=nl&amp;ref=web",
    "foot_support": "Steun het project",

    "own_h": "Je eigen node: MeshCore Hub",
    "own_p": "LibreTag kan je eigen MeshCore-companionradio gebruiken. De app hoort dan de meldingen van de tracker rechtstreeks en stuurt commando's vanaf je node. Daarvoor heeft hij de <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a> nodig, waarmee andere apps op de telefoon de radio kunnen delen. Het officiële MeshCore Open heeft die nog niet. <a href=\"https://cypherpunk.today/meshcorehub/\" rel=\"noopener\">MeshCore Hub</a> is MeshCore Open met deze ene kleine wijziging: dezelfde app, gebouwd uit <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">een pull request voor MeshCore Open</a>, onder een eigen naam en icoon. Zodra de wijziging is samengevoegd, kan de officiële app hetzelfde.",
    "own_steps": "<li>Installeer MeshCore Hub via <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, dat hem bijwerkt, of als APK van <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. De SHA-256 van het ondertekeningscertificaat is <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Hij wordt naast het officiële MeshCore Open geïnstalleerd. Er kan maar één van de twee tegelijk met je radio verbonden zijn, dus verbreek de verbinding van de andere. Kanalen en contacten staan op de node en blijven daar.</li>"
                     "<li>Verbind in MeshCore Hub met je companionnode en zet in Instellingen <i>Op de achtergrond verbonden blijven</i> aan. De Local API staat vanaf het begin aan.</li>"
                     "<li>Open LibreTag en geef toestemming wanneer MeshCore Hub erom vraagt.</li>",
    "own_note": "Dit is optioneel. Zonder gaan meldingen en commando's via Nostr-bruggen, en instellingen via de kabel of Bluetooth.",

    "nostr_sec_h": "Vind ons op Nostr",
    "nostr_sec_p": "Updates en vragen gaan via het Nostr-account van het project.",
    "copy": "Kopiëren", "copied": "Gekopieerd",

    "foot_1": "LibreTag is gemaakt door jooray. MIT-licentie.",
    "foot_2": "Deze pagina volgt je niet: ze plaatst geen cookies en gebruikt geen analytics. Lettertypen en afbeeldingen worden op deze site gehost, behalve in de nieuwsfeed: als je daarheen scrolt, worden berichten en hun afbeeldingen geladen vanaf Nostr-relays en beeldhosts.",
    "foot_license": "De hardware, de firmware en het protocol zijn open.",
}

B = {
    "b_title": "Draai je eigen LibreTag-brug",
    "b_desc": "Een LibreTag-brug geeft versleutelde trackermeldingen van het MeshCore-mesh door aan Nostr-relays en stuurt de antwoorden van de eigenaar terug naar de tracker. Zet er een op een Android-telefoon, een kleine computer of een zelfstandig ESP32-S3-bord.",
    "b_og_alt": "Draai je eigen LibreTag-brug: een MeshCore-node en een klein programma.",
    "b_nav_what": "Wat het doet", "b_nav_why": "Waarom", "b_nav_phone": "Telefoon", "b_nav_pc": "Computer", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Controleren", "b_nav_tell": "Laat het ons weten", "b_nav_agents": "AI-agents",
    "b_back": "Terug naar LibreTag",

    "b_h1": "Draai je eigen brug",
    "b_lede": "Een brug is een MeshCore-radionode met een klein programma, of een zelfstandig ESP32-S3-bord dat beide doet. Hij brengt LibreTag-meldingen van het mesh naar Nostr-relays en brengt de bevestigingen en commando's van de eigenaar terug naar de tracker. Iedereen kan er een draaien, en elke nieuwe brug maakt het netwerk steviger en het gedeelde mesh rustiger.",
    "b_cta_phone": "Instellen op een telefoon",
    "b_cta_pc": "Instellen op een computer",
    "b_cta_esp": "Zelfstandig ESP32-S3",
    "b_status": "Huidige versies: Nostr-brug-app 0.8.2 en Python-brug 0.9.2 (beide previews) en experimentele firmware 0.20.0 voor zelfstandige Heltec-borden. De LibreTag-app is een brug sinds versie 0.15.0.",

    "b_what_h": "Wat een brug doet",
    "b_what_p": "Hij zit tussen het MeshCore LoRa-mesh en de Nostr-relays op internet en geeft verkeer in beide richtingen door.",
    "b_what1_h": "Luistert op het mesh",
    "b_what1_p": "Hij luistert op het kanaal <code>#libretag</code>. Meldingen zijn versleuteld voor de eigenaar van de tracker, dus de brug kan ze niet lezen. Hij publiceert elke melding op Nostr-relays, ondertekend met een nieuwe willekeurige sleutel.",
    "b_what2_h": "Geeft antwoorden terug",
    "b_what2_p": "Als de app van de eigenaar een melding bevestigt, stuurt de brug die haar hoorde de bevestiging terug als zero-hop, zodat geen repeater hem doorstuurt. Voor een tracker die een paar repeaters verderop zit, antwoordt hij langs dat korte pad. Commando's wachten in een Nostr-postbus en gaan uit als de tracker luistert.",
    "b_what3_h": "Controleert wat hij verstuurt",
    "b_what3_p": "Hij stuurt alleen commando's die zijn ondertekend met de sleutel waar de eigen melding van de tracker naar wijst, dus een vreemde kan je brug niet gebruiken om met andermans tracker te praten. Hij houdt eigen limieten voor zendtijd aan. Horen meerdere bruggen dezelfde melding, dan antwoordt er één: voor het verzenden luistert elke brug even of hetzelfde antwoord al in de lucht is.",

    "b_why_h": "Waarom er een draaien",
    "b_why_p": "Meestal verzendt een tracker niets wat repeaters doorgeven. Zijn melding is een stille zero-hop-groet die alleen radio's binnen bereik horen. Is er een brug of de eigen node van de eigenaar binnen bereik, dan komt de bevestiging op dezelfde manier terug en gaat de tracker weer slapen. De tracker stuurt een melding alleen als flood door de repeaters als niemand haar bevestigde, en dat moet de zeldzame terugvaloptie blijven.",
    "b_why": [
        ("Een rustiger mesh", "Elke brug is een plek meer waar een tracker zijn antwoord krijgt zonder de melding verder via de repeaters te sturen. Hoe meer bruggen, hoe minder verkeer trackers op het communitymesh leggen dat iedereen bij MeshCore deelt."),
        ("Trackers zijn te vinden", "Via Nostr hoort de app een tracker alleen waar een brug hem hoort. Een brug in jouw stad betekent dat de trackers in jouw stad hun eigenaren bereiken, waar die ook zijn."),
        ("Nergens voor aanmelden", "De brug bewaart de sleutels van geen enkele tracker en ontsleutelt niets. Zijn enige identiteit is een brugsleutel die hij zelf maakt, waarmee hij zich op Nostr aankondigt en met andere bruggen afspreekt wie er verstuurt."),
        ("Iedereen kan er een draaien", "Geen bedrijf beheert de bruggen. Ze kondigen zichzelf aan op Nostr, en de app richt commando's aan de bruggen die een tracker hoorden. Heb je een MeshCore-node en een telefoon of computer die aan blijft, dan kun je er een toevoegen."),
    ],

    "b_need_h": "Kies een opzet",
    "b_need_p": "Alle drie volgen dezelfde brugregels. Een telefoon is sneller ingesteld. Op een computer draait de brug als service die zichzelf na een storing herstart. Een zelfstandig ESP32-S3-bord heeft geen hostcomputer of telefoon nodig en is nog experimenteel.",
    "b_need_phone_role": "Optie A",
    "b_need_phone_h": "Android-telefoon",
    "b_need_phone_p": "Een MeshCore-companionnode via Bluetooth en een Android-telefoon in de buurt, met MeshCore Hub en de LibreTag-app. Een eigen tracker heb je niet nodig. De radio blijft in MeshCore Hub, dus je kunt gewoon blijven chatten.",
    "b_need_pc_role": "Optie B",
    "b_need_pc_h": "Computer",
    "b_need_pc_p": "Een MeshCore-companionnode op USB en een computer die aan blijft: een Raspberry Pi, een thuisserver of een Mac. De Python-brug draait als service die zichzelf herstart.",
    "b_need_esp_role": "Optie C · Experimenteel",
    "b_need_esp_h": "Zelfstandig ESP32-S3",
    "b_need_esp_p": "Eén Heltec ESP32-S3 LoRa-bord (V4.3 of V3 / Wireless Stick Lite V3) dat ZephCore rechtstreeks op wifi draait. Een Raspberry Pi of telefoon heeft het niet nodig.",
    "b_need_btn": "Stappen",

    "b_fw_h": "Eerst: de companionnode",
    "b_fw_p": "Optie A en B hebben een MeshCore-node nodig met <b>companion</b>-firmware, niet met repeaterfirmware. Flash voor een telefoon de Bluetooth-companionbuild (BLE) voor je bord. Flash voor een computer de USB-companionbuild. Je kunt ook de companionrol van <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore op Zephyr) gebruiken, waar LibreTag zelf op is gebouwd. Optie C slaat deze stap over en flasht direct zijn eigen ZephCore-brugfirmware.",
    "b_fw_list": "<li>MeshCore flash je het makkelijkst met de <a href=\"https://meshcore.io/flasher\" " + A + ">MeshCore-webflasher</a>, in een browser met Web Serial-ondersteuning, zoals Chrome. Kies je bord en de companionfirmware (USB of BLE).</li>"
                     "<li>Zet de radio van de node op de preset die je lokale netwerk gebruikt. In Slowakije en Hongarije is dat 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Tsjechië gebruikt 869,432&nbsp;MHz met dezelfde SF7 / 62,5&nbsp;kHz / CR5. Vraag het elders aan je lokale MeshCore-community.</li>"
                     "<li>Een brug op een computer heeft een eigen node nodig. De Python-brug leest de hele berichtenwachtrij van de node, dus hij kan de node niet delen met de telefoon waarop je chat.</li>",

    "b_phone_h": "Optie A: een brug op een Android-telefoon",
    "b_phone_p": "De LibreTag-app is ook een brug. Zolang ze met je node verbonden is, geeft ze de meldingen door van alle trackers die de node hoort, niet alleen van de jouwe. Ze bereikt de node via de <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> van MeshCore Hub. MeshCore Hub is MeshCore Open met die ene kleine wijziging, gebouwd uit <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">een pull request voor MeshCore Open</a>.",
    "b_phone_steps": "<li>Installeer MeshCore Hub via <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, dat hem bijwerkt, of als APK van <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Hij wordt naast MeshCore Open geïnstalleerd, maar er kan maar één van de twee tegelijk met de radio verbonden zijn.</li>"
                     "<li>Maak in MeshCore Hub verbinding met je companionnode. Open dan <i>Instellingen</i> &gt; <i>App Instellingen</i> en zet <i>Op de achtergrond verbonden blijven</i> aan. De Local API staat vanaf het begin aan.</li>"
                     "<li>Installeer LibreTag via <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> of als APK van de <a href=\"" + REPO + "/releases/latest\" " + A + ">laatste release</a>. Beide apps zijn met hetzelfde certificaat ondertekend, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Open LibreTag en sta toe dat het op de achtergrond draait. Als MeshCore Hub erom vraagt, sta LibreTag toe en laat het het kanaal <code>#libretag</code> toevoegen. Zie je de vraag niet, schakel dan over naar MeshCore Hub.</li>"
                     "<li>Controleer het. Bovenin LibreTag hoort <i>mesh</i> te staan, en het menu-item <i>Brug voor andermans trackers</i> hoort te zeggen dat de brug aan staat en hoeveel hij al heeft verstuurd. De brug staat standaard aan en je kunt hem daar uitzetten.</li>",
    "b_phone_note": "De brug werkt zolang de telefoon online is en de app met je node is verbonden. Valt die verbinding weg, dan stopt hij na 15 minuten en start hij weer zodra de node terug is. Hij ondertekent alles met nieuwe sleutels, dus hij heeft geen eigen npub.",
    "b_phone_alt_h": "De aparte Nostr-brug-app",
    "b_phone_alt": "De Nostr-brug-app doet hetzelfde werk zonder LibreTag. Ze draagt ook berichten van andere apparaten op <code>#nostr</code>, en haar floodregio stel je zelf in. Installeer <code>nostrmesh-bridge-&lt;version&gt;.apk</code> van de <a href=\"" + REPO + "/releases/latest\" " + A + ">laatste release</a>, zet de schakelaar aan en sta de app toe in MeshCore Hub. Sta op Android 12 en nieuwer ook <i>Alarms &amp; reminders</i> toe (Instellingen &gt; Apps &gt; Speciale app-toegang), anders kunnen commando's op een vaste tijd te laat de deur uit gaan. Draait LibreTag op dezelfde telefoon, zet de brug dan in een van beide uit: twee bruggen op één node sturen dezelfde pakketten dubbel.",

    "b_pc_h": "Optie B: een brug op een computer",
    "b_pc_p": "De Python-brug, <code>nostrmesh</code>, draait op Linux en macOS. Hij heeft <code>git</code> en <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> nodig en kan de node op drie manieren bereiken:",
    "b_pc_adapters": "<li><b>companion_serial</b>: een companionnode op USB. De eenvoudigste keuze. Hij antwoordt trackers zero-hop, maar kan niet langs een pad antwoorden, omdat de companion hem het pad van wat hij hoorde niet doorgeeft. Als hij via de repeaters verstuurt, gaat dat in de scope die de node zelf heeft.</li>"
                     "<li><b>kiss</b>: een node met KISS-modemfirmware. De brug ziet dan elk pakket zoals het binnenkomt, kan langs een kort pad antwoorden en bepaalt de scope van zijn floods zelf.</li>"
                     "<li><b>local_api</b>: MeshCore Hub op een Android-telefoon die via USB is aangesloten, met <code>adb forward</code>. De radio blijft in MeshCore Hub.</li>",
    "b_pc_s1_h": "Haal de code op",
    "b_pc_s1_p": "De servicesjablonen verwachten de checkout in <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Zoek de poort van de node",
    "b_pc_s2_p": "Op Linux moet je gebruiker in de groep zitten die de poort bezit, meestal <code>dialout</code> of <code>uucp</code>. Zit hij er niet in, voeg hem dan eenmalig toe met <code>sudo usermod -aG dialout $USER</code> en log opnieuw in. Dat is de enige stap waarvoor sudo nodig is.",
    "b_pc_s3_h": "Maak de config en de brugsleutel",
    "b_pc_s3_p": "<code>bridge-key</code> schrijft de sleutel met modus 600 en toont alleen de npub. Houd het sleutelbestand voor jezelf.",
    "b_pc_s4_h": "Stel de radio, de regio's en de relays in",
    "b_pc_s4_p": "Open <code>~/.config/nostrmesh/bridge.toml</code> en wijzig deze regels. <code>bridge.example.toml</code> legt elke andere instelling uit, en de standaardwaarden zijn prima.",
    "b_pc_s4_list": "<li><code>regions</code> somt de floodscopes op die de brug bedient, smalste eerst: je kraj en buurkraje, de macroregio als het land er een heeft, dan het land. In Slowakije zijn de kraj-scopes <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (<code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>), en het land is <code>sk</code>. In Tsjechië zijn het <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> en <code>cz-msk</code>, en het land is <code>cz</code>. Noem je eigen kraj, buurkraje waarvan je trackers hoort, je macroregio en het land. De brug noemt ze in zijn aankondiging en antwoordt op een melding in de scope van die melding.</li>"
                    "<li><code>[airtime]</code> moet overeenkomen met de preset van de node. Het voorbeeld is SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. Met <code>local_api</code> leest de brug de preset uit de node en waarschuwt hij als de config afwijkt.</li>"
                    "<li><code>[relays]</code>: de standaardwaarden zijn dezelfde relays die de app en de Android-brug gebruiken.</li>",
    "b_pc_s5_h": "Draai hem één keer met de hand",
    "b_pc_s5_p": "Kijk een minuut of twee naar het log (waar je op moet letten staat <a href=\"#check\">hieronder</a>) en stop hem dan met Ctrl-C.",
    "b_pc_s6_h": "Draai hem als service",
    "b_pc_s6_p": "<code>host/deploy/</code> bevat twee sjablonen. Niets installeert ze voor je. De systemd-unit start de brug na een storing opnieuw en geeft nooit op. Op Linux:",
    "b_pc_s6_mac": "Op macOS, met launchd (dat <code>~</code> niet uitbreidt, dus schrijf het volledige pad):",
    "b_pc_adb_h": "Via MeshCore Hub op een telefoon",
    "b_pc_adb_p": "Sluit de telefoon aan op de computer en stuur de poort van de Local API door. MeshCore Hub vraagt of de brug is toegestaan en toont een vingerafdruk. <code>nostrmesh pairing</code> toont dezelfde.",

    "b_esp_h": "Optie C: zelfstandig ESP32-S3-bord (experimenteel)",
    "b_esp_p": "Deze experimentele optie draait de brug rechtstreeks op een ESP32-S3 + SX1262 LoRa-bord met de rol <code>nostr_bridge</code> in <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Het bord heeft alleen USB-stroom en wifi nodig.",
    "b_esp_facts": "<li>Het draait op de Heltec WiFi LoRa 32 V4.3 (met 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 en Heltec Wireless Stick Lite V3.</li>"
                   "<li>Het bord verbindt zelf met je wifi en via <code>wss://</code> met de Nostr-relays.</li>"
                   "<li>Het verwerkt <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) en <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Flash de firmware",
    "b_esp_s1_p": "Een Heltec WiFi LoRa 32 V3 heeft geen computer nodig. Sluit hem met een USB-kabel aan op een Android-telefoon, open LibreTag en kies een brug als de app vraagt wat het bord moet worden. Voor de andere borden, of vanaf een computer, download je de bridge-image van de <a href=\"" + REPO + "/releases/latest\" " + A + ">laatste release</a> en schrijf je hem via USB met <code>esptool</code> naar het bord: het bestand <code>heltec_wifi_lora32_v43</code> voor de V4.3, het bestand <code>heltec_wifi_lora32_v3</code> voor de Heltec WiFi LoRa 32 V3 en de Wireless Stick Lite V3. De <code>west</code>-commando's zijn om hem zelf te bouwen.",
    "b_esp_s2_h": "Stel wifi, radio en regio's in via USB",
    "b_esp_s2_p": "Het makkelijkst gaat het met de LibreTag-app. Sluit het bord aan op de telefoon en de app opent het brugscherm: kies het wifi-netwerk (alleen 2,4 GHz) en voer het wachtwoord in, kies dan onder <i>Gebied en radio</i> het land en de regio. Vanaf een computer gebruik je <code>nostrmesh hw</code> in <code>~/libre-tag/host</code> zoals hierboven. Koppel het bord daarna los en voed het met een willekeurige USB-oplader.",
    "b_esp_note": "Deze firmware is experimenteel. Reken op kleine gebreken en meer firmware-updates.",

    "b_check_h": "Controleer of het werkt",
    "b_check_p": "Als de brug start, hoort het log de node, de relays en de aankondiging te tonen:",
    "b_check_list": "<li><b>De radio.</b> <code>companion ready, channels</code> met <code>#libretag</code> in de lijst. Met de Local API zie je in plaats daarvan de preset en de regio's uit de catalogus van de node.</li><li><b>De relays.</b> <code>connected wss://…</code> voor elk ervan.</li><li><b>De aankondiging.</b> <code>announcement … accepted by N relay(s)</code>. Het is een Nostr-event (kind 38244), ondertekend met de brugsleutel, met je regio's en de radiostatus. De brug stuurt het bij het starten, regelmatig en zodra de radio uitvalt of terugkomt. De app leest het om een eigenaar te vertellen dat de brug bij zijn tracker offline is, voordat hij alarm slaat.</li><li><b>Waarschuwingen.</b> <code>the node runs SF… but [airtime] says …</code> betekent dat de config niet bij de preset van de node past. <code>radio down (…)</code> betekent dat de brug de node kwijt is. Hij blijft draaien, meldt het in zijn aankondiging en probeert de node terug te krijgen.</li>",
    "b_check_status": "De brug schrijft regelmatig een hartslag: wat hij hoorde en publiceerde, de gebruikte zendtijd en de radiostatus. Dit toont hem en stopt met code 1 als hij verouderd is, zodat een cronjob je kan waarschuwen:",
    "b_check_android": "Open op Android in het LibreTag-menu <i>Brug voor andermans trackers</i>: daar zie je of de brug aan staat en hoeveel hij heeft verstuurd. De Nostr-brug-app toont op het hoofdscherm de status van MeshCore Hub en de relays, statistieken en een activiteitenlijst. Sluit een zelfstandige Heltec aan op de telefoon en LibreTag toont zijn status, of draai op een computer <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Laat weten dat je er een draait",
    "b_tell_p": "Draait je brug, laat het ons dan weten. We willen weten welke gebieden een brug dekt en waar er nog een ontbreekt, zodat we mensen kunnen vertellen wat ze kunnen verwachten en om hulp kunnen vragen waar de dekking dun is. Stuur de regioscope die hij bedient en de npub van de brug, als hij er een heeft. De regio volstaat, stuur geen exact adres.",
    "b_tell_nostr": "Stuur het project een bericht op Nostr",
    "b_tell_issue": "Open een GitHub-issue",

    "b_ai_h": "Voor AI-agents",
    "b_ai_p": "Gebruik je Claude Code of een andere coderingsagent, start hem dan op de computer waaraan de node hangt en plak deze prompt. Hij zet de Python-brug met een USB-companionnode van begin tot eind op, vraagt je alleen wat hij niet zelf kan achterhalen en drukt geen geheimen af.",
    "b_ai_note": "",
    "b_ai_label": "Prompt voor een coderingsagent",

    "b_more": "De volledige brugreferentie, met elke instelling en het draadformaat, staat in <a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

OG = [
    "Een GPS-tracker op infrastructuur die iedereen kan draaien.",
    "Alleen jij kunt lezen waar hij is. Nostr-bruggen, geen simkaart, geen cloud, geen account.",
    "Auto",
    "Gehoord 12 min geleden · volgende ~14:31",
]
