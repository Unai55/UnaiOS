# Cambios

Lo que cambia en cada versión de UnaiOS. Los sistemas instalados reciben las
versiones nuevas como una actualización más ([cómo](docs/actualizar.md)).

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
