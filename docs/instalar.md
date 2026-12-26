# Probar e instalar UnaiOS

La imagen `out\unaios-<versión>-amd64.iso` sirve para las dos cosas: arranca un
sistema **en vivo** (no toca el disco del equipo) y desde él se puede lanzar
el **instalador**.

## Requisitos del equipo

|  | Mínimo | Recomendado |
| --- | --- | --- |
| Procesador | x86-64 (Intel o AMD de 64 bits) | 4 núcleos |
| Memoria | 2 GB | 8 GB |
| Disco | 25 GB | SSD de 64 GB o más |
| Firmware | BIOS o UEFI | UEFI (el arranque seguro puede quedarse activado) |

## Probar sin instalar nada

### En una ventana, desde Windows

```powershell
.\probar.cmd
```

Abre la imagen en una máquina virtual. Tiene un disco virtual propio de 40 GB
(solo ocupa lo que se usa), así que también puedes recorrer el instalador
completo: al reiniciar, la máquina arranca ya el sistema instalado.

| Orden | Qué hace |
| --- | --- |
| `.\probar.cmd` | Arranca la imagen (o el sistema instalado, si ya lo instalaste). |
| `.\probar.cmd -Live` | Arranca la imagen aunque el disco virtual ya tenga UnaiOS. |
| `.\probar.cmd -DiscoNuevo` | Vacía el disco virtual y empieza de cero. |
| `.\probar.cmd -Firmware bios` | Simula un equipo antiguo (BIOS). |
| `.\probar.cmd -Firmware seguro` | UEFI con arranque seguro activado. |
| `.\probar.cmd -Memoria 8192 -Nucleos 8` | Más memoria y procesadores para la máquina. |
| `.\probar.cmd -Grafica std` | Tarjeta gráfica clásica en lugar de la virtual (hace falta para probar la hibernación). |
| `.\probar.cmd -Maquina otra` | Otra máquina, con su propio disco virtual. |

`.\probar.cmd -?` las explica todas.

La ventana se abre a 1280×800 y la pantalla de UnaiOS se adapta a ella:
agrándala o maximízala y el escritorio la sigue. `Ctrl+Alt+G` libera el ratón
y `Ctrl+Alt+F` alterna la pantalla completa. La máquina virtual no tiene
aceleración 3D, así que las animaciones del escritorio van menos fluidas que
en un equipo real.

### En VMware, VirtualBox o Hyper-V

La imagen se abre también con otros programas de máquinas virtuales: crea una
máquina de tipo «Debian (64 bits)» y elige la imagen como unidad óptica. Como
punto de partida:

| Ajuste | Valor |
| --- | --- |
| Memoria | 8 GB si el equipo tiene 16 o más; 4 GB como mínimo |
| Procesadores | 4 (2 como mínimo) |
| Disco | 60 GB que crezca según se use (30 GB como mínimo), guardado en un SSD |
| Pantalla | Aceleración 3D activada |
| Red | NAT |

- No cambies el firmware de la máquina (BIOS o UEFI) después de instalar: el
  sistema dejaría de arrancar.
- UnaiOS trae ya las herramientas de invitado de VMware (`open-vm-tools`) y de
  QEMU/SPICE, así que no hay que instalar nada más dentro.
- Si la imagen se ve mal o el escritorio no arranca, elige la sesión
  *Plasma (X11)* en la pantalla de acceso, o desactiva la aceleración 3D.
- En un Windows con Hyper-V o WSL2 activos, VMware funciona a través del
  hipervisor de Windows: va más despacio y ocupa desde el primer momento toda
  la memoria asignada a la máquina, la use o no. No le des más de la que
  necesite.

Estas combinaciones no forman parte de las pruebas automáticas, que usan
QEMU/KVM.

### En un equipo real

1. Prepara una memoria USB de 4 GB o más (mira [Preparar la memoria
   USB](#preparar-la-memoria-usb)).
2. Arranca el equipo desde la memoria (normalmente con `F12`, `F8`, `F2` o
   `Esc` al encender).
3. En el menú elige **Iniciar UnaiOS (probar o instalar)**. Si no ves imagen,
   prueba el [**modo gráfico seguro**](#modo-gráfico-seguro). El idioma y el
   teclado se cambian en ese mismo menú.

En el sistema en vivo el usuario se llama `live` y su contraseña es `live`.

### Preparar la memoria USB

Desde la carpeta del proyecto, en Windows:

```powershell
.\grabar-usb.cmd               # enseña las memorias conectadas, sin tocar nada
.\grabar-usb.cmd H             # prepara la memoria de la unidad H: (la borra entera)
.\grabar-usb.cmd H -SinBorrar  # añade UnaiOS a la memoria H: sin borrar lo que tiene
.\grabar-usb.cmd H -Imagen     # vuelca la imagen tal cual (para equipos BIOS antiguos)
```

| Forma | Qué hace | Dónde arranca | Permiso de administrador |
| --- | --- | --- | --- |
| *(sin más)* | **Borra la memoria**, la deja con una partición FAT32 y copia dentro los archivos de la imagen. | Equipos UEFI, también con arranque seguro. | Sí |
| `-SinBorrar` | Copia los archivos a una memoria que ya tiene formato FAT32 (casi todas vienen así) y conserva lo que haya. Se niega si la memoria ya lleva otro sistema de arranque. | Equipos UEFI, también con arranque seguro. | No |
| `-Imagen` | **Borra la memoria** y vuelca en ella la imagen sector a sector (lo que otros programas llaman «modo DD»). | Equipos UEFI y BIOS. | Sí |

En todos los casos el guion enseña antes qué memoria es y qué contiene, y al
terminar la relee para comprobar que la copia es exacta. Solo admite memorias
USB de hasta 256 GB: nunca el disco de Windows ni los discos externos grandes.
Cuando borra, pide confirmación, y Windows pide permiso de administrador: si el
aviso no aparece, búscalo en la barra de tareas (un escudo que parpadea).

Con las dos primeras formas la memoria sigue siendo una memoria normal: se
abre desde Windows y, cuando ya no quieras UnaiOS en ella, basta con borrar
sus carpetas (`boot`, `EFI`, `live`, `.disk`) y los archivos sueltos que copió.

Con `-Imagen` (y con el «modo DD» de otros programas) Windows deja de entender
el contenido y puede proponer formatearla: cancela mientras la uses para
UnaiOS. Para recuperarla como memoria normal, abre *Administración de discos*
(clic derecho en el botón Inicio), elimina sus volúmenes y crea uno nuevo.

**Si Windows no deja escribir («acceso denegado»).** Con el *acceso controlado
a carpetas* activado (Seguridad de Windows → Protección antivirus y contra
amenazas → Protección contra ransomware), Windows impide que los programas que
no conoce escriban directamente en un disco. Eso para a `-Imagen` (PowerShell
está entre los bloqueados) y puede parar también a otros programas de
grabación; las otras dos formas de este guion no lo necesitan. Si quieres el
volcado directo, permite el programa en esa misma pantalla («Permitir que una
aplicación acceda…») o usa otro equipo.

También sirven [Rufus](https://rufus.ie), [balenaEtcher](https://etcher.balena.io)
o una memoria preparada con [Ventoy](https://www.ventoy.net). Rufus pregunta
cómo escribir la imagen: el «modo Imagen DD» es el equivalente a `-Imagen`.

### Modo gráfico seguro

Es la segunda entrada del menú del medio (tecla `s`). Arranca sin el
controlador de la tarjeta gráfica y dibuja en la pantalla básica que deja
preparada el firmware: es la salida para los equipos en los que el arranque
normal se queda en negro. A cambio el escritorio va sin aceleración —las
animaciones y el vídeo, más lentos— y usa la sesión X11 en lugar de Wayland.

Si instalas UnaiOS desde este modo, el sistema instalado arranca también así;
de lo contrario se quedaría en negro igual que el medio. Para volver al
arranque normal cuando el equipo tenga un controlador que funcione (por
ejemplo, tras una actualización), abre
`/etc/default/grub.d/55-unaios-instalacion.cfg`, borra la línea que añade
`nomodeset`, ejecuta `sudo update-grub` y reinicia. La pantalla de acceso
recuerda la última sesión usada, que era la de X11: para volver a Wayland,
elige *Plasma (Wayland)* en «Sesión de escritorio», abajo a la izquierda,
antes de escribir la contraseña. Solo hay que hacerlo una vez.

El **modo a prueba de fallos** (*Más opciones* en el menú del medio) es este
mismo modo con dos precauciones más para equipos difíciles: desactiva el
controlador avanzado de interrupciones y la animación de arranque.

## Instalar

En el escritorio en vivo abre **Instalar UnaiOS** (icono del escritorio o del
menú). El instalador pregunta, por este orden:

1. **Idioma.** El del instalador y el que tendrá el sistema.
2. **Zona horaria.**
3. **Teclado.** Hay un cuadro para probarlo; el cambio se aplica al momento,
   también al resto del escritorio en vivo.
4. **Disco.**
   - *Borrar disco*: usa el disco entero. Es la opción sencilla.
   - *Instalar junto a otro sistema*: encoge una partición (por ejemplo la de
     Windows) y usa el hueco. El menú de arranque ofrecerá los dos sistemas.
   - *Reemplazar una partición* o
     [*particionado manual*](#particionado-manual), para quien quiera
     decidirlo todo.

   Aquí se elige también el **sistema de archivos** (ext4 por defecto; Btrfs,
   XFS y F2FS disponibles), si se quiere partición de **intercambio** (no hace
   falta: UnaiOS usa memoria comprimida; elige *Con «swap» (y con
   hibernación)* si quieres [hibernar](#hibernación)) y el **cifrado del
   disco**.
5. **Usuario y contraseña.** La cuenta de administrador (`root`) queda
   bloqueada; las tareas de administración piden tu contraseña.
6. **Resumen.** Hasta que no pulses *Instalar* no se escribe nada en el disco.

La copia tarda entre 5 y 15 minutos según el disco. Al terminar, el
instalador suelta el disco (si lo cifraste, queda cerrado con su contraseña):
reinicia y retira la memoria USB.

El registro de la instalación se guarda en el sistema instalado, en
`/var/log/unaios-instalacion.log` (solo lo puede leer el administrador).

### Cifrado del disco

Marca **Cifrar sistema** y escribe una contraseña. Todo el sistema y tus
datos quedan cifrados con LUKS2 (Argon2id); al arrancar se pide esa contraseña
una sola vez, en el idioma del sistema. Solo queda sin cifrar una partición
pequeña (`/boot`, 1 GB) con el núcleo, que es lo que permite pedir la
contraseña con el teclado correcto y una pantalla legible.

Si eliges además una partición de intercambio, también se cifra: sin
hibernación se abre sola con una llave guardada dentro del sistema cifrado;
con hibernación la abre la misma contraseña del arranque.

Si pierdes la contraseña no hay forma de recuperar los datos. Para cambiarla,
`lsblk -f` muestra las particiones cifradas (tipo `crypto_LUKS`); ejecuta en
cada una `sudo cryptsetup luksChangeKey /dev/…` y ponles la misma. (Si
particionaste a mano y no creaste una partición `/boot` aparte, la orden es
otra: mira [Particionado manual](#particionado-manual).)

### Hibernación

Hibernar guarda la sesión en el disco y apaga el equipo del todo; al
encenderlo vuelve todo como estaba. Necesita una partición de intercambio tan
grande como la memoria: en el paso del disco elige *Con «swap» (y con
hibernación)*. Con particionado manual sirve cualquier partición de
intercambio que sea al menos tan grande como la memoria.

Funciona también con el disco cifrado: la contraseña del arranque abre a la
vez el sistema y la sesión guardada, que queda cifrada como todo lo demás.

El instalador la deja desactivada —y «Hibernar» no aparece en el menú de
apagado— cuando sabe que no va a funcionar bien:

- con el **arranque seguro** activado: el núcleo no permite hibernar en ese
  modo;
- en una **máquina virtual con gráfica virtio**, que no vuelve bien de la
  hibernación (en `probar.cmd`, usa `-Grafica std`);
- con particionado manual, si el sistema está cifrado y el intercambio no (o
  al revés), o si no hay una partición `/boot` sin cifrar.

Para activarla más adelante en un equipo **sin cifrar** que tenga una
partición de intercambio de ese tamaño (`lsblk -f` dice cuál es y su UUID):

```bash
echo "RESUME=UUID=el-uuid-de-la-partición" | sudo tee /etc/initramfs-tools/conf.d/resume
sudo rm -f /etc/systemd/sleep.conf.d/50-unaios-hibernacion.conf
sudo update-initramfs -u
```

y reinicia. Con el disco cifrado hay que cambiar además cómo se abren los
volúmenes al arrancar, y un error ahí deja el equipo sin arrancar: es mejor
elegirlo al instalar.

### Particionado manual

Para decidir cada partición. Lo imprescindible depende del equipo:

| Equipo | Particiones necesarias |
| --- | --- |
| UEFI | La partición del sistema EFI (FAT32, 512 MB o más, montada en `/boot/efi`, con el indicador `arranque`) y una partición para `/`. Si el disco ya tiene partición EFI —la de Windows, por ejemplo— úsala **sin formatearla**. |
| BIOS, tabla MBR | Una partición para `/`. |
| BIOS, tabla GPT | Una partición de 8 MB sin formato con el indicador `arranque BIOS` y otra para `/`. |

Si la partición EFI tiene menos de 512 MB —la que crea Windows suele ser de
100 MB— el instalador muestra el aviso *Recomendación de partición del
sistema EFI*. Puedes aceptarlo y seguir: UnaiOS ocupa en ella menos de 10 MB.

En los equipos BIOS, el desplegable *Instalar gestor de arranque en* trae ya
elegido el disco del sistema: déjalo como está. Solo si arrancas UnaiOS desde
el cargador de otro sistema tiene sentido elegir *No instalar el gestor de
arranque*.

**Con cifrado.** Marca *Cifrar* al crear la partición de `/` y crea además
una partición **`/boot` sin cifrar** (ext4, 1 GB). Es el mismo reparto que usa
*Borrar disco* y el más cómodo: la contraseña se pide una sola vez, en tu
idioma y con tu teclado. En `/boot` solo están el núcleo y el cargador, nunca
tus datos.

Si no creas `/boot` aparte, queda dentro del disco cifrado. El sistema
arranca igual, pero con estas diferencias:

- La contraseña la pide el cargador de arranque (GRUB) nada más encender, en
  inglés (`Enter passphrase for…`), **con el teclado en distribución
  estadounidense** y sin mostrar nada mientras se escribe. Las letras sin
  acento y los números están en el mismo sitio que en un teclado español; los
  signos, la `ñ` y la `ç`, no. Por eso conviene una contraseña larga hecha
  solo de letras y números.
- Tarda entre 15 y 20 segundos en comprobarla y admite un solo intento: si
  falla aparece `grub rescue>` (en equipos UEFI, `grub>`); `Ctrl+Alt+Supr`
  reinicia para probar de nuevo.
- No se vuelve a pedir durante el arranque: el sistema guarda, dentro del
  propio disco cifrado, una llave para abrirlo la segunda vez.
- La hibernación queda desactivada.
- **Para cambiar la contraseña** usa
  `sudo cryptsetup luksChangeKey --pbkdf pbkdf2 /dev/…`. Sin `--pbkdf pbkdf2`
  la contraseña nueva se guarda con Argon2, que GRUB no entiende, y el equipo
  deja de arrancar. Tiene arreglo: arranca con el medio de instalación y
  ejecuta `sudo cryptsetup luksConvertKey --pbkdf pbkdf2 /dev/…`.
- En equipos BIOS el instalador coloca un pequeño envoltorio en
  `/usr/sbin/grub-install` (el original pasa a llamarse
  `grub-install.distrib`), para que el cargador lleve siempre lo necesario
  para abrir el disco, también cuando una actualización lo reinstale. Si
  algún día dejas de necesitarlo:
  `sudo rm /usr/sbin/grub-install` y después
  `sudo dpkg-divert --local --rename --remove /usr/sbin/grub-install`.

### Junto a Windows

- Antes de instalar, en Windows: desactiva el **inicio rápido** (Panel de
  control → Opciones de energía → Elegir el comportamiento de los botones) y,
  si usas BitLocker, ten a mano la clave de recuperación.
- UnaiOS detecta Windows y lo añade al menú de arranque. Como hay dos
  sistemas, el menú se muestra unos segundos en cada arranque.
- El reloj del equipo se deja en hora local, como espera Windows, para que
  los dos sistemas marquen la misma hora.
- La partición UEFI se comparte: UnaiOS solo escribe en su propia carpeta
  (`EFI\unaios`) y no toca el cargador de Windows.

### Arranque seguro (Secure Boot)

No hace falta desactivarlo. UnaiOS arranca con el cargador firmado de Debian
(shim + GRUB) y el núcleo firmado de Debian. Lo único que se pierde con él es
la [hibernación](#hibernación).

## Después de instalar

- La primera vez se abre el **Centro UnaiOS**, que da un repaso rápido al
  sistema. Está siempre en el menú y en `unai centro`.
- Actualiza: `unai actualizar` (o la tienda de aplicaciones, Discover). Trae
  lo nuevo de Debian y también lo de UnaiOS: [Actualizar](actualizar.md).
- Las correcciones de seguridad se instalan solas a partir de entonces.

## Si algo no va

| Síntoma | Qué probar |
| --- | --- |
| Pantalla negra al arrancar el medio | Entrada [**modo gráfico seguro**](#modo-gráfico-seguro) del menú. |
| Pantalla negra al arrancar el sistema ya instalado (tras cambiar de tarjeta gráfica, por ejemplo) | Al encender pulsa `Esc` hasta que aparezca el menú de arranque; con la primera entrada marcada pulsa `e`, añade ` nomodeset` al final de la línea que empieza por `linux` y pulsa `F10`. Vale para ese arranque: es el mismo [modo gráfico seguro](#modo-gráfico-seguro) del medio. |
| El equipo no arranca desde la memoria USB | Revisa el orden de arranque en el firmware. Si el equipo es antiguo (BIOS, o UEFI en modo «Legacy/CSM»), la memoria tiene que estar hecha con `-Imagen` o en «modo DD»: mira [Preparar la memoria USB](#preparar-la-memoria-usb). |
| Al preparar la memoria, Windows responde «acceso denegado» | Es el *acceso controlado a carpetas* de Seguridad de Windows: mira [Preparar la memoria USB](#preparar-la-memoria-usb). |
| El medio de instalación se queda en la pantalla de acceso y pide contraseña | Es `live` (usuario `live`). Lo normal es que entre solo al escritorio; si no lo hace, el escritorio no ha podido arrancar: elige abajo a la izquierda la sesión *Plasma (X11)* o reinicia con la entrada **modo gráfico seguro**. |
| No aparece la wifi | Conecta por cable y ejecuta `unai actualizar`; algunos adaptadores necesitan firmware más reciente. |
| Tras instalar junto a Windows arranca Windows directamente | En el firmware (UEFI), pon «UnaiOS» el primero en el orden de arranque. |
| Quiero ver los mensajes del arranque | Menú del medio → *Más opciones* → *Arranque detallado*; en el sistema instalado, pulsa `Esc` durante la animación. |
| Los avisos del escritorio salen en el centro de la pantalla, unos encima de otros | Se ha visto en la sesión *Plasma (X11)* cuando la pantalla se desactiva y se vuelve a activar (al desconectarla y conectarla, por ejemplo): el escritorio se queda sin saber en qué pantalla está. Es un fallo de Plasma 6.3 ([481736](https://bugs.kde.org/show_bug.cgi?id=481736)). Cierra la sesión y vuelve a entrar, o ejecuta `systemctl --user restart plasma-plasmashell.service` en una terminal. |
| No aparece «Hibernar» en el menú de apagado | Mira [Hibernación](#hibernación): hace falta una partición de intercambio del tamaño de la memoria y el arranque seguro desactivado. |
| Al encender aparece `Enter passphrase for…` y no acepta la contraseña | Es el cargador de un disco cifrado sin `/boot` aparte: escribe con el teclado como si fuera estadounidense y espera unos 20 segundos. Detalles en [Particionado manual](#particionado-manual). |
| Tras escribir esa contraseña aparece `grub rescue>` o `grub>` | No era correcta (o alguna tecla no está donde crees): `Ctrl+Alt+Supr` y prueba otra vez. |
| El instalador se detiene con un error | El detalle está en `/root/.cache/calamares/session.log` del sistema en vivo (`sudo less …`); tras una instalación completa, en `/var/log/unaios-instalacion.log`. |

### Detalles conocidos

- En el resumen del instalador, el modelo y la distribución del teclado
  aparecen con su nombre en inglés («Generic 105-key PC», «Spanish»). Es solo
  el texto: el teclado elegido es el que se instala.
- En equipos BIOS, al pasar del particionado manual a la página siguiente
  aparece siempre un aviso sobre el arranque en modo BIOS. Es informativo: con
  una tabla MBR no hay que hacer nada.
- Con el arranque seguro activado, el menú de arranque se dibuja con la letra
  básica del cargador y no con la de UnaiOS: en ese modo el cargador firmado
  no admite tipos de letra que no lleve dentro. Solo cambia el aspecto.
