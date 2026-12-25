# Programas de Windows en UnaiOS

UnaiOS es un sistema Linux: sus programas nativos son los de Linux (hay
decenas de miles, gratuitos, en la tienda de aplicaciones). Además trae
preparada una capa de compatibilidad, **Wine**, que permite abrir muchos
programas de Windows sin tener Windows.

## Abrir un programa de Windows

- **Doble clic** sobre el `.exe` o `.msi` en el explorador de archivos, o
- `unai windows ruta/al/programa.exe`, o
- **Centro UnaiOS → Windows → Abrir un programa**.

La primera vez se prepara tu «carpeta de Windows» (`~/.wine`), lo que tarda
dos o tres minutos y ocupa alrededor de 1,4 GB. Antes de abrir un programa que
no has abierto antes, UnaiOS pregunta: un programa de Windows tiene acceso a
tus archivos, igual que cualquier otro, así que ábrelo solo si confías en su
procedencia.

Los instaladores funcionan como en Windows: instalan dentro de la unidad `C:`
virtual (`~/.wine/drive_c`) y añaden el programa al menú de aplicaciones.

## Si un programa no arranca

| Qué probar | Cómo |
| --- | --- |
| Instalar componentes que el programa espera (.NET, Visual C++, DirectX, tipografías) | `unai windows componentes` o Centro UnaiOS → Windows → Componentes |
| Cambiar la versión de Windows que se simula, bibliotecas, gráficos | `unai windows configurar` |
| Consultar si alguien ya lo ha hecho funcionar | [appdb.winehq.org](https://appdb.winehq.org) |
| Empezar de cero | Borra la carpeta `~/.wine` (se pierde lo instalado en ella) |

## Juegos

- **Steam** se instala desde la tienda de aplicaciones (Discover → Steam). Su
  tecnología *Proton* ejecuta la mayor parte del catálogo de Windows; en
  [protondb.com](https://www.protondb.com) se ve cómo va cada juego.
- Para juegos de otras tiendas (Epic, GOG, Battle.net…), instala **Heroic
  Games Launcher**, **Lutris** o **Bottles** desde la tienda.
- UnaiOS trae *GameMode* (da prioridad al juego mientras se ejecuta), los
  controladores Vulkan de Mesa y los ajustes del núcleo que piden los juegos.

## Lo que no funciona

Conviene saberlo antes de instalar:

- Juegos con **anti-trampas a nivel de núcleo** (Valorant, algunos títulos con
  ciertas configuraciones de EasyAntiCheat o BattlEye).
- Programas que instalan **controladores de Windows** (algunos dispositivos
  USB especiales, llaves de protección, software de tarjetas capturadoras).
- Versiones recientes de **Microsoft Office** y de **Adobe Creative Cloud**.
  Alternativas: LibreOffice (incluido, abre y guarda `.docx`, `.xlsx`,
  `.pptx`), las versiones web de Office, GIMP, Krita, Inkscape, Kdenlive,
  DaVinci Resolve.

Para lo que no funcione con Wine queda la opción de una **máquina virtual**
con Windows (instala *GNOME Boxes* o *VirtualBox* desde la tienda), o
instalar UnaiOS junto a Windows y elegir sistema al arrancar.

## Lo que sí es igual que en Windows

- **Tus discos y memorias**: se leen y escriben NTFS, exFAT y FAT32. La
  partición de Windows aparece en el explorador de archivos.
- **Carpetas compartidas de la red** (SMB): en el explorador, *Red*.
- **Atajos de teclado**: `Win+E`, `Win+R`, `Win+L`, `Win+D`, `Ctrl+Mayús+Esc`,
  `Alt+Tab`, `Win+flechas`… (lista completa en
  [personalizar.md](personalizar.md#atajos-de-teclado)).
- **Aspecto**: las disposiciones «Windows 11» y «Windows clásico» colocan la
  barra de tareas y el menú donde los esperas.
- **Documentos de Office, PDF, ZIP/RAR/7z, fotos, música y vídeo**: se abren
  con las aplicaciones incluidas.
- **Impresoras y escáneres** modernos (AirPrint / IPP): se detectan solos.
