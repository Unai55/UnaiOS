// UnaiOS — disposición «Mínimo»: un único dock centrado que se oculta solo.

var dock = new Panel
dock.location = "bottom"
dock.height = 2 * Math.round(gridUnit * 2.6 / 2)
dock.floating = true
dock.lengthMode = "fit"
dock.alignment = "center"
dock.hiding = "autohide"

var menu = dock.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "unaios-logo")
// Los favoritos del menú los fija /usr/lib/unaios/primera-sesion (Plasma no los lee de aquí).

var tareas = dock.addWidget("org.kde.plasma.icontasks")
tareas.currentConfigGroup = ["General"]
tareas.writeConfig("launchers", [
    "preferred://browser",
    "preferred://filemanager"
])

dock.addWidget("org.kde.plasma.marginsseparator")
dock.addWidget("org.kde.plasma.systemtray")
dock.addWidget("org.kde.plasma.digitalclock")
