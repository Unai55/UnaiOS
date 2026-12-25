// UnaiOS — disposición «Windows clásico»: menú a la izquierda, lista de
// ventanas con su título y área de estado a la derecha.

var panel = new Panel
panel.location = "bottom"
panel.height = 2 * Math.round(gridUnit * 2.4 / 2)
panel.floating = false
panel.lengthMode = "fill"
panel.hiding = "none"

var menu = panel.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "unaios-logo")
// Los favoritos del menú los fija /usr/lib/unaios/primera-sesion (Plasma no los lee de aquí).

var tareas = panel.addWidget("org.kde.plasma.taskmanager")
tareas.currentConfigGroup = ["General"]
tareas.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser"
])

panel.addWidget("org.kde.plasma.marginsseparator")
panel.addWidget("org.kde.plasma.systemtray")
panel.addWidget("org.kde.plasma.digitalclock")
panel.addWidget("org.kde.plasma.showdesktop")
