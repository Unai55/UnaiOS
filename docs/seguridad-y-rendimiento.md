# Seguridad y rendimiento: qué trae UnaiOS de serie

Nada de lo que sigue hay que activarlo: viene así. Cada ajuste está en un
archivo pequeño y comentado (se indica entre paréntesis) para que sea fácil
ver qué hace y cambiarlo.

## Seguridad

**Actualizaciones**
- Las correcciones de seguridad de Debian se instalan solas cada día
  (`unattended-upgrades`). Nunca reinician el equipo por su cuenta ni
  descargan en conexiones de uso medido.
  (`/etc/apt/apt.conf.d/51unaios-unattended-upgrades`)
- El firmware del equipo se actualiza desde la tienda de aplicaciones (`fwupd`).

**Red**
- Cortafuegos activo: se rechazan las conexiones entrantes y se permiten las
  salientes (`ufw`). Se gestiona en Centro UnaiOS → Seguridad o con
  `unai cortafuegos`.
- Privacidad en redes wifi: una dirección MAC distinta para cada red y
  direcciones IPv6 temporales, para que no se pueda seguir al equipo de una
  red a otra. (`/usr/lib/NetworkManager/conf.d/20-unaios.conf`)
- Sin servidor SSH ni otros servicios a la escucha.
- LLMNR desactivado (protocolo antiguo que se presta a suplantaciones).

**Sistema**
- La cuenta `root` está bloqueada: se administra con `sudo` y con las
  ventanas de autorización de PolicyKit, que piden tu contraseña.
- Aislamiento de aplicaciones con **AppArmor**, y aplicaciones de la tienda
  (Flatpak) en su propio entorno, con permisos que se pueden revisar.
- Núcleo endurecido sin coste apreciable: punteros y registro del núcleo
  ocultos a los programas, `ptrace` restringido, BPF sin privilegios
  desactivado, ASLR al máximo, protección de enlaces en carpetas compartidas…
  (`/usr/lib/sysctl.d/60-unaios-seguridad.conf`)
- Protocolos de red y sistemas de archivos obsoletos bloqueados.
  (`/usr/lib/modprobe.d/unaios-seguridad.conf`)
- Contraseñas de al menos 8 caracteres con dos tipos de carácter.

**Arranque y disco**
- Compatible con **arranque seguro** (Secure Boot): cargador y núcleo firmados.
- **Cifrado completo del disco** opcional en el instalador (LUKS2, Argon2id),
  también de la memoria de intercambio y de la sesión guardada al hibernar. La
  contraseña se pide una sola vez al arrancar.
- Carpetas cifradas para documentos concretos con *Plasma Vault*.

`unai` (sin argumentos) muestra el estado de todo esto en una pantalla.

## Rendimiento

**Arranque**
- Menú de arranque oculto (1 s; `Esc` o `Mayús` lo muestran) y arranque
  silencioso con animación propia.
- Los servicios arrancan en paralelo y bajo demanda (impresión, Bluetooth…);
  no se espera a la red para mostrar el escritorio.
- Imagen del sistema comprimida con *zstd*, que se descomprime muy rápido.
- `unai arranque` dice cuánto tardó el último arranque;
  `systemd-analyze blame` lo desglosa.

Como referencia, esto es lo que tardó UnaiOS 1.0 en arrancar en una máquina
virtual modesta —4 núcleos, 4 GB de memoria y el disco virtual guardado en un
disco duro USB—, desde que empieza a cargar el núcleo hasta que el sistema
termina de iniciarse (sin contar el firmware ni el menú de arranque):

| Situación | Tiempo |
| --- | --- |
| Sistema instalado | 9 s |
| Medio de instalación (sesión en vivo) | 12 s |

En esa misma máquina, copiar el sistema al disco durante la instalación llevó
algo más de 8 minutos. Son medidas de una máquina virtual, no una promesa: en
un equipo real dependen sobre todo del disco, y `unai arranque` te dice lo que
tarda el tuyo.

**Memoria**
- Memoria de intercambio comprimida en RAM (*zram*, zstd): el equipo aguanta
  más programas abiertos sin escribir en disco.
  (`/usr/lib/systemd/zram-generator.conf.d/unaios.conf`)
- Si la memoria se agota, *systemd-oomd* cierra el programa que la acapara
  antes de que el equipo deje de responder.
- El indexador de archivos solo indexa nombres, no contenidos.

**Disco**
- Planificador de E/S según el tipo de unidad: ninguno en NVMe, `mq-deadline`
  en SSD SATA, `BFQ` en discos mecánicos. (`/usr/lib/udev/rules.d/60-unaios-discos.rules`)
- TRIM semanal en SSD; `noatime` en los sistemas de archivos; compresión
  transparente si eliges Btrfs.
- Las escrituras se vuelcan pronto y en lotes pequeños: copiar archivos
  grandes a una memoria USB no congela el escritorio.
  (`/usr/lib/sysctl.d/60-unaios-rendimiento.conf`)

**Red y energía**
- Control de congestión BBR y TCP Fast Open.
- Perfiles de energía (ahorro, equilibrado, rendimiento) en la bandeja del
  sistema, en el Centro UnaiOS o con `unai energia`.
- Suspensión siempre disponible; hibernación si se eligió al instalar
  ([instalar.md](instalar.md#hibernación)).
- Gestión térmica en procesadores Intel (`thermald`).

**Juegos y programas exigentes**
- `vm.max_map_count` y límites de `inotify` ampliados (los piden muchos juegos
  y entornos de desarrollo), *GameMode*, controladores Vulkan y decodificación
  de vídeo por hardware.

**Apagado**
- Un servicio que no responde retiene el apagado 15 segundos como mucho, no
  minuto y medio. (`/usr/lib/systemd/system.conf.d/10-unaios.conf`)

## Privacidad

UnaiOS no envía datos de uso a nadie y no incluye telemetría. El navegador
(Firefox ESR) viene con la telemetría desactivada y con uBlock Origin.
