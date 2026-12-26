"""English translation of the UnaiOS tools (the source strings are Spanish).

«tools/textos.py» checks that this file covers every string in the code.
"""

EN = {
    # ── unai (terminal) ──────────────────────────────────────────────────────
    "no se ha podido completar la operación.": "the operation could not be completed.",
    "Núcleo": "Kernel",
    "Tema": "Theme",
    "acento": "accent",
    "personalizado": "custom",
    "disposición": "layout",
    "Energía": "Power",
    "%s libres de %s": "%s free of %s",
    "Memoria": "Memory",
    "%s guardados en %s": "%s stored in %s",
    "preparada (%s), aún sin usar": "ready (%s), not used yet",
    "Memoria comprimida": "Compressed memory",
    "Disco del sistema": "System disk",
    "Último arranque": "Last boot",
    "Cortafuegos": "Firewall",
    "activo": "on",
    "desactivado": "off",
    "no instalado": "not installed",
    "Actualizaciones automáticas": "Automatic updates",
    "activas": "on",
    "desactivadas": "off",
    "Aislamiento de aplicaciones": "Application confinement",
    "Arranque seguro": "Secure Boot",
    "equipo sin UEFI": "no UEFI on this computer",
    "Disco cifrado": "Encrypted disk",
    "no": "no",
    "sí": "yes",
    "Escribe «unai ayuda» para ver todo lo que puedes hacer.": "Type “unai help” to see everything you can do.",
    "Miniaturas antiguas borradas: %s": "Old thumbnails removed: %s",
    "indica qué quieres instalar, por ejemplo: unai instalar vlc":
        "say what to install, for example: unai install vlc",
    "¿No aparece? Búscala con «unai buscar %s» o en la tienda de aplicaciones (Discover).":
        "Not found? Try “unai search %s” or look in the app store (Discover).",
    "indica qué quieres desinstalar, por ejemplo: unai quitar vlc":
        "say what to remove, for example: unai remove vlc",
    "indica qué buscar, por ejemplo: unai buscar editor de vídeo":
        "say what to look for, for example: unai search video editor",
    "Paquetes del sistema": "System packages",
    "… y %d más. Afina la búsqueda para verlos.": "… and %d more. Narrow the search to see them.",
    "Sin resultados. Si acabas de instalar el sistema, ejecuta antes «unai actualizar».":
        "No results. If you have just installed the system, run “unai update” first.",
    "Tienda de aplicaciones (Flathub)": "App store (Flathub)",
    "Sin resultados (hace falta conexión a Internet).": "No results (an Internet connection is needed).",
    "Tema actual: %s": "Current theme: %s",
    "Cámbialo con: unai tema oscuro | claro": "Change it with: unai theme dark | light",
    "Tema %s aplicado.": "Theme “%s” applied.",
    "Color de acento actual: %s": "Current accent colour: %s",
    "Cámbialo con: unai acento NOMBRE  (o un color como #FF8800)":
        "Change it with: unai accent NAME  (or a colour such as #FF8800)",
    "Color de acento aplicado.": "Accent colour applied.",
    "Cámbiala con: unai disposicion NOMBRE  (sustituye los paneles actuales)":
        "Change it with: unai layout NAME  (replaces the current panels)",
    "Disposición aplicada.": "Layout applied.",
    "Cámbialo con: unai fondo NOMBRE  (o la ruta de una imagen)":
        "Change it with: unai wallpaper NAME  (or the path to an image)",
    "Fondo de pantalla cambiado.": "Wallpaper changed.",
    "este equipo no ofrece perfiles de energía.": "this computer offers no power profiles.",
    "Cámbialo con: unai energia ahorro | equilibrado | rendimiento":
        "Change it with: unai power power-saver | balanced | performance",
    "este equipo no admite el perfil «%s».": "this computer does not support the “%s” profile.",
    "Perfil de energía: %s.": "Power profile: %s.",
    "usa: activar, desactivar o estado.": "use: on, off or status.",
    "Último arranque: %s": "Last boot: %s",
    "unai arranque menu     muestra el menú de arranque durante 5 segundos":
        "unai boot menu    shows the boot menu for 5 seconds",
    "unai arranque rapido   arranca directamente (pulsa Esc o Mayús para ver el menú)":
        "unai boot fast    boots straight away (hold Esc or Shift to see the menu)",
    "Compatibilidad con Windows": "Windows compatibility",
    "no instalada": "not installed",
    "Carpeta de Windows": "Windows folder",
    "se creará al abrir el primer programa": "created when you open your first program",
    "unai windows PROGRAMA.exe   abre un programa o instalador de Windows":
        "unai windows PROGRAM.exe   opens a Windows program or installer",
    "unai windows configurar     ajustes de compatibilidad (winecfg)":
        "unai windows configure     compatibility settings (winecfg)",
    "unai windows componentes    instala .NET, Visual C++, tipografías… (winetricks)":
        "unai windows components    installs .NET, Visual C++, fonts… (winetricks)",
    "no se ha podido abrir el Centro UnaiOS.": "UnaiOS Hub could not be opened.",
    "resumen del sistema: seguridad, memoria, disco y arranque": "system summary: security, memory, disk and boot",
    "ficha del equipo con el logotipo de UnaiOS": "computer details with the UnaiOS logo",
    "actualiza el sistema y las aplicaciones": "updates the system and the apps",
    "libera espacio: paquetes sin uso, cachés y registros antiguos":
        "frees space: unused packages, caches and old logs",
    "instala aplicaciones": "installs apps",
    "desinstala aplicaciones": "removes apps",
    "busca aplicaciones en el sistema y en la tienda": "searches for apps in the system and the store",
    "cambia entre el aspecto oscuro y el claro": "switches between the dark and the light look",
    "color de acento: un nombre de la paleta o #RRGGBB": "accent colour: a palette name or #RRGGBB",
    "escritorio al estilo UnaiOS, Windows, macOS, Ubuntu…": "desktop in the style of UnaiOS, Windows, macOS, Ubuntu…",
    "fondo de pantalla": "wallpaper",
    "ahorro, equilibrado o rendimiento": "power-saver, balanced or performance",
    "protección frente a conexiones entrantes": "protection against incoming connections",
    "actualizaciones automáticas de seguridad": "automatic security updates",
    "tiempo de arranque y menú de inicio": "boot time and boot menu",
    "abre programas de Windows y ajusta su compatibilidad": "opens Windows programs and tunes their compatibility",
    "abre el Centro UnaiOS": "opens UnaiOS Hub",
    "abre Preferencias del sistema": "opens System Settings",
    "versión de UnaiOS": "UnaiOS version",
    "UnaiOS desde el terminal": "UnaiOS from the terminal",
    "Uso: unai ORDEN [opciones]": "Usage: unai COMMAND [options]",
    "Las órdenes también se entienden en inglés: update, install, theme, layout…":
        "Commands are shown in Spanish and also work in English: update, install, theme, layout…",
    "no conozco la orden «%s». Escribe «unai ayuda».": "unknown command “%s”. Type “unai help”.",

    # ── Centro UnaiOS: listas ────────────────────────────────────────────────
    "Navegador": "Browser",
    "Música": "Music",
    "Vídeo": "Video",
    "Juegos": "Games",
    "Chat": "Chat",
    "Mensajería": "Messaging",
    "Programación": "Coding",
    "Grabación y directos": "Recording and streaming",
    "Retoque de fotos": "Photo editing",
    "Edición de vídeo": "Video editing",
    "Correo": "Mail",
    "Más programas de Windows": "More Windows programs",
    "Abrir el menú de aplicaciones": "Open the application menu",
    "Explorador de archivos": "File manager",
    "Mostrar el escritorio": "Show the desktop",
    "Bloquear la pantalla": "Lock the screen",
    "Buscar y ejecutar": "Search and run",
    "Preferencias del sistema": "System Settings",
    "Historial del portapapeles": "Clipboard history",
    "Emojis": "Emojis",
    "Recortar la pantalla": "Screen snip",
    "Acoplar la ventana a un lado": "Snap the window to a side",
    "Monitor del sistema": "System monitor",
    "Cambiar de ventana": "Switch windows",
    "Azul": "Blue",
    "Violeta": "Violet",
    "Turquesa": "Teal",
    "Verde": "Green",
    "Ámbar": "Amber",
    "Naranja": "Orange",
    "Rosa": "Pink",
    "Rojo": "Red",
    "Grafito": "Graphite",

    # ── Centro UnaiOS: tareas ────────────────────────────────────────────────
    "En marcha… no apagues el equipo.": "Working… do not turn the computer off.",
    "Cerrar": "Close",
    "Terminado correctamente.": "Finished successfully.",
    "No se ha concedido el permiso de administrador: no se ha cambiado nada.":
        "Administrator permission was not granted: nothing has been changed.",
    "Ha terminado con errores (código %d). Revisa los mensajes.": "Finished with errors (code %d). Check the messages.",

    # ── Inicio ───────────────────────────────────────────────────────────────
    "Inicio": "Home",
    "Hola, %s": "Hello, %s",
    "Te damos la bienvenida": "Welcome",
    "Esto es %s. Todo lo importante está a un clic.": "This is %s. Everything that matters is one click away.",
    "Estás probando UnaiOS sin tocar tu disco": "You are trying UnaiOS without touching your disk",
    "Explóralo con calma. Cuando quieras quedártelo, instálalo: tarda unos minutos y puede convivir con Windows.":
        "Take your time exploring. When you want to keep it, install it: it takes a few minutes and can live alongside Windows.",
    "Instalar UnaiOS": "Install UnaiOS",
    "De un vistazo": "At a glance",
    "Empieza por aquí": "Start here",
    "Dale tu estilo": "Make it yours",
    "Tema claro u oscuro, colores, fondo y disposición del escritorio":
        "Light or dark theme, colours, wallpaper and desktop layout",
    "Instala tus aplicaciones": "Install your apps",
    "Miles de aplicaciones gratuitas en la tienda": "Thousands of free apps in the store",
    "Abre tus .exe con un doble clic": "Open your .exe files with a double click",
    "Usa programas de Windows": "Use Windows programs",
    "Actualiza el sistema": "Update the system",
    "Ponlo al día con un solo botón": "Bring it up to date with one button",
    "Acelera y ahorra": "Speed up and save",
    "Modo de energía, memoria y tiempo de arranque": "Power mode, memory and boot time",
    "Pantallas, sonido, red, teclado y mucho más": "Displays, sound, network, keyboard and much more",
    "Todas las preferencias": "All settings",
    "Cortafuegos activo": "Firewall on",
    "Cortafuegos desactivado": "Firewall off",
    "Actualizaciones de seguridad automáticas": "Automatic security updates",
    "Actualizaciones automáticas desactivadas": "Automatic updates off",
    "Disco: %s libres de %s": "Disk: %s free of %s",
    "Memoria: %s libres de %s": "Memory: %s free of %s",

    # ── Apariencia ───────────────────────────────────────────────────────────
    "Apariencia": "Appearance",
    "Haz tuyo el escritorio. Cada cambio se aplica al momento.":
        "Make the desktop yours. Every change is applied at once.",
    "Descansa la vista y luce en pantallas OLED": "Easy on the eyes and great on OLED screens",
    "Oscuro": "Dark",
    "Claro": "Light",
    "Luminoso y nítido para trabajar de día": "Bright and crisp for daytime work",
    "Tema aplicado": "Theme applied",
    "Color de acento": "Accent colour",
    "El color de los botones, los enlaces y lo que seleccionas.":
        "The colour of buttons, links and whatever you select.",
    "Color de acento aplicado": "Accent colour applied",
    "Más colores…": "More colours…",
    "Disposición del escritorio": "Desktop layout",
    "¿Vienes de Windows, de macOS o de otro Linux? Coloca las barras como te resulte familiar. Al cambiarla se sustituyen los paneles actuales.":
        "Coming from Windows, macOS or another Linux? Arrange the bars the way you know. Changing it replaces the current panels.",
    "Fondo de pantalla": "Wallpaper",
    "Fondo de pantalla cambiado": "Wallpaper changed",
    "Elegir una imagen…": "Choose an image…",
    "Más fondos y presentaciones…": "More wallpapers and slideshows…",
    "Cada detalle del escritorio se puede cambiar.": "Every detail of the desktop can be changed.",
    "Personalización completa": "Full customisation",
    "Temas globales": "Global themes",
    "Iconos": "Icons",
    "Cursores": "Cursors",
    "Tipografías": "Fonts",
    "Estilo de las aplicaciones": "Application style",
    "Estilo de Plasma": "Plasma style",
    "Bordes de las ventanas": "Window decorations",
    "Efectos y animaciones": "Effects and animations",
    "Pantalla de carga": "Splash screen",
    "Pantalla de acceso": "Login screen",
    "Animación de arranque": "Boot animation",
    "Sonidos del sistema": "System sounds",
    "Luz nocturna": "Night light",
    "Escritorios virtuales": "Virtual desktops",
    "Atajos de teclado": "Keyboard shortcuts",
    "¿Cambiar a la disposición «%s»?": "Switch to the “%s” layout?",
    "Los paneles actuales se sustituyen por los de la nueva disposición. Los elementos que hayas añadido a mano a los paneles se pierden.":
        "The current panels are replaced by those of the new layout. Anything you added to the panels by hand is lost.",
    "Cambiar": "Switch",
    "Cancelar": "Cancel",
    "Disposición aplicada": "Layout applied",
    "Elegir una imagen": "Choose an image",
    "Imágenes": "Images",

    # ── Aplicaciones ─────────────────────────────────────────────────────────
    "Aplicaciones": "Apps",
    "Instala lo que necesites desde un único lugar, sin buscar instaladores por Internet.":
        "Install what you need from one place, without hunting for installers on the Internet.",
    "Tienda de aplicaciones": "App store",
    "Aplicaciones del sistema y de Flathub, con sus actualizaciones. Busca, pulsa «Instalar» y listo.":
        "Apps from the system and from Flathub, with their updates. Search, press “Install”, done.",
    "Abrir la tienda": "Open the store",
    "Populares": "Popular",
    "Ver «%s» en la tienda": "See “%s” in the store",
    "También desde el terminal": "From the terminal too",
    "Gestión": "Management",
    "Aplicaciones predeterminadas": "Default applications",
    "Asociaciones de archivos": "File associations",
    "Aplicaciones al inicio": "Startup applications",

    # ── Windows ──────────────────────────────────────────────────────────────
    "Programas de Windows": "Windows programs",
    "UnaiOS abre programas e instaladores de Windows sin máquinas virtuales. La mayoría funciona; unos pocos (sobre todo con protección antitrampas) no.":
        "UnaiOS opens Windows programs and installers without virtual machines. Most of them work; a few (mainly those with anti-cheat protection) do not.",
    "Abre un .exe o un .msi": "Open an .exe or an .msi",
    "También puedes hacer doble clic sobre él en el explorador de archivos.":
        "You can also double-click it in the file manager.",
    "Abrir un programa…": "Open a program…",
    "Compatibilidad": "Compatibility",
    "Ajustes de compatibilidad": "Compatibility settings",
    "Componentes (.NET, Visual C++…)": "Components (.NET, Visual C++…)",
    "Abrir la unidad C:": "Open drive C:",
    "Juegos de Windows con Steam": "Windows games with Steam",
    "Más compatibilidad con Bottles": "More compatibility with Bottles",
    "Escritorio al estilo Windows": "Windows-style desktop",
    "La tecla Windows funciona igual que siempre.": "The Windows key works the way it always has.",
    "Los atajos que ya conoces": "The shortcuts you already know",
    "Tus discos y documentos": "Your drives and documents",
    "• Los discos y memorias USB de Windows (NTFS, exFAT, FAT32) se abren directamente.\n• Los documentos de Word, Excel y PowerPoint se abren y guardan con LibreOffice.\n• Las carpetas compartidas de la red de Windows aparecen en el explorador, en «Red».\n• Si conservas Windows en el equipo, el menú de arranque te deja elegir sistema.":
        "• Windows drives and USB sticks (NTFS, exFAT, FAT32) open directly.\n• Word, Excel and PowerPoint documents open and save with LibreOffice.\n• Shared folders on the Windows network appear in the file manager, under “Network”.\n• If you keep Windows on the computer, the boot menu lets you choose the system.",
    "Comprobando…": "Checking…",
    "Wine no está instalado.": "Wine is not installed.",
    "carpeta de Windows lista": "Windows folder ready",
    "se prepara solo la primera vez": "sets itself up the first time",
    "Abrir un programa de Windows": "Open a Windows program",
    "La unidad C: se crea al abrir el primer programa de Windows.":
        "Drive C: is created when you open your first Windows program.",

    # ── Rendimiento ──────────────────────────────────────────────────────────
    "Rendimiento": "Performance",
    "UnaiOS viene afinado de serie: memoria comprimida, arranque en paralelo y servicios bajo demanda. Aquí decides el resto.":
        "UnaiOS comes tuned out of the box: compressed memory, parallel boot and on-demand services. The rest is up to you here.",
    "Modo de energía": "Power mode",
    "Ahorro": "Power saver",
    "Más batería y menos ruido": "More battery and less noise",
    "Equilibrado": "Balanced",
    "Lo mejor para el día a día": "Best for everyday use",
    "Toda la potencia para jugar o renderizar": "Full power for gaming or rendering",
    "Modo de energía cambiado": "Power mode changed",
    "Este equipo no ofrece modos de energía.": "This computer offers no power modes.",
    "Liberar espacio": "Free up space",
    "Ver qué ocupa más": "See what takes up most",
    "Arranque": "Boot",
    "Mostrar el menú de arranque": "Show the boot menu",
    "Desactivado, el equipo arranca directamente (mantén pulsada Mayús o Esc para verlo). Si hay otro sistema instalado, el menú aparece siempre.":
        "When off, the computer boots straight away (hold Shift or Esc to see it). If another system is installed, the menu always appears.",
    "Qué tarda más en arrancar": "What slows down the boot",
    "Más ajustes": "More settings",
    "Energía y suspensión": "Power and sleep",
    "Búsqueda de archivos": "File search",
    "Servicios en segundo plano": "Background services",
    "En uso: %s de %s": "In use: %s of %s",
    "Memoria comprimida: %s guardados ocupando solo %s. Así caben más aplicaciones abiertas sin usar el disco.":
        "Compressed memory: %s stored using only %s. More apps fit in memory without touching the disk.",
    "Memoria comprimida preparada (%s): entra en acción cuando la memoria se llena.":
        "Compressed memory ready (%s): it kicks in when memory fills up.",
    "Libres: %s de %s": "Free: %s of %s",
    "Midiendo el último arranque…": "Measuring the last boot…",
    "El último arranque tardó %s (desde el encendido hasta el escritorio).":
        "The last boot took %s (from power-on to the desktop).",
    "El tiempo de arranque estará disponible cuando termine de iniciarse el sistema.":
        "The boot time will be available once the system has finished starting.",
    "Menú de arranque actualizado": "Boot menu updated",

    # ── Seguridad ────────────────────────────────────────────────────────────
    "Seguridad": "Security",
    "Protección activa desde el primer arranque, sin antivirus que ralenticen el equipo.":
        "Protection that is on from the first boot, with no antivirus slowing the computer down.",
    "Protección": "Protection",
    "Cortafuegos actualizado": "Firewall updated",
    "Bloquea las conexiones entrantes que no has pedido. Navegar, jugar y descargar funcionan con normalidad.":
        "Blocks incoming connections you did not ask for. Browsing, gaming and downloading work as usual.",
    "Actualizaciones automáticas actualizadas": "Automatic updates setting changed",
    "Los parches de seguridad se instalan solos, en segundo plano y sin reiniciar por sorpresa.":
        "Security patches install themselves in the background, with no surprise restarts.",
    "Estado del equipo": "Computer status",
    "Más protección": "More protection",
    "Reglas del cortafuegos": "Firewall rules",
    "Copias de seguridad": "Backups",
    "Bloqueo de pantalla": "Screen locking",
    "Usuarios y contraseñas": "Users and passwords",
    "Permisos de las aplicaciones": "App permissions",
    "Cartera de contraseñas": "Password wallet",
    "Carpetas cifradas": "Encrypted folders",
    "Para guardar documentos delicados, crea una «bóveda» cifrada desde el icono del candado en la bandeja del sistema. Para cifrar el disco entero, elige esa opción al instalar.":
        "To keep sensitive documents, create an encrypted “vault” from the padlock icon in the system tray. To encrypt the whole disk, choose that option when installing.",
    "Aislamiento de aplicaciones (AppArmor) activo": "Application confinement (AppArmor) on",
    "Aislamiento de aplicaciones (AppArmor) desactivado": "Application confinement (AppArmor) off",
    "Arranque seguro (Secure Boot) activo": "Secure Boot on",
    "Arranque seguro (Secure Boot) desactivado: puedes activarlo en la BIOS/UEFI":
        "Secure Boot off: you can turn it on in the BIOS/UEFI",
    "Este equipo arranca en modo BIOS, sin arranque seguro": "This computer boots in BIOS mode, without Secure Boot",
    "Disco sin cifrar: recomendable en portátiles (se elige al instalar)":
        "Disk not encrypted: recommended on laptops (chosen when installing)",
    "Cuenta «root» bloqueada: las tareas de administración piden tu contraseña":
        "The “root” account is locked: administration tasks ask for your password",

    # ── Sistema ──────────────────────────────────────────────────────────────
    "Sistema": "System",
    "Basado en Debian · Centro UnaiOS %s": "Based on Debian · UnaiOS Hub %s",
    "Actualizar ahora": "Update now",
    "Escritorio": "Desktop",
    "Gráficos": "Graphics",
    "Procesador": "Processor",
    "Toda la información": "Full details",
    "Controladores y firmware": "Drivers and firmware",
    "Equipo": "Hardware",
    "Pantallas": "Displays",
    "Sonido": "Sound",
    "Redes y wifi": "Networks and Wi-Fi",
    "Bluetooth": "Bluetooth",
    "Impresoras": "Printers",
    "Teclado": "Keyboard",
    "Ratón": "Mouse",
    "Panel táctil": "Touchpad",
    "Discos y particiones": "Disks and partitions",
    "General": "General",
    "Idioma y región": "Language and region",
    "Fecha y hora": "Date and time",
    "Usuarios": "Users",
    "Notificaciones": "Notifications",
    "Accesibilidad": "Accessibility",

    # ── Ventana ──────────────────────────────────────────────────────────────
    "Centro UnaiOS": "UnaiOS Hub",
    "No está instalado: %s": "Not installed: %s",
    "No se ha podido abrir: %s": "Could not open: %s",
    "Aplicando…": "Applying…",
    "No se ha podido aplicar. %s": "Could not apply it. %s",
    "Esperando el permiso de administrador…": "Waiting for administrator permission…",
    "Sin permiso de administrador no se ha cambiado nada.": "Without administrator permission nothing was changed.",
    "Las actualizaciones se instalan una vez instalado UnaiOS en el equipo.":
        "Updates are installed once UnaiOS has been installed on the computer.",
    "Actualizar el sistema": "Update the system",
    "Uso: unaios-hub [--pagina N] [--actualizar] [--bienvenida] [--una-vez]":
        "Usage: unaios-hub [--pagina N] [--actualizar] [--bienvenida] [--una-vez]",

    # ── Avisos de versión nueva ──────────────────────────────────────────────
    "Esto es una prueba del aviso: no hay ninguna versión nueva (tienes la %s).":
        "This is a test of the notice: there is no new version (you have %s).",
    "Ya está disponible la versión %s. Tienes la %s.": "Version %s is now available. You have %s.",
    "Hay una versión nueva de UnaiOS": "A new version of UnaiOS is available",
    "Más tarde": "Later",
    "Ahora tienes la versión %s.": "You now have version %s.",
    "Algunos cambios terminan de aplicarse al reiniciar el equipo.":
        "Some changes finish applying when you restart the computer.",
    "Ver novedades": "See what’s new",
    "UnaiOS se ha actualizado": "UnaiOS has been updated",
    "Uso: novedades [--prueba]": "Usage: novedades [--prueba]",

    # ── Operaciones comunes ──────────────────────────────────────────────────
    "Barra flotante con el menú y las aplicaciones centrados": "Floating bar with the menu and apps centred",
    "Barra de tareas inferior con los iconos centrados": "Bottom taskbar with centred icons",
    "Menú a la izquierda y ventanas con su nombre": "Menu on the left and windows with their titles",
    "Windows clásico": "Classic Windows",
    "Barra superior con menú global y dock centrado": "Top bar with global menu and a centred dock",
    "Barra superior y dock vertical a la izquierda": "Top bar and a vertical dock on the left",
    "Mínimo": "Minimal",
    "Un dock pequeño que se esconde solo": "A small dock that hides itself",
    "Tema desconocido: %s": "Unknown theme: %s",
    "Color no válido: %s": "Invalid colour: %s",
    "Disposición desconocida: %s": "Unknown layout: %s",
    "No se pudo hablar con el escritorio. ¿Está abierta la sesión de Plasma?":
        "Could not talk to the desktop. Is the Plasma session running?",
    "No existe el fondo: %s": "Wallpaper not found: %s",
    "Perfil desconocido: %s": "Unknown profile: %s",
    "hilos": "threads",

    # ── Programas de Windows ─────────────────────────────────────────────────
    "La compatibilidad con Windows (Wine) no está instalada.\nInstálala con:  unai instalar wine":
        "Windows compatibility (Wine) is not installed.\nInstall it with:  unai install wine",
    "Preparando la compatibilidad con Windows. Solo ocurre la primera vez y puede tardar unos minutos.":
        "Setting up Windows compatibility. This only happens the first time and may take a few minutes.",
    "No se ha podido preparar la compatibilidad con Windows.": "Windows compatibility could not be set up.",
    "No existe el archivo: %s": "File not found: %s",
    "¿Quieres abrir «%s»?\n\nEs un programa de Windows y tendrá acceso a tus archivos. Ábrelo solo si confías en su procedencia.":
        "Do you want to open “%s”?\n\nIt is a Windows program and it will have access to your files. Open it only if you trust where it came from.",
    "Abrir": "Open",
    "No se ha podido iniciar Wine: %s": "Wine could not be started: %s",
    "«%s» no ha podido iniciarse (código %d).\n\nAlgunos programas necesitan componentes adicionales de Windows: puedes instalarlos desde el Centro UnaiOS → Windows → Componentes.":
        "“%s” could not start (code %d).\n\nSome programs need extra Windows components: you can install them from UnaiOS Hub → Windows → Components.",
    "Winetricks no está instalado. Instálalo con:  unai instalar winetricks":
        "Winetricks is not installed. Install it with:  unai install winetricks",
    "Uso: unaios-winrun PROGRAMA.exe [argumentos]": "Usage: unaios-winrun PROGRAM.exe [arguments]",

    # ── Administración ───────────────────────────────────────────────────────
    "«%s» no está disponible en la sesión de prueba: instala UnaiOS primero.":
        "“%s” is not available in the trial session: install UnaiOS first.",
    "Esperando a que termine otra instalación de paquetes (suelen ser las actualizaciones automáticas)":
        "Waiting for another package installation to finish (usually the automatic updates)",
    "Otro programa sigue instalando paquetes. Vuelve a intentarlo cuando termine.":
        "Another program is still installing packages. Try again when it has finished.",
    "Terminando una instalación de paquetes que se quedó a medias":
        "Finishing a package installation that was left half-done",
    "Reparando los paquetes": "Repairing the packages",
    "Buscando actualizaciones": "Looking for updates",
    "Instalando las actualizaciones del sistema": "Installing system updates",
    "Actualizando las aplicaciones de Flatpak": "Updating Flatpak apps",
    "Retirando lo que ya no hace falta": "Removing what is no longer needed",
    "La actualización ha terminado con errores.": "The update finished with errors.",
    "Sistema actualizado.": "System up to date.",
    "Retirando paquetes que ya no hacen falta": "Removing packages that are no longer needed",
    "Vaciando la caché de paquetes descargados": "Emptying the downloaded package cache",
    "Recortando los registros antiguos": "Trimming old logs",
    "Retirando componentes de Flatpak sin uso": "Removing unused Flatpak components",
    "Limpieza terminada.": "Clean-up finished.",
    "Indica entre 1 y 40 paquetes.": "Give between 1 and 40 packages.",
    "Nombre de paquete no válido: %s": "Invalid package name: %s",
    "Actualizando el catálogo de software": "Refreshing the software catalogue",
    "Instalando": "Installing",
    "Desinstalando": "Removing",
    "Actualizando el menú de arranque": "Updating the boot menu",
    "tarea no reconocida. Usa la orden «unai» o el Centro UnaiOS.":
        "unknown task. Use the “unai” command or UnaiOS Hub.",
    "Esta herramienta la ejecuta el sistema con permiso de administrador: usa «unai».":
        "This tool is run by the system with administrator permission: use “unai”.",
}
