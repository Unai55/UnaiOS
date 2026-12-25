// UnaiOS — disposición «Windows 11»: barra de tareas pegada al borde inferior,
// con el menú y las aplicaciones centrados.

var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.round(gridUnit * 2.7 / 2)
panel.floating = false
panel.lengthMode = "fill"
panel.hiding = "none"

panel.addWidget("org.kde.plasma.panelspacer")

var menu = panel.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "unaios-logo")
// Los favoritos del menú los fija /usr/lib/unaios/primera-sesion (Plasma no los lee de aquí).

var tareas = panel.addWidget("org.kde.plasma.icontasks")
tareas.currentConfigGroup = ["General"]
tareas.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser",
    "applications:org.kde.discover.desktop",
    "applications:unaios-hub.desktop"
])

panel.addWidget("org.kde.plasma.panelspacer")
panel.addWidget("org.kde.plasma.systemtray")
panel.addWidget("org.kde.plasma.digitalclock")
panel.addWidget("org.kde.plasma.showdesktop")
