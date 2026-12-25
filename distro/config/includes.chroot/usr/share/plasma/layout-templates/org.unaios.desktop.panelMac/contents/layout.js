// UnaiOS — disposición «macOS»: barra superior con el menú de la aplicación
// activa y un dock flotante centrado en la parte inferior.

var barra = new Panel
barra.location = "top"
barra.height = 2 * Math.round(gridUnit * 1.6 / 2)
barra.floating = false
barra.lengthMode = "fill"
barra.hiding = "none"

var menu = barra.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "unaios-logo")
// Los favoritos del menú los fija /usr/lib/unaios/primera-sesion (Plasma no los lee de aquí).

barra.addWidget("org.kde.plasma.appmenu")
barra.addWidget("org.kde.plasma.panelspacer")
barra.addWidget("org.kde.plasma.systemtray")
barra.addWidget("org.kde.plasma.digitalclock")

var dock = new Panel
dock.location = "bottom"
dock.height = 2 * Math.round(gridUnit * 3.2 / 2)
dock.floating = true
dock.lengthMode = "fit"
dock.alignment = "center"
dock.hiding = "dodgewindows"

var tareas = dock.addWidget("org.kde.plasma.icontasks")
tareas.currentConfigGroup = ["General"]
tareas.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser",
    "applications:org.kde.konsole.desktop",
    "applications:org.kde.discover.desktop",
    "applications:systemsettings.desktop",
    "applications:unaios-hub.desktop"
])
dock.addWidget("org.kde.plasma.trash")
