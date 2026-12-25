# Traducciones propias de UnaiOS

Los textos del Centro UnaiOS y de la orden `unai` están junto a su código
(`unaios/en.py`). Aquí están los de dos piezas que no son de UnaiOS pero a las
que les faltaba traducción o la traían con erratas.

## `arranque/` — menú de arranque

El GRUB de Debian 13 no trae traducidas las entradas que escribe
`update-grub` («Advanced options for…», «recovery mode»…): salían en inglés
en cualquier idioma. Cada archivo `LL.po` las aporta para un idioma, junto con
los dos rótulos del tema (cuenta atrás y ayuda de teclas) y los dos textos del
arranque con el disco cifrado: la petición de la contraseña y el aviso al
volver de la hibernación.

- `tools/catalogos.py` los compila al construir la imagen y los instala como
  `/usr/share/locale/LL@unaios/LC_MESSAGES/grub.mo`.
- `/etc/default/grub.d/50-unaios.cfg` pone `LL@unaios` al frente de la lista de
  idiomas, así que estos textos tienen preferencia y todo lo demás sigue
  saliendo del catálogo de GRUB.
- `/etc/initramfs-tools/hooks/unaios-cifrado` usa esos mismos catálogos cada
  vez que se genera el initramfs: sustituye, solo en la copia que va dentro de
  él, el «Please unlock disk luks-…» de cryptsetup por la frase traducida. Si
  el guion de cryptsetup cambia y ya no trae ese texto, no toca nada.
- Para añadir un idioma: copia `es.po` con el código nuevo (por ejemplo
  `nl.po`), traduce cada `msgstr` y ejecuta
  `python3 tools/catalogos.py --comprobar`.

## `instalador/` — instalador gráfico (Calamares)

`reglas.json` describe qué se arregla en las traducciones de Calamares:

- `correcciones`: erratas concretas (el botón «%Regresar» de la confirmación,
  que debía llevar `&`; un resumen que decía «partición de 1 Mio» fuera cual
  fuera el tamaño porque a la traducción le faltaba el `%`; una etiqueta sin
  cerrar que dejaba en negrita el resto del texto…). Cada una indica el texto
  original en inglés y la traducción buena; si el texto tiene formas de plural,
  la traducción es una lista con una forma por elemento;
- `completar`: idiomas a medio traducir, a los que cada texto que falta se les
  pone del idioma más cercano en vez de dejarlo en inglés (al español de México
  le falta más de la mitad: se completa con el español general);
- `teclados`: la pantalla del teclado enseña los nombres de modelos y
  distribuciones en inglés («Spanish», «Generic 105-key PC») porque Calamares
  no trae su traducción. Se genera con las del propio X.org (paquete
  `xkb-data`) para todos los idiomas del instalador que X.org traduce; aquí se
  indican los que, por no tener traducción propia, la toman de otro (el
  euskera, del español).

`tools/instalador-idiomas.py` aplica las reglas sobre las traducciones
originales, que `tools/build-iso.sh` descarga de las fuentes de Calamares que
publica Debian (la dirección y su huella SHA-256 están en `reglas.json`), y deja
el resultado en `/usr/share/calamares/lang`, donde el instalador mira antes que
en las suyas. Si la versión de Calamares de la imagen no es la de `reglas.json`,
se descartan y el instalador usa las originales.

Para buscar erratas de este tipo en un idioma (marcadores `%1`, `%2`… que no
coinciden con los del original):

    python3 tools/instalador-idiomas.py --revisar CARPETA_LANG de fr it_IT

Las traducciones de Calamares son obra de sus autores y traductores y se
distribuyen bajo la licencia GPL-3.0-or-later; las de los nombres de teclado
son de X.org (xkeyboard-config, licencia MIT).
