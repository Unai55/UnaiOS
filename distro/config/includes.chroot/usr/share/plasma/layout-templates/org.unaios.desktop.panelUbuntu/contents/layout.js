// UnaiOS — disposición «Ubuntu / GNOME»: barra superior con el reloj en el
// centro y un dock vertical a la izquierda con el lanzador a pantalla completa.

var barra = new Panel
barra.location = "top"
barra.height = 2 * Math.round(gridUnit * 1.7 / 2)
barra.floating = false
barra.lengthMode = "fill"
barra.hiding = "none"

barra.addWidget("org.kde.plasma.pager")
barra.addWidget("org.kde.plasma.panelspacer")
barra.addWidget("org.kde.plasma.digitalclock")
barra.addWidget("org.kde.plasma.panelspacer")
barra.addWidget("org.kde.plasma.systemtray")

var dock = new Panel
dock.location = "left"
dock.height = 2 * Math.round(gridUnit * 3.2 / 2)
dock.floating = false
dock.lengthMode = "fill"
dock.hiding = "none"

var tareas = dock.addWidget("org.kde.plasma.icontasks")
tareas.currentConfigGroup = ["General"]
tareas.writeConfig("launchers", [
    "preferred://browser",
    "preferred://filemanager",
    "applications:org.kde.konsole.desktop",
    "applications:org.kde.discover.desktop",
    "applications:unaios-hub.desktop"
])

dock.addWidget("org.kde.plasma.panelspacer")

var menu = dock.addWidget("org.kde.plasma.kickerdash")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "unaios-logo")
menu.writeConfig("favoriteApps", [
    "preferred://browser",
    "org.kde.dolphin.desktop",
    "unaios-hub.desktop",
    "org.kde.discover.desktop",
    "systemsettings.desktop",
    "org.kde.konsole.desktop",
    "libreoffice-writer.desktop",
    "org.kde.kate.desktop"
])
