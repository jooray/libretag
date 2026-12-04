# Czech copy for the LibreTag website (T: main page, B: bridge page, OG: social card).
# Translated from EN; SK used as a tone reference. Tykání, „dolní a horní“ quotes, no em dashes.
from content_bridge import A, REPO, CERT
from content import NPUB

T = {
    "og_locale": "cs_CZ",
    "title": "LibreTag: otevřený GPS lokátor v síti MeshCore",
    "desc": "Otevřený GPS lokátor na infrastruktuře, kterou může provozovat kdokoli: mosty Nostr a žádný firemní server uprostřed. Bez SIM karty, cloudu a účtu. Polohy přečtou jen tvoje klíče.",
    "og_alt": "LibreTag: GPS lokátor na infrastruktuře, kterou může provozovat kdokoli. Kde je, přečteš jen ty.",
    "skip": "Přeskočit na obsah",
    "nav_label": "Hlavní navigace",
    "nav_how": "Jak to funguje", "nav_privacy": "Soukromí", "nav_features": "Funkce", "nav_hw": "Hardware", "nav_news": "Novinky", "nav_get": "Získej", "nav_bridge": "Provozuj most",
    "news_h": "Co je v&nbsp;projektu nového",
    "news_p": "Nová vydání a&nbsp;poznámky z&nbsp;testování, které zveřejňujeme na účtu projektu na Nostru.",

    "h1": "GPS lokátor na infrastruktuře, kterou může provozovat kdokoli. Kde je, přečteš jen ty.",
    "lede": "LibreTag se většinou hlásí nejbližšímu mostu Nostr, tedy malému rádiovému uzlu s&nbsp;programem, který může provozovat kdokoli a&nbsp;kdekoli. Funguje bez SIM karty, cloudu i účtu a&nbsp;mezi vámi nestojí žádný firemní server. Polohy přečtou jen klíče majitele. Rádiový spoj je LoRa MeshCore a&nbsp;lokátor jde přes širší síť, až když nablízku nikdo neodpoví. Když nemá GPS, aplikace ukáže oblast, ne vymyšlený bod.",
    "cta_get": "Získat aplikaci", "cta_how": "Jak to funguje",
    "status": "Stav: funkční prototyp. Lokátor běží na skutečném hardwaru. Aplikace a&nbsp;mosty jsou zatím v&nbsp;rané fázi.",
    "hero_alt": "Kmen břízy s červenobílým turistickým značením a malým visačkovým lokátorem na větvi, v pozadí mlžné kopce.",
    "plates_label": "Ukázka dvou lokátorů v aplikaci",
    "plates_cap": "Dva lokátory tak, jak je ukazuje aplikace (ukázka)",
    "p1_name": "Auto", "p1_kind": "věc", "p1_st": "Ozval se před 12&nbsp;min · další hlášení ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Pípnutí · odejde ~14:31",
    "p2_name": "Batoh", "p2_kind": "věc", "p2_st": "Ozval se před 41&nbsp;min · další hlášení ~14:50",
    "p2_pos": "Bez GPS · oblast ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "what_h": "Co to je",
    "what_p": "LibreTag je malý lokátor do auta, do tašky nebo dítěti do batohu. Skoro pořád spí. Když se probudí, aby se ozval, najde GPS a&nbsp;pošle jeden šifrovaný paket, nejdřív jako tichý pozdrav, který slyší jen rádia v&nbsp;dosahu. Tvoje aplikace ho potvrdí. Hlášení jde dál po síti, jen když ho nikdo nepotvrdí nebo se stane něco důležitého. Lokátor při každé kontrole také poslouchá, jestli mu nepřišel příkaz, a&nbsp;pak zase usne.",
    "what1_h": "Rádio místo mobilní sítě",
    "what1_p": "Lokátor mluví přes LoRa protokolem MeshCore. Nekupuješ SIM kartu ani datový balíček. Většinou mu stačí most nebo tvůj vlastní uzel v&nbsp;dosahu.",
    "what2_h": "Nikdo uprostřed",
    "what2_p": "Mezi lokátorem a&nbsp;telefonem jsou mosty a&nbsp;relaye Nostr a&nbsp;každý z&nbsp;nich může provozovat kdokoli, kdekoli. Polohy nedrží žádný firemní server. Účet si nezakládáš. Hlášení jsou šifrovaná, takže je přečtou jen klíče majitele.",
    "what3_h": "Spárování kabelem",
    "what3_p": "Lokátor spáruješ kabelem USB-C. Tím je nastavení hotové a&nbsp;žádný účet si nezakládáš. Pozdější změny jdou přes kabel nebo přes Bluetooth.",

    "how_h": "Jak to funguje",
    "how_p": "Lokátor většinu času spí, aby šetřil baterii. Probuzení, při kterém se hlásí, probíhá takhle.",
    "c1_h": "Spánek", "c1_p": "Většinu času. Čas probuzení se posouvá asi o&nbsp;±10&nbsp;%, takže z&nbsp;něj nikdo nevyčte pravidelnost.",
    "c2_h": "Hledání GPS", "c2_p": "Čeká na polohu nejvýš 90&nbsp;sekund a&nbsp;poznamená si, které repeatery slyší.",
    "c3_h": "Hlášení", "c3_p": "Odejde jeden zapečetěný paket, nejdřív jako tichý pozdrav, který slyší jen rádia v&nbsp;dosahu. Nic jiného se nevysílá.",
    "c4_h": "Poslech", "c4_p": "Krátké okno. Přijde sem potvrzení z&nbsp;tvé aplikace i tvůj příkaz, přes mesh síť nebo, když je telefon nablízku, přes Bluetooth.",
    "c5_h": "Zase spánek", "c5_p": "Pokud přišel příkaz, provede se teď. Pokud pozdrav nikdo nepotvrdil a&nbsp;něco se děje, hlášení nejdřív odejde dál.",
    "mesh_h": "Přes mesh síť",
    "mesh_p": "První paket je pozdrav bez skoků: repeatery ho neposílají dál, takže zabere skoro žádný společný vysílací čas. Slyší ho tvůj vlastní uzel MeshCore nebo most v&nbsp;dosahu a&nbsp;tvoje aplikace odpoví krátkým potvrzením, které dokážou vyrobit jen klíče majitele. Lokátor rozešle hlášení přes repeatery, jen když ho nikdo nepotvrdil a&nbsp;lokátor se pohnul nebo moc dlouho mlčel, nebo když se stane něco důležitého: odpověď na příkaz, slabá baterie, restart. Začne v&nbsp;nejužší oblasti MeshCore, ve které most poslouchá, pak v&nbsp;oblasti celé země a&nbsp;bez oblasti až jako poslední možnost. Pokud není slyšet, že by ho nějaký repeater poslal dál, lokátor pošle ještě jednu širší kopii. Širší síť je záloha, ne běžná cesta: lokátor, který zůstane u&nbsp;mostu nebo u&nbsp;tvého uzlu, obvykle síť nezahltí vůbec. Telefon připojený k&nbsp;vlastnímu uzlu slyší pozdrav přímo, a&nbsp;když je lokátor v&nbsp;dosahu toho uzlu, příkaz jde rovnou z&nbsp;něj, jen k&nbsp;rádiím v&nbsp;dosahu. Zatím na to potřebuješ naši upravenou verzi MeshCore Open, viz <a href=\"#own-node\">Vlastní uzel</a>.",
    "nostr_h": "Přes mosty do Nostru",
    "nostr_p": "Most je uzel MeshCore a&nbsp;malý program, který to, co slyší, publikuje na relayích Nostr. Nic nedešifruje a&nbsp;každé hlášení podepíše náhodným klíčem. Může ho provozovat kdokoli a&nbsp;kdekoli a&nbsp;čím víc je mostů, tím víc pozdravů se potvrdí bez plošného rozeslání, takže mesh síť zůstává tišší. Díky mostům najde aplikace lokátor i v&nbsp;jiném městě nebo v&nbsp;jiné zemi. Když aplikace potvrdí pozdrav přes Nostr, potvrzení vyšle most, který lokátor slyšel. Příkazy jdou stejnou cestou: aplikace je nechá ve schránce na Nostru a&nbsp;most, který lokátor slyšel, je pošle, když lokátor poslouchá. Poslouchá potichu, při pravidelných kontrolách, a&nbsp;přitom nic nevysílá. Mosty se na Nostru ohlašují, takže aplikace umí adresovat příkaz těm, které tvůj lokátor slyšely. <a href=\"bridge/\">Provozuj vlastní most</a>.",
    "how_note": "Bez vlastního uzlu aplikace funguje přes kabel USB nebo Bluetooth (spárování a&nbsp;nastavení) a&nbsp;přes Nostr. Hlášení a&nbsp;příkazy pak jdou přes mosty mezi MeshCore a&nbsp;Nostrem, takže most musí být v&nbsp;dosahu lokátoru, v&nbsp;jeho zemi nebo oblasti. Když žádný most nablízku není, přes Nostr žádná hlášení nedorazí.",
    "cmd_h": "Příkazy",
    "cmd_p": "Režim Ztracený (lokátor se hlásí často, jeden den), Sledování na omezenou dobu v&nbsp;intervalu, který si vybereš, Pípnout, Sken Bluetooth a&nbsp;Otevřít Bluetooth na dálku. Režim Ztracený i Sledování se dají ukončit dřív. Lokátor spí, takže příkaz odejde, až bude lokátor příště poslouchat, a&nbsp;aplikace ti řekne kdy a&nbsp;kudy: „Pípnutí · odejde ~14:31“ a, když lokátor odpoví, „potvrzeno“. Je-li telefon u&nbsp;lokátoru, příkaz jde přes Bluetooth, jinak z&nbsp;tvého vlastního uzlu, pokud je lokátor v&nbsp;jeho dosahu, a&nbsp;přes mosty, pokud nedosáhne ani jeden.",

    "nogps_h": "Bez GPS dostaneš oblast a&nbsp;míru jistoty",
    "nogps_p1": "V garáži nebo pod hustým porostem může lokátor ztratit GPS. Každé hlášení proto nese až pět repeaterů MeshCore, které lokátor zachytil, a&nbsp;jeho poslední polohu GPS s&nbsp;časem.",
    "nogps_p2": "Aplikace je porovná s&nbsp;veřejnou mapou repeaterů (asi 55&nbsp;000 repeaterů, stáhne se jednou a&nbsp;po 30&nbsp;dnech se obnoví) a&nbsp;nakreslí dvě oblasti, jednu na 68&nbsp;% a&nbsp;druhou na 95&nbsp;%. Je to oblast, ne bod. Když si kód sdílí víc repeaterů, aplikace řekne, že to neumí určit, a&nbsp;nehádá.",
    "nogps_p3": "Na skutečných datech se odhad mýlil asi o&nbsp;1 až 1,4&nbsp;km. Ber ho jako místo, kde začít hledat. Tvoje polohy se nikdy neposílají geokódovací službě.",
    "map_title": "Mapa s odhadnutou oblastí", "map_desc": "Mapa se čtyřmi repeatery, značkou lokátoru uprostřed a dvěma přerušovanými kruhy, vnitřním na 68 procent a vnějším na 95 procent.",
    "map_cap": "Ilustrace se syntetickými daty. Čtverce jsou repeatery, které lokátor zachytil.",

    "priv_h": "Přečíst to může jen majitel",
    "priv_p": "Každou funkci posuzujeme podle toho, co se z&nbsp;ní dozví zloděj se zařízením v&nbsp;ruce, provozovatel relaye nebo někdo s&nbsp;rádiem.",
    "priv1_h": "Zapečetěná hlášení",
    "priv1_p": "Hlášení jsou šifrovaná v&nbsp;režimu SIV, takže opakované číslo počítadla nic neprozradí.",
    "priv2_h": "Pokaždé nová značka",
    "priv2_p": "Každé hlášení nese měnící se 4bajtovou značku místo stálé identity. Kterému lokátoru paket patří, poznáš jen ty.",
    "priv3_h": "Račna",
    "priv3_p": "Klíče se posouvají každých 64&nbsp;hlášení a&nbsp;staré se v&nbsp;lokátoru přepíšou. Kdo lokátor ukradne a&nbsp;vyčte, starší hlášení nerozluští.",
    "priv4_h": "Zamčený port USB",
    "priv4_p": "Po spárování klíč lokátor opustí a&nbsp;jeho konzole USB se zamkne. Odemknout ji umí jen tvoje aplikace.",
    "honest_h": "Co vidí pozorovatel s&nbsp;rádiem",
    "honest_p": "Že se vysílalo hlášení LibreTag a&nbsp;zhruba odkud, podle prvního repeateru na cestě. Nevidí, o&nbsp;který lokátor šlo, ani co hlášení říká. Samotný kanál #libretag je veřejný. Dokud lokátor poslouchá přes Bluetooth, telefon nablízku vidí zařízení, které vysílá ze soukromé adresy, ale ne který lokátor to je, a&nbsp;bez tvého klíče lokátor na nic neodpoví.",
    "priv5_h": "Podepsané příkazy",
    "priv5_p": "Každé hlášení odkazuje na klíč, kterým můžeš podepisovat jen ty a&nbsp;lidé, kterým jsi dal ovládání lokátoru. Mosty posílají jen příkazy jím podepsané, takže cizí člověk nedonutí most poslat lokátoru cokoli.",

    "feat_h": "Co funguje dnes",
    "feat_p": "Tyto funkce už mají aktuální aplikace a&nbsp;firmware.",
    "features": [
        ("Zóny", "Klepni na mapě tam, kde lokátor obvykle bývá, třeba doma nebo v&nbsp;garáži. V zóně je lokátor potichu: rádia nablízku slyší krátký pozdrav a&nbsp;dál jde jen zřídka kontrolní hlášení. Když zónu opustí, ozve se. U každé zóny si vybereš, jestli ti aplikace dá vědět, když lokátor odejde a&nbsp;když přijde."),
        ("Ticho u&nbsp;tvých zařízení s&nbsp;Bluetooth", "Vyber zařízení, která nosíš a&nbsp;která mají stálou identitu Bluetooth, třeba prsten, hodinky nebo naslouchátko. Dokud je jedno z&nbsp;nich nablízku, lokátor mlčí a&nbsp;jen zřídka pošle kontrolní hlášení, pro případ, že by to zařízení ukradli spolu s&nbsp;ním. Telefon mění adresu Bluetooth a&nbsp;v&nbsp;klidu obvykle nic nevysílá, takže se na to hodí jen výjimečně."),
        ("Šifrovaná historie", "Připoj lokátor k&nbsp;telefonu kabelem nebo přes Bluetooth a&nbsp;aplikace si zkopíruje historii, kterou má uloženou. Přenos je šifrovaný."),
        ("Nastavení přes Bluetooth", "Po restartu lokátor 3&nbsp;minuty poslouchá přes Bluetooth. Aplikace se připojí bez kabelu a&nbsp;zvládne všechno, co kabel, kromě aktualizace firmwaru, nového klíče a&nbsp;resetu spárování. Restart můžeš i vynechat: Otevřít Bluetooth na dálku řekne lokátoru, aby poslouchal při nejbližší kontrole, a&nbsp;aplikace ukáže kdy. Vyžaduje Android 12 nebo novější."),
        ("Odhad baterie", "Po zhruba dvou týdnech dat aplikace odhadne, jak dlouho baterie ještě vydrží. Je to odhad. Na stole jsme to ještě neměřili."),
        ("Zpráva o&nbsp;slabé baterii", "Při 25&nbsp;% ti aplikace pošle přímou zprávu přes Nostr z&nbsp;vlastního klíče lokátoru. Pod 10&nbsp;% ji pošle lokátor sám přes mesh síť, přes kterýkoli most. Z relayí zmizí po 14&nbsp;dnech."),
        ("Sken Bluetooth na příkaz", "Zeptej se lokátoru, jaká zařízení s&nbsp;Bluetooth má kolem sebe, a&nbsp;vypíše je. V režimu Ztracený je přidává sám."),
        ("Režim Ztracený", "Lokátor se hlásí často, jeden den. Přežije i restart lokátoru. Když lokátor zůstane chvíli na jednom místě, hlásí se méně často, dokud se nepohne. Je to režim, který síť zatěžuje nejvíc, takže ho zapni, když ho potřebuješ. U mostu nebo u&nbsp;tvého uzlu zůstávají hlášení většinou lokální."),
        ("Sledování", "Lokátor se hlásí v&nbsp;intervalu, který si vybereš, a&nbsp;to na omezenou dobu. U mostu nebo u&nbsp;tvého uzlu zůstávají hlášení lokální. Dál od nich jdou přes repeatery."),
        ("Ohleduplnost k&nbsp;mesh síti", "Většinu času lokátor nevysílá nic, co by repeatery přenášely. Hlášení je pozdrav bez skoků, který žádný repeater neposílá dál, takže lokátor u&nbsp;mostu nebo u&nbsp;tvého uzlu síť vůbec nezatěžuje. Plošné rozeslání je vzácná výjimka: lokátor se pohnul a&nbsp;nikdo to nepotvrdil, stalo se něco důležitého, nebo byl dlouho mimo dosah. Čím víc je mostů, tím méně takových rozeslání. Lokátor má pevný denní limit na to, kolik vysílá, Sledování a&nbsp;režim Ztracený drží mezi hlášeními minimální odstup a&nbsp;na příkazy lokátor pořád odpovídá. Při příliš nízkém napětí baterie nevysílá."),
        ("Časová osa", "Historii lokátoru procházíš po dnech (Dnes, Včera) s&nbsp;posuvníkem přes hlášení. Mapa a&nbsp;stav se hýbou spolu s&nbsp;ním."),
        ("Kontroly", "Lokátor v&nbsp;tichém režimu se i tak pravidelně probudí, rozhlédne se a&nbsp;chvíli potichu poslouchá, déle, když GPS hledá signál. Příkaz nebo potvrzení z&nbsp;tvé aplikace se k&nbsp;němu dostane bez čekání na kontrolní hlášení. Vysílá jen tehdy, když se něco změnilo."),
        ("Ticho po zaparkování", "Auto, které se nepohnulo, po zaparkování ztichne. Rádia nablízku dál slyší krátký pozdrav a&nbsp;zřídka odejde kontrolní hlášení. Jakmile se pohne, ozve se hned."),
        ("Vlastní intervaly", "Vybereš si, jak často lokátor hlásí polohu, od minut po hodiny. Může se probudit i častěji, než hlásí, jen aby poslouchal příkazy. Šetří to baterii i provoz v&nbsp;mesh síti."),
        ("Webová aplikace", "Na den, kdy ztratíš telefon, nebo když chceš větší obrazovku. Přihlásíš se přes Nostr nebo obnovíš ze své obnovovací fráze, pak uvidíš lokátory a&nbsp;jejich polohy a&nbsp;můžeš posílat příkazy i je rušit. Funguje jen přes Nostr, takže most musí být blízko lokátoru, a&nbsp;bez GPS na webu neukáže odhad oblasti. <a href=\"[[root]]app/\">Otevřít webovou aplikaci</a>."),
        ("Upozornění", "Střež místo a&nbsp;aplikace spustí alarm, když se lokátor pohne o&nbsp;víc než 300&nbsp;m. Je to jediný alarm. Aplikace ti také dá vědět, když se lokátor neozve, ačkoli se čekalo, a&nbsp;když má slabou baterii. Obojí si nastavuješ u&nbsp;každého lokátoru zvlášť."),
    ],

    "next_h": "Testujeme",
    "next_plan_label": "Připraveno, testujeme",
    "next_plan_p": "Je postavené, čeká na testy v&nbsp;terénu.",
    "next_plan": [
        ("Lokátor bez GPS, který pozná místa podle Wi-Fi", "Malá deska s&nbsp;ESP32-S3 (Heltec Wireless Stick Lite V3) běží s&nbsp;firmwarem na stole. GPS nemá. Místo uložíš, když je lokátor na kabelu, a&nbsp;od té doby ho pozná podle sítí Wi-Fi, které slyší, a&nbsp;je tam potichu. Na stole to funguje. Odchod z&nbsp;místa se zatím jen simuloval a&nbsp;desku na baterii ještě nikdo nespustil. X1 ani Wio Tracker L1 Pro Wi-Fi nemají."),
        ("Poloha přes Wi-Fi", "Hlášení z&nbsp;této desky obsahuje seznam sítí Wi-Fi, které zachytila. Aplikace z&nbsp;nich umí určit polohu přes BeaconDB, proxy GrapheneOS nebo Apple: jen když klepneš, v&nbsp;režimu Ztracený, nebo u&nbsp;každého hlášení bez GPS. Každé vyhledání prozradí službě, jaké sítě jsou u&nbsp;lokátoru, proto je vypnuté, dokud si službu nevybereš."),
        ("Příkazy přes Bluetooth", "Když je telefon blízko lokátoru, pošle čekající příkaz i přes Bluetooth a&nbsp;lokátor ho hledá při každém probuzení, takže příkaz dorazí při nejbližší kontrole bez průchodu mesh sítí. Strana lokátoru funguje na stole. Doručení ze skutečného telefonu rádiem se ještě netestovalo."),
    ],

    "uses_h": "Věci a&nbsp;lidé",
    "uses_p": "Stejný lokátor, v&nbsp;aplikaci nastavený jinak.",
    "things_h": "Věci: auto, taška, klíče",
    "things_ul": "<li>Dokud máš nablízku zařízení, které nosíš, lokátor mlčí, protože jste spolu. Zloděj tvoje hodinky nenosí.</li><li>Zřídkavé kontrolní hlášení pokryje případ, kdy to zařízení ukradli spolu s&nbsp;autem.</li><li>Ticho po zaparkování zabrání zaparkovanému autu rozesílat „pořád tu“ přes repeatery. Zóny ho utiší doma.</li>",
    "things_limit": "Krádeži nezabrání. Řekne ti, kde věc byla při posledním hlášení, a&nbsp;kde je teď, pokud se ještě hlásí. Zloděj, který lokátor najde a&nbsp;vyndá, stopu přeruší.",
    "people_h": "Lidé: dítě nebo ty",
    "people_ul": "<li>Tvůj telefon lokátor neutiší, protože telefon může někdo vzít s&nbsp;sebou. Mlčí jen ve svých zónách.</li><li>Ticho po zaparkování je vypnuté.</li><li>V běžném režimu se hlásí v&nbsp;intervalu, který si nastavíš. Když někdo mešká nebo se ztratil v&nbsp;horách, přepni na Sledování v&nbsp;krátkém intervalu.</li>",
    "people_limit": "LibreTag není certifikované bezpečnostní zařízení a&nbsp;neslibujeme, že před čímkoli někoho ochrání. Řekni to člověku, který ho nosí. Lokátor na dospělém potřebuje jeho souhlas.",

    "cta_video": "Podívej se na video (9 min, slovensky)",
    "video_h": "Podívej se na video (9 minut, slovensky)",
    "video_p": "Krátké vysvětlení nápadu a&nbsp;toho, jak se hlášení dostane k&nbsp;tvému telefonu. Video je ve slovenštině.",
    "video_label": "Vysvětlující video o LibreTagu, slovensky",
    "video_fallback": "Tvůj prohlížeč toto video nepřehraje.",

    "hw_h": "Hardware",
    "hw_p": "Firmware LibreTag je sada záplat na ZephCore. Důležité jsou dvě desky od Seeed.",
    "x1_role": "Běží, zkoušky v terénu teprve přijdou",
    "x1_p": "Lokátor velikosti platební karty s&nbsp;dvoupásmovým GNSS, USB-C a&nbsp;tělem s&nbsp;krytím IP66. Je to deska, kolem které je LibreTag navržený. Firmware LibreTag na ní už běží: nastartuje a rádio LR2021 komunikuje s&nbsp;repeatery MeshCore v&nbsp;obou směrech. Zkoušky na cestě s&nbsp;polohou GPS a&nbsp;baterií teprve přijdou. Nabídka Seeed zmiňuje Meshtastic, protože s&nbsp;ním se prodává.",
    "x1_dl": "<dt>Čip</dt><dd>nRF52840 a&nbsp;rádio LR2021</dd><dt>Baterie</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>nemá</dd>",
    "l1_role": "Otestované",
    "l1_p": "Deska, na které se LibreTag vyvíjí a&nbsp;testuje. Firmware LibreTag na ní běží už dnes. Je větší než X1 a&nbsp;má displej, takže se hodí spíš do auta nebo do tašky než do kapsy. Firmware nahraješ zkopírováním souboru .uf2 na disk USB, který se objeví.",
    "l1_dl": "<dt>Čip</dt><dd>nRF52840 a&nbsp;rádio SX1262, GPS L76K</dd><dt>Baterie</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>nemá</dd>",
    "hw_buy": "Podívej se na něj u&nbsp;Seeed",
    "hw_disclose": "Oba odkazy na Seeed jsou affiliate odkazy. Když přes ně nakoupíš, projekt může dostat provizi a&nbsp;ty nic nepřiplatíš. Kupónový kód Seeed: <span class=\"coupon\">56BZ8WER</span> (u pokladny si ověř, na co platí). Odkaz na L1 Pro vede na verzi desky pro MeshCore.",

    "get_h": "Získej ho",
    "get1_h": "Aplikace pro Android", "get1_p": "Na <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, který ji také aktualizuje, nebo jako podepsaný APK. Běží i na telefonech bez služeb Google, například s&nbsp;GrapheneOS. K připojení k&nbsp;vlastnímu uzlu MeshCore potřebuješ MeshCore Hub (<a href=\"#own-node\">níže</a>).", "get1_btn": "Stáhnout APK",
    "get1b_h": "Webová aplikace", "get1b_p": "Běží v&nbsp;prohlížeči přes Nostr, pro chvíle, kdy nemáš po ruce telefon. Potřebuje most blízko lokátoru.", "get1b_btn": "Otevřít webovou aplikaci",
    "get2_h": "Zdrojový kód", "get2_p": "Otevřený kód pod licencí MIT. Repozitář zatím není veřejný.", "get2_p_rel": "Otevřený kód pod licencí MIT: firmware, aplikace, mosty i tento web.", "get2_btn": "Zdrojový kód",
    "get3_h": "Provozuj most", "get3_p": "Most je uzel MeshCore na kabelu USB a&nbsp;malý program, nebo aplikace Nostr most v&nbsp;telefonu. Přes Nostr aplikace slyší lokátor jen tam, kde je most v&nbsp;jeho dosahu, takže čím víc mostů, tím víc míst, kde se dá lokátor najít.", "get3_btn": "Návod na most",
    "get4_h": "Podpoř projekt", "get4_p": "LibreTag je zdarma. Pokud ti je užitečný, můžeš podpořit jeho vývoj.", "get4_btn": "Podpořit LibreTag",
    "soon": "brzy",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=cs&amp;ref=web",
    "foot_support": "Podpořit projekt",

    "own_h": "Vlastní uzel: MeshCore Hub",
    "own_p": "LibreTag umí používat tvoje vlastní rádio MeshCore (companion). Aplikace pak slyší hlášení lokátoru přímo a&nbsp;příkazy posílá z&nbsp;tvého uzlu. K tomu potřebuje <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, díky kterému mohou rádio sdílet i další aplikace v&nbsp;telefonu. Oficiální MeshCore Open ho zatím nemá. MeshCore Hub je MeshCore Open s&nbsp;touto jednou malou změnou: stejná aplikace, sestavená z <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">pull requestu do MeshCore Open</a>, jen pod vlastním názvem a&nbsp;ikonou. Až změnu převezmou, bude to umět i oficiální aplikace.",
    "own_steps": "<li>Nainstaluj MeshCore Hub ze <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, který ho také aktualizuje, nebo jako APK (<a href=\"https://github.com/jooray/meshcore-open/releases/latest\" rel=\"noopener\" target=\"_blank\">GitHub</a>). SHA-256 jeho podpisového certifikátu je <code class=\"fp\">79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d</code></li><li>Nainstaluje se vedle oficiálního MeshCore Open. K tvému rádiu může být najednou připojený jen jeden z&nbsp;nich, takže ten druhý odpoj. Kanály a&nbsp;kontakty jsou uložené v&nbsp;uzlu a&nbsp;tam také zůstanou.</li><li>V MeshCore Hub se připoj ke svému uzlu a&nbsp;v&nbsp;nastavení zapni <i>Keep connected in the background</i>. Local API je zapnuté od začátku.</li><li>Otevři LibreTag a&nbsp;povol mu přístup, když se MeshCore Hub zeptá.</li>",
    "own_note": "Nemusíš to dělat. Bez toho LibreTag funguje dál: hlášení a&nbsp;příkazy jdou přes mosty Nostr a&nbsp;nastavení přes kabel nebo Bluetooth.",

    "nostr_sec_h": "Najdeš nás na Nostru",
    "nostr_sec_p": "Novinky a&nbsp;otázky jdou přes účet projektu na Nostru.",
    "copy": "Kopírovat", "copied": "Zkopírováno",

    "foot_1": "LibreTag dělá jooray. Licence MIT.",
    "foot_2": "Na této stránce nejsou sledovače, cookies ani analytika. Písma a&nbsp;obrázky jsou hostované tady.",
    "foot_license": "Otevřený hardware, otevřený firmware, otevřený protokol.",
}

B = {
    "b_title": "Provozuj vlastní most LibreTag",
    "b_desc": "Most LibreTag posílá šifrovaná hlášení lokátorů z mesh sítě MeshCore na relaye Nostr a odpovědi majitele vrací lokátoru. Spusť ho na telefonu s Androidem, na malém počítači nebo na samostatné desce ESP32-S3.",
    "b_og_alt": "Provozuj vlastní most LibreTag: uzel MeshCore a malý program.",
    "b_nav_what": "Co dělá", "b_nav_why": "Proč", "b_nav_phone": "Telefon", "b_nav_pc": "Počítač", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Ověření", "b_nav_tell": "Dej vědět", "b_nav_agents": "AI agenti",
    "b_back": "Zpět na LibreTag",

    "b_h1": "Provozuj vlastní most",
    "b_lede": "Most je rádiový uzel MeshCore a&nbsp;malý program, nebo samostatná deska ESP32-S3, která zvládne obojí. Přenáší hlášení LibreTagu z&nbsp;mesh sítě na relaye Nostr a&nbsp;potvrzení a&nbsp;příkazy majitele vrací lokátoru. Může ho provozovat kdokoli a&nbsp;každý další most znamená méně plošných rozeslání v&nbsp;komunitní síti.",
    "b_cta_phone": "Nastavit na telefonu",
    "b_cta_pc": "Nastavit na počítači",
    "b_cta_esp": "Samostatné ESP32-S3",
    "b_status": "Aktuální verze: most pro Android 0.6.0, most v&nbsp;Pythonu 0.7.0 (obě zatím ukázkové) a&nbsp;experimentální firmware pro samostatné ESP32-S3.",

    "b_what_h": "Co most dělá",
    "b_what_p": "Stojí mezi LoRa mesh sítí MeshCore a&nbsp;relayi Nostr na internetu a&nbsp;přenáší provoz oběma směry.",
    "b_what1_h": "Poslouchá mesh síť",
    "b_what1_p": "Poslouchá na kanálu <code>#libretag</code>. Hlášení jsou šifrovaná pro majitele lokátoru, takže je most přečíst neumí. Každé publikuje na relayích Nostr, podepsané novým náhodným klíčem.",
    "b_what2_h": "Vrací odpovědi",
    "b_what2_p": "Když aplikace majitele hlášení potvrdí, most, který ho slyšel, pošle potvrzení zpátky bez skoků, takže ho žádný repeater neposílá dál. Lokátoru, který je jeden nebo dva repeatery daleko, odpoví po té krátké cestě. Příkazy čekají ve schránce na Nostru a&nbsp;odejdou, když lokátor poslouchá.",
    "b_what3_h": "Kontroluje, co posílá",
    "b_what3_p": "Posílá jen příkazy podepsané klíčem, na který odkazuje hlášení samotného lokátoru, takže přes tvůj most nemůže cizí člověk mluvit s&nbsp;cizím lokátorem. Drží si vlastní limity vysílacího času. Když stejné hlášení slyší víc mostů, odpoví jeden z&nbsp;nich: každý před odesláním krátce poslouchá, jestli stejnou odpověď už nevysílá někdo jiný.",

    "b_why_h": "Proč ho provozovat",
    "b_why_p": "Lokátor většinu času nevysílá nic, co by repeatery přenášely. Hlášení je tichý pozdrav bez skoků, který slyší jen rádia v&nbsp;dosahu. Když je v&nbsp;dosahu most nebo uzel majitele, potvrzení se vrátí stejnou cestou a&nbsp;lokátor zase usne. Přes repeatery lokátor hlášení rozesílá, jen když ho nikdo nepotvrdil, a&nbsp;to má zůstat vzácná záložní cesta.",
    "b_why": [
        ("Méně plošných rozeslání", "Každý most je další místo, kde lokátor dostane odpověď bez plošného rozeslání. Čím víc je mostů, tím méně provozu lokátory přidávají do komunitní mesh sítě, kterou sdílejí všichni na MeshCore."),
        ("Lokátory se dají najít", "Přes Nostr aplikace slyší lokátor jen tam, kde ho slyší nějaký most. Most ve tvém městě znamená, že lokátory z&nbsp;tvého města se dostanou k&nbsp;majitelům, ať jsou kdekoli."),
        ("Bez registrace", "Nezakládáš si žádný účet. Most nedrží klíče žádného lokátoru a&nbsp;nic nedešifruje. Jeho jedinou identitou je klíč mostu, který si vytvoří sám. Ohlašuje jím sebe na Nostru a&nbsp;domlouvá se jím s&nbsp;ostatními mosty, kdo odpoví."),
        ("Může ho mít kdokoli", "Mosty nespravuje žádná firma. Ohlašují se na Nostru a&nbsp;aplikace adresuje příkazy těm, které lokátor slyšely. Pokud máš uzel MeshCore a&nbsp;telefon nebo počítač, který zůstává zapnutý, můžeš přidat další."),
    ],

    "b_need_h": "Vyber si způsob",
    "b_need_p": "Všechny tři fungují podle stejných pravidel mostu. Telefon se nastaví rychleji. Na počítači běží most jako služba, hlídá rádio a&nbsp;po poruše se sám restartuje. Samostatná deska ESP32-S3 nepotřebuje počítač ani telefon a&nbsp;zatím je experimentální.",
    "b_need_phone_role": "Možnost A",
    "b_need_phone_h": "Telefon s&nbsp;Androidem",
    "b_need_phone_p": "Uzel MeshCore (companion) přes Bluetooth, telefon s&nbsp;Androidem, který zůstává zapnutý nablízku, MeshCore Hub a&nbsp;aplikace Nostr most. Rádio zůstává v&nbsp;MeshCore Hub, takže můžeš dál chatovat.",
    "b_need_pc_role": "Možnost B",
    "b_need_pc_h": "Počítač",
    "b_need_pc_p": "Uzel MeshCore (companion) na USB a&nbsp;počítač, který zůstává zapnutý: Raspberry Pi, domácí server nebo Mac. Most v&nbsp;Pythonu běží jako služba, která se sama restartuje.",
    "b_need_esp_role": "Možnost C · Experimentální",
    "b_need_esp_h": "Samostatné ESP32-S3",
    "b_need_esp_p": "Jediná LoRa deska Heltec ESP32-S3 (V4.3 nebo V3 / Wireless Stick Lite V3) se ZephCore přímo na Wi-Fi. Žádné Raspberry Pi ani telefon není potřeba.",
    "b_need_btn": "Postup",

    "b_fw_h": "Nejdřív: uzel companion",
    "b_fw_p": "Možnosti A a&nbsp;B potřebují uzel MeshCore s&nbsp;firmwarem <b>companion</b>, ne s&nbsp;firmwarem repeateru. Pro telefon nahraj build companion pro Bluetooth (BLE) pro svou desku. Pro počítač nahraj build companion pro USB. Můžeš použít i roli companion ze <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore na Zephyru), na kterém stojí i samotný LibreTag. Možnost C tento krok přeskočí a&nbsp;nahraje přímo vlastní firmware mostu ze ZephCore.",
    "b_fw_list": "<li>MeshCore se nejsnáze nahrává přes <a href=\"https://meshcore.io/flasher\" " + A + ">webový flasher MeshCore</a> v&nbsp;prohlížeči s&nbsp;podporou Web Serial, například v&nbsp;Chrome. Vyber svou desku a&nbsp;firmware companion (USB nebo BLE).</li>"
                 "<li>Nastav rádio uzlu na preset, který používá místní síť. Na Slovensku a&nbsp;v&nbsp;Maďarsku je to 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5. Česko používá 869,432&nbsp;MHz a&nbsp;stejné SF7 / 62,5&nbsp;kHz / CR5. Jinde se zeptej místní komunity MeshCore.</li>"
                 "<li>Most potřebuje vlastní uzel. Most v&nbsp;Pythonu čte celou frontu zpráv uzlu, takže se o&nbsp;uzel nemůže dělit s&nbsp;telefonem, na kterém chatuješ.</li>",

    "b_phone_h": "Možnost A: most na telefonu s&nbsp;Androidem",
    "b_phone_p": "Aplikace Nostr most mluví s&nbsp;uzlem přes <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> v&nbsp;MeshCore Hub. MeshCore Hub je MeshCore Open s&nbsp;Local API, tedy malá úprava nad MeshCore Open, sestavená z&nbsp;<a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">pull requestu do MeshCore Open</a>.",
    "b_phone_steps": "<li>Nainstaluj MeshCore Hub ze <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, který ho také aktualizuje, nebo jako APK z&nbsp;<a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHubu</a>. Nainstaluje se vedle MeshCore Open, ale s&nbsp;rádiem může být najednou spojená jen jedna z&nbsp;nich.</li>"
                     "<li>V MeshCore Hub se připoj k&nbsp;uzlu companion a&nbsp;v&nbsp;nastavení zapni <i>Keep connected in the background</i>.</li>"
                     "<li>Stáhni <code>nostrmesh-bridge-&lt;version&gt;.apk</code> z&nbsp;<a href=\"" + REPO + "/releases/latest\" " + A + ">nejnovějšího vydání LibreTagu</a> a&nbsp;nainstaluj ho. SHA-256 jeho podpisového certifikátu je stejný jako u&nbsp;aplikace LibreTag: <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Otevři Nostr most a&nbsp;zapni jeho přepínač. Když se MeshCore Hub zeptá, povol mostu přístup a&nbsp;nech ho přidat kanály, které potřebuje.</li>"
                     "<li>Když o&nbsp;to most požádá, povol výjimku z&nbsp;optimalizace baterie. Na Androidu 12 a&nbsp;novějším povol i <i>Alarms &amp; reminders</i> (Nastavení &gt; Aplikace &gt; Speciální přístup aplikací), jinak mohou příkazy ve stanovený čas odejít pozdě.</li>"
                     "<li>V nastavení mostu vyplň oblast rozeslání: oblasti, které tento most obsluhuje, od užší, oddělené čárkami, například <code>sk-ke, sk</code>. Když ji necháš prázdnou, most použije nastavení rádia v&nbsp;MeshCore Hub.</li>",
    "b_phone_note": "Po restartu nebo aktualizaci aplikace se most spustí sám, pokud byl zapnutý. Jeho obrazovka ukazuje stav MeshCore Hub a&nbsp;relayí, statistiky a&nbsp;poslední události.",

    "b_pc_h": "Možnost B: most na počítači",
    "b_pc_p": "Most v&nbsp;Pythonu, <code>nostrmesh</code>, běží na Linuxu a&nbsp;macOS. Potřebuje <code>git</code> a&nbsp;<a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a> a&nbsp;k&nbsp;uzlu se umí dostat třemi způsoby:",
    "b_pc_adapters": "<li><b>companion_serial</b>: uzel companion na USB. Nejjednodušší volba. Lokátorům odpovídá bez skoků, ale po cestě odpovědět neumí, protože mu companion cestu slyšeného paketu neřekne. Jeho plošná rozeslání jdou v&nbsp;oblasti samotného uzlu.</li>"
                     "<li><b>kiss</b>: uzel s&nbsp;firmwarem modemu KISS. Most pak vidí každý surový paket, umí odpovědět po krátké cestě a&nbsp;oblast rozeslání si nastavuje sám.</li>"
                     "<li><b>local_api</b>: MeshCore Hub na telefonu s&nbsp;Androidem připojeném přes USB, přes <code>adb forward</code>. Rádio zůstává v&nbsp;MeshCore Hub.</li>",
    "b_pc_s1_h": "Stáhni kód",
    "b_pc_s1_p": "Šablony služeb počítají s&nbsp;tím, že repozitář je v <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Najdi port uzlu",
    "b_pc_s2_p": "Na Linuxu musí tvůj uživatel patřit do skupiny, které port patří, obvykle <code>dialout</code> nebo <code>uucp</code>. Pokud nepatří, přidej ho jednou příkazem <code>sudo usermod -aG dialout $USER</code> a&nbsp;přihlas se znovu. Je to jediný krok, který potřebuje sudo.",
    "b_pc_s3_h": "Vytvoř konfiguraci a&nbsp;klíč mostu",
    "b_pc_s3_p": "<code>bridge-key</code> zapíše klíč s&nbsp;právy 600 a&nbsp;vypíše jen jeho npub. Soubor s&nbsp;klíčem nikomu nedávej.",
    "b_pc_s4_h": "Nastav rádio, oblasti a&nbsp;relaye",
    "b_pc_s4_p": "Otevři <code>~/.config/nostrmesh/bridge.toml</code> a&nbsp;změň tyto řádky. Všechna ostatní nastavení vysvětluje <code>bridge.example.toml</code> a&nbsp;výchozí hodnoty stačí.",
    "b_pc_s4_list": "<li><code>regions</code> uvádí oblasti rozeslání, které most obsluhuje, od nejužší: nejdřív kraj a&nbsp;sousední kraje, pak makroregion (pokud jej země má), nakonec zemi. Na Slovensku jsou kraje <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (oblast <code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>) a&nbsp;země je <code>sk</code>. V Česku jsou to <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> a <code>cz-msk</code> a&nbsp;země je <code>cz</code>. Uveď svůj kraj, sousední, ze kterých slyšíš lokátory, oblast a&nbsp;zemi. Most je uvádí ve svém ohlášení a&nbsp;na hlášení odpovídá v&nbsp;jeho oblasti.</li>"
                    "<li><code>[airtime]</code> se musí shodovat s&nbsp;presetem uzlu. Příklad má SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. S <code>local_api</code> si most preset přečte z&nbsp;uzlu a&nbsp;upozorní, když se konfigurace liší.</li>"
                    "<li><code>[relays]</code>: výchozí jsou stejné relaye, které používá aplikace a&nbsp;most pro Android.</li>",
    "b_pc_s5_h": "Spusť ho jednou ručně",
    "b_pc_s5_p": "Sleduj log minutu nebo dvě (co hledat, je <a href=\"#check\">níže</a>) a&nbsp;pak ho zastav přes Ctrl-C.",
    "b_pc_s6_h": "Spusť ho jako službu",
    "b_pc_s6_p": "<code>host/deploy/</code> obsahuje dvě šablony. Nic je za tebe nenainstaluje. Jednotka systemd restartuje most 30&nbsp;s po poruše a&nbsp;nikdy to nevzdá. Na Linuxu:",
    "b_pc_s6_mac": "Na macOS přes launchd (ten nerozbaluje <code>~</code>, takže napiš celou cestu):",
    "b_pc_adb_h": "Přes MeshCore Hub na telefonu",
    "b_pc_adb_p": "Připoj telefon k&nbsp;počítači a&nbsp;přesměruj port Local API. MeshCore Hub se zeptá, jestli povolit most, a&nbsp;ukáže otisk. Stejný vypíše <code>nostrmesh pairing</code>.",

    "b_esp_h": "Možnost C: samostatná deska ESP32-S3 (Experimentální)",
    "b_esp_p": "Tato experimentální možnost spouští most přímo na desce ESP32-S3 + SX1262 LoRa s&nbsp;rolí <code>nostr_bridge</code> ze <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. Raspberry Pi, server ani telefon není potřeba: desku stačí napájet přes USB a&nbsp;připojit na Wi-Fi.",
    "b_esp_facts": "<li><b>Podporované desky.</b> Heltec WiFi LoRa 32 V4.3 (s 2&nbsp;MB PSRAM), Heltec WiFi LoRa 32 V3 a&nbsp;Heltec Wireless Stick Lite V3.</li>"
                   "<li><b>Přímo na Wi-Fi a&nbsp;Nostr.</b> Připojuje se přímo na Wi-Fi a&nbsp;k&nbsp;relayím Nostr přes <code>wss://</code>, bez počítače nebo telefonu mezi nimi.</li>"
                   "<li><b>Co přemosťuje.</b> <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) a <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Sestav a&nbsp;nahraj firmware",
    "b_esp_s1_p": "Sestav obraz ZephCore s&nbsp;rolí <code>nostr_bridge</code> přes <code>west</code> a&nbsp;nahraj ho přes USB. Pro desku s&nbsp;2&nbsp;MB PSRAM vyber cíl V4.3, pro Heltec WiFi LoRa 32 V3 a&nbsp;Wireless Stick Lite V3 cíl V3.",
    "b_esp_s2_h": "Nastav Wi-Fi, preset a&nbsp;oblasti přes USB",
    "b_esp_s2_p": "Desku jednou nastav přes USB sériovou linku příkazem <code>nostrmesh hw</code> z&nbsp;adresáře <code>~/libre-tag/host</code>: vyhledej sítě Wi-Fi, ulož přihlašovací údaje, nastav rádiový preset a&nbsp;oblasti rozeslání a&nbsp;ověř stav. Pak ji odpoj a&nbsp;napájej z&nbsp;běžné nabíječky USB.",
    "b_esp_note": "Stav: experimentální. Počítej s&nbsp;drobnými mouchami a&nbsp;aktualizacemi firmwaru, než tato role dozraje. Plánujeme i nastavení přes USB-OTG přímo z&nbsp;aplikace LibreTag na Androidu, takže na první nastavení nebude potřeba ani počítač.",

    "b_check_h": "Ověř, že funguje",
    "b_check_p": "Po spuštění mostu by log měl ukázat uzel, relaye a&nbsp;ohlášení:",
    "b_check_list": "<li><b>Rádio.</b> <code>companion ready, channels</code> a&nbsp;v&nbsp;seznamu <code>#libretag</code>. S Local API uvidíš místo toho preset a&nbsp;oblasti nalezené v&nbsp;katalogu uzlu.</li>"
                    "<li><b>Relaye.</b> <code>connected wss://…</code> pro každý z&nbsp;nich.</li>"
                    "<li><b>Ohlášení.</b> <code>announcement … accepted by N relay(s)</code>. Je to událost Nostr (kind 38244) podepsaná klíčem mostu, s&nbsp;oblastmi a&nbsp;stavem rádia. Most ji pošle při startu, každou hodinu a&nbsp;hned, jakmile rádio vypadne nebo se vrátí. Aplikace z&nbsp;ní zjistí, že most blízko lokátoru je offline, a&nbsp;řekne to majiteli dřív, než spustí alarm.</li>"
                    "<li><b>Varování, která stojí za přečtení.</b> <code>the node runs SF… but [airtime] says …</code> znamená, že konfigurace nesedí s&nbsp;presetem uzlu. <code>radio down (…)</code> znamená, že most uzel ztratil. Běží dál, napíše to ve svém ohlášení a&nbsp;snaží se uzel obnovit.</li>",
    "b_check_status": "Most každou hodinu zapíše kontrolní záznam: co slyšel a&nbsp;publikoval, použitý vysílací čas a&nbsp;stav rádia. Tento příkaz ho vypíše a&nbsp;skončí s&nbsp;kódem 1, když je starší než dvě hodiny, takže tě může upozornit úloha v&nbsp;cronu:",
    "b_check_android": "Na Androidu ukazuje aplikace mostu totéž na hlavní obrazovce: stav MeshCore Hub a&nbsp;relayí, statistiky a&nbsp;seznam událostí. Na samostatné desce ESP32-S3 ji připoj přes USB a&nbsp;spusť <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Dej nám vědět, že ho provozuješ",
    "b_tell_p": "Když most běží, dej nám vědět. Chceme vědět, které oblasti most pokrývá a&nbsp;kde ještě chybí, abychom lidem uměli říct, co čekat, a&nbsp;požádat o&nbsp;pomoc tam, kde je pokrytí slabé. Pošli npub mostu a&nbsp;oblast, kterou obsluhuje. Stačí oblast, přesnou adresu neposílej.",
    "b_tell_nostr": "Napiš projektu na Nostru",
    "b_tell_issue": "Otevři issue na GitHubu",

    "b_ai_h": "Pro AI agenty",
    "b_ai_p": "Pokud používáš Claude Code nebo jiného programovacího agenta, spusť ho na počítači, do kterého je uzel zapojený, a&nbsp;vlož mu tento prompt. Nastaví most v&nbsp;Pythonu s&nbsp;uzlem companion na USB od začátku do konce, zeptá se tě jen na to, co sám nezjistí, a&nbsp;tajné údaje nevypisuje.",
    "b_ai_note": "",
    "b_ai_label": "Prompt pro programovacího agenta",

    "b_more": "Úplný popis mostu, se všemi nastaveními a&nbsp;formátem zpráv, je v&nbsp;<a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

OG = [
    "GPS lokátor na síti, kterou může provozovat kdokoli.",
    "Kde je, přečteš jen ty. Mosty Nostr, bez SIM karty, cloudu a účtu.",
    "Auto",
    "Ozval se před 12 min · další ~14:31",
]
