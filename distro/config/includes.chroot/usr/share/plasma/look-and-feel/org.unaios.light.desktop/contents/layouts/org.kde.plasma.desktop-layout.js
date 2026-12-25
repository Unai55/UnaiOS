// UnaiOS — escritorio inicial: barra flotante propia y fondo de UnaiOS.
// El Centro UnaiOS (o «unai disposicion») cambia a otras disposiciones.

loadTemplate("org.unaios.desktop.panelUnaios")

var escritorios = desktopsForActivity(currentActivity());
for (var i = 0; i < escritorios.length; i++) {
    escritorios[i].wallpaperPlugin = "org.kde.image";
}
