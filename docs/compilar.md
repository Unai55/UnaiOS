# Compilar y modificar UnaiOS

UnaiOS se construye con [live-build](https://live-team.pages.debian.net/live-manual/),
la herramienta oficial con la que Debian fabrica sus imágenes en vivo. El
resultado es un único archivo, `out\unaios-<versión>-amd64.iso`, que arranca en
equipos BIOS y UEFI (también con arranque seguro) y contiene el sistema en
vivo y el instalador.

## En Windows

```powershell
.\compilar.cmd
```

La primera vez el guion:

1. crea el **entorno de compilación**: una distro WSL2 aislada llamada
   `UnaiOS-Builder`, a partir de la imagen oficial de Debian 13 (se descarga de
   Docker Hub y se comprueba su suma SHA-256). Su disco vive en
   `.builder\wsl`, dentro de la carpeta del proyecto: no toca otras distros
   WSL ni la unidad `C:`;
2. instala en él las herramientas (live-build, QEMU, etc.) desde los
   repositorios de Debian;
3. compila la imagen y la copia a `out\`, junto a su suma SHA-256.

Durante la compilación se descargan los paquetes del sistema de los
repositorios de Debian, la lista de aplicaciones de Flathub y, una sola vez,
las fuentes de Calamares que publica Debian (de ahí salen las traducciones del
instalador que UnaiOS corrige; se comprueba su huella SHA-256).

Opciones:

| Orden | Qué hace |
| --- | --- |
| `.\compilar.cmd` | Imagen definitiva (compresión máxima, fondos en 4K). |
| `.\compilar.cmd -Rapido` | Imagen de pruebas: se comprime mucho menos y tarda menos. |
| `.\compilar.cmd -Limpio` | Descarta la caché de paquetes y lo descarga todo de nuevo. |
| `.\compilar.cmd -Comprobar` | No compila: verifica que todos los paquetes existen en Debian. |
| `.\compilar.cmd -SoloPreparar` | Deja listo el árbol de live-build sin compilar. |

Requisitos: Windows 10/11 con WSL2 (`wsl --install`), unos 30 GB libres en la
unidad del proyecto y conexión a Internet (la primera compilación descarga
unos 2 GB de paquetes; las siguientes los reutilizan).

> **Tiempo.** La compilación instala más de 2000 paquetes. Para que no dependa
> de la velocidad del disco, durante esa fase se desactivan las esperas de
> sincronización (`fsync`) con *libeatmydata*; aun así, en un disco mecánico o
> USB todo va más despacio que en un SSD.

> **Avisos que se pueden ignorar** en el registro de la compilación:
>
> - `SSL connection failed … certificate verify failed`, un par de veces hacia
>   el final. live-build usa un sistema mínimo auxiliar para empaquetar la
>   imagen y, al terminar, intenta actualizar en él las listas de paquetes por
>   HTTPS; ese sistema auxiliar no lleva certificados y se descarta después.
>   La imagen sí los lleva y no se ve afectada.
> - `cryptsetup: WARNING: Couldn't determine root device`: al generar el
>   arranque dentro de la imagen aún no hay ningún disco de destino.
> - `ld.so: object '…libeatmydata.so' … wrong ELF class`: los programas de 32
>   bits no usan el atajo de escritura descrito arriba.

Para eliminar por completo el entorno de compilación:

```powershell
wsl --unregister UnaiOS-Builder
```

y borra la carpeta `.builder`.

## En Debian 13 (sin Windows)

```bash
sudo bash tools/provision-builder.sh     # instala las herramientas
sudo bash tools/build-iso.sh             # o con --rapido
sudo bash tools/build-iso.sh --solo-paquetes   # solo los paquetes de actualización
```

`build-iso.sh` trabaja en `/build/unaios` (se cambia con `UNAIOS_WORK`); tiene
que ser un sistema de archivos de Linux.

## Probar la imagen

```powershell
.\probar.cmd
```

Abre la imagen en una máquina virtual (QEMU/KVM) dentro de una ventana. Más
detalles en [instalar.md](instalar.md#probar-sin-instalar-nada).

Para pruebas automáticas, `tools/vm.py` maneja máquinas virtuales sin ventana
desde la terminal del entorno de compilación:

```bash
python3 tools/vm.py iniciar demo --iso out/unaios-1.0.2-amd64.iso --firmware uefi
python3 tools/vm.py esperar demo                      # hasta que el sistema responde
python3 tools/vm.py captura demo /tmp/pantalla.png    # captura de pantalla
python3 tools/vm.py invitado demo -- unai estado      # ejecuta una orden dentro
python3 tools/vm.py clic demo 640 400                 # ratón
python3 tools/vm.py texto demo "hola"                 # teclado
python3 tools/vm.py apagar demo
```

`iniciar` admite además `--firmware bios|uefi|seguro`, `--bus virtio|sata|nvme`
(cómo ve la máquina su disco), `--grafica virtio|std`, `--memoria`,
`--nucleos`, `--sin-red` y `--extra "…"` para pasar opciones propias a QEMU.
Para probar la hibernación hace falta `--grafica std`: con la gráfica virtio
las máquinas virtuales no vuelven bien de ella.

Esas máquinas no tienen ventana. Para verlas trabajar, desde Windows:

```powershell
.\mirar.cmd                    # sigue a la máquina de pruebas que esté en marcha
.\mirar.cmd -Maquina demo      # o a una concreta
```

Abre un visor con la pantalla de la máquina en directo. Solo mira —no envía
teclado ni ratón— y cerrarlo no afecta a la prueba. (Dentro del entorno de
compilación es `python3 tools/vm.py mirar`.)

Los módulos propios del instalador (cifrado, cargador de arranque,
hibernación, registro, cierre del disco) tienen además sus propias pruebas,
que trabajan con volúmenes cifrados de verdad creados sobre archivos
temporales, sin tocar ningún disco:

```bash
sudo python3 tools/pruebas/instalador.py
```

## Cómo está organizado

```
compilar.cmd / probar.cmd      puntos de entrada en Windows (y mirar.cmd, el
                               visor de las pruebas automáticas)
grabar-usb.cmd                 prepara una memoria USB con la imagen compilada
publicar.cmd                   publica una actualización para los sistemas instalados
CAMBIOS.md                     qué cambia en cada versión
branding/                      logotipo e iconos (SVG) y generate.py, que dibuja
                               fondos, tema de arranque, animación e imágenes
distro/
  unaios.conf                  nombre, versión, base y réplicas
  auto/config                  opciones de live-build
  config/package-lists/        qué programas incluye el sistema
  config/hooks/normal/         pasos que se ejecutan al construir la imagen
  config/bootloaders/          menú de arranque del medio de instalación
  config/includes.chroot/      archivos propios de UnaiOS, tal como quedan
                               en el sistema (/etc, /usr…)
  traducciones/                textos del menú de arranque y correcciones a
                               las traducciones del instalador (ver su LEEME.md)
  paquetes/                    los paquetes con los que lo propio de UnaiOS llega
                               a los sistemas ya instalados (ver su LEEME.md)
tools/                         guiones de compilación y pruebas
docs/                          esta documentación
out/                           imagen compilada y repositorio de actualizaciones
                               listo para subir (no se versiona)
.claves/                       clave privada con la que se firman las
                               actualizaciones (no se versiona ni se sube)
```

Dentro de `config/includes.chroot` está todo lo que hace que UnaiOS sea UnaiOS:

| Ruta | Contenido |
| --- | --- |
| `usr/lib/python3/dist-packages/unaios/` | El Centro UnaiOS (`hub.py`), la orden `unai` (`cli.py`), la lógica común (`sistema.py`), los programas de Windows (`windows.py`) y los textos en inglés (`en.py`). |
| `usr/lib/unaios/unaios-admin` | Las únicas tareas que se ejecutan como administrador (actualizar, instalar, cortafuegos…), siempre a través de PolicyKit. |
| `usr/share/plasma/look-and-feel/` | Los temas globales claro y oscuro. |
| `usr/share/plasma/layout-templates/` | Las seis disposiciones del escritorio. |
| `usr/lib/sysctl.d/`, `usr/lib/udev/rules.d/`, `usr/lib/systemd/` | Ajustes de rendimiento y seguridad. |
| `etc/calamares/`, `usr/lib/calamares/modules/` | El instalador: pasos, aspecto y los tres módulos propios (`unaios-prepare` adapta el sistema al equipo: cargador, cifrado, hibernación; `unaios-finalize` remata el arranque UEFI y el reloj; `unaios-cerrar` suelta el disco al terminar). |
| `etc/default/grub.d/`, `etc/grub.d/`, `usr/share/grub/themes/unaios/` | El menú de arranque: ajustes, entradas propias y tema. |
| `etc/initramfs-tools/hooks/unaios-cifrado` | La petición de la contraseña del disco cifrado, en el idioma del sistema. |
| `usr/lib/systemd/system/sddm.service.d/10-unaios.conf` | Protege la pantalla de acceso de una carrera al cambiar de consola que, a veces, devolvía a ella nada más entrar, y la hace esperar a que la consola esté lista (el propio archivo lo explica). |
| `usr/lib/unaios/consola-lista`, `unaios-consola.service` | Devuelven la consola a su estado normal si la animación de arranque la deja a medias, lo que pasa en el modo gráfico seguro cuando el equipo arranca muy rápido; sin eso la pantalla de acceso no llegaba a aparecer. |
| `usr/share/unaios/apt/`, `usr/lib/tmpfiles.d/unaios-repositorio.conf`, `usr/share/keyrings/unaios-archive-keyring.gpg` | El repositorio de actualizaciones de UnaiOS: su dirección, el alta en cada sistema y la clave pública con la que se comprueban. |
| `etc/xdg/`, `etc/skel/` | Valores por defecto del escritorio para los usuarios nuevos. |

## Cambios habituales

**Añadir o quitar programas.** Edita las listas de `distro/config/package-lists/`
(un paquete de Debian por línea) y vuelve a compilar. `.\compilar.cmd -Comprobar`
avisa de nombres mal escritos sin tener que esperar a la compilación.

**Cambiar el nombre, la versión o la base.** `distro/unaios.conf`. La versión
se escribe solo ahí: la compilación la lleva a la imagen, a los paquetes, al
instalador y a las herramientas.

**Que un cambio llegue a los sistemas ya instalados.** Sube `UNAIOS_VERSION`
y ejecuta `.\publicar.cmd`: lo explica
[actualizar.md](actualizar.md#publicar-una-actualización).

**Cambiar colores, logotipo o fondos.** El logotipo está en `branding/logo.svg`
y la paleta al principio de `branding/generate.py`; todo lo demás (fondos,
tema de GRUB, animación de arranque, imágenes del instalador, esquemas de
color) se genera a partir de ahí en cada compilación.

**Cambiar los valores por defecto del escritorio.** Los archivos de
`config/includes.chroot/etc/xdg/` son la configuración inicial de KDE para
todos los usuarios; el reparto de paneles está en `layout-templates/`.

**Traducir.** Los textos propios están en español en el código y en inglés en
`unaios/en.py`. `python3 tools/textos.py` comprueba que no falta ninguno. Los
del menú de arranque y las correcciones al instalador están en
`distro/traducciones/` ([cómo funcionan](../distro/traducciones/LEEME.md)).

**Ejecutar algo al construir la imagen.** Añade un guion a
`distro/config/hooks/normal/` con el nombre `NNNN-nombre.hook.chroot`; se
ejecutan por orden dentro del sistema a medio construir.
