# Dutch copy (nl). EN is the source (content.py, content_bridge.py). Terms follow the app's values-nl.
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "nl_NL",
    "title": "LibreTag: een open GPS-tracker op het MeshCore-mesh",
    "desc": "Een open GPS-tracker op infrastructuur die iedereen kan draaien: Nostr-bruggen en geen bedrijfsserver ertussen. Geen simkaart, geen cloud, geen account. Alleen jouw sleutels kunnen de posities lezen.",
    "og_alt": "LibreTag: een GPS-tracker op infrastructuur die iedereen kan draaien. Alleen jij kunt lezen waar hij is.",
    "skip": "Naar de inhoud",
    "nav_label": "Hoofdmenu",
    "nav_how": "Hoe het werkt", "nav_privacy": "Privacy", "nav_features": "Functies", "nav_hw": "Hardware", "nav_news": "Nieuws", "nav_get": "Downloaden", "nav_bridge": "Draai een brug",
    "news_h": "Het laatste nieuws van het project",
    "news_p": "Nieuwe versies en testnotities, geplaatst op het Nostr-account van het project.",

    "h1": "Een GPS-tracker op infrastructuur die iedereen kan draaien. Alleen jij kunt lezen waar hij is.",
    "lede": "LibreTag praat meestal met de dichtstbijzijnde Nostr-brug: een kleine radionode met een programma dat iedereen overal kan draaien. Het werkt zonder simkaart, cloud of account, en er zit geen bedrijfsserver tussen. Alleen de sleutels van de eigenaar kunnen de posities lezen. De radioverbinding is MeshCore LoRa, en de tracker gebruikt het bredere mesh pas als er in de buurt niets antwoordt. Heeft hij geen GPS-fix, dan toont de app een gebied en geen verzonnen punt.",
    "cta_get": "Download de app", "cta_how": "Hoe het werkt",
    "status": "Status: een werkend prototype. De tracker draait op echte hardware. De app en de bruggen zijn nog in een vroeg stadium.",
    "hero_alt": "Een berkenstam met een rood-wit wandelmarkering en een klein bagagelabel aan een tak, boven mistige heuvels.",
    "plates_label": "Voorbeeld van twee trackers in de app",
    "plates_cap": "Twee trackers zoals de app ze toont (voorbeeld)",
    "p1_name": "Auto", "p1_kind": "ding", "p1_st": "Gehoord 12&nbsp;min geleden · volgende ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Piepen · gaat uit ~14:31",
    "p2_name": "Rugzak", "p2_kind": "ding", "p2_st": "Gehoord 41&nbsp;min geleden · volgende ~14:50",
    "p2_pos": "Geen GPS · gebied ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "what_h": "Wat het is",
    "what_p": "LibreTag is een kleine tracker voor een auto, een tas of de rugzak van een kind. Hij slaapt bijna de hele tijd. Wakker geworden om te melden zoekt hij een GPS-fix en stuurt hij één versleuteld pakket, eerst als stille groet die alleen radio's binnen bereik horen. Jouw app bevestigt die. Alleen als niemand bevestigt, of als er iets belangrijks gebeurt, gaat de melding verder over het mesh. Bij elke controle luistert de tracker ook naar je commando's en gaat daarna weer slapen.",
    "what1_h": "Radio, geen mobiel netwerk",
    "what1_p": "De tracker praat via LoRa met het MeshCore-protocol. Je hoeft geen simkaart te kopen en geen databundel te betalen. Meestal heeft hij alleen een brug of je eigen node binnen bereik nodig.",
    "what2_h": "Niemand ertussen",
    "what2_p": "Tussen de tracker en je telefoon staan bruggen en Nostr-relays, en iedereen kan ze overal draaien. Geen bedrijfsserver bewaart je posities. Je maakt geen account aan. Meldingen zijn versleuteld, dus alleen de sleutels van de eigenaar kunnen ze lezen.",
    "what3_h": "Koppelen met een kabel",
    "what3_p": "Je koppelt de tracker met een USB-C-kabel. Meer instellen is er niet, en je maakt nergens een account aan. Latere wijzigingen gaan via de kabel of via Bluetooth.",

    "how_h": "Hoe het werkt",
    "how_p": "De tracker slaapt het grootste deel van de tijd om de batterij te sparen. Een ontwaken waarbij hij meldt, verloopt zo.",
    "c1_h": "Slapen", "c1_p": "Het grootste deel van de tijd. Het moment van ontwaken schuift ongeveer ±10&nbsp;% op, zodat niemand er een ritme uit kan aflezen.",
    "c2_h": "GPS zoeken", "c2_p": "Hij wacht maximaal 90&nbsp;seconden op een fix en noteert welke repeaters hij hoort.",
    "c3_h": "Melden", "c3_p": "Er gaat één verzegeld pakket uit, eerst als stille groet die alleen radio's binnen bereik horen. Er wordt verder niets verzonden.",
    "c4_h": "Luisteren", "c4_p": "Een kort venster. De bevestiging van je app komt hier binnen, en ook een commando van jou, via het mesh of, als je telefoon in de buurt is, via Bluetooth.",
    "c5_h": "Weer slapen", "c5_p": "Een commando, als er een kwam, wordt nu uitgevoerd. Heeft niemand de groet bevestigd en is er iets aan de hand, dan gaat de melding eerst breder uit.",
    "mesh_h": "Over het mesh",
    "mesh_p": "Het eerste pakket is een zero-hop-groet: repeaters sturen die niet door, dus hij kost bijna geen gedeelde zendtijd. Je eigen MeshCore-node of een brug binnen bereik hoort hem, en je app antwoordt met een korte bevestiging die alleen de sleutels van de eigenaar kunnen maken. De tracker stuurt de melding alleen als flood door de repeaters als niemand hem bevestigde en de tracker bewoog of te lang stil was, of als er iets belangrijks gebeurt: een beantwoord commando, een lage batterij, een herstart. De flood begint in de smalste MeshCore-regio waarin een brug luistert, dan in de regio van het land, en pas als laatste stap zonder regio. Hoort hij niet dat een repeater het doorgeeft, dan stuurt de tracker één bredere kopie. Het bredere mesh is een terugvaloptie en niet de gewone weg: een tracker die bij een brug of je eigen node blijft, doet meestal helemaal geen flood. Een telefoon die met je eigen node verbonden is, hoort de groet rechtstreeks, en als de tracker binnen bereik van die node is, gaat een commando er direct vandaan, alleen naar radio's binnen bereik. Voorlopig heb je daarvoor ons aangepaste MeshCore Open nodig, zie <a href=\"#own-node\">Je eigen node</a>.",
    "nostr_h": "Via Nostr-bruggen",
    "nostr_p": "Een brug is een MeshCore-node plus een klein programma dat publiceert wat hij hoort op Nostr-relays. Hij ontsleutelt niets en ondertekent elke melding met een willekeurige sleutel. Iedereen kan er een draaien, overal. Hoe meer bruggen er zijn, hoe meer groeten zonder flood worden bevestigd, en hoe rustiger het mesh blijft. Dankzij bruggen vindt de app de tracker ook in een andere stad of een ander land. Bevestigt je app een groet via Nostr, dan stuurt de brug die de tracker hoorde de bevestiging. Commando's gaan op dezelfde manier: de app laat ze achter in een Nostr-postbus, en een brug die de tracker hoorde stuurt ze wanneer de tracker luistert. De tracker doet dat stil, bij vaste controles, en verzendt niets terwijl hij luistert. Bruggen kondigen zichzelf aan op Nostr, zodat de app een commando kan richten aan de bruggen die je tracker hoorden. <a href=\"bridge/\">Draai je eigen brug</a>.",
    "how_note": "Zonder eigen node werkt de app via de USB-kabel of Bluetooth (koppelen en instellingen) en via Nostr. Meldingen en commando's gaan dan via bruggen tussen MeshCore en Nostr, dus er moet een brug binnen bereik van de tracker zijn, in zijn land of regio. Is er geen brug in de buurt, dan komen er geen meldingen binnen via Nostr.",
    "cmd_h": "Commando's",
    "cmd_p": "Verloren-modus (de tracker meldt een dag lang vaak), Volgen voor een beperkte tijd met een interval dat je kiest, Piepen, een Bluetooth-scan en Bluetooth op afstand openen. Verloren-modus en Volgen kun je eerder stoppen. De tracker slaapt, dus een commando gaat uit als hij weer luistert, en de app zegt wanneer en langs welke weg: “Piepen · gaat uit ~14:31”, en daarna “bevestigd” zodra de tracker antwoordt. Ligt je telefoon naast de tracker, dan gaat het commando via Bluetooth. Anders gaat het vanaf je eigen node als de tracker daarbinnen valt, en via de bruggen als geen van beide hem bereikt.",

    "nogps_h": "Geen GPS? Je krijgt een gebied en hoe zeker dat is",
    "nogps_p1": "In een garage of onder dichte begroeiing heeft de tracker misschien geen fix. Elke melding bevat ook maximaal vijf MeshCore-repeaters die de tracker hoorde, en zijn laatste GPS-fix met de tijd.",
    "nogps_p2": "De app legt die repeaters naast een openbare repeaterkaart (ongeveer 55.000 repeaters, eenmalig gedownload en na 30&nbsp;dagen vernieuwd) en tekent twee gebieden, één van 68&nbsp;% en één van 95&nbsp;%. Het is een gebied, geen punt. Als meerdere repeaters dezelfde code delen, zegt de app dat hij het niet kan bepalen en gaat hij niet gokken.",
    "nogps_p3": "Op echte data zat de schatting er ongeveer 1 tot 1,4&nbsp;km naast. Zie het als de plek waar je begint te zoeken. Je posities worden nooit naar een geocoder gestuurd.",
    "map_title": "Kaart met een geschat gebied", "map_desc": "Een kaart met vier repeaters, een trackermarkering in het midden en twee gestippelde cirkels, de binnenste voor 68 procent en de buitenste voor 95 procent.",
    "map_cap": "Illustratie met synthetische data. De vierkantjes zijn repeaters die de tracker hoorde.",

    "priv_h": "Alleen de eigenaar kan het lezen",
    "priv_p": "We beoordelen elke functie op wat een dief met het apparaat, een relay-beheerder of iemand met een radio ervan kan leren.",
    "priv1_h": "Verzegelde meldingen",
    "priv1_p": "Meldingen zijn versleuteld in SIV-modus, dus een herhaalde teller verklapt niets.",
    "priv2_h": "Elke keer een nieuw label",
    "priv2_p": "Elke melding draagt een wisselend label van 4&nbsp;bytes in plaats van een vaste identiteit. Alleen jij kunt zien bij welke tracker een pakket hoort.",
    "priv3_h": "Een ratchet",
    "priv3_p": "De sleutels schuiven elke 64&nbsp;meldingen op en de oude worden op de tracker overschreven. Wie hem steelt en uitleest, kan de oudere meldingen niet lezen.",
    "priv4_h": "Een vergrendelde USB-poort",
    "priv4_p": "Na het koppelen verlaat de sleutel de tracker en gaat de USB-console op slot. Alleen jouw app kan hem ontgrendelen.",
    "honest_h": "Wat een radiowaarnemer nog wel ziet",
    "honest_p": "Dat er een LibreTag-melding is verzonden, en ongeveer waar, vanaf de eerste repeater op het pad. Welke tracker het was en wat er in de melding staat, ziet hij niet. Het kanaal #libretag zelf is openbaar. Terwijl de tracker via Bluetooth luistert, ziet een telefoon in de buurt een apparaat dat adverteert vanaf een privéadres, maar niet welke tracker het is, en zonder jouw sleutel antwoordt de tracker op niets.",
    "priv5_h": "Ondertekende commando's",
    "priv5_p": "Elke melding wijst naar een sleutel waarmee alleen jij en de mensen aan wie je de bediening van de tracker gaf kunnen ondertekenen. Bruggen sturen alleen commando's die daarmee zijn ondertekend, dus een vreemde kan een brug niets naar jouw tracker laten sturen.",

    "feat_h": "Wat nu werkt",
    "feat_p": "Deze functies zitten in de huidige app en firmware.",
    "features": [
        ("Plekken", "Tik op de kaart waar de tracker meestal ligt, zoals thuis of in de garage. Binnen een plek blijft de tracker rustig: radio's in de buurt horen een korte groet, en maar zelden gaat een hartslag verder. Verlaat hij de plek, dan meldt hij zich. Per plek kies je of de app je laat weten wanneer de tracker vertrekt en wanneer hij aankomt."),
        ("Rustig bij je Bluetooth-apparaten", "Kies apparaten die je bij je draagt en die een vaste Bluetooth-identiteit houden, zoals een ring, een horloge of een gehoorapparaat. Zolang een van die apparaten in de buurt is, blijft de tracker rustig, met een zeldzame hartslag voor het geval dat apparaat samen met hem is gestolen. Een telefoon wisselt van Bluetooth-adres en zendt in rust meestal niets uit, dus hij is zelden geschikt."),
        ("Versleutelde geschiedenis", "Verbind de tracker met de telefoon via de kabel of Bluetooth en de app kopieert de geschiedenis die erop staat. De overdracht is versleuteld."),
        ("Instellingen via Bluetooth", "Na een herstart luistert de tracker 3&nbsp;minuten via Bluetooth. De app verbindt zonder kabel en kan alles wat de kabel kan, behalve een firmware-update, een nieuwe sleutel en het opnieuw koppelen. Je kunt de herstart ook overslaan: Bluetooth op afstand openen vraagt de tracker om bij zijn volgende controle te luisteren, en de app laat zien wanneer dat is. Vereist Android 12 of nieuwer."),
        ("Batterijschatting", "Na ongeveer twee weken aan gegevens schat de app de resterende looptijd. Het is een schatting. We hebben hem nog niet op de werkbank gemeten."),
        ("Bericht bij lage batterij", "Bij 25&nbsp;% stuurt de app je een Nostr-privébericht vanaf de eigen sleutel van de tracker. Onder 10&nbsp;% stuurt de tracker het zelf over het mesh, via elke brug. Het bericht verdwijnt na 14&nbsp;dagen van de relays."),
        ("Bluetooth-scan op commando", "Vraag de tracker welke Bluetooth-apparaten er om hem heen zijn en hij meldt ze. In Verloren-modus voegt hij ze uit zichzelf toe."),
        ("Verloren-modus", "De tracker meldt een dag lang vaak. Dit blijft staan na een herstart van de tracker. Blijft hij een tijd op dezelfde plek, dan meldt hij minder vaak tot hij weer beweegt. Dit is de modus die het mesh het meest belast, dus zet hem aan als je hem nodig hebt. In de buurt van een brug of je eigen node blijven de meldingen meestal lokaal."),
        ("Volgen", "De tracker meldt met een interval dat je kiest, voor een beperkte tijd. In de buurt van een brug of je eigen node blijven de meldingen lokaal. Verder weg gaan ze via de repeaters."),
        ("Eerlijk voor het mesh", "Meestal verzendt de tracker niets wat repeaters doorgeven. Een melding is een zero-hop-groet die geen repeater doorstuurt, dus een tracker bij een brug of je eigen node legt geen last op het netwerk. Een flood is de zeldzame uitzondering: de tracker bewoog en niemand bevestigde, er gebeurde iets belangrijks, of hij was lang buiten bereik. Hoe meer bruggen, hoe minder floods. De tracker heeft een harde daglimiet op wat hij verzendt, Volgen en Verloren-modus houden een minimale pauze tussen meldingen aan, en hij antwoordt nog steeds op je commando's. Bij een te lage batterijspanning zendt hij niet."),
        ("Tijdlijn", "Blader per dag door de geschiedenis van een tracker (Vandaag, Gisteren) met een schuifbalk over zijn meldingen. De kaart en de status lopen mee met de schuifbalk."),
        ("Controles", "Een rustige tracker wordt toch regelmatig wakker, kijkt rond en luistert even stil, langer terwijl de GPS zoekt. Een commando of een bevestiging van je app bereikt hem zonder te wachten op zijn volgende hartslag. Hij zendt alleen uit als er iets veranderd is."),
        ("Rustig na parkeren", "Een auto die niet bewoogen heeft, wordt na het parkeren stil. Radio's in de buurt horen nog steeds een korte groet, en er gaat een zeldzame hartslag uit. Zodra de auto beweegt, meldt hij zich."),
        ("Je eigen intervallen", "Kies hoe vaak de tracker meldt, van minuten tot uren. Hij kan ook vaker wakker worden dan hij meldt, alleen om naar commando's te luisteren. Dat spaart batterij en meshverkeer."),
        ("Webversie", "Voor de dag dat je je telefoon kwijt bent, of als je een groter scherm wilt. Log in met Nostr of herstel met je herstelzin, bekijk dan je trackers en hun posities en stuur of annuleer commando's. Het werkt alleen via Nostr, dus er moet een brug bij de tracker in de buurt zijn, en zonder GPS toont het geen gebiedsschatting. <a href=\"[[root]]app/\">Open de webversie</a>."),
        ("Waarschuwingen", "Bewaak een plek en de app slaat alarm als de tracker meer dan 300&nbsp;m verplaatst wordt. Dat is het enige alarm. De app laat je ook weten wanneer een tracker niet gehoord wordt als dat wel verwacht werd en wanneer de batterij bijna leeg is. Beide stel je per tracker in."),
    ],

    "next_h": "In test",
    "next_plan_label": "Klaar, wordt getest",
    "next_plan_p": "Gebouwd, wacht op tests in het veld.",
    "next_plan": [
        ("Een tracker zonder GPS die plekken herkent aan wifi", "Een klein ESP32-S3-bord (Heltec Wireless Stick Lite V3) draait de firmware op de werkbank. Het heeft geen GPS. Je legt een plek vast terwijl de tracker aan de kabel hangt, en daarna herkent hij de plek aan de wifi-netwerken die hij hoort en blijft hij er rustig. Op de werkbank werkt dat. Het verlaten van een plek is alleen gesimuleerd, en niemand heeft het bord al op een batterij laten draaien. De X1 en de Wio Tracker L1 Pro hebben geen wifi."),
        ("Positie uit wifi", "Een melding van dat bord bevat de wifi-netwerken die het hoorde. De app kan er een positie van maken via BeaconDB, een GrapheneOS-proxy of Apple: alleen als je tikt, in Verloren-modus, of bij elke melding zonder GPS. Elke opvraag vertelt de dienst welke netwerken er bij de tracker zijn, dus het staat uit tot je een dienst kiest."),
        ("Commando's via Bluetooth", "Als je telefoon bij de tracker is, stuurt hij een wachtend commando via Bluetooth, en de tracker zoekt ernaar bij elk ontwaken, zodat het commando bij de volgende controle aankomt zonder het mesh over te steken. De kant van de tracker werkt op de werkbank. Aflevering vanaf een echte telefoon via de lucht is nog niet getest."),
    ],

    "uses_h": "Dingen en mensen",
    "uses_p": "Dezelfde tracker, anders ingesteld in de app.",
    "things_h": "Dingen: een auto, een tas, sleutels",
    "things_ul": "<li>De tracker blijft rustig zolang een apparaat dat je bij je draagt in de buurt is, want jullie zijn samen. Een dief draagt je horloge niet.</li><li>Een zeldzame hartslag dekt het geval dat dat apparaat samen met de auto is gestolen.</li><li>Rustig na parkeren voorkomt dat een geparkeerde auto “nog hier” door de repeaters stuurt. Plekken houden hem thuis rustig.</li>",
    "things_limit": "Het voorkomt geen diefstal. Het vertelt je waar het ding was bij zijn laatste melding, en waar het nu is als hij nog meldt. Een dief die de tracker vindt en eruit haalt, maakt een einde aan het spoor.",
    "people_h": "Mensen: een kind, of jij",
    "people_ul": "<li>Je telefoon maakt de tracker niet rustig, want iemand kan de telefoon meenemen. Hij is alleen rustig op zijn plekken.</li><li>Rustig na parkeren staat uit.</li><li>In de normale modus meldt hij met het interval dat je instelt. Is iemand te laat of verdwaald in de bergen, schakel dan over op Volgen met een kort interval.</li>",
    "people_limit": "LibreTag is geen gecertificeerd veiligheidsmiddel en we beloven niet dat het iemand tegen schade beschermt. Vertel het aan de persoon die hem draagt. Een tracker op een volwassene vraagt om diens toestemming.",

    "cta_video": "Bekijk de video (8 min, Engels)",
    "video_h": "Bekijk de uitleg (8 minuten, in het Engels)",
    "video_p": "Een korte uitleg van het idee en van hoe een melding bij je telefoon komt. De video is in het Engels.",
    "video_label": "LibreTag-uitlegvideo, in het Engels",
    "video_fallback": "Je browser kan deze video niet afspelen.",

    "hw_h": "Hardware",
    "hw_p": "De LibreTag-firmware is een set patches bovenop ZephCore. Twee Seeed-borden zijn van belang.",
    "x1_role": "Draait, praktijktests volgen nog",
    "x1_p": "Een tracker ter grootte van een bankpas met GNSS op twee banden, USB-C en een IP66-behuizing. Dit is het bord waar LibreTag omheen is ontworpen. LibreTag-firmware draait er nu op: het bord start op en de LR2021-radio praat in beide richtingen met MeshCore-repeaters. Tests onderweg, met een GPS-fix en een batterij, moeten nog volgen. De Seeed-pagina noemt Meshtastic, omdat dat de firmware is waarmee het wordt geleverd.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 en een LR2021-radio</dd><dt>Batterij</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wifi</dt><dd>geen</dd>",
    "l1_role": "Getest",
    "l1_p": "Het bord waarop LibreTag wordt ontwikkeld en getest. LibreTag-firmware draait er nu op. Het is groter dan de X1 en heeft een display, dus het past beter bij een auto of een tas dan bij een broekzak. Je flasht de firmware door een .uf2-bestand te kopiëren naar een USB-schijf die verschijnt.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 en een SX1262-radio, L76K-GPS</dd><dt>Batterij</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wifi</dt><dd>geen</dd>",
    "hw_buy": "Bekijk het bij Seeed",
    "hw_disclose": "Beide Seeed-links zijn affiliate-links. Koop je erdoor, dan kan het project een commissie ontvangen zonder extra kosten voor jou. Seeed-kortingscode: <span class=\"coupon\">56BZ8WER</span> (controleer bij het afrekenen waarvoor hij geldt). De L1 Pro-link gaat naar de MeshCore-versie van het bord.",

    "get_h": "Downloaden",
    "get1_h": "Android-app", "get1_p": "Op <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, dat hem bijwerkt, of als ondertekende APK. Werkt op telefoons zonder Google-diensten, zoals GrapheneOS. Voor je eigen MeshCore-node heb je MeshCore Hub nodig (<a href=\"#own-node\">hieronder</a>).", "get1_btn": "APK downloaden",
    "get1b_h": "Webversie", "get1b_p": "Draait in de browser via Nostr, voor als je je telefoon niet bij je hebt. Er moet een brug bij de tracker in de buurt zijn.", "get1b_btn": "Open de webversie",
    "get2_h": "Broncode", "get2_p": "Open source onder de MIT-licentie. De repository is nog niet openbaar.", "get2_p_rel": "Open source onder de MIT-licentie: firmware, app, bruggen en deze website.", "get2_btn": "Broncode",
    "get3_h": "Draai een brug", "get3_p": "Een brug is een MeshCore-node aan een USB-kabel met een klein programma, of de Nostr-brug-app op een telefoon. Via Nostr hoort de app een tracker alleen waar een brug binnen bereik is, dus meer bruggen betekent meer plekken waar een tracker te vinden is.", "get3_btn": "Brugpagina",
    "get4_h": "Steun het project", "get4_p": "LibreTag is gratis. Als het je bevalt, kun je de ontwikkeling steunen.", "get4_btn": "Steun LibreTag",
    "soon": "binnenkort",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=nl&amp;ref=web",
    "foot_support": "Steun het project",

    "own_h": "Je eigen node: MeshCore Hub",
    "own_p": "LibreTag kan je eigen MeshCore-companionradio gebruiken. De app hoort dan de meldingen van de tracker rechtstreeks en stuurt commando's vanaf je node. Daarvoor heeft hij de <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a> nodig, waarmee andere apps op de telefoon de radio kunnen delen. Het officiële MeshCore Open heeft die nog niet. MeshCore Hub is MeshCore Open met deze ene kleine wijziging: dezelfde app, gebouwd uit <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">een pull request voor MeshCore Open</a>, onder een eigen naam en icoon. Zodra de wijziging is samengevoegd, kan de officiële app hetzelfde.",
    "own_steps": "<li>Installeer MeshCore Hub via <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, dat hem bijwerkt, of als APK van <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" rel=\"noopener\" target=\"_blank\">GitHub</a>. De SHA-256 van het ondertekeningscertificaat is <code class=\"fp\">79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d</code></li><li>Hij wordt naast het officiële MeshCore Open geïnstalleerd. Er kan maar één van de twee tegelijk met je radio verbonden zijn, dus verbreek de verbinding van de andere. Kanalen en contacten staan op de node en blijven daar.</li><li>Verbind in MeshCore Hub met je companionnode en zet in Instellingen <i>Keep connected in the background</i> aan. De Local API staat vanaf het begin aan.</li><li>Open LibreTag en geef toestemming wanneer MeshCore Hub erom vraagt.</li>",
    "own_note": "Je hoeft dit niet te doen. Zonder werkt LibreTag nog steeds: meldingen en commando's gaan via Nostr-bruggen, en instellingen via de kabel of Bluetooth.",

    "nostr_sec_h": "Vind ons op Nostr",
    "nostr_sec_p": "Updates en vragen gaan via het Nostr-account van het project.",
    "copy": "Kopiëren", "copied": "Gekopieerd",

    "foot_1": "LibreTag is gemaakt door jooray. MIT-licentie.",
    "foot_2": "Deze pagina heeft geen trackers, geen cookies en geen analytics. Lettertypen en afbeeldingen worden op deze site gehost.",
    "foot_license": "Open hardware, open firmware, open protocol.",
}

B = {
    "b_title": "Draai je eigen LibreTag-brug",
    "b_desc": "Een LibreTag-brug geeft versleutelde trackermeldingen van het MeshCore-mesh door aan Nostr-relays en stuurt de antwoorden van de eigenaar terug naar de tracker. Zet er een op een Android-telefoon, een kleine computer of een zelfstandig ESP32-S3-bord.",
    "b_og_alt": "Draai je eigen LibreTag-brug: een MeshCore-node en een klein programma.",
    "b_nav_what": "Wat het doet", "b_nav_why": "Waarom", "b_nav_phone": "Telefoon", "b_nav_pc": "Computer", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Controleren", "b_nav_tell": "Laat het ons weten", "b_nav_agents": "AI-agents",
    "b_back": "Terug naar LibreTag",

    "b_h1": "Draai je eigen brug",
    "b_lede": "Een brug is een MeshCore-radionode met een klein programma, of een zelfstandig ESP32-S3-bord dat beide doet. Hij brengt LibreTag-meldingen van het mesh naar Nostr-relays en brengt de bevestigingen en commando's van de eigenaar terug naar de tracker. Iedereen kan er een draaien, en elke nieuwe brug betekent minder floods op het gemeenschapsmesh.",
    "b_cta_phone": "Instellen op een telefoon",
    "b_cta_pc": "Instellen op een computer",
    "b_cta_esp": "Zelfstandig ESP32-S3",
    "b_status": "Huidige versies: Android-brug 0.6.0, Python-brug 0.7.0 (beide previews) en een experimentele zelfstandige ESP32-S3-firmware.",

    "b_what_h": "Wat een brug doet",
    "b_what_p": "Hij zit tussen het MeshCore LoRa-mesh en de Nostr-relays op internet en geeft verkeer in beide richtingen door.",
    "b_what1_h": "Luistert op het mesh",
    "b_what1_p": "Hij luistert op het kanaal <code>#libretag</code>. Meldingen zijn versleuteld voor de eigenaar van de tracker, dus de brug kan ze niet lezen. Hij publiceert elke melding op Nostr-relays, ondertekend met een nieuwe willekeurige sleutel.",
    "b_what2_h": "Geeft antwoorden terug",
    "b_what2_p": "Als de app van de eigenaar een melding bevestigt, stuurt de brug die haar hoorde de bevestiging terug als zero-hop, zodat geen repeater hem doorstuurt. Voor een tracker die een of twee repeaters verderop zit, antwoordt hij langs dat korte pad. Commando's wachten in een Nostr-postbus en gaan uit als de tracker luistert.",
    "b_what3_h": "Controleert wat hij verstuurt",
    "b_what3_p": "Hij stuurt alleen commando's die zijn ondertekend met de sleutel waar de eigen melding van de tracker naar wijst, dus een vreemde kan je brug niet gebruiken om met andermans tracker te praten. Hij houdt eigen limieten voor zendtijd aan. Horen meerdere bruggen dezelfde melding, dan antwoordt er één: voor het verzenden luistert elke brug even of hetzelfde antwoord al in de lucht is.",

    "b_why_h": "Waarom er een draaien",
    "b_why_p": "Meestal verzendt een tracker niets wat repeaters doorgeven. Zijn melding is een stille zero-hop-groet die alleen radio's binnen bereik horen. Is er een brug of de eigen node van de eigenaar binnen bereik, dan komt de bevestiging op dezelfde manier terug en gaat de tracker weer slapen. De tracker stuurt een melding alleen als flood door de repeaters als niemand haar bevestigde, en dat moet de zeldzame terugvaloptie blijven.",
    "b_why": [
        ("Minder floods", "Elke brug is een plek erbij waar een tracker zijn antwoord krijgt zonder flood. Hoe meer bruggen, hoe minder verkeer trackers toevoegen aan het gemeenschapsmesh dat iedereen op MeshCore deelt."),
        ("Trackers zijn te vinden", "Via Nostr hoort de app een tracker alleen waar een brug hem hoort. Een brug in jouw stad betekent dat de trackers in jouw stad hun eigenaren bereiken, waar die ook zijn."),
        ("Nergens voor aanmelden", "Je maakt geen account aan. De brug bewaart de sleutels van geen enkele tracker en ontsleutelt niets. Zijn enige identiteit is een brugsleutel die hij zelf maakt, waarmee hij zich op Nostr aankondigt en met andere bruggen afspreekt wie er verstuurt."),
        ("Iedereen kan er een draaien", "Geen bedrijf beheert de bruggen. Ze kondigen zichzelf aan op Nostr, en de app richt commando's aan de bruggen die een tracker hoorden. Heb je een MeshCore-node en een telefoon of computer die aan blijft, dan kun je er een toevoegen."),
    ],

    "b_need_h": "Kies een opzet",
    "b_need_p": "Alle drie volgen dezelfde regels voor bruggen. Een telefoon is sneller ingesteld. Op een computer draait de brug als service, houdt hij de radio in de gaten en start hij opnieuw na een storing. Een zelfstandig ESP32-S3-bord heeft geen computer of telefoon nodig en is op dit moment experimenteel.",
    "b_need_phone_role": "Optie A",
    "b_need_phone_h": "Android-telefoon",
    "b_need_phone_p": "Een MeshCore-companionnode via Bluetooth, een Android-telefoon die in de buurt aan blijft, MeshCore Hub en de Nostr-brug-app. De radio blijft in MeshCore Hub, dus je kunt gewoon blijven chatten.",
    "b_need_pc_role": "Optie B",
    "b_need_pc_h": "Computer",
    "b_need_pc_p": "Een MeshCore-companionnode op USB en een computer die aan blijft: een Raspberry Pi, een thuisserver of een Mac. De Python-brug draait als service die zichzelf herstart.",
    "b_need_esp_role": "Optie C · Experimenteel",
    "b_need_esp_h": "Zelfstandig ESP32-S3",
    "b_need_esp_p": "Eén Heltec ESP32-S3 LoRa-bord (V4.3 of V3 / Wireless Stick Lite V3) dat ZephCore rechtstreeks op wifi draait. Geen Raspberry Pi of telefoon nodig.",
    "b_need_btn": "Stappen",

    "b_fw_h": "Eerst: de companionnode",
    "b_fw_p": "Optie A en B hebben een MeshCore-node nodig met <b>companion</b>-firmware, niet met repeaterfirmware. Flash voor een telefoon de Bluetooth-companionbuild (BLE) voor je bord. Flash voor een computer de USB-companionbuild. Je kunt ook de companionrol van <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore op Zephyr) gebruiken, waar LibreTag zelf op is gebouwd. Optie C slaat deze stap over en flasht direct zijn eigen ZephCore-brugfirmware.",
    "b_fw_list": "<li>MeshCore flash je het makkelijkst met de <a href=\"https://meshcore.io/flasher\" " + A + ">MeshCore-webflasher</a>, in een browser met Web Serial-ondersteuning, zoals Chrome. Kies je bord en de companionfirmware (USB of BLE).</li>"
                 "<li>Zet de radio van de node op de preset die je lokale netwerk gebruikt. In Slowakije en Hongarije is dat 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Tsjechië gebruikt 869,432&nbsp;MHz met dezelfde SF7 / 62,5&nbsp;kHz / CR5. Vraag het elders aan je lokale MeshCore-community.</li>"
                 "<li>Geef de brug een eigen node. De Python-brug leest de hele berichtenwachtrij van de node, dus hij kan een node niet delen met de telefoon waarop je chat.</li>",

    "b_phone_h": "Optie A: een brug op een Android-telefoon",
    "b_phone_p": "De Nostr-brug-app praat met je node via de <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> van MeshCore Hub. MeshCore Hub is MeshCore Open met de Local API, een kleine wijziging bovenop MeshCore Open, gebouwd uit <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">een pull request voor MeshCore Open</a>.",
    "b_phone_steps": "<li>Installeer MeshCore Hub via <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, dat hem bijwerkt, of als APK van <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Hij wordt naast MeshCore Open geïnstalleerd, maar er kan maar één van de twee tegelijk met de radio verbonden zijn.</li>"
                     "<li>Verbind in MeshCore Hub met je companionnode en zet in Instellingen <i>Keep connected in the background</i> aan.</li>"
                     "<li>Download <code>nostrmesh-bridge-&lt;version&gt;.apk</code> van de <a href=\"" + REPO + "/releases/latest\" " + A + ">nieuwste LibreTag-release</a> en installeer hem. De SHA-256 van het ondertekeningscertificaat is dezelfde als die van de LibreTag-app: <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Open de Nostr-brug en zet de schakelaar aan. Als MeshCore Hub erom vraagt, geef de brug toestemming en laat hem de kanalen toevoegen die hij nodig heeft.</li>"
                     "<li>Sta de uitzondering voor batterijoptimalisatie toe als de brug erom vraagt. Sta op Android 12 en nieuwer ook <i>Alarms &amp; reminders</i> toe (Instellingen &gt; Apps &gt; Speciale app-toegang), anders kunnen commando's op een vaste tijd te laat uitgaan.</li>"
                     "<li>Vul in de instellingen van de brug de floodregio in met de scopes die deze brug bedient, smalste eerst en gescheiden door komma's, bijvoorbeeld <code>sk-ke, sk</code>. Laat je het leeg, dan gebruikt de brug de radio-instelling in MeshCore Hub.</li>",
    "b_phone_note": "Na een herstart of een app-update begint de brug uit zichzelf opnieuw als hij aan stond. Zijn scherm toont de status van MeshCore Hub en de relays, statistieken en recente activiteit.",

    "b_pc_h": "Optie B: een brug op een computer",
    "b_pc_p": "De Python-brug, <code>nostrmesh</code>, draait op Linux en macOS. Hij heeft <code>git</code> en <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> nodig en kan de node op drie manieren bereiken:",
    "b_pc_adapters": "<li><b>companion_serial</b>: een companionnode op USB. De eenvoudigste keuze. Hij antwoordt trackers zero-hop, maar kan niet langs een pad antwoorden, omdat de companion hem het pad van wat hij hoorde niet doorgeeft. Zijn floods gaan in de eigen scope van de node.</li>"
                     "<li><b>kiss</b>: een node met KISS-modemfirmware. De brug ziet dan elk ruw pakket, kan langs een kort pad antwoorden en bepaalt de scope van zijn floods zelf.</li>"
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
    "b_pc_s6_p": "<code>host/deploy/</code> bevat twee sjablonen. Niets installeert ze voor je. De systemd-unit start de brug 30&nbsp;s na een storing opnieuw en geeft nooit op. Op Linux:",
    "b_pc_s6_mac": "Op macOS, met launchd (dat <code>~</code> niet uitbreidt, dus schrijf het volledige pad):",
    "b_pc_adb_h": "Via MeshCore Hub op een telefoon",
    "b_pc_adb_p": "Sluit de telefoon aan op de computer en stuur de poort van de Local API door. MeshCore Hub vraagt of de brug is toegestaan en toont een vingerafdruk. <code>nostrmesh pairing</code> toont dezelfde.",

    "b_esp_h": "Optie C: zelfstandig ESP32-S3-bord (experimenteel)",
    "b_esp_p": "Deze experimentele optie draait de brug rechtstreeks op een ESP32-S3 + SX1262 LoRa-bord met de rol <code>nostr_bridge</code> in <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Je hebt geen Raspberry Pi, server of telefoon nodig: voed het bord via USB en geef het wifi.",
    "b_esp_facts": "<li><b>Ondersteunde borden.</b> Heltec WiFi LoRa 32 V4.3 (met 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 en Heltec Wireless Stick Lite V3.</li>"
                   "<li><b>Rechtstreeks wifi en Nostr.</b> Verbindt direct met je wifi en met Nostr-relays via <code>wss://</code>, zonder companionhost of telefoon ertussen.</li>"
                   "<li><b>Wat het overbrugt.</b> <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) en <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Bouw en flash de firmware",
    "b_esp_s1_p": "Bouw de ZephCore-image <code>nostr_bridge</code> met <code>west</code> en flash hem via USB. Gebruik het V4.3-doel voor het bord met 2&nbsp;MB PSRAM, of het V3-doel voor Heltec WiFi LoRa 32 V3 en Wireless Stick Lite V3.",
    "b_esp_s2_h": "Stel wifi, preset en regio's in via USB",
    "b_esp_s2_p": "Stel het bord eenmalig in via USB-serieel met <code>nostrmesh hw</code> vanuit <code>~/libre-tag/host</code>: scan op wifi-netwerken, bewaar je wifi-gegevens, stel de radiopreset en de floodregio's in en controleer dan de live status. Koppel hem daarna los en voed hem met een willekeurige USB-oplader.",
    "b_esp_note": "Status: experimenteel. Reken op ruwere kantjes en firmware-updates terwijl deze rol rijpt. Instellen via USB-OTG rechtstreeks vanuit de LibreTag Android-app staat gepland, zodat je ook voor de eerste installatie geen computer nodig hebt.",

    "b_check_h": "Controleer of het werkt",
    "b_check_p": "Als de brug start, hoort het log de node, de relays en de aankondiging te tonen:",
    "b_check_list": "<li><b>De radio.</b> <code>companion ready, channels</code> met <code>#libretag</code> in de lijst. Met de Local API zie je in plaats daarvan de preset en de regio's uit de catalogus van de node.</li>"
                    "<li><b>De relays.</b> <code>connected wss://…</code> voor elk ervan.</li>"
                    "<li><b>De aankondiging.</b> <code>announcement … accepted by N relay(s)</code>. Het is een Nostr-event (kind 38244), ondertekend met de brugsleutel, met je regio's en de radiostatus. De brug stuurt het bij het starten, elk uur en zodra de radio uitvalt of terugkomt. De app leest het om een eigenaar te vertellen dat de brug bij zijn tracker offline is, voordat hij alarm slaat.</li>"
                    "<li><b>Waarschuwingen om te lezen.</b> <code>the node runs SF… but [airtime] says …</code> betekent dat de config niet bij de preset van de node past. <code>radio down (…)</code> betekent dat de brug de node kwijt is. Hij blijft draaien, meldt het in zijn aankondiging en probeert de node terug te krijgen.</li>",
    "b_check_status": "Elk uur schrijft de brug een hartslag: wat hij hoorde en publiceerde, de gebruikte zendtijd en de radiostatus. Dit toont hem en stopt met code 1 als hij meer dan twee uur oud is, zodat een cronjob je kan waarschuwen:",
    "b_check_android": "Op Android toont de brug-app hetzelfde op het hoofdscherm: de status van MeshCore Hub en de relays, statistieken en een activiteitenlijst. Sluit een zelfstandig ESP32-S3-bord aan op USB en draai <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Laat weten dat je er een draait",
    "b_tell_p": "Draait je brug, laat het ons dan weten. We willen weten welke gebieden een brug dekt en waar er nog een ontbreekt, zodat we mensen kunnen vertellen wat ze kunnen verwachten en om hulp kunnen vragen waar de dekking dun is. Stuur de npub van de brug en de regioscope die hij bedient. De regio volstaat, stuur geen exact adres.",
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
