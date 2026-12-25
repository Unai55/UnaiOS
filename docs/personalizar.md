# Personalizar UnaiOS

UnaiOS usa el escritorio KDE Plasma 6, el más configurable que existe, y le
añade una capa propia para que los cambios habituales estén a un clic (el
**Centro UnaiOS**) o a una orden (**`unai`**). Todo lo demás sigue ahí, en
Preferencias del sistema.

## Centro UnaiOS

Se abre desde el menú, con `unai centro` o la primera vez que inicias sesión.

| Sección | Qué encuentras |
| --- | --- |
| **Inicio** | El estado del equipo de un vistazo y accesos a lo más usado. |
| **Apariencia** | Tema claro u oscuro, color de acento, disposición del escritorio, fondo de pantalla y enlaces a cada detalle (iconos, cursores, tipografías, bordes de ventana, efectos, pantalla de acceso, animación de arranque, sonidos…). |
| **Aplicaciones** | La tienda (Discover), actualizaciones y permisos de las aplicaciones. |
| **Windows** | Abrir programas `.exe`, ajustes de compatibilidad y componentes. |
| **Rendimiento** | Modo de energía, memoria, disco, tiempo de arranque. |
| **Seguridad** | Cortafuegos, actualizaciones automáticas, estado del cifrado y del arranque seguro, carpetas cifradas. |
| **Sistema** | Datos del equipo y ajustes generales. |

## Disposición del escritorio

Seis repartos de paneles, para que el escritorio se parezca a lo que ya conoces.
Se cambian en **Apariencia → Disposición del escritorio** o con
`unai disposicion NOMBRE`:

| Nombre | Cómo es |
| --- | --- |
| `unaios` | Barra flotante con el menú y las aplicaciones centrados. Es la que viene puesta. |
| `windows11` | Barra de tareas inferior con los iconos centrados. |
| `windows` | Windows clásico: menú a la izquierda y ventanas con su nombre. |
| `macos` | Barra superior con menú global y dock centrado. |
| `ubuntu` | Barra superior y dock vertical a la izquierda. |
| `minimo` | Un dock pequeño que se esconde solo. |

Cambiar de disposición sustituye los paneles actuales (no toca tus archivos ni
tus aplicaciones). Después puedes seguir ajustándolos a mano: clic derecho
sobre un panel → *Entrar en modo de edición*.

## Tema, color y fondo

```bash
unai tema oscuro          # o: claro
unai acento               # muestra la paleta
unai acento violeta       # azul, violeta, turquesa, verde, ambar, naranja, rosa, rojo, grafito
unai acento azul          # vuelve al color original
unai acento '#FF8800'     # o cualquier color
unai fondo                # lista los fondos incluidos
unai fondo ~/Imágenes/mi-foto.jpg
```

El color de acento tiñe botones, enlaces, selecciones y los iconos de carpeta.
Los fondos incluidos (Alba, Brasa, Bosque y Grafito) tienen versión clara y
oscura, y cambian con el tema.

## La orden `unai`

```
unai                      resumen del sistema
unai actualizar           actualiza el sistema y las aplicaciones
unai instalar vlc gimp    instala aplicaciones
unai quitar vlc           las desinstala
unai buscar editor vídeo  busca en los repositorios y en Flathub
unai limpiar              libera espacio
unai energia rendimiento  ahorro | equilibrado | rendimiento
unai cortafuegos estado   activar | desactivar | estado
unai actualizaciones estado
unai arranque menu        muestra el menú de arranque 5 s (rapido lo oculta)
unai windows programa.exe abre un programa de Windows
unai ajustes              abre Preferencias del sistema
unai ayuda                todas las órdenes
```

Las órdenes se entienden también en inglés (`unai update`, `unai install`,
`unai theme dark`, `unai layout macos`…). Las que cambian el sistema piden tu
contraseña.

## Atajos de teclado

Vienen puestos los de Windows, además de los propios de KDE:

| Atajo | Acción |
| --- | --- |
| `Win` | Menú de aplicaciones |
| `Win+E` | Archivos |
| `Win+R` o `Alt+Espacio` | Buscar y ejecutar |
| `Win+I` | Preferencias del sistema |
| `Win+L` | Bloquear la sesión |
| `Win+D` | Mostrar el escritorio |
| `Win+flechas` | Ajustar la ventana a un lado o maximizarla |
| `Win+Tab` / `Alt+Tab` | Cambiar de ventana |
| `Ctrl+Mayús+Esc` | Monitor del sistema |
| `Win+Mayús+S` o `Impr Pant` | Captura de pantalla |
| `Win+.` | Emojis |
| `Ctrl+Alt+T` | Terminal |

Se cambian en *Preferencias del sistema → Teclado → Atajos*.

## Idioma

El idioma y los formatos (fecha, moneda, medidas) se cambian en *Preferencias
del sistema → Región e idioma*. El escritorio y las aplicaciones incluidas
están traducidos a decenas de idiomas; el Centro UnaiOS y `unai` hablan
español e inglés.

El menú de arranque y la petición de la contraseña del disco cifrado usan el
idioma del sistema (español, catalán, gallego, euskera, portugués, francés,
italiano, alemán o inglés). Si lo cambias, ponlos al día con:

```bash
sudo update-grub && sudo update-initramfs -u
```

## Todo lo demás

**Preferencias del sistema** (`unai ajustes`) tiene el resto: efectos y
animaciones de las ventanas, comportamiento del ratón y del panel táctil,
escritorios virtuales, reglas por ventana, pantallas, sonido, notificaciones,
aplicaciones predeterminadas, cuentas… Y desde *Apariencia → Obtener
novedades* se descargan temas, iconos, cursores y efectos hechos por la
comunidad.

Los *widgets* (reloj, tiempo, notas, monitor del sistema…) se añaden con clic
derecho sobre el escritorio o un panel → *Añadir elementos gráficos*.

## Cambiar los ajustes internos

Los valores de rendimiento y seguridad están en `/usr/lib/…` y no se editan
ahí: cada archivo indica en su cabecera dónde poner tu propia versión para que
las actualizaciones la respeten. Por ejemplo:

| Qué | Dónde está | Dónde poner tu cambio |
| --- | --- | --- |
| Parámetros del núcleo | `/usr/lib/sysctl.d/60-unaios-*.conf` | `/etc/sysctl.d/90-local.conf` |
| Memoria comprimida (zram) | `/usr/lib/systemd/zram-generator.conf.d/unaios.conf` | `/etc/systemd/zram-generator.conf` |
| Menú y parámetros de arranque | `/etc/default/grub.d/50-unaios.cfg` | `/etc/default/grub.d/90-local.cfg` y `sudo update-grub` |
| Módulos bloqueados | `/usr/lib/modprobe.d/unaios-seguridad.conf` | `/etc/modprobe.d/local.conf` |

Si lo que quieres es cambiar cómo *nace* el sistema (programas incluidos,
colores, logotipo, valores por defecto), eso se hace en las fuentes: mira
[compilar.md](compilar.md).
