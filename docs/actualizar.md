# Actualizar UnaiOS

Un sistema UnaiOS ya instalado se mantiene al día sin reinstalar nada. Las
novedades llegan de dos sitios, y las dos por el mismo camino (el gestor de
paquetes del sistema):

| De dónde | Qué trae |
| --- | --- |
| Repositorios de **Debian** | El núcleo, el escritorio, los programas y sus correcciones de seguridad. |
| Repositorio de **UnaiOS** | Lo propio de UnaiOS: los ajustes del arranque y de la pantalla de acceso, los temas, el Centro UnaiOS, la orden `unai`… Viaja en dos paquetes, `unaios-sistema` y `unaios-fondos`. |

La imagen ISO solo hace falta para instalar: un sistema instalado no la
vuelve a necesitar.

## Actualizar

Cualquiera de estas formas hace lo mismo:

- **Centro UnaiOS** → *Sistema* → *Actualizar ahora* (o la tarjeta *Actualiza
  el sistema* de la página de inicio).
- **Discover** (la tienda de aplicaciones) → *Actualizaciones*.
- En una terminal (Konsole): `unai actualizar`
- O a la manera de Debian: `sudo apt update && sudo apt full-upgrade`

Con las actualizaciones automáticas activadas —lo están de fábrica; se
cambian en *Centro UnaiOS → Seguridad*— el sistema instala además por su
cuenta, una vez al día, las correcciones de seguridad de Debian y las mejoras
de UnaiOS.

Para saber qué versión tienes: `unai --version`, o *Preferencias del sistema →
Acerca de este sistema*. Los cambios de cada versión están en
[CAMBIOS.md](../CAMBIOS.md).

### El aviso de versión nueva

Desde la versión 1.0.2, cuando sale una versión nueva de UnaiOS el escritorio
lo anuncia con una notificación que se queda en pantalla hasta que la
atiendes:

- **Actualizar ahora** abre el Centro UnaiOS y empieza la actualización (pide
  la contraseña, como siempre).
- **Más tarde** la cierra; vuelve a avisar al día siguiente.

El sistema pregunta al repositorio de UnaiOS al poco de arrancar y cada tres
horas. Solo consulta: no instala nada. Si las actualizaciones automáticas la
instalan antes de que pulses nada, otra notificación te cuenta después que el
sistema se ha actualizado. De las actualizaciones de Debian sigue avisando
Discover, en la bandeja del sistema.

Para ver cómo es el aviso sin esperar a una versión nueva:

```bash
/usr/lib/unaios/novedades --prueba
```

Para no recibirlo (las actualizaciones siguen llegando igual):

```bash
systemctl --user mask unaios-novedades.timer
```

### Si una actualización se quedó a medias

Si el equipo se apaga o se reinicia de golpe mientras se instalaba algo, el
gestor de paquetes se niega después a continuar, con el mensaje «se
interrumpió la ejecución de dpkg». Desde la versión 1.0.2, *Actualizar ahora*
y `unai actualizar` lo arreglan solos antes de seguir. En una versión
anterior, o si lo ves al usar `apt` a mano, se arregla con:

```bash
sudo dpkg --configure -a
```

y repitiendo después lo que estabas haciendo.

## Dar de alta el repositorio en un sistema instalado con la imagen 1.0

El repositorio de UnaiOS llegó con la versión 1.0.1. Los sistemas instalados
con la imagen 1.0 no lo conocen y hay que dárselo de alta una vez. Abre
Konsole y ejecuta estas cuatro órdenes, una detrás de otra:

```bash
sudo curl -fsSLo /usr/share/keyrings/unaios-archive-keyring.gpg https://unai55.github.io/UnaiOS/apt/unaios-archive-keyring.gpg
```

```bash
printf '%s\n' 'Types: deb' 'URIs: https://unai55.github.io/UnaiOS/apt' 'Suites: alba' 'Components: main' 'Signed-By: /usr/share/keyrings/unaios-archive-keyring.gpg' | sudo tee /etc/apt/sources.list.d/unaios.sources
```

```bash
sudo apt update
```

```bash
sudo apt install unaios-sistema
```

La primera descarga la clave con la que el sistema comprueba que las
actualizaciones vienen de UnaiOS; la segunda apunta el repositorio; las otras
dos instalan la versión actual. Tarda alrededor de un minuto, porque esa
primera vez actualiza el menú de arranque y regenera el disco de arranque
inicial. Al terminar, reinicia. Desde entonces las actualizaciones de UnaiOS
llegan con las demás.

Si quieres comprobar la clave antes de fiarte de ella,
`gpg --show-keys /usr/share/keyrings/unaios-archive-keyring.gpg` debe mostrar
esta huella:

```
09EC 68AA 11D6 46E4 5A5A  0D02 3197 9A8C 994C 4C10
```

## Qué toca una actualización y qué no

- **Tus ajustes no se tocan.** Lo que hayas cambiado en tu escritorio
  (paneles, tema, atajos, programas) vive en tu carpeta personal, y las
  actualizaciones no entran ahí.
- **Los archivos propios de UnaiOS se sustituyen por los nuevos**, sin
  preguntar. Si quieres cambiar uno de ellos para todo el equipo, no lo
  edites: pon tu cambio en un archivo aparte, que las actualizaciones
  respetan. [Personalizar](personalizar.md#cambiar-los-ajustes-internos)
  dice dónde va cada uno.
- **El arranque se regenera solo cuando hace falta**: si la actualización
  cambia el menú de arranque o la animación, el sistema los reconstruye; si
  no, no pierde el tiempo en ello.
- **La imagen ISO no cambia.** Para tener un medio de instalación con la
  última versión hay que compilarlo de nuevo ([Compilar](compilar.md)); lleva
  ya dentro la versión del momento y el repositorio dado de alta.

Para dejar de recibir las actualizaciones de UnaiOS (las de Debian siguen
llegando), añade la línea `Enabled: no` al archivo
`/etc/apt/sources.list.d/unaios.sources`. No lo borres: el sistema lo crearía
otra vez en el siguiente arranque.

## Publicar una actualización

Esta parte es para quien mantiene UnaiOS: quien tiene las fuentes y la clave
de firma.

1. Haz el cambio en las fuentes (`distro/config/includes.chroot`, `branding/`…).
2. Sube la versión en `distro/unaios.conf`: `UNAIOS_VERSION`, por ejemplo de
   `1.0.1` a `1.0.2`. Si han cambiado los fondos de pantalla, sube también
   `UNAIOS_FONDOS_VERSION`. Apunta el cambio en `CAMBIOS.md`.
3. Publica:

   ```powershell
   .\publicar.cmd
   ```

   Construye los dos paquetes, los añade firmados al repositorio y lo sube a
   GitHub (la rama `gh-pages` del proyecto, que GitHub Pages sirve como sitio
   web). Si la versión no ha subido y el contenido sí ha cambiado, se detiene
   y lo dice: los sistemas instalados no verían nada nuevo.
4. Sube también las fuentes, para que el proyecto y lo publicado digan lo
   mismo:

   ```powershell
   git add -A; git commit -m "UnaiOS 1.0.2: lo que cambia"; git push
   ```

En uno o dos minutos GitHub sirve la versión nueva. Cada sistema instalado la
recibe la próxima vez que se actualice, o solo si tiene las actualizaciones
automáticas.

`.\publicar.cmd -SinSubir` hace lo mismo sin subir nada: deja el repositorio
en `out\repositorio` para revisarlo. En Debian, sin Windows, lo equivalente es
`sudo bash tools/publicar-repo.sh CARPETA`, y después subir esa carpeta a la
rama `gh-pages`.

Antes de publicar conviene probar el cambio: `.\compilar.cmd -Rapido` y
`.\probar.cmd` dan una imagen de pruebas con él dentro.

### Si la actualización tiene que ejecutar algo

Un paquete solo cambia archivos. Cuando un cambio necesita además hacer algo
una vez en los sistemas ya instalados (activar un servicio, migrar un ajuste),
se añade un guion de un solo uso:
[distro/paquetes/LEEME.md](../distro/paquetes/LEEME.md#pasos-de-una-sola-vez)
explica cómo.

### La clave de firma

Los sistemas instalados solo aceptan las actualizaciones firmadas con la clave
de UnaiOS. Tiene dos partes:

| Parte | Dónde está | Qué hacer con ella |
| --- | --- | --- |
| Pública | `distro/config/includes.chroot/usr/share/keyrings/unaios-archive-keyring.gpg` | Va en las fuentes y en cada sistema. Se puede enseñar. |
| Privada | `.claves\unaios-repositorio.clave-privada.asc` | **No se sube a ningún sitio** (`.gitignore` la deja fuera de git). Guarda una copia fuera del equipo. |

La clave privada no tiene contraseña, porque se usa sin nadie delante. Quien
la consiga puede publicar actualizaciones que tus sistemas instalarán como
buenas: trátala como la contraseña de administrador de todos ellos.

Si se pierde, no se pueden firmar más actualizaciones con ella. Borra el
archivo de la parte pública, ejecuta `.\publicar.cmd` (crea una clave nueva y
publica con ella), sube las fuentes y, en cada sistema instalado, repite la
primera orden de [dar de alta el repositorio](#dar-de-alta-el-repositorio-en-un-sistema-instalado-con-la-imagen-10)
para que descargue la clave nueva.

### Si copias el proyecto a otra cuenta

El repositorio de actualizaciones va ligado a la cuenta de GitHub que lo
publica. En una copia del proyecto:

1. cambia `UNAIOS_WEB` y `UNAIOS_REPO_URL` en `distro/unaios.conf` por las
   direcciones de tu cuenta, y las de esta guía;
2. borra el archivo de la clave pública, para que `publicar.cmd` cree tu
   propia clave;
3. publica y, en GitHub, comprueba en *Settings → Pages* que el sitio se sirve
   desde la rama `gh-pages`, carpeta `/ (root)`.
