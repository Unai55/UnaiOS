# Cambios

Lo que cambia en cada versión de UnaiOS. Los sistemas instalados reciben las
versiones nuevas como una actualización más ([cómo](docs/actualizar.md)).

## 1.0.4

**Corregido**

- **Los avisos aparecían a veces en la esquina superior izquierda de la
  pantalla, o pegados al borde de arriba**, en lugar de junto a la bandeja del
  sistema. Pasaba de vez en cuando —más si llegaban varios avisos seguidos— y
  solo en la sesión *Plasma (X11)*: la que se elige a mano en la pantalla de
  acceso y la del modo gráfico seguro. Es un fallo de Plasma 6.3 que sus
  autores no han corregido todavía
  ([499970](https://bugs.kde.org/show_bug.cgi?id=499970)): el aviso, nada más
  aparecer, pide sin querer una posición con un cero que no toca. UnaiOS añade
  un complemento del gestor de ventanas que lo devuelve a su sitio en el mismo
  instante. Si alguna vez estorba, se desactiva en *Preferencias del sistema →
  Gestión de ventanas → Guiones de KWin* («UnaiOS: avisos en su sitio»). La
  sesión Wayland, que es la predeterminada, no tenía el fallo.

La corrección empieza a funcionar al volver a entrar en la sesión (o al
reiniciar) después de instalar esta versión.

## 1.0.3

Sin cambios en el sistema: solo sube el número de versión. Se publica para
comprobar, con una versión de verdad, que el aviso de versión nueva llega a
los sistemas instalados.

## 1.0.2

**Nuevo**

- **Aviso de versión nueva.** Cuando el repositorio de UnaiOS publica una
  versión, el escritorio lo anuncia con una notificación que se queda en
  pantalla, con el botón *Actualizar ahora* (abre el Centro UnaiOS y la
  instala) y *Más tarde* (vuelve a avisar al día siguiente). El sistema
  pregunta al repositorio al poco de arrancar y cada tres horas; solo consulta,
  no instala nada. `/usr/lib/unaios/novedades --prueba` enseña el aviso sin
  que haya versión nueva.
- **Aviso de que el sistema se ha actualizado.** Después de pasar a una versión
  nueva de UnaiOS —también si la instalaron las actualizaciones automáticas—
  una notificación lo cuenta, con un enlace a esta lista de cambios.

**Corregido**

- **«Actualizar» se quedaba sin hacer nada si una instalación anterior se
  había cortado** (un apagón o un reinicio forzado mientras se instalaba
  algo). El gestor de paquetes se negaba a continuar con «se interrumpió la
  ejecución de dpkg» y había que arreglarlo a mano en una terminal. Ahora
  *Actualizar ahora*, `unai actualizar`, `unai instalar` y `unai quitar`
  terminan primero lo que hubiera quedado a medias.
- **«Actualizar» fallaba si coincidía con las actualizaciones automáticas.**
  Ahora espera a que terminen (hasta un cuarto de hora) y sigue.
- **El aviso «no admite la arquitectura i386»** que aparecía en cada
  `sudo apt update`. El repositorio de UnaiOS publica ahora también el índice
  de 32 bits que el sistema le pide. No hay que cambiar nada en los sistemas
  instalados.

Los avisos nuevos empiezan a funcionar en el primer arranque después de
instalar esta versión.

## 1.0.1

**Corregido**

- **Pantalla negra en el modo gráfico seguro, en equipos que arrancan muy
  rápido.** Con el modo gráfico seguro (`nomodeset`), si el sistema terminaba
  de arrancar en menos de ocho segundos, la pantalla de acceso no llegaba a
  aparecer. La animación de arranque dejaba la consola en modo gráfico y sin
  dueño, y en ese estado el núcleo ignora los cambios de consola que la
  pantalla de acceso necesita. Ahora un paso previo a la pantalla de acceso
  (`unaios-consola.service`) devuelve la consola a su estado normal.
- **Pantalla negra en el modo gráfico seguro, en máquinas virtuales con
  firmware BIOS y tarjeta «std» o Cirrus** (QEMU, virt-manager, Proxmox). El
  menú de arranque elegía ahí un modo de vídeo de 24 bits de color, que el
  servidor gráfico ya no admite. Ahora pide 32 bits.

**Nuevo**

- **Actualizaciones propias.** Lo que UnaiOS añade a Debian viaja ahora en dos
  paquetes, `unaios-sistema` y `unaios-fondos`, que se publican en un
  repositorio firmado. Un sistema instalado recibe las correcciones y mejoras
  de UnaiOS sin reinstalar, desde el Centro UnaiOS, Discover o
  `unai actualizar`, y también con las actualizaciones automáticas.
- `publicar.cmd` construye, firma y publica una actualización.
- La versión del sistema se escribe en un solo sitio (`distro/unaios.conf`) y
  de ahí pasa a la imagen, a los paquetes, al instalador y a las herramientas.

Los sistemas instalados con la imagen 1.0 tienen que
[dar de alta el repositorio](docs/actualizar.md#dar-de-alta-el-repositorio-en-un-sistema-instalado-con-la-imagen-10)
una vez para recibir esta versión y las siguientes.

## 1.0

Primera versión.
