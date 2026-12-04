# Spanish (es) copy for the LibreTag website. Terms follow the Android app (values-es):
# localizador, puente, repetidor, malla, zona, lugar, informe, modo Perdido, Seguimiento.
# Informal address (tú), «comillas», no em dashes.
from content_bridge import A, REPO, CERT

T = {
    "og_locale": "es_ES",
    "title": "LibreTag: un localizador GPS abierto en la malla MeshCore",
    "desc": "Un localizador GPS abierto sobre una infraestructura que cualquiera puede operar: puentes Nostr y ningún servidor de empresa en medio. Sin tarjeta SIM, sin nube, sin cuenta. Solo tus claves pueden leer las posiciones.",
    "og_alt": "LibreTag: un localizador GPS sobre una infraestructura que cualquiera puede operar. Solo tú puedes leer dónde está.",
    "skip": "Saltar al contenido",
    "nav_label": "Principal",
    "nav_how": "Cómo funciona", "nav_privacy": "Privacidad", "nav_features": "Funciones", "nav_hw": "Hardware", "nav_news": "Novedades", "nav_get": "Consíguelo", "nav_bridge": "Opera un puente",
    "news_h": "Lo último del proyecto",
    "news_p": "Versiones nuevas y notas de las pruebas, publicadas en la cuenta de Nostr del proyecto.",

    "h1": "Un localizador GPS sobre una infraestructura que cualquiera puede operar. Solo tú puedes leer dónde está.",
    "lede": "LibreTag habla sobre todo con el puente Nostr más cercano: un pequeño nodo de radio con un programa que cualquiera puede operar, en cualquier lugar. Funciona sin tarjeta SIM, sin nube y sin cuenta, y no hay ningún servidor de empresa en medio. Solo las claves del propietario pueden leer las posiciones. El enlace de radio es MeshCore LoRa, y el localizador recurre a la malla más amplia solo cuando nada cercano responde. Cuando no tiene señal GPS, la app muestra una zona, no un punto inventado.",
    "cta_get": "Consigue la app", "cta_how": "Cómo funciona",
    "status": "Estado: un prototipo que funciona. El localizador corre en hardware real. La app y los puentes aún están en una fase temprana.",
    "hero_alt": "Un tronco de abedul con una marca de sendero roja y blanca y una pequeña etiqueta de equipaje colgada de una rama, sobre colinas con niebla.",
    "plates_label": "Ejemplo de dos localizadores en la app",
    "plates_cap": "Dos localizadores como los muestra la app (ejemplo)",
    "p1_name": "Coche", "p1_kind": "objeto", "p1_st": "Escuchado hace 12&nbsp;min · próximo ~14:31", "p1_age": "12&nbsp;min",
    "p1_ticket": "Pitar · sale ~14:31",
    "p2_name": "Mochila", "p2_kind": "objeto", "p2_st": "Escuchado hace 41&nbsp;min · próximo ~14:50",
    "p2_pos": "Sin GPS · zona ±1,2&nbsp;km (68&nbsp;%)", "p2_age": "41&nbsp;min",

    "what_h": "Qué es",
    "what_p": "LibreTag es un pequeño localizador para un coche, una bolsa o la mochila de un niño. Duerme casi todo el tiempo. Cuando despierta para informar, busca una posición GPS y envía un paquete cifrado, primero como un saludo discreto que solo oyen las radios al alcance. Tu app lo confirma. Solo cuando nadie lo confirma, o cuando pasa algo importante, el informe viaja más lejos por la malla. En cada comprobación el localizador también escucha tus comandos y luego vuelve a dormir.",
    "what1_h": "Radio, no red móvil",
    "what1_p": "El localizador habla por LoRa con el protocolo MeshCore. No hay tarjeta SIM que comprar ni plan de datos que pagar. Casi siempre le basta un puente o tu propio nodo a su alcance.",
    "what2_h": "Nadie en medio",
    "what2_p": "Entre el localizador y tu teléfono hay puentes y relays de Nostr, y cualquiera puede operar cualquiera de ellos, en cualquier lugar. Ningún servidor de empresa guarda tus posiciones. No creas ninguna cuenta. Los informes van cifrados, así que solo las claves del propietario pueden leerlos.",
    "what3_h": "Emparejamiento por cable",
    "what3_p": "Emparejas el localizador con un cable USB-C. Esa es toda la configuración, y nunca creas una cuenta. Los cambios posteriores se hacen por cable o por Bluetooth.",

    "how_h": "Cómo funciona",
    "how_p": "El localizador duerme casi todo el tiempo para ahorrar batería. Un despertar con informe sigue este ciclo.",
    "c1_h": "Dormir", "c1_p": "Casi todo el tiempo. La hora del despertar varía en torno a ±10&nbsp;%, así que nadie puede deducir un periodo a partir de ella.",
    "c2_h": "Buscar GPS", "c2_p": "Espera hasta 90&nbsp;segundos una posición y anota los repetidores que oye.",
    "c3_h": "Informar", "c3_p": "Sale un paquete sellado, primero como un saludo discreto que solo oyen las radios al alcance. No se transmite nada más.",
    "c4_h": "Escuchar", "c4_p": "Una ventana corta. Aquí llegan la confirmación de tu app y también un comando tuyo, por la malla o, cuando tu teléfono está cerca, por Bluetooth.",
    "c5_h": "Dormir otra vez", "c5_p": "Si llegó un comando, se ejecuta ahora. Si nadie confirmó el saludo y algo importa, el informe sale primero más lejos.",
    "mesh_h": "Por la malla",
    "mesh_p": "El primer paquete es un saludo de cero saltos: los repetidores no lo reenvían, así que casi no usa tiempo de aire compartido. Lo oye tu propio nodo MeshCore o un puente al alcance, y tu app responde con una confirmación corta que solo pueden generar las claves del propietario. El localizador inunda la malla con el informe a través de los repetidores solo cuando nadie lo confirmó y el localizador se movió o estuvo callado demasiado tiempo, o cuando pasa algo importante: un comando respondido, batería baja, un reinicio. La inundación empieza en la región de MeshCore más estrecha en la que escucha un puente, sigue con la región del país y, como último paso, sale sin región. Si no se oye que ningún repetidor lo reenvía, el localizador envía una copia más amplia. La malla más amplia es un recurso de reserva, no el camino normal: un localizador que se queda cerca de un puente o de tu nodo normalmente no inunda nada. Un teléfono conectado a tu propio nodo oye el saludo directamente, y cuando el localizador está al alcance de ese nodo, el comando sale directo de él, solo hacia las radios al alcance. Por ahora esto necesita nuestro MeshCore Open modificado, mira <a href=\"#own-node\">Tu propio nodo</a>.",
    "nostr_h": "A través de puentes Nostr",
    "nostr_p": "Un puente es un nodo MeshCore más un pequeño programa que publica en relays de Nostr lo que oye. No descifra nada y firma cada informe con una clave aleatoria. Cualquiera puede operar uno, en cualquier lugar, y cuantos más puentes haya, más saludos se confirman sin inundar, así que la malla se mantiene más tranquila. Gracias a los puentes, la app encuentra el localizador en otra ciudad o en otro país. Cuando tu app confirma un saludo por Nostr, envía la confirmación el puente que oyó al localizador. Los comandos viajan igual: la app los deja en un buzón de Nostr y un puente que oyó al localizador los envía cuando este escucha. El localizador lo hace en silencio, en las comprobaciones regulares, y no transmite nada mientras escucha. Los puentes se anuncian en Nostr, así que la app puede dirigir un comando a los que oyeron a tu localizador. <a href=\"bridge/\">Opera tu propio puente</a>.",
    "how_note": "Sin un nodo propio, la app funciona por el cable USB o Bluetooth (emparejamiento y ajustes) y por Nostr. Entonces los informes y los comandos pasan por puentes entre MeshCore y Nostr, así que tiene que haber un puente al alcance del localizador, en su país o su zona. Sin ningún puente cerca, no llega ningún informe por Nostr.",
    "cmd_h": "Comandos",
    "cmd_p": "Modo Perdido (el localizador informa a menudo durante un día), Seguimiento durante un tiempo limitado con el intervalo que elijas, Pitar, un escaneo Bluetooth y Abrir Bluetooth a distancia. El modo Perdido y el Seguimiento se pueden detener antes. El localizador duerme, así que un comando sale cuando vuelve a escuchar, y la app te dice cuándo y por qué vía: «Pitar · sale ~14:31» y, cuando el localizador responde, «confirmado». Con tu teléfono junto al localizador, el comando va por Bluetooth; si no, sale de tu propio nodo cuando el localizador está a su alcance, y por los puentes si no llega por ninguna de las dos.",

    "nogps_h": "¿Sin GPS? Recibes una zona y cuánta certeza hay",
    "nogps_p1": "En un garaje o bajo una cubierta espesa, el localizador puede no tener posición. Cada informe lleva además hasta cinco repetidores MeshCore que el localizador oyó, y su última posición GPS con la hora.",
    "nogps_p2": "La app compara esos repetidores con un mapa público de repetidores (unos 55&nbsp;000 repetidores, que se descarga una vez y se actualiza a los 30&nbsp;días) y dibuja dos zonas, una al 68&nbsp;% y otra al 95&nbsp;%. Es una zona, no un punto. Cuando varios repetidores comparten un mismo código, la app dice que no puede saberlo en lugar de adivinar.",
    "nogps_p3": "Con datos reales, la estimación se desvió entre 1 y 1,4&nbsp;km. Tómala como el lugar por donde empezar a buscar. Tus posiciones nunca se envían a un geocodificador.",
    "map_title": "Mapa con una zona estimada", "map_desc": "Un mapa con cuatro repetidores, una marca del localizador en el centro y dos círculos de trazo discontinuo: el interior para el 68 por ciento y el exterior para el 95 por ciento.",
    "map_cap": "Ilustración con datos sintéticos. Los cuadrados son repetidores que el localizador oyó.",

    "priv_h": "Solo el propietario puede leerlo",
    "priv_p": "Cada función se juzga por lo que puede averiguar con ella un ladrón con el dispositivo, un operador de relay o alguien con una radio.",
    "priv1_h": "Informes sellados",
    "priv1_p": "Los informes se cifran en modo SIV, así que un contador repetido no revela nada.",
    "priv2_h": "Una etiqueta nueva cada vez",
    "priv2_p": "Cada informe lleva una etiqueta rotatoria de 4 bytes en lugar de una identidad permanente. Solo tú puedes saber a qué localizador pertenece un paquete.",
    "priv3_h": "Un trinquete",
    "priv3_p": "Las claves avanzan cada 64&nbsp;informes y las antiguas se sobrescriben en el localizador. Quien lo robe y lo lea no puede leer los informes anteriores.",
    "priv4_h": "Un puerto USB bloqueado",
    "priv4_p": "Tras el emparejamiento, la clave sale del localizador y su consola USB se bloquea. Solo tu app puede desbloquearla.",
    "honest_h": "Lo que un observador con radio aún puede ver",
    "honest_p": "Que se envió un informe de LibreTag y, más o menos, desde dónde, según el primer repetidor de su camino. No puede ver de qué localizador era ni qué dice el informe. El canal #libretag es público. Mientras el localizador escucha por Bluetooth, un teléfono cercano ve un dispositivo que se anuncia desde una dirección privada, pero no cuál es el localizador, y sin tu clave el localizador no responde a nada.",
    "priv5_h": "Comandos firmados",
    "priv5_p": "Cada informe apunta a una clave con la que solo pueden firmar tú y las personas a las que diste el control del localizador. Los puentes envían solo comandos firmados con ella, así que un desconocido no puede lograr que un puente envíe nada a tu localizador.",

    "feat_h": "Lo que funciona hoy",
    "feat_p": "Estas funciones existen en la app y el firmware actuales.",
    "features": [
        ("Lugares", "Toca el mapa donde el localizador suele estar, como la casa o el garaje. Dentro de un lugar el localizador se mantiene callado: las radios cercanas oyen un saludo corto y solo de vez en cuando un latido viaja más lejos. Informa cuando sale. En cada lugar eliges si la app te avisa cuando el localizador sale y cuando llega."),
        ("En reposo cerca de tus dispositivos Bluetooth", "Elige dispositivos que llevas contigo y que mantienen una identidad Bluetooth estable, como un anillo, un reloj o un audífono. Mientras uno de ellos está cerca, el localizador se mantiene callado, con un latido poco frecuente por si ese dispositivo fue robado junto con él. Un teléfono cambia su dirección Bluetooth y en reposo normalmente no emite nada, así que rara vez sirve como uno de estos dispositivos."),
        ("Historial cifrado", "Conecta el localizador al teléfono por cable o por Bluetooth y la app copia el historial guardado en él. La transferencia va cifrada."),
        ("Ajustes por Bluetooth", "Tras un reinicio, el localizador escucha por Bluetooth durante 3&nbsp;minutos. La app se conecta sin cable y puede hacer todo lo que hace el cable, salvo actualizar el firmware, poner una clave nueva y restablecer el emparejamiento. También puedes saltarte el reinicio: Abrir Bluetooth a distancia le pide al localizador que escuche en su próxima comprobación, y la app muestra cuándo será. Necesita Android 12 o posterior."),
        ("Estimación de batería", "Tras unas dos semanas de datos, la app estima la autonomía restante. Es una estimación. Todavía no la hemos medido en banco de pruebas."),
        ("Mensaje de batería baja", "Al 25&nbsp;% la app te envía un mensaje directo de Nostr desde la clave propia del localizador. Por debajo del 10&nbsp;% lo envía el propio localizador por la malla, a través de cualquier puente. El mensaje desaparece de los relays a los 14&nbsp;días."),
        ("Escaneo Bluetooth por comando", "Pregúntale al localizador qué dispositivos Bluetooth hay a su alrededor y te los informa. En modo Perdido los incluye por su cuenta."),
        ("Modo Perdido", "El localizador informa a menudo durante un día. Sobrevive a un reinicio del localizador. Si se queda un rato en un mismo sitio, informa menos a menudo hasta que se mueva. Es el modo que más carga la malla, así que actívalo solo cuando lo necesites. Cerca de un puente o de tu propio nodo, los informes se quedan casi siempre en lo local."),
        ("Seguimiento", "El localizador informa con el intervalo que elijas, durante un tiempo limitado. Cerca de un puente o de tu propio nodo, los informes se quedan en lo local. Lejos de uno, pasan por los repetidores."),
        ("Respeto por la malla", "Casi todo el tiempo el localizador no envía nada que los repetidores transporten. Un informe es un saludo de cero saltos que ningún repetidor reenvía, así que un localizador cerca de un puente o de tu propio nodo no carga la red. Una inundación es la excepción rara: el localizador se movió y nadie lo confirmó, pasó algo importante, o lleva mucho tiempo fuera de alcance. Cuantos más puentes haya, menos inundaciones. El localizador tiene un límite diario estricto de lo que transmite, el Seguimiento y el modo Perdido mantienen una separación mínima entre informes, y aun así responde a tus comandos. No transmite cuando el voltaje de la batería es demasiado bajo."),
        ("Cronología", "Recorre el historial de un localizador por días (Hoy, Ayer) con un control deslizante sobre sus informes. El mapa y el estado siguen al control."),
        ("Comprobaciones", "Un localizador en reposo despierta igualmente de forma regular, mira a su alrededor y escucha en silencio un rato, más tiempo mientras el GPS busca. Un comando o una confirmación de tu app le llega sin esperar a su próximo latido. Solo transmite si algo cambió."),
        ("Reposo al estacionar", "Un coche que no se ha movido se queda callado tras estacionar. Las radios cercanas siguen oyendo un saludo corto y sale algún latido poco frecuente. Informa en cuanto se mueve."),
        ("Tus propios intervalos", "Elige con qué frecuencia informa el localizador, de minutos a horas. También puede despertar más a menudo de lo que informa, solo para escuchar comandos, lo que ahorra batería y tráfico en la malla."),
        ("App web", "Para el día en que pierdas el teléfono, o cuando quieras una pantalla más grande. Inicia sesión con Nostr o restaura con tu frase de recuperación, y verás tus localizadores y sus posiciones, y podrás enviar o cancelar comandos. Funciona solo por Nostr, así que tiene que haber un puente cerca del localizador, y sin GPS no muestra una estimación de zona. <a href=\"[[root]]app/\">Abrir la app web</a>."),
        ("Alertas", "Vigila un lugar y la app da la alarma si el localizador se mueve más de 300&nbsp;m. Es la única alarma. La app también te avisa cuando un localizador no responde cuando se esperaba y cuando su batería está baja, y ambas cosas las eliges para cada localizador."),
    ],

    "next_h": "En pruebas",
    "next_plan_label": "Listo, en pruebas",
    "next_plan_p": "Construido, a la espera de pruebas sobre el terreno.",
    "next_plan": [
        ("Un localizador sin GPS que reconoce lugares por Wi-Fi", "Una pequeña placa ESP32-S3 (Heltec Wireless Stick Lite V3) ejecuta el firmware en el banco de pruebas. No tiene GPS. Capturas un lugar con el localizador en el cable y, desde entonces, lo reconoce por las redes Wi-Fi que oye y se mantiene callado allí. Eso funciona en el banco. La salida de un lugar solo se ha simulado, y nadie ha puesto aún la placa a funcionar con batería. El X1 y el Wio Tracker L1 Pro no tienen Wi-Fi."),
        ("Posición por Wi-Fi", "Un informe de esa placa lista las redes Wi-Fi que oyó. La app puede convertirlas en una posición mediante BeaconDB, un proxy de GrapheneOS o Apple: solo cuando tú tocas, en modo Perdido, o en cada informe sin GPS. Cada consulta le dice al servicio qué redes hay cerca del localizador, así que está desactivada hasta que elijas un servicio."),
        ("Comandos por Bluetooth", "Cuando tu teléfono está cerca del localizador, envía por Bluetooth un comando en espera, y el localizador lo busca en cada despertar, de modo que el comando llega en la siguiente comprobación sin cruzar la malla. La parte del localizador funciona en el banco. La entrega desde un teléfono real por el aire aún no se ha probado."),
    ],

    "uses_h": "Cosas y personas",
    "uses_p": "El mismo localizador, configurado de otra manera en la app.",
    "things_h": "Cosas: un coche, una bolsa, llaves",
    "things_ul": "<li>El localizador se mantiene callado mientras hay cerca un dispositivo que llevas contigo, porque estáis juntos. Un ladrón no lleva tu reloj.</li><li>Un latido poco frecuente cubre el caso de que ese dispositivo se haya robado junto con el coche.</li><li>El reposo al estacionar evita que un coche aparcado envíe «sigo aquí» por los repetidores. Los lugares lo mantienen callado en casa.</li>",
    "things_limit": "No evita un robo. Te dice dónde estaba la cosa en su último informe, y dónde está ahora si sigue informando. Un ladrón que encuentre el localizador y lo quite corta el rastro.",
    "people_h": "Personas: un niño, o tú",
    "people_ul": "<li>Tu teléfono no silencia el localizador, porque alguien podría llevarse el teléfono. Solo está callado en sus lugares.</li><li>El reposo al estacionar está desactivado.</li><li>En modo normal informa con el intervalo que fijes. Cuando alguien se retrasa o se pierde en el monte, cambia a Seguimiento con un intervalo corto.</li>",
    "people_limit": "LibreTag no es un dispositivo de seguridad certificado, y no prometemos que proteja a nadie de ningún daño. Díselo a la persona que lo lleva. Un rastreador en un adulto necesita su acuerdo.",

    "cta_video": "Ver el video (8 min, en inglés)",
    "video_h": "Mira la explicación (8 minutos, en inglés)",
    "video_p": "Una explicación breve de la idea y de cómo un informe llega hasta tu teléfono. El video está en inglés.",
    "video_label": "Video explicativo de LibreTag, en inglés",
    "video_fallback": "Tu navegador no puede reproducir este video.",

    "hw_h": "Hardware",
    "hw_p": "El firmware de LibreTag es un conjunto de parches sobre ZephCore. Importan dos placas de Seeed.",
    "x1_role": "Funciona, faltan pruebas en ruta",
    "x1_p": "Un rastreador del tamaño de una tarjeta, con GNSS de doble banda, USB-C y carcasa IP66. Es la placa en torno a la que se diseñó LibreTag. El firmware de LibreTag ya se ejecuta en ella: arranca y su radio LR2021 se comunica con repetidores MeshCore en ambos sentidos. Aún faltan las pruebas en ruta, con posición GPS y batería. El anuncio de Seeed menciona Meshtastic, porque es el firmware con el que se vende.",
    "x1_dl": "<dt>Chip</dt><dd>nRF52840 y una radio LR2021</dd><dt>Batería</dt><dd>1100&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>no tiene</dd>",
    "l1_role": "Probada",
    "l1_p": "La placa con la que se desarrolla y se prueba LibreTag. El firmware de LibreTag funciona hoy en ella. Es más grande que el X1 y tiene pantalla, así que va mejor en un coche o una bolsa que en un bolsillo. El firmware se instala copiando un archivo .uf2 a una unidad USB que aparece.",
    "l1_dl": "<dt>Chip</dt><dd>nRF52840 y una radio SX1262, GPS L76K</dd><dt>Batería</dt><dd>2000&nbsp;mAh (Seeed)</dd><dt>Wi-Fi</dt><dd>no tiene</dd>",
    "hw_buy": "Verlo en Seeed",
    "hw_disclose": "Los dos enlaces de Seeed son enlaces de afiliado. Si compras a través de ellos, el proyecto puede recibir una comisión sin coste adicional para ti. Código de cupón de Seeed: <span class=\"coupon\">56BZ8WER</span> (comprueba al pagar qué cubre). El enlace del L1 Pro lleva a la versión MeshCore de la placa.",

    "get_h": "Consíguelo",
    "get1_h": "App para Android", "get1_p": "En <a href=\"https://zapstore.dev/apps/app.libretag\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, que la mantiene actualizada, o como APK firmado. Funciona en teléfonos sin servicios de Google, como GrapheneOS. Para usar tu propio nodo MeshCore necesitas MeshCore Hub (<a href=\"#own-node\">más abajo</a>).", "get1_btn": "Descargar APK",
    "get1b_h": "App web", "get1b_p": "Funciona en el navegador por Nostr, para cuando no tienes el teléfono a mano. Necesita un puente cerca del localizador.", "get1b_btn": "Abrir la app web",
    "get2_h": "Código fuente", "get2_p": "Código abierto con licencia MIT. El repositorio aún no es público.", "get2_p_rel": "Código abierto con licencia MIT: firmware, app, puentes y este sitio web.", "get2_btn": "Código",
    "get3_h": "Opera un puente", "get3_p": "Un puente es un nodo MeshCore en un cable USB y un pequeño programa, o la app Nostr bridge en un teléfono. Por Nostr, la app solo oye un localizador donde hay un puente a su alcance, así que más puentes significan más lugares donde se puede encontrar un localizador.", "get3_btn": "Guía del puente",
    "get4_h": "Apoya el proyecto", "get4_p": "LibreTag es gratuito. Si te resulta útil, puedes apoyar su desarrollo.", "get4_btn": "Apoyar LibreTag",
    "soon": "pronto",
    "support_url": "https://hackyourself.io/support/s/libre-tag?lang=es&amp;ref=web",
    "foot_support": "Apoya el proyecto",

    "own_h": "Tu propio nodo: MeshCore Hub",
    "own_p": "LibreTag puede usar tu propia radio MeshCore companion. Entonces la app oye los informes del localizador directamente y envía los comandos desde tu nodo. Para eso necesita la <a href=\"https://github.com/jooray/meshcore-local-api\" rel=\"noopener\" target=\"_blank\">Local API</a>, que permite que otras apps del teléfono compartan la radio. El MeshCore Open oficial aún no la tiene. MeshCore Hub es MeshCore Open con este único cambio pequeño: la misma app, compilada a partir de <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" rel=\"noopener\" target=\"_blank\">un pull request a MeshCore Open</a>, con nombre e icono propios. Cuando el cambio se integre, la app oficial hará lo mismo.",
    "own_steps": "<li>Instala MeshCore Hub desde <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" rel=\"noopener\" target=\"_blank\">Zapstore</a>, que lo mantiene actualizado, o como APK desde <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" rel=\"noopener\" target=\"_blank\">GitHub</a>. El SHA-256 de su certificado de firma es <code class=\"fp\">79750fb49349ec3729be5a3e825507a15e47c6d987e854ae91d5d50a20b3a24d</code></li><li>Se instala junto al MeshCore Open oficial. Solo uno de los dos puede estar conectado a tu radio a la vez, así que desconecta el otro. Los canales y los contactos viven en el nodo y se quedan ahí.</li><li>En MeshCore Hub, conéctate a tu nodo companion y en Ajustes activa <i>Keep connected in the background</i>. La Local API está activada desde el principio.</li><li>Abre LibreTag y concede el permiso cuando MeshCore Hub lo pida.</li>",
    "own_note": "No tienes por qué hacerlo. Sin esto, LibreTag funciona igualmente: los informes y los comandos pasan por puentes Nostr, y los ajustes por el cable o por Bluetooth.",

    "nostr_sec_h": "Encuéntranos en Nostr",
    "nostr_sec_p": "Las novedades y las preguntas pasan por la cuenta de Nostr del proyecto.",
    "copy": "Copiar", "copied": "Copiado",

    "foot_1": "LibreTag lo construye jooray. Licencia MIT.",
    "foot_2": "Esta página no tiene rastreadores, cookies ni analítica. Las fuentes y las imágenes se alojan en este sitio.",
    "foot_license": "Hardware abierto, firmware abierto, protocolo abierto.",
}

B = {
    "b_title": "Opera tu propio puente LibreTag",
    "b_desc": "Un puente LibreTag pasa los informes cifrados de los localizadores desde la malla MeshCore a relays de Nostr y devuelve al localizador las respuestas del propietario. Móntalo en un teléfono Android, en un ordenador pequeño o en una placa ESP32-S3 independiente.",
    "b_og_alt": "Opera tu propio puente LibreTag: un nodo MeshCore y un pequeño programa.",
    "b_nav_what": "Qué hace", "b_nav_why": "Por qué", "b_nav_phone": "Teléfono", "b_nav_pc": "Ordenador", "b_nav_esp": "ESP32-S3",
    "b_nav_check": "Compruébalo", "b_nav_tell": "Avísanos", "b_nav_agents": "Agentes de IA",
    "b_back": "Volver a LibreTag",

    "b_h1": "Opera tu propio puente",
    "b_lede": "Un puente es un nodo de radio MeshCore y un pequeño programa, o una placa ESP32-S3 independiente que hace las dos cosas. Lleva los informes de LibreTag desde la malla a relays de Nostr y devuelve al localizador las confirmaciones y los comandos del propietario. Cualquiera puede operar uno, y cada puente nuevo significa menos inundaciones en la malla comunitaria.",
    "b_cta_phone": "Montarlo en un teléfono",
    "b_cta_pc": "Montarlo en un ordenador",
    "b_cta_esp": "ESP32-S3 independiente",
    "b_status": "Versiones actuales: puente Android 0.6.0, puente Python 0.7.0 (ambos en versión preliminar) y un firmware experimental independiente para ESP32-S3.",

    "b_what_h": "Qué hace un puente",
    "b_what_p": "Está entre la malla LoRa de MeshCore y los relays de Nostr en internet, y pasa el tráfico en los dos sentidos.",
    "b_what1_h": "Escucha en la malla",
    "b_what1_p": "Escucha en el canal <code>#libretag</code>. Los informes van cifrados para el propietario del localizador, así que el puente no puede leerlos. Publica cada uno en relays de Nostr, firmado con una clave aleatoria nueva.",
    "b_what2_h": "Devuelve las respuestas",
    "b_what2_p": "Cuando la app del propietario confirma un informe, el puente que lo oyó envía la confirmación de vuelta con cero saltos, así que ningún repetidor la reenvía. Para un localizador a uno o dos repetidores de distancia, responde por ese camino corto. Los comandos esperan en un buzón de Nostr y salen cuando el localizador escucha.",
    "b_what3_h": "Comprueba lo que envía",
    "b_what3_p": "Solo envía comandos firmados con la clave a la que apunta el propio informe del localizador, así que un desconocido no puede usar tu puente para hablar con el localizador de otra persona. Mantiene sus propios límites de tiempo de aire. Cuando varios puentes oyen el mismo informe, responde uno solo: antes de enviar, cada uno escucha un momento en el aire por si ya sale la misma respuesta.",

    "b_why_h": "Por qué operar uno",
    "b_why_p": "Casi todo el tiempo un localizador no envía nada que los repetidores transporten. Su informe es un saludo discreto de cero saltos que solo oyen las radios al alcance. Cuando hay un puente o el nodo del propietario al alcance, la confirmación vuelve por el mismo camino y el localizador vuelve a dormir. El localizador inunda la malla con un informe a través de los repetidores solo cuando nadie lo confirmó, y eso debe seguir siendo un recurso de reserva poco frecuente.",
    "b_why": [
        ("Menos inundaciones", "Cada puente es un sitio más donde un localizador recibe su respuesta sin inundar. Cuantos más puentes haya, menos tráfico ponen los localizadores en la malla comunitaria que comparte todo el mundo en MeshCore."),
        ("Los localizadores se pueden encontrar", "Por Nostr, la app solo oye un localizador donde algún puente lo oye. Un puente en tu ciudad significa que los localizadores de tu ciudad llegan a sus propietarios, estén donde estén."),
        ("Sin nada a lo que apuntarse", "No hay cuenta que crear. El puente no guarda las claves de ningún localizador y no descifra nada. Su única identidad es una clave de puente que se genera él mismo, usada para anunciarse en Nostr y para acordar con otros puentes quién envía."),
        ("Cualquiera puede operar uno", "Ninguna empresa opera los puentes. Se anuncian en Nostr, y la app dirige los comandos a los que oyeron a un localizador. Si tienes un nodo MeshCore y un teléfono u ordenador que se quede encendido, puedes añadir uno."),
    ],

    "b_need_h": "Elige una configuración",
    "b_need_p": "Las tres siguen las mismas reglas de puente. Un teléfono es más rápido de montar. En un ordenador el puente corre como servicio, vigila la radio y se reinicia tras un fallo. Una placa ESP32-S3 independiente no necesita ordenador anfitrión ni teléfono, y por ahora es experimental.",
    "b_need_phone_role": "Opción A",
    "b_need_phone_h": "Teléfono Android",
    "b_need_phone_p": "Un nodo MeshCore companion por Bluetooth, un teléfono Android que se quede encendido cerca, MeshCore Hub y la app Nostr bridge. La radio sigue en MeshCore Hub, así que puedes seguir chateando.",
    "b_need_pc_role": "Opción B",
    "b_need_pc_h": "Ordenador",
    "b_need_pc_p": "Un nodo MeshCore companion por USB y un ordenador que se quede encendido: una Raspberry Pi, un servidor doméstico o un Mac. El puente Python corre como un servicio que se reinicia solo.",
    "b_need_esp_role": "Opción C · Experimental",
    "b_need_esp_h": "ESP32-S3 independiente",
    "b_need_esp_p": "Una sola placa LoRa Heltec ESP32-S3 (V4.3 o V3 / Wireless Stick Lite V3) que ejecuta ZephCore directamente sobre Wi-Fi. No hace falta Raspberry Pi ni teléfono.",
    "b_need_btn": "Pasos",

    "b_fw_h": "Primero: el nodo companion",
    "b_fw_p": "Las opciones A y B necesitan un nodo MeshCore con firmware <b>companion</b>, no con firmware de repetidor. Para un teléfono, instala la versión companion Bluetooth (BLE) de tu placa. Para un ordenador, instala la versión companion USB. También puedes usar el rol companion de <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a> (MeshCore sobre Zephyr), en el que se basa el propio LibreTag. La opción C se salta este paso y graba directamente su propio firmware de puente ZephCore.",
    "b_fw_list": "<li>La forma más fácil de instalar MeshCore es el <a href=\"https://meshcore.io/flasher\" " + A + ">flasher web de MeshCore</a>, en un navegador compatible con Web Serial, como Chrome. Elige tu placa y el firmware companion (USB o BLE).</li>"
                 "<li>Ajusta la radio del nodo al preset que usa tu red local. En Eslovaquia y Hungría es 869,618&nbsp;MHz, 62,5&nbsp;kHz, SF7, CR5; Chequia usa 869,432&nbsp;MHz con los mismos SF7 / 62,5&nbsp;kHz / CR5. En otros lugares, pregunta a tu comunidad MeshCore local.</li>"
                 "<li>Dale al puente un nodo propio. El puente Python lee toda la cola de mensajes del nodo, así que no puede compartir nodo con el teléfono en el que chateas.</li>",

    "b_phone_h": "Opción A: un puente en un teléfono Android",
    "b_phone_p": "La app Nostr bridge habla con tu nodo a través de la <a href=\"https://github.com/jooray/meshcore-local-api\" " + A + ">Local API</a> de MeshCore Hub. MeshCore Hub es MeshCore Open con la Local API, un pequeño cambio sobre MeshCore Open, compilado a partir de <a href=\"https://github.com/zjs81/meshcore-open/pull/628\" " + A + ">un pull request a MeshCore Open</a>.",
    "b_phone_steps": "<li>Instala MeshCore Hub desde <a href=\"https://zapstore.dev/apps/today.cypherpunk.meshcorehub\" " + A + ">Zapstore</a>, que lo mantiene actualizado, o como APK desde <a href=\"https://github.com/jooray/meshcore-open/releases/latest\" " + A + ">GitHub</a>. Se instala junto a MeshCore Open, pero solo uno de los dos puede estar conectado a la radio a la vez.</li>"
                     "<li>En MeshCore Hub, conéctate a tu nodo companion y en Ajustes activa <i>Keep connected in the background</i>.</li>"
                     "<li>Descarga <code>nostrmesh-bridge-&lt;version&gt;.apk</code> de la <a href=\"" + REPO + "/releases/latest\" " + A + ">última versión de LibreTag</a> e instálalo. El SHA-256 de su certificado de firma es el mismo que el de la app LibreTag: <code class=\"fp\">" + CERT + "</code></li>"
                     "<li>Abre Nostr bridge y activa su interruptor. Cuando MeshCore Hub lo pida, permite el puente y deja que añada los canales que necesita.</li>"
                     "<li>Concede la exención de optimización de batería cuando el puente la pida. En Android 12 y posterior, permite también <i>Alarmas y recordatorios</i> (Ajustes &gt; Apps &gt; Acceso especial de apps), o los comandos programados a una hora pueden salir tarde.</li>"
                     "<li>En los ajustes del puente, rellena la región de inundación con los scopes que sirve este puente, el más estrecho primero y separados por comas, por ejemplo <code>sk-ke, sk</code>. Si lo dejas vacío, el puente usa el ajuste de la radio en MeshCore Hub.</li>",
    "b_phone_note": "Tras un reinicio o una actualización de la app, el puente vuelve a arrancar solo si estaba activado. Su pantalla muestra el estado de MeshCore Hub y de los relays, estadísticas y la actividad reciente.",

    "b_pc_h": "Opción B: un puente en un ordenador",
    "b_pc_p": "El puente Python, <code>nostrmesh</code>, funciona en Linux y macOS. Necesita <code>git</code> y <a href=\"https://docs.astral.sh/uv/\" " + A + ">uv</a>, y puede llegar al nodo de tres maneras:",
    "b_pc_adapters": "<li><b>companion_serial</b>: un nodo companion por USB. La opción más sencilla. Responde a los localizadores con cero saltos, pero no puede responder a lo largo de un camino, porque el companion no le dice el camino de lo que oyó. Sus inundaciones salen en el scope propio del nodo.</li>"
                     "<li><b>kiss</b>: un nodo con firmware de módem KISS. Entonces el puente ve cada paquete en bruto, puede responder a lo largo de un camino corto y define él mismo el scope de sus inundaciones.</li>"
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
    "b_pc_s6_p": "<code>host/deploy/</code> tiene dos plantillas; nada las instala por ti. La unidad de systemd reinicia el puente 30&nbsp;s después de un fallo y nunca se rinde. En Linux:",
    "b_pc_s6_mac": "En macOS, con launchd (no expande <code>~</code>, así que escribe la ruta completa):",
    "b_pc_adb_h": "A través de MeshCore Hub en un teléfono",
    "b_pc_adb_p": "Conecta el teléfono al ordenador y reenvía el puerto de la Local API. MeshCore Hub pregunta si permitir el puente y muestra una huella; <code>nostrmesh pairing</code> imprime la misma.",

    "b_esp_h": "Opción C: placa ESP32-S3 independiente (experimental)",
    "b_esp_p": "Esta opción experimental ejecuta el puente directamente en una placa LoRa ESP32-S3 + SX1262 con el rol <code>nostr_bridge</code> de <a href=\"https://github.com/liquidraver/ZephCore\" " + A + ">ZephCore</a>. No hace falta Raspberry Pi, servidor ni teléfono: alimenta la placa por USB y dale Wi-Fi.",
    "b_esp_facts": "<li><b>Placas compatibles.</b> Heltec WiFi LoRa 32 V4.3 (con 2&nbsp;MB de PSRAM), Heltec WiFi LoRa 32 V3 y Heltec Wireless Stick Lite V3.</li>"
                   "<li><b>Wi-Fi y Nostr directos.</b> Se conecta directamente a tu Wi-Fi y a relays de Nostr por <code>wss://</code>, sin anfitrión companion ni teléfono en medio.</li>"
                   "<li><b>Qué pasa por el puente.</b> <code>#libretag</code> (LT2 Quiet Mesh), <code>#roadstr</code> (<code>0x0150</code>) y <code>#nostr</code> (<code>dm4x.full</code>).</li>",
    "b_esp_s1_h": "Compila y graba el firmware",
    "b_esp_s1_p": "Compila la imagen <code>nostr_bridge</code> de ZephCore con <code>west</code> y grábala por USB. Usa el destino V4.3 para la placa con 2&nbsp;MB de PSRAM, o el destino V3 para Heltec WiFi LoRa 32 V3 y Wireless Stick Lite V3.",
    "b_esp_s2_h": "Configura Wi-Fi, preset y regiones por USB",
    "b_esp_s2_p": "Configura la placa una vez por el serie USB con <code>nostrmesh hw</code> desde <code>~/libre-tag/host</code>: busca redes Wi-Fi, guarda las credenciales de tu Wi-Fi, ajusta el preset de radio y las regiones de inundación, y luego revisa el estado en vivo. Después, desconéctala y aliméntala con cualquier cargador USB.",
    "b_esp_note": "Estado: experimental. Puede haber fallos y actualizaciones de firmware mientras madura este rol. Está previsto configurar por USB-OTG directamente desde la app Android de LibreTag, así que tampoco necesitarás un ordenador para la configuración inicial.",

    "b_check_h": "Comprueba que funciona",
    "b_check_p": "Cuando el puente arranca, su registro debería mostrar el nodo, los relays y el anuncio:",
    "b_check_list": "<li><b>La radio.</b> <code>companion ready, channels</code> con <code>#libretag</code> en la lista. Con la Local API ves en su lugar el preset y las regiones encontradas en el catálogo del nodo.</li>"
                    "<li><b>Los relays.</b> <code>connected wss://…</code> para cada uno.</li>"
                    "<li><b>El anuncio.</b> <code>announcement … accepted by N relay(s)</code>. Es un evento de Nostr (kind 38244) firmado con la clave del puente, con tus regiones y el estado de la radio. El puente lo envía al arrancar, cada hora y en cuanto la radio se cae o vuelve. La app lo lee para decirle a un propietario que el puente cercano a su localizador está desconectado, antes de dar una alarma.</li>"
                    "<li><b>Avisos que conviene leer.</b> <code>the node runs SF… but [airtime] says …</code> significa que la configuración no coincide con el preset del nodo. <code>radio down (…)</code> significa que el puente perdió el nodo. Sigue funcionando, lo dice en su anuncio e intenta recuperar el nodo.</li>",
    "b_check_status": "Cada hora el puente escribe un latido: lo que oyó y publicó, el tiempo de aire usado y el estado de la radio. Esto lo imprime y sale con 1 cuando tiene más de dos horas, así que un cron job puede avisarte:",
    "b_check_android": "En Android, la app del puente muestra lo mismo en su pantalla principal: estado de MeshCore Hub y de los relays, estadísticas y una lista de actividad. En una placa ESP32-S3 independiente, conéctala por USB y ejecuta <code>uv run nostrmesh hw status</code>.",

    "b_tell_h": "Avísanos de que operas uno",
    "b_tell_p": "Cuando tu puente funcione, avísanos. Queremos saber qué zonas cubre un puente y dónde aún falta uno, para poder decirle a la gente qué esperar y pedir ayuda donde la cobertura es escasa. Envía el npub del puente y el scope de región que sirve. Basta con la región; no envíes una dirección exacta.",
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
