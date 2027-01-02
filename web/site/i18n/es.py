# Spanish (es) copy for the LibreTag website. Terms follow the Android app (values-es):
# localizador, puente, repetidor, malla, zona, lugar, informe, modo Perdido, Seguimiento.
# Informal address (tú), «comillas», no em dashes.
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "es_ES",
    "title": "LibreTag: un localizador GPS abierto en la malla MeshCore",
    "desc": "Un localizador GPS abierto que informa a través de puentes Nostr que cualquiera puede operar. No necesita tarjeta SIM ni cuenta, y no hay ningún servidor de empresa en medio. Solo tus claves pueden leer las posiciones.",
    "og_alt": "LibreTag: un localizador GPS sobre una infraestructura que cualquiera puede operar. Solo tú puedes leer dónde está.",
    "skip": "Saltar al contenido",
    "nav_label": "Principal",
    "nav_how": "Cómo funciona", "nav_privacy": "Privacidad", "nav_features": "Funciones", "nav_hw": "Hardware", "nav_news": "Novedades", "nav_get": "Consíguelo", "nav_bridge": "Opera un puente",
    "news_h": "Lo último del proyecto",
    "news_p": "Versiones nuevas y notas de las pruebas, publicadas en la cuenta de Nostr del proyecto.",

    "h1": "Un localizador GPS sobre una infraestructura que cualquiera puede operar. Solo tú puedes leer dónde está.",
    "lede": "LibreTag habla sobre todo con el puente Nostr más cercano: un pequeño nodo de radio con un programa que cualquiera puede operar, en cualquier lugar. No necesita tarjeta SIM ni cuenta, y no hay ningún servidor de empresa en medio. Solo las claves del propietario pueden leer las posiciones. El enlace de radio es MeshCore LoRa, y el localizador recurre a la malla más amplia solo cuando nada cercano responde. Cuando no tiene señal GPS, la app muestra la zona en la que probablemente está.",
    "cta_get": "Consigue la app", "cta_how": "Cómo funciona",
    "status": "Estado: un prototipo que funciona. El localizador corre en hardware real. La app y los puentes aún están en una fase temprana.",
    "hero_alt": "Un tronco de abedul con una marca de sendero roja y blanca y una pequeña etiqueta de equipaje colgada de una rama, sobre colinas con niebla.",
    "plates_label": "Ejemplo de dos localizadores en la app",
    "plates_cap": "Dos localizadores como los muestra la app (ejemplo)",
    "p1_name": "Coche", "p1_kind": "objeto", "p1_st": "Escuchado hace 12&nbsp;min · próximo ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Pitar · sale ~14:31",
    "p2_name": "Mochila", "p2_kind": "objeto", "p2_st": "Escuchado hace 41&nbsp;min · próximo ~14:50",
    "p2_pos": "Sin GPS · zona ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "start_h": "Empieza aquí",
    "start1_h": "Consigue una placa", "start1_p": "LibreTag funciona en placas LoRa pequeñas con GPS. El Wio Tracker L1 Pro es el que usamos para probar; el MeshTracker X1 tiene el tamaño de una tarjeta.", "start1_a": "Ver las placas",
    "start2_h": "Conéctala al teléfono", "start2_p": "Instala la app para Android y conecta la placa con un cable USB-C. La app le instala el firmware a la placa y la empareja con tu teléfono.", "start2_a": "Consigue la app",
    "start3_h": "Ten un puente cerca", "start3_p": "Un puente al alcance de radio del localizador pasa sus informes a tu app por internet. Si nadie opera uno allí, sirve un teléfono Android o un ordenador pequeño con un nodo MeshCore.", "start3_a": "Opera un puente",

    "what_h": "Qué es",
    "what_p": "LibreTag es un localizador pequeño para un coche, una bolsa o la mochila de un niño. Duerme casi todo el tiempo, despierta para informar de dónde está y escucha tus comandos antes de volver a dormir.",
    "what1_h": "Radio, no red móvil",
    "what1_p": "El localizador habla por LoRa con el protocolo MeshCore. No compras una tarjeta SIM ni pagas un plan de datos. Casi siempre le basta un puente o tu propio nodo a su alcance.",
    "what2_h": "Ninguna empresa en medio",
    "what2_p": "Entre el localizador y tu teléfono hay puentes y relays de Nostr, y cualquiera puede operarlos, en cualquier lugar. Ningún servidor de empresa guarda tus posiciones y no creas ninguna cuenta. Los informes van cifrados, así que solo las claves del propietario pueden leerlos.",
    "what3_h": "Emparejamiento por cable",
    "what3_p": "Emparejas el localizador con un cable USB-C. Los cambios posteriores se hacen por cable o por Bluetooth.",

    "how_h": "Cómo funciona",
    "how_p": "El localizador duerme casi todo el tiempo para ahorrar batería. Un despertar con informe sigue este ciclo.",
    "c1_h": "Dormir", "c1_p": "Casi todo el tiempo. La hora del despertar varía un poco, así que nadie puede deducir un patrón a partir de ella.",
    "c2_h": "Buscar GPS", "c2_p": "Espera un momento una posición y anota los repetidores que oye.",
    "c3_h": "Informar", "c3_p": "Sale un paquete sellado, primero como un saludo discreto que solo oyen las radios al alcance. No se transmite nada más.",
    "c4_h": "Escuchar", "c4_p": "Una ventana corta. Aquí llegan la confirmación de tu app y también un comando tuyo, por la malla o, cuando tu teléfono está cerca, por Bluetooth.",
    "c5_h": "Dormir otra vez", "c5_p": "Si llegó un comando, se ejecuta ahora. Si nadie confirmó el saludo y el localizador se ha movido o lleva mucho tiempo sin confirmación, el informe sale antes a una zona más amplia.",
    "mesh_h": "Por la malla",
    "mesh_p": "El primer paquete es un saludo de cero saltos: las radios al alcance lo oyen y los repetidores no lo reenvían. Tu app responde a través de tu propio nodo o de un puente con una confirmación corta que solo pueden generar las claves del propietario.",
    "nostr_h": "A través de puentes Nostr",
    "nostr_p": "Un puente es un nodo MeshCore más un programa pequeño que publica lo que oye en relays de Nostr, así que la app encuentra el localizador en otra ciudad u otro país. No descifra nada y cualquiera puede operar uno. <a href=\"bridge/\">Opera tu propio puente</a>.",
    "more": "Más",
    "mesh_more": "Cuando nadie confirma el saludo, o pasa algo importante, el localizador manda el informe más lejos por los repetidores, empezando por la región más estrecha en la que escucha un puente. Es un recurso de reserva: un localizador que se queda cerca de un puente o de tu nodo normalmente no lo necesita. Un teléfono conectado a tu propio nodo oye el saludo directamente, y el nodo puede mandar un comando directo a un localizador a su alcance. Por ahora esto requiere MeshCore Hub, mira <a href=\"#own-node\">Tu propio nodo</a>.",
    "nostr_more": "Un puente firma cada informe con una clave aleatoria. Las confirmaciones y los comandos viajan por el mismo camino: la app deja un comando en un buzón de Nostr, y un puente que oyó al localizador lo envía cuando este escucha. Los puentes se anuncian en Nostr, así que la app puede dirigir un comando a los que oyeron tu localizador. Cuantos más puentes haya, más sólida es la red y más tranquila la malla.",
    "cmd_more": "El modo Perdido hace que el localizador informe más a menudo durante un tiempo limitado. El Seguimiento hace lo mismo con el intervalo que elijas. Puedes detener ambos antes. Abrir Bluetooth a distancia le pide al localizador que escuche por Bluetooth. La app también muestra hasta dónde ha llegado un comando: «Pitar · sale ~14:31» y luego «confirmado» cuando el localizador responde. Con tu teléfono junto al localizador, el comando va por Bluetooth; si no, sale de tu propio nodo cuando el localizador está a su alcance, y por los puentes si ninguno de los dos llega.",
    "shot_tag_alt": "La app LibreTag con un localizador abierto: su última posición en el mapa y un comando que espera el próximo despertar del localizador.",
    "shot_tag_cap": "Un comando espera hasta que el localizador despierta.",
    "shot_map_alt": "La app LibreTag muestra un localizador sin GPS como dos círculos en el mapa, para el 68 y el 95 por ciento.",
    "shot_map_cap": "Sin GPS, la app dibuja un área.",
    "how_note": "Sin un nodo propio, la app funciona por el cable USB o Bluetooth (emparejamiento y ajustes) y por Nostr. Entonces los informes y los comandos pasan por puentes entre MeshCore y Nostr, así que tiene que haber un puente al alcance del localizador, en su país o su zona. Sin ningún puente cerca, no llega ningún informe por Nostr.",
    "cmd_h": "Comandos",
    "cmd_p": "Puedes activar el modo Perdido, hacer un Seguimiento del localizador durante un rato, hacerlo Pitar o escanear los dispositivos Bluetooth a su alrededor. El localizador duerme, así que un comando sale cuando vuelve a escuchar, y la app te dice cuándo.",

    "nogps_h": "Sin GPS recibes una zona y cuánta certeza hay",
    "nogps_p1": "En un garaje o bajo una cubierta espesa, el localizador puede no tener posición. Cada informe lleva además hasta cinco repetidores MeshCore que el localizador oyó, y su última posición GPS con la hora.",
    "nogps_p2": "La app compara esos repetidores con un mapa público de repetidores (unos 55&nbsp;000 repetidores, que se descarga una vez y se actualiza a los 30&nbsp;días) y dibuja dos zonas, una al 68&nbsp;% y otra al 95&nbsp;%. Cuando varios repetidores comparten un mismo código, la app dice que no puede saberlo en lugar de adivinar.",
    "nogps_p3": "Con datos reales, la estimación se desvió entre 1 y 1,4&nbsp;km. Tómala como el lugar por donde empezar a buscar. Tus posiciones nunca se envían a un geocodificador.",
    "map_title": "Mapa con una zona estimada", "map_desc": "Un mapa con cuatro repetidores, una marca del localizador en el centro y dos círculos de trazo discontinuo: el interior para el 68 por ciento y el exterior para el 95 por ciento.",
    "map_cap": "Ilustración con datos sintéticos. Los cuadrados son repetidores que el localizador oyó.",

    "priv_h": "Solo el propietario puede leerlo",
    "priv_p": "Cada función se juzga por lo que puede averiguar con ella un ladrón con el dispositivo, un operador de relay o alguien con una radio. Los detalles técnicos están en <a href=\"https://github.com/jooray/libretag/blob/main/PROTOCOL.md\" rel=\"noopener\" target=\"_blank\">PROTOCOL.md</a>.",
    "priv1_h": "Informes sellados",
    "priv1_p": "Los informes van cifrados de modo que no se vea ningún patrón de uno a otro.",
    "priv2_h": "Una etiqueta nueva cada vez",
    "priv2_p": "Cada informe lleva una etiqueta que cambia sin parar, en lugar de una identidad permanente. Solo tú puedes saber a qué localizador pertenece un paquete.",
    "priv3_h": "Un trinquete",
    "priv3_p": "Las claves avanzan a medida que el localizador informa, y las antiguas se sobrescriben en el localizador. Quien lo robe y lo lea no puede leer los informes anteriores.",
    "priv4_h": "Un puerto USB bloqueado",
    "priv4_p": "Tras el emparejamiento, la clave sale del localizador y su consola USB se bloquea. Solo tu app puede desbloquearla.",
    "honest_h": "Lo que un observador con radio aún puede ver",
    "honest_p": "Que se envió un informe de LibreTag y, más o menos, desde dónde, según el primer repetidor de su camino. No puede ver de qué localizador era ni qué dice el informe. El canal #libretag es público. Mientras el localizador escucha por Bluetooth, un teléfono cercano ve un dispositivo que se anuncia desde una dirección privada, pero no cuál es el localizador, y sin tu clave el localizador no responde a nada.",
    "priv5_h": "Comandos firmados",
    "priv5_p": "Cada informe apunta a una clave con la que solo pueden firmar tú y las personas a las que diste el control del localizador. Los puentes envían solo comandos firmados con ella, así que un desconocido no puede lograr que un puente envíe nada a tu localizador.",

    "feat_h": "Lo que funciona hoy",
    "features": [
        ("Lugares y dispositivos en reposo", "Marca dónde suele estar el localizador, por ejemplo en casa o en el garaje, y allí se queda callado: las radios cercanas oyen un saludo corto y, en cuanto sale, informa. Tú eliges si la app te avisa cuando se va y cuando llega. Un coche aparcado se calla igual. El localizador también puede callar mientras haya cerca un dispositivo que llevas contigo y que mantiene una identidad Bluetooth estable, como un anillo, un reloj o un audífono. Por si ese dispositivo fuera robado junto con él, envía un latido poco frecuente. Un teléfono cambia su dirección Bluetooth, así que rara vez sirve para esto."),
        ("Modo Perdido y Seguimiento", "En el modo Perdido el localizador informa más a menudo durante un tiempo limitado, y sobrevive a un reinicio. El Seguimiento informa con el intervalo que elijas, también durante un tiempo limitado. Cerca de un puente o de tu propio nodo los informes se quedan locales; lejos de uno, pasan por los repetidores. El modo Perdido es el que más usa la malla, así que actívalo solo cuando lo necesites. En modo normal eliges con qué frecuencia informa, y puede despertar más a menudo de lo que informa, solo para escuchar comandos, lo que ahorra batería. Un escaneo Bluetooth por comando te dice qué dispositivos hay alrededor del localizador, y el modo Perdido lo añade por sí solo."),
        ("Respeto por la malla", "Casi todo el tiempo el localizador no envía nada que los repetidores transporten. Un informe es un saludo de cero saltos que ningún repetidor reenvía, así que un localizador cerca de un puente o de tu propio nodo no carga la red. Por los repetidores solo envía en casos excepcionales, y cuantos más puentes haya, menos. El localizador limita lo que transmite, también en Seguimiento y en modo Perdido, sigue respondiendo a tus comandos y calla cuando la batería está demasiado baja."),
        ("Historial y cronología", "Conecta el localizador por cable o por Bluetooth y la app copia el historial guardado en él, cifrado. Lo recorres por días con un deslizador sobre los informes, y el mapa y el estado siguen al deslizador."),
        ("Ajustes por Bluetooth", "Tras un reinicio el localizador escucha por Bluetooth durante unos minutos. La app se conecta sin cable y puede hacer todo lo que hace el cable, salvo actualizar el firmware, poner una clave nueva y restablecer el emparejamiento. También puedes saltarte el reinicio: Abrir Bluetooth a distancia le pide al localizador que escuche en su próxima comprobación, y la app muestra cuándo será. Requiere Android 12 o posterior."),
        ("Batería", "Cuando tiene datos suficientes, la app estima la autonomía que queda. Todavía no hemos contrastado esa estimación con una medición en el banco. Con la batería baja, la app te manda un mensaje directo de Nostr desde la clave propia del localizador, y un localizador casi vacío lo envía él mismo por la malla, a través de cualquier puente."),
        ("Alertas", "Vigila un lugar y la app da la alarma si el localizador se mueve más de 300&nbsp;m. Es la única alarma. La app muestra de inmediato un localizador en silencio y te avisa pasado el tiempo que elijas para ese localizador. También te avisa cuando la batería está baja."),
    ],

    "next_h": "En pruebas",
    "next_plan_label": "Construido, a la espera de pruebas de campo",
    "next_plan": [
        ("Un localizador sin GPS que reconoce lugares por Wi-Fi", "Una pequeña placa ESP32-S3 (Heltec Wireless Stick Lite V3) ejecuta el firmware en el banco de pruebas. No tiene GPS. Capturas un lugar con el localizador en el cable y, desde entonces, lo reconoce por las redes Wi-Fi que oye y se mantiene callado allí. Eso funciona en el banco. La salida de un lugar solo se ha simulado, y nadie ha puesto aún la placa a funcionar con batería. El X1 y el Wio Tracker L1 Pro no tienen Wi-Fi."),
        ("Posición por Wi-Fi", "Un informe de esa placa lista las redes Wi-Fi que oyó. La app puede convertirlas en una posición mediante BeaconDB, un proxy de GrapheneOS o Apple: solo cuando tú tocas, en modo Perdido, o en cada informe sin GPS. Cada consulta le dice al servicio qué redes hay cerca del localizador, así que está desactivada hasta que elijas un servicio."),
        ("Comandos por Bluetooth", "Cuando tu teléfono está cerca del localizador, puede entregarle por Bluetooth un comando en espera, de modo que el comando llega en la siguiente comprobación sin cruzar la malla. La app ha entregado así un comando a un MeshTracker X1. Otros localizadores y teléfonos aún necesitan pruebas."),
    ],

    "uses_h": "Cosas y personas",
    "uses_p": "El mismo localizador, configurado de otra manera en la app.",
    "things_h": "Cosas: un coche, una bolsa, llaves",
    "things_ul": "<li>El localizador se mantiene callado mientras hay cerca un dispositivo que llevas contigo, porque estáis juntos. Un ladrón no lleva tu reloj.</li><li>Un latido poco frecuente cubre el caso de que ese dispositivo se haya robado junto con el coche.</li><li>El reposo al estacionar evita que un coche aparcado envíe «sigo aquí» por los repetidores. Los lugares lo mantienen callado en casa.</li>",
    "things_limit": "No evita un robo. Te dice dónde estaba la cosa en su último informe, y dónde está ahora si sigue informando. Un ladrón que encuentre el localizador y lo quite corta el rastro.",
    "people_h": "Personas: un niño, o tú",
    "people_ul": "<li>Tu teléfono no silencia el localizador, porque alguien podría llevarse el teléfono. Solo está callado en sus lugares.</li><li>El reposo al estacionar está desactivado.</li><li>En modo normal informa con el intervalo que fijes. Cuando alguien se retrasa o se pierde en el monte, cambia a Seguimiento con un intervalo corto.</li>",
    "people_limit": "LibreTag no es un dispositivo de seguridad certificado, y no prometemos que proteja a nadie de ningún daño. Díselo a la persona que lo lleva. Un rastreador en un adulto necesita su acuerdo.",

    "cta_video": "Ver el video (9 min, en inglés)",
    "video_h": "Mira la explicación (9 minutos, en inglés)",
    "video_p": "La idea detrás de LibreTag y cómo un informe llega hasta tu teléfono. El video está en inglés.",
    "video_label": "Video explicativo de LibreTag, en inglés",
    "video_fallback": "Tu navegador no puede reproducir este video.",

    "hw_h": "Hardware",
    "hw_p": "El firmware de LibreTag es un conjunto de parches sobre ZephCore. No necesitas un ordenador para instalarlo: conecta la placa a un teléfono Android con un cable USB-C y la app LibreTag le instala el firmware.",
    "x1_role": "Funciona, aún en pruebas",
    "x1_p": "Un rastreador del tamaño de una tarjeta, con GNSS de doble banda, USB-C y carcasa IP66. Es la placa en torno a la que se diseñó LibreTag. El firmware de LibreTag funciona en ella: la app la ha emparejado, ha recibido sus informes y le ha enviado comandos. Cuánto dura con una carga y qué tal va su GPS en el campo aún requiere pruebas más largas. El anuncio de Seeed menciona Meshtastic, porque es el firmware con el que se vende.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 y una radio LR2021</dd><dt>Batería</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>no tiene</dd>",
    "l1_role": "Probada",
    "l1_p": "La placa con la que se desarrolla y se prueba LibreTag. Es más grande que el X1 y tiene pantalla, así que va mejor en un coche o una bolsa que en un bolsillo. Además de la app, puedes instalar el firmware desde un ordenador: pulsa reset dos veces y copia el archivo .uf2 a la unidad USB que aparece.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 y una radio SX1262, GPS L76K</dd><dt>Batería</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>no tiene</dd>",
    "m3_note": "El <b>Elecrow ThinkNode M3</b> también ejecuta el firmware, como experimento. En nuestra mesa su radio era más débil que la del Wio, y aún no hemos medido su posición GPS, su consumo en reposo ni su alcance.",
    "hw_buy": "Verlo en Seeed",
    "hw_disclose": "Los dos enlaces de Seeed son enlaces de afiliado. Si compras a través de ellos, el proyecto puede recibir una comisión sin coste adicional para ti. Código de cupón de Seeed: <span class=\"coupon\">56BZ8WER</span> (comprueba al pagar qué cubre). El enlace del L1 Pro lleva a la versión MeshCore de la placa.",

    "get_h": "Consíguelo",
    "get1_h": "App para Android", "get1_p": "En <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, que la mantiene actualizada, o como APK firmado. Funciona en teléfonos sin servicios de Google, como GrapheneOS. Para usar tu propio nodo MeshCore necesitas MeshCore Hub (<a href=\"#own-node\">más abajo</a>).", "get1_btn": "Descargar APK",
    "get1b_h": "App web", "get1b_p": "Funciona en el navegador por Nostr, para cuando no tienes el teléfono a mano. Necesita un puente cerca del localizador.", "get1b_btn": "Abrir la app web",
    "get2_h": "Código fuente", "get2_p": "Código abierto con licencia MIT. El repositorio aún no es público.", "get2_p_rel": "Código abierto con licencia MIT: firmware, app, puentes y este sitio web.", "get2_btn": "Código",
    "get3_h": "Opera un puente", "get3_p": "Un puente puede ser un teléfono Android con la app LibreTag conectada a tu nodo MeshCore, un nodo en el puerto USB de un ordenador con un pequeño programa, o una placa Heltec independiente. Por Nostr, la app solo oye un localizador donde hay un puente a su alcance, así que más puentes significan más lugares donde se puede encontrar un localizador.", "get3_btn": "Guía del puente",
    "get4_h": "Apoya el proyecto", "get4_p": "LibreTag es gratuito. Si te resulta útil, puedes apoyar su desarrollo.", "get4_btn": "Apoyar LibreTag",
    "soon": "pronto",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=es&amp;ref=web",
    "foot_support": "Apoya el proyecto",

    "own_h": "Tu propio nodo: MeshCore Hub",
    "own_p": "LibreTag puede usar tu propia radio MeshCore companion. Entonces la app oye los informes del localizador directamente y envía los comandos desde tu nodo. Para eso necesita la <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, que permite que otras apps del teléfono compartan la radio. El MeshCore Open oficial aún no la tiene. <a href=\"https://cypherpunk.today/meshcorehub/es/\" rel=\"noopener\">MeshCore Hub</a> es MeshCore Open con este único cambio pequeño: la misma app, compilada a partir de <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">un pull request a MeshCore Open</a>, con nombre e icono propios. Cuando el cambio se integre, la app oficial hará lo mismo.",
    "own_steps": "<li>Instala MeshCore Hub desde <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, que lo mantiene actualizado, o como APK desde <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. El SHA-256 de su certificado de firma es <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Se instala junto al MeshCore Open oficial. Solo uno de los dos puede estar conectado a tu radio a la vez, así que desconecta el otro. Los canales y los contactos viven en el nodo y se quedan ahí.</li>"
                     "<li>En MeshCore Hub, conéctate a tu nodo companion y en Ajustes activa <i>Mantener la conexión en segundo plano</i>. La Local API está activada desde el principio.</li>"
                     "<li>Abre LibreTag y concede el permiso cuando MeshCore Hub lo pida.</li>",
    "own_note": "Es opcional. Sin esto, los informes y los comandos pasan por puentes Nostr, y los ajustes por el cable o por Bluetooth.",

    "nostr_sec_h": "Encuéntranos en Nostr",
    "nostr_sec_p": "Las novedades y las preguntas pasan por la cuenta de Nostr del proyecto.",
    "copy": "Copiar", "copied": "Copiado",

    "foot_1": "LibreTag lo construye jooray. Licencia MIT.",
    "foot_2": "Esta página no te rastrea: no usa cookies ni analítica. Las fuentes y las imágenes se alojan en este sitio, salvo en el feed de noticias: al llegar a él, las publicaciones y sus imágenes se cargan desde relays de Nostr y servidores de imágenes.",
    "foot_license": "El hardware, el firmware y el protocolo son abiertos.",
}

B = {
    "b_title": "Opera tu propio puente LibreTag",
    "b_desc": "Un puente LibreTag pasa los informes cifrados de los localizadores desde la malla MeshCore a relays de Nostr y devuelve al localizador las respuestas del propietario. Móntalo en un teléfono Android, en un ordenador pequeño o en una placa ESP32-S3 independiente.",
    "b_og_alt": "Opera tu propio puente LibreTag: un nodo MeshCore y un pequeño programa.",
    "b_nav_what": "Qué hace", "b_nav_why": "Por qué", "b_nav_phone": "Teléfono", "b_nav_pc": "Ordenador", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Compruébalo", "b_nav_tell": "Avísanos", "b_nav_agents": "Agentes de IA",
    "b_back": "Volver a LibreTag",

    "b_h1": "Opera tu propio puente",
    "b_lede": "Un puente es un nodo de radio MeshCore y un programa pequeño, o una placa ESP32-S3 independiente que ejecuta ambos. Lleva los informes de LibreTag de la malla a los relays de Nostr y devuelve al localizador las confirmaciones y los comandos del propietario. Cualquiera puede operar uno, y cada puente nuevo hace la red más sólida y la malla compartida más tranquila.",
    "b_cta_phone": "Montarlo en un teléfono",
    "b_cta_pc": "Montarlo en un ordenador",
    "b_cta_esp": "ESP32-S3 independiente",
    "b_status": "Versiones actuales: app Nostr bridge 0.8.2 y puente Python 0.9.2 (ambos en versión preliminar), y firmware experimental 0.20.0 para placas Heltec independientes. La app LibreTag es un puente desde la versión 0.15.0.",

    "b_what_h": "Qué hace un puente",
    "b_what_p": "Está entre la malla LoRa de MeshCore y los relays de Nostr en internet, y pasa el tráfico en los dos sentidos.",
    "b_what1_h": "Escucha en la malla",
    "b_what1_p": "Escucha en el canal <code>#libretag</code>. Los informes van cifrados para el propietario del localizador, así que el puente no puede leerlos. Publica cada uno en relays de Nostr, firmado con una clave aleatoria nueva.",
    "b_what2_h": "Devuelve las respuestas",
    "b_what2_p": "Cuando la app del propietario confirma un informe, el puente que lo oyó envía la confirmación de vuelta con cero saltos, así que ningún repetidor la reenvía. Para un localizador a unos pocos repetidores de distancia, responde por ese camino corto. Los comandos esperan en un buzón de Nostr y salen cuando el localizador escucha.",
    "b_what3_h": "Comprueba lo que envía",
    "b_what3_p": "Solo envía comandos firmados con la clave a la que apunta el propio informe del localizador, así que un desconocido no puede usar tu puente para hablar con el localizador de otra persona. Mantiene sus propios límites de tiempo de aire. Cuando varios puentes oyen el mismo informe, responde uno solo: antes de enviar, cada uno escucha un momento en el aire por si ya sale la misma respuesta.",

    "b_why_h": "Por qué operar uno",
    "b_why_p": "Casi todo el tiempo un localizador no envía nada que los repetidores transporten. Su informe es un saludo discreto de cero saltos que solo oyen las radios al alcance. Cuando hay un puente o el nodo del propietario al alcance, la confirmación vuelve por el mismo camino y el localizador vuelve a dormir. El localizador inunda la malla con un informe a través de los repetidores solo cuando nadie lo confirmó, y eso debe seguir siendo un recurso de reserva poco frecuente.",
    "b_why": [
        ("Una malla más tranquila", "Cada puente es un sitio más donde un localizador recibe su respuesta sin tener que mandar el informe más lejos por los repetidores. Cuantos más puentes haya, menos tráfico ponen los localizadores en la malla comunitaria que comparte todo el mundo en MeshCore."),
        ("Los localizadores se pueden encontrar", "Por Nostr, la app solo oye un localizador donde algún puente lo oye. Un puente en tu ciudad significa que los localizadores de tu ciudad llegan a sus propietarios, estén donde estén."),
        ("Sin registro", "El puente no guarda las claves de ningún localizador y no descifra nada. Su única identidad es una clave de puente que se genera él mismo, usada para anunciarse en Nostr y para acordar con otros puentes quién envía."),
        ("Cualquiera puede operar uno", "Ninguna empresa opera los puentes. Se anuncian en Nostr, y la app dirige los comandos a los que oyeron a un localizador. Si tienes un nodo MeshCore y un teléfono u ordenador que se quede encendido, puedes añadir uno."),
    ],

    "b_need_h": "Elige una configuración",
    "b_need_p": "Los tres siguen las mismas reglas de puente. Un teléfono se configura más rápido. En un ordenador el puente funciona como un servicio que se reinicia solo tras un fallo. Una placa ESP32-S3 independiente no necesita ordenador anfitrión ni teléfono y por ahora es experimental.",
    "b_need_phone_role": "Opción A",
    "b_need_phone_h": "Teléfono Android",
    "b_need_phone_p": "Un nodo MeshCore companion por Bluetooth y un teléfono Android cerca, con MeshCore Hub y la app LibreTag. No necesitas un localizador propio. La radio sigue en MeshCore Hub, así que puedes seguir chateando.",
    "b_need_pc_role": "Opción B",
    "b_need_pc_h": "Ordenador",
    "b_need_pc_p": "Un nodo MeshCore companion por USB y un ordenador que se quede encendido: una Raspberry Pi, un servidor doméstico o un Mac. El puente Python corre como un servicio que se reinicia solo.",
    "b_need_esp_role": "Opción C · Experimental",
    "b_need_esp_h": "ESP32-S3 independiente",
    "b_need_esp_p": "Una sola placa LoRa Heltec ESP32-S3 (V4.3 o V3 / Wireless Stick Lite V3) que ejecuta ZephCore directamente sobre Wi-Fi. No necesita Raspberry Pi ni teléfono.",
    "b_need_btn": "Pasos",

    "b_fw_h": "Primero: el nodo companion",
    "b_fw_p": "Las opciones A y B necesitan un nodo MeshCore con firmware <b>companion</b>, no con firmware de repetidor. Para un teléfono, instala la versión companion Bluetooth (BLE) de tu placa. Para un ordenador, instala la versión companion USB. También puedes usar el rol companion de <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore sobre Zephyr), en el que se basa el propio LibreTag. La opción C se salta este paso y graba directamente su propio firmware de puente ZephCore.",
    "b_fw_list": "<li>La forma más fácil de instalar MeshCore es el <a href=\"https://meshcore.io/flasher\" " + A + ">flasher web de MeshCore</a>, en un navegador compatible con Web Serial, como Chrome. Elige tu placa y el firmware companion (USB o BLE).</li>"
                     "<li>Ajusta la radio del nodo al preset que usa tu red local. En Eslovaquia y Hungría es 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5; Chequia usa 869,432&nbsp;MHz con los mismos SF7 / 62,5&nbsp;kHz / CR5. En otros lugares, pregunta a tu comunidad MeshCore local.</li>"
                     "<li>Un puente en un ordenador necesita un nodo propio. El puente Python lee toda la cola de mensajes del nodo, así que no puede compartirlo con el teléfono en el que chateas.</li>",

    "b_phone_h": "Opción A: un puente en un teléfono Android",
    "b_phone_p": "La app LibreTag también es un puente. Mientras está conectada a tu nodo, reenvía los informes de todos los localizadores que el nodo oye, no solo del tuyo. Llega al nodo a través de la <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> de MeshCore Hub. MeshCore Hub es MeshCore Open con ese único cambio pequeño, compilado a partir de <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">un pull request a MeshCore Open</a>.",
    "b_phone_steps": "<li>Instala MeshCore Hub desde <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, que lo mantiene actualizado, o como APK desde <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Se instala junto a MeshCore Open, pero solo uno de los dos puede estar conectado a la radio a la vez.</li>"
                     "<li>En MeshCore Hub, conéctate a tu nodo companion. Luego abre <i>Configuración</i> &gt; <i>Configuración de la App</i> y activa <i>Mantener la conexión en segundo plano</i>. La Local API está activada desde el principio.</li>"
                     "<li>Instala LibreTag desde <a href=\"https://zapstore.dev/apps/app.libretag\" " + A + ">Zapstore</a> o como APK de la <a href=\"" + REPO + "/releases/latest\" " + A + ">última versión</a>. Ambas apps están firmadas con el mismo certificado, SHA-256 <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Abre LibreTag y permítele ejecutarse en segundo plano. Cuando MeshCore Hub pregunte, permite LibreTag y deja que añada el canal <code>#libretag</code>. Si no ves la pregunta, cambia a MeshCore Hub.</li>"
                     "<li>Compruébalo. En la parte superior de LibreTag debe aparecer <i>malla</i>, y la opción de menú <i>Puente para otros localizadores</i> debe indicar que está activada y cuánto ha enviado. El puente viene activado por defecto y puedes desactivarlo ahí.</li>",
    "b_phone_note": "El puente funciona mientras el teléfono tenga conexión y la app esté conectada a tu nodo. Si esa conexión se pierde, se detiene a los 15 minutos y vuelve a arrancar cuando el nodo regresa. Firma todo con claves nuevas, así que no tiene npub propio.",
    "b_phone_alt_h": "La app Nostr bridge independiente",
    "b_phone_alt": "La app Nostr bridge hace el mismo trabajo sin LibreTag. También lleva mensajes de otros dispositivos en <code>#nostr</code>, y su región de inundación la ajustas tú. Instala <code>nostrmesh-bridge-&lt;version&gt;.apk</code> de la <a href=\"" + REPO + "/releases/latest\" " + A + ">última versión</a>, activa su interruptor y permítela en MeshCore Hub. En Android 12 y posterior, permite también <i>Alarmas y recordatorios</i> (Ajustes &gt; Apps &gt; Acceso especial de apps), o los comandos a una hora fijada pueden salir tarde. Si LibreTag está en el mismo teléfono, desactiva el puente en una de las dos apps: dos puentes en un nodo envían los mismos paquetes dos veces.",

    "b_pc_h": "Opción B: un puente en un ordenador",
    "b_pc_p": "El puente Python, <code>nostrmesh</code>, funciona en Linux y macOS. Necesita <code>git</code> y <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a>, y puede llegar al nodo de tres maneras:",
    "b_pc_adapters": "<li><b>companion_serial</b>: un nodo companion por USB. La opción más sencilla. Responde a los localizadores con cero saltos, pero no puede responder a lo largo de un camino, porque el companion no le dice el camino de lo que oyó. Cuando envía por los repetidores, lo hace en el scope propio del nodo.</li>"
                     "<li><b>kiss</b>: un nodo con firmware de módem KISS. Entonces el puente ve cada paquete tal como llega, puede responder a lo largo de un camino corto y define él mismo el scope de sus inundaciones.</li>"
                     "<li><b>local_api</b>: MeshCore Hub en un teléfono Android conectado por USB, mediante <code>adb forward</code>. La radio sigue en MeshCore Hub.</li>",
    "b_pc_s1_h": "Obtén el código",
    "b_pc_s1_p": "Las plantillas de servicio esperan el repositorio en <code>~/libre-tag</code>.",
    "b_pc_s2_h": "Encuentra el puerto del nodo",
    "b_pc_s2_p": "En Linux, tu usuario tiene que estar en el grupo propietario del puerto, normalmente <code>dialout</code> o <code>uucp</code>. Si no lo está, añádelo una vez con <code>sudo usermod -aG dialout $USER</code> y vuelve a iniciar sesión. Es el único paso que necesita sudo.",
    "b_pc_s3_h": "Crea la configuración y la clave del puente",
    "b_pc_s3_p": "<code>bridge-key</code> escribe la clave con modo 600 e imprime solo su npub. Guarda el archivo de la clave para ti.",
    "b_pc_s4_h": "Ajusta la radio, las regiones y los relays",
    "b_pc_s4_p": "Abre <code>~/.config/nostrmesh/bridge.toml</code> y cambia estas líneas. <code>bridge.example.toml</code> explica todos los demás ajustes, y los valores por defecto sirven.",
    "b_pc_s4_list": "<li><code>regions</code> lista los scopes de inundación que sirve el puente, el más estrecho primero: tu kraj y los vecinos, la macrorregión si el país la tiene, y el país. En Eslovaquia los scopes de kraj son <code>sk-ba</code>, <code>sk-tt</code>, <code>sk-tn</code>, <code>sk-nr</code> (<code>sk-zapad</code>), <code>sk-za</code>, <code>sk-bb</code> (<code>sk-stred</code>), <code>sk-ke</code>, <code>sk-po</code> (<code>sk-vychod</code>), y el del país es <code>sk</code>. En Chequia son <code>cz-pha</code>, <code>cz-stc</code>, <code>cz-jhc</code>, <code>cz-plz</code>, <code>cz-kvk</code>, <code>cz-ulk</code>, <code>cz-lbk</code>, <code>cz-hkk</code>, <code>cz-pak</code>, <code>cz-vys</code>, <code>cz-jmk</code>, <code>cz-olk</code>, <code>cz-zlk</code> y <code>cz-msk</code>, y el del país es <code>cz</code>. Incluye tu propio kraj, los vecinos de los que oyes localizadores, tu macrorregión y el país. El puente los lista en su anuncio y responde a un informe en el scope de ese informe.</li>"
                    "<li><code>[airtime]</code> tiene que coincidir con el preset del nodo. El ejemplo es SF7 / 62,5&nbsp;kHz / CR&nbsp;4/5. Con <code>local_api</code> el puente lee el preset del nodo y avisa cuando la configuración difiere.</li>"
                    "<li><code>[relays]</code>: los valores por defecto son los mismos relays que usan la app y el puente Android.</li>",
    "b_pc_s5_h": "Ejecútalo una vez a mano",
    "b_pc_s5_p": "Mira el registro durante uno o dos minutos (lo que debes buscar está <a href=\"#check\">más abajo</a>) y luego páralo con Ctrl-C.",
    "b_pc_s6_h": "Ejecútalo como servicio",
    "b_pc_s6_p": "<code>host/deploy/</code> tiene dos plantillas; nada las instala por ti. La unidad de systemd reinicia el puente tras un fallo y nunca se rinde. En Linux:",
    "b_pc_s6_mac": "En macOS, con launchd (no expande <code>~</code>, así que escribe la ruta completa):",
    "b_pc_adb_h": "A través de MeshCore Hub en un teléfono",
    "b_pc_adb_p": "Conecta el teléfono al ordenador y reenvía el puerto de la Local API. MeshCore Hub pregunta si permitir el puente y muestra una huella; <code>nostrmesh pairing</code> imprime la misma.",

    "b_esp_h": "Opción C: placa ESP32-S3 independiente (experimental)",
    "b_esp_p": "Esta opción experimental ejecuta el puente directamente en una placa LoRa ESP32-S3 + SX1262 con el rol <code>nostr_bridge</code> de <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. A la placa le basta con alimentación USB y Wi-Fi.",
    "b_esp_facts": "<li>Funciona en las Heltec WiFi LoRa 32 V4.3 (con 2&nbsp;MB de PSRAM), Heltec WiFi LoRa 32 V3 y Heltec Wireless Stick Lite V3.</li>"
                   "<li>La placa se conecta sola a tu Wi-Fi y, por <code>wss://</code>, a los relays de Nostr.</li>"
                   "<li>Lleva <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) y <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Graba el firmware",
    "b_esp_s1_p": "Una Heltec WiFi LoRa 32 V3 no necesita ordenador. Conéctala a un teléfono Android con un cable USB, abre LibreTag y, cuando la app pregunte en qué se convertirá la placa, elige un puente. Para las otras placas, o desde un ordenador, descarga la imagen del puente de la <a href=\"" + REPO + "/releases/latest\" " + A + ">última versión</a> y grábala por USB con <code>esptool</code>: el archivo <code>heltec_wifi_lora32_v43</code> para la V4.3, el archivo <code>heltec_wifi_lora32_v3</code> para la Heltec WiFi LoRa 32 V3 y la Wireless Stick Lite V3. Los comandos de <code>west</code> son para compilarla tú.",
    "b_esp_s2_h": "Configura Wi-Fi, radio y regiones por USB",
    "b_esp_s2_p": "Lo más fácil es la app LibreTag. Conecta la placa al teléfono y la app abre la pantalla del puente: elige la red Wi-Fi (solo 2,4 GHz) e introduce su contraseña, y luego elige el país y la región en <i>Zona y radio</i>. Desde un ordenador, usa <code>nostrmesh hw</code> en <code>~/libre-tag/host</code> como arriba. Después, desconecta la placa y aliméntala con cualquier cargador USB.",
    "b_esp_note": "Este firmware es experimental. Puede haber fallos, y habrá más actualizaciones.",

    "b_check_h": "Comprueba que funciona",
    "b_check_p": "Cuando el puente arranca, su registro debería mostrar el nodo, los relays y el anuncio:",
    "b_check_list": "<li><b>La radio.</b> <code>companion ready, channels</code> con <code>#libretag</code> en la lista. Con la Local API ves en su lugar el preset y las regiones encontradas en el catálogo del nodo.</li><li><b>Los relays.</b> <code>connected wss://…</code> para cada uno.</li><li><b>El anuncio.</b> <code>announcement … accepted by N relay(s)</code>. Es un evento de Nostr (kind 38244) firmado con la clave del puente, con tus regiones y el estado de la radio. El puente lo envía al arrancar, de forma periódica y en cuanto la radio se cae o vuelve. La app lo lee para decirle a un propietario que el puente cercano a su localizador está desconectado, antes de dar una alarma.</li><li><b>Avisos.</b> <code>the node runs SF… but [airtime] says …</code> significa que la configuración no coincide con el preset del nodo. <code>radio down (…)</code> significa que el puente perdió el nodo. Sigue funcionando, lo dice en su anuncio e intenta recuperar el nodo.</li>",
    "b_check_status": "El puente escribe un latido periódico: lo que oyó y publicó, el tiempo de aire usado y el estado de la radio. Esto lo imprime y sale con 1 cuando está desactualizado, así que un cron job puede avisarte:",
    "b_check_android": "En Android, abre <i>Puente para otros localizadores</i> en el menú de LibreTag: indica si el puente está activado y cuánto ha enviado. La app Nostr bridge muestra en su pantalla principal el estado de MeshCore Hub y de los relays, estadísticas y una lista de actividad. Conecta una Heltec independiente al teléfono y LibreTag muestra su estado, o ejecuta <code>uv run nostrmesh hw status</code> en un ordenador.",

    "b_tell_h": "Avísanos de que operas uno",
    "b_tell_p": "Cuando tu puente funcione, avísanos. Queremos saber qué zonas cubre un puente y dónde aún falta uno, para poder decirle a la gente qué esperar y pedir ayuda donde la cobertura es escasa. Envía el scope de región que sirve y el npub del puente, si lo tiene. Basta con la región; no envíes una dirección exacta.",
    "b_tell_nostr": "Escribe al proyecto en Nostr",
    "b_tell_issue": "Abre una issue en GitHub",

    "b_ai_h": "Para agentes de IA",
    "b_ai_p": "Si usas Claude Code u otro agente de programación, ponlo a trabajar en el ordenador al que está conectado el nodo y pega este prompt. Monta el puente Python con un nodo companion USB de principio a fin, te pregunta solo lo que no puede detectar y no imprime secretos.",
    "b_ai_note": "",
    "b_ai_label": "Prompt para un agente de programación",

    "b_more": "La referencia completa del puente, con todos los ajustes y el formato de transmisión, está en <a href=\"" + REPO + "/blob/main/docs/nostr-mesh-bridge.md\" " + A + ">docs/nostr-mesh-bridge.md</a>.",
}

OG = [
    "Un localizador GPS en una red que cualquiera puede operar.",
    "Solo tú puedes leer dónde está. Puentes Nostr, sin SIM, sin nube, sin cuenta.",
    "Coche",
    "Escuchado hace 12 min · próximo ~14:31",
]
