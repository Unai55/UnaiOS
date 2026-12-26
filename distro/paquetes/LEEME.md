# Paquetes propios de UnaiOS

Lo que UnaiOS añade a Debian (ajustes, temas, herramientas) viaja en dos
paquetes, para que un sistema ya instalado reciba los cambios como una
actualización más, sin reinstalar:

| Paquete | Contenido |
| --- | --- |
| `unaios-sistema` | Todo lo propio del sistema instalado, salvo los fondos |
| `unaios-fondos` | Los fondos de pantalla (pesan más y cambian poco) |

Los dos se construyen a partir del mismo árbol de archivos que se copia a la
imagen: lo escrito a mano en `distro/config/includes.chroot` más lo que genera
`branding/generate.py`. No hay que mantener dos copias de nada.

## Qué no va en los paquetes

- Lo que solo sirve en el medio de instalación (el instalador y sus ajustes):
  la lista es `ARCHIVOS_DEL_MEDIO`, en el módulo `unaios-prepare` del
  instalador, que es quien lo retira del sistema instalado.
- Las rutas de [`excluir.txt`](excluir.txt): archivos que pertenecen a un
  paquete de Debian o que cada equipo cambia por su cuenta.

## Versiones

Están en [`distro/unaios.conf`](../unaios.conf). `unaios-sistema` lleva la
versión del sistema, `UNAIOS_VERSION`; `unaios-fondos` tiene la suya,
`UNAIOS_FONDOS_VERSION`, que solo se sube cuando cambian los fondos. Para
publicar un cambio hay que **subir la versión**; si no, los sistemas
instalados no ven nada nuevo (y `publicar.cmd` se niega a publicar un
contenido distinto con la misma versión).

La imagen y el repositorio tienen que llevar lo mismo bajo el mismo número: no
cambies las fuentes sin subir la versión entre compilar una imagen y publicar.

Lo que identifica a un paquete es su contenido (sus datos de control y las
sumas de sus archivos), no el `.deb` byte a byte, que cambia con las fechas.
Volver a construir sin tocar nada da el mismo contenido, también en otro
equipo o en otro disco: el tamaño instalado se calcula a partir de los
archivos, no midiendo el disco. La única excepción posible son los archivos
generados (fondos, temas): si una versión nueva de las bibliotecas de Debian
los dibujara con algún byte distinto, `publicar.cmd` avisaría de que esa
versión «ya está publicada con otro contenido»; basta con subir la versión
del paquete que nombra el aviso.

## Pasos de una sola vez

Un paquete solo cambia archivos. Si una actualización necesita además ejecutar
algo una única vez en los sistemas ya instalados (activar un servicio, migrar
un ajuste…), se añade un guion de `sh` en
`distro/config/includes.chroot/usr/lib/unaios/actualizaciones/`, con un nombre
que empiece por un número (`010-loquesea.sh`). El paquete lo ejecuta como root
la primera vez que se instala esa versión y lo apunta en
`/var/lib/unaios/actualizaciones-hechas` para no repetirlo. En la imagen se dan
por hechos: lo mismo debe estar ya en los ganchos de `distro/config/hooks`.

## Guiones

- `tools/build-deb.sh` construye los paquetes (`build-iso.sh --solo-paquetes`
  lo llama con el árbol de archivos ya montado).
- `tools/repo-clave.sh` crea la clave de firma la primera vez y comprueba que
  la parte pública de las fuentes es la suya.
- `tools/build-repo.sh` monta y firma el repositorio APT.
- `tools/publicar-repo.sh` encadena los tres dentro del entorno de compilación.
- `publicar.cmd` (en la raíz) lo lanza desde Windows y sube el resultado a
  GitHub Pages.

La guía para quien usa el sistema está en [docs/actualizar.md](../../docs/actualizar.md).
