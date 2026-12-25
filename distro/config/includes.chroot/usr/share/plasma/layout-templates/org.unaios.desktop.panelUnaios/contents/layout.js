// UnaiOS — disposición propia: barra inferior flotante con el menú y las
// aplicaciones centrados, y el área de estado a la derecha.

var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.round(gridUnit * 2.6 / 2)
panel.floating = true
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
    "preferred://browser",
    "preferred://filemanager",
    "applications:org.kde.konsole.desktop",
    "applications:org.kde.discover.desktop",
    "applications:unaios-hub.desktop"
])

panel.addWidget("org.kde.plasma.panelspacer")
panel.addWidget("org.kde.plasma.systemtray")
panel.addWidget("org.kde.plasma.digitalclock")
panel.addWidget("org.kde.plasma.showdesktop")
