# UnaiOS 1.0 «Alba»

Un sistema operativo completo para PC: moderno, rápido, seguro y que se deja
personalizar de arriba abajo. Se instala como cualquier otro sistema (solo o
junto a Windows), arranca en equipos BIOS y UEFI —también con arranque
seguro— y ejecuta programas de Linux y muchos de Windows.

UnaiOS está construido sobre **Debian 13** (núcleo Linux 6.12) con el
escritorio **KDE Plasma 6**, y añade su propia identidad, sus valores por
defecto y sus herramientas: el **Centro UnaiOS**, la orden **`unai`**, seis
disposiciones de escritorio, un instalador en español y un conjunto de ajustes
de rendimiento y seguridad ya aplicados.

## Empezar

```powershell
.\compilar.cmd      # crea out\unaios-<versión>-amd64.iso (la primera vez prepara el entorno)
.\probar.cmd        # abre la imagen en una máquina virtual, en una ventana
.\mirar.cmd         # enseña en directo las máquinas de las pruebas automáticas
.\grabar-usb.cmd H  # prepara la memoria USB de la unidad H: para arrancar con ella (la borra entera)
.\publicar.cmd      # publica una actualización para los sistemas ya instalados
```

La imagen no se distribuye ya hecha —ocupa más de 3 GB—: se compila con la
primera orden.

Para usarlo en un equipo real, graba la imagen en una memoria USB con
`grabar-usb.cmd` (o con Rufus, balenaEtcher o Ventoy), arranca el equipo desde
ella y pulsa **Instalar UnaiOS**. Guía completa:
[docs/instalar.md](docs/instalar.md).

Un sistema ya instalado no necesita una imagen nueva para ponerse al día:
recibe las novedades de Debian y las de UnaiOS como actualizaciones
([docs/actualizar.md](docs/actualizar.md)).

## Qué ofrece

| | |
| --- | --- |
| **Elegante** | Tema propio claro y oscuro, nueve colores de acento (o el que elijas), fondos, iconos Papirus, tipografía Inter, y la misma identidad desde el menú de arranque hasta la pantalla de acceso. |
| **A tu manera** | Seis disposiciones del escritorio —UnaiOS, Windows 11, Windows clásico, macOS, Ubuntu y mínima— que se cambian con un clic. Y debajo, todo KDE Plasma: paneles, widgets, efectos, atajos, reglas por ventana, temas de la comunidad. |
| **Intuitivo** | El Centro UnaiOS reúne lo importante en una ventana. Los atajos de Windows funcionan (`Win+E`, `Win+R`, `Win+L`…). La orden `unai` hace en una palabra lo que en otros sistemas son cinco. |
| **Rápido** | Memoria comprimida (zram), planificador de disco según el tipo de unidad, servicios bajo demanda, arranque silencioso sin esperas, BBR en red, y cierre ordenado del programa que agote la memoria. |
| **Seguro** | Cortafuegos activo, actualizaciones de seguridad automáticas, AppArmor, núcleo endurecido, `root` bloqueado, arranque seguro, cifrado completo del disco opcional (también con hibernación) y privacidad en redes wifi. |
| **Linux y Windows** | Decenas de miles de aplicaciones de Linux (repositorios de Debian y Flathub) desde una tienda gráfica, y los `.exe` de Windows se abren con doble clic gracias a Wine. Lee y escribe discos NTFS y exFAT y convive con Windows en el mismo equipo. |
| **Completo** | Navegador (Firefox con uBlock Origin), ofimática (LibreOffice), fotos, música, vídeo, PDF, capturas, escáner, impresoras sin controladores, copias de seguridad, conexión con el móvil (KDE Connect) y escritorio remoto. |

El escritorio y las aplicaciones vienen en español, catalán, euskera, gallego
e inglés, con sus correctores ortográficos; el escritorio está traducido
además a decenas de idiomas, que se eligen en el menú de arranque (doce de
ellos) o en Preferencias del sistema. El instalador y el menú de arranque
también hablan tu idioma; las herramientas propias (el Centro UnaiOS y `unai`)
están en español e inglés.

## Documentación

- [Probar e instalar](docs/instalar.md)
- [Actualizar](docs/actualizar.md) — cómo llegan las novedades y cómo se publican
- [Personalizar](docs/personalizar.md) — Centro UnaiOS, disposiciones, temas, `unai`, atajos
- [Programas de Windows](docs/windows.md) — qué funciona, qué no y alternativas
- [Seguridad y rendimiento](docs/seguridad-y-rendimiento.md) — qué viene ajustado y dónde
- [Compilar y modificar](docs/compilar.md) — cómo se construye y cómo cambiarlo
- [Cambios de cada versión](CAMBIOS.md)

## Qué es exactamente (y qué no)

UnaiOS es una **distribución de Linux**: no reescribe el núcleo ni el
escritorio, que son el trabajo de miles de personas durante décadas, sino que
los selecciona, configura, integra y completa para que el resultado sea un
sistema coherente y listo para usar. Lo propio de UnaiOS es lo que hay en este
repositorio: la identidad visual, el Centro UnaiOS y `unai`, las
disposiciones, la configuración del instalador, los ajustes del sistema y todo
el proceso de construcción y pruebas.

Dos límites que conviene conocer:

- **Programas de Windows**: funcionan muchos, no todos. Los juegos con
  anti-trampas a nivel de núcleo y algunas suites (Office reciente, Adobe) no
  funcionan con Wine. Detalles y alternativas en [docs/windows.md](docs/windows.md).
- **Actualizaciones**: el sistema base se actualiza desde los repositorios de
  Debian, con su mismo calendario de soporte. UnaiOS solo publica lo suyo
  —ajustes, temas y herramientas— en un repositorio pequeño y firmado.

## Qué está probado

UnaiOS se ha compilado y probado en **máquinas virtuales** (QEMU/KVM),
con el guion de pruebas de `tools/vm.py`. Todavía no se ha probado en equipos
reales.

Comprobado de principio a fin en máquina virtual:

- el arranque del medio en equipos BIOS y UEFI (también con arranque seguro),
  como disco óptico y como memoria USB, el menú de arranque en varios idiomas
  y la sesión en vivo;
- una memoria preparada copiando los archivos de la imagen a una partición
  FAT32, que es lo que hace `grabar-usb.cmd`: arranca en UEFI con arranque
  seguro y el instalador no la ofrece como disco de destino;
- las demás entradas del menú del medio: el **modo gráfico seguro** (en BIOS
  y en UEFI con arranque seguro), el modo a prueba de fallos, el arranque
  detallado y la carga del sistema en la memoria RAM;
- la instalación desde el modo gráfico seguro: el sistema instalado arranca
  igual, lo deja explicado y vuelve al modo normal siguiendo la guía;
- el modo gráfico seguro en los dos casos que en la versión 1.0 dejaban la
  pantalla en negro: un sistema que arranca en menos de ocho segundos (nueve
  arranques seguidos) y una máquina BIOS con tarjeta «std»;
- las **actualizaciones**: dar de alta el repositorio publicado en GitHub en
  un sistema instalado con la imagen 1.0, siguiendo la guía, y pasar así a la
  1.0.1; recibir después una versión posterior con «Actualizar», con un paso
  de un solo uso incluido; y que un sistema instalado con la imagen 1.0.1 ya
  trae el repositorio dado de alta y no tiene nada pendiente;
- de la versión 1.0.2, en la sesión en vivo de la imagen 1.0.1 (no en un
  sistema instalado, ni con una actualización de principio a fin): que el
  paquete se instala sobre la 1.0.1; que una instalación interrumpida, simulada,
  se repara sola; que «Actualizar» espera a otra instalación en marcha; que el
  repositorio ya no provoca el aviso de i386; y los dos avisos del escritorio,
  con sus botones, simulando una versión posterior;
- `publicar.cmd` contra un repositorio de git local: primera publicación,
  publicación sin cambios, rechazo de un cambio sin subir la versión y
  versión nueva;
- la instalación con *Borrar disco* en UEFI y en BIOS, sin cifrar y cifrada,
  y el primer arranque del sistema instalado;
- el disco cifrado con hibernación: una sola petición de contraseña en
  español, hibernar y volver con la sesión intacta;
- el particionado manual con el sistema cifrado y sin `/boot` aparte, en BIOS
  y en UEFI, que es el caso más delicado para el cargador de arranque;
- la pantalla de acceso: entrar, cambiar de consola, cerrar la sesión y
  volver a entrar, con las sesiones de Wayland y de X11;
- el Centro UnaiOS, la orden `unai` y las seis disposiciones del escritorio;
- la apertura de programas de Windows con doble clic (Wine);
- los módulos propios del instalador, con sus pruebas automáticas
  (`tools/pruebas/instalador.py`).

Sin probar todavía, y por tanto sin garantía:

- **equipos reales**: wifi y Bluetooth, tarjetas gráficas (sobre todo
  NVIDIA), portátiles (suspensión, brillo, batería, teclas especiales),
  impresoras y escáneres. Todo eso depende del núcleo y los controladores de
  Debian 13, que UnaiOS usa sin cambios;
- la instalación **junto a un Windows real**: el instalador y el cargador
  llevan la lógica para detectarlo y convivir con él, pero no se ha ejecutado
  contra un Windows de verdad. Haz antes una copia de seguridad;
- **otros programas de máquinas virtuales** (VMware, VirtualBox, Hyper-V): la
  imagen lleva las herramientas de invitado de VMware y de QEMU, pero las
  pruebas automáticas solo usan QEMU/KVM;
- programas de Windows concretos, más allá de que Wine arranca y abre los
  `.exe`;
- las **actualizaciones automáticas** de lo propio de UnaiOS: se ha
  comprobado en simulación que el sistema las acepta e instalaría, no una
  instalación desatendida real;
- `grabar-usb.cmd` contra una memoria real de principio a fin: se ha probado
  contra archivos y carpetas, y en una memoria real el borrado, la partición
  y el formato. El volcado directo (`-Imagen`) no se pudo completar en el
  equipo de desarrollo, porque Seguridad de Windows lo bloquea (lo explica
  [la guía](docs/instalar.md#preparar-la-memoria-usb)).

La primera instalación en un equipo real conviene hacerla en uno que no
guarde nada importante, o en un disco vacío.

## Licencias

**Lo que UnaiOS añade a Debian**, que es lo que hay en este repositorio
(ajustes, temas, herramientas, guiones de compilación y documentación), es
software libre. Copyright © 2026 Unai55. Se puede usar, copiar, cambiar y
redistribuir bajo los términos de la
[Licencia Pública General de GNU](LICENSE) publicada por la Free Software
Foundation, en su versión 3 o, a elección de cada cual, en cualquier versión
posterior (GPL-3.0-or-later). Quien redistribuya UnaiOS, tal cual o
modificado, tiene que hacerlo bajo esa misma licencia y ofrecer las fuentes.
Se distribuye con la esperanza de que sea útil, pero SIN NINGUNA GARANTÍA; los
detalles están en el texto de la licencia, que es el oficial, en inglés.

Los fondos de pantalla que genera `branding/generate.py` se publican bajo
CC-BY-SA-4.0, como indican sus metadatos.

**El sistema que se compila** incluye además software libre de Debian, KDE y
muchos otros proyectos, cada uno con su licencia (GPL, LGPL, MIT, MPL…), más
el firmware no libre que Debian distribuye para que funcionen tarjetas wifi y
gráficas. Quien redistribuya la imagen debe respetar esas licencias; las
fuentes de cada paquete están en los repositorios de Debian. Debian, KDE,
Plasma, Firefox, Windows y macOS son marcas de sus respectivos propietarios;
UnaiOS no está afiliado a ellos.
