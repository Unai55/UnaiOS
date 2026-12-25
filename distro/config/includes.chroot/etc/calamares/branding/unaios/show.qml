/* UnaiOS — pase de diapositivas del instalador.
 *
 * Se muestra mientras se copia el sistema al disco. Los textos están en
 * español y en inglés; se elige según el idioma escogido en el instalador
 * (para catalán, gallego, euskera y asturiano se usa el español).
 */

import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: pase

    // Idioma de los textos; se recalcula al empezar la instalación.
    property string idioma: "es"

    readonly property color tinta: "#0B1020"
    readonly property color acento: "#5B8CFF"

    function t(es, en) {
        return idioma === "es" ? es : en
    }

    function detectarIdioma() {
        var codigo = Qt.locale().name.substring(0, 2)
        var comoEspanol = ["es", "ca", "gl", "eu"]
        idioma = (comoEspanol.indexOf(codigo) >= 0 || Qt.locale().name.substring(0, 3) === "ast") ? "es" : "en"
    }

    // Fondo común a todas las diapositivas.
    Rectangle {
        anchors.fill: parent
        color: pase.tinta
        z: -2
    }
    Image {
        anchors.fill: parent
        source: "slide-bg.jpg"
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        z: -1
    }

    Timer {
        interval: 9000
        running: pase.activatedInCalamares
        repeat: true
        onTriggered: pase.goToNextSlide()
    }

    // Indicador de la diapositiva actual.
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: parent.height * 0.06
        spacing: 10
        Repeater {
            model: pase.slides.length
            Rectangle {
                width: index === pase.currentSlide ? 26 : 8
                height: 8
                radius: 4
                color: index === pase.currentSlide ? pase.acento : "#55FFFFFF"
                Behavior on width { NumberAnimation { duration: 250 } }
            }
        }
    }

    // Una diapositiva: título, texto y, si hace falta, una línea destacada.
    // No depende de nada de fuera (los componentes en línea tienen su propio
    // ámbito): el alto de referencia es el del pase, que es su elemento padre.
    component Lamina: Slide {
        id: lamina
        property string titulo: ""
        property string cuerpo: ""
        property string detalle: ""
        readonly property real alto: parent ? parent.height : 600

        Column {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            width: Math.min(parent.width, 760)
            spacing: lamina.alto * 0.035

            Rectangle {
                width: 56
                height: 5
                radius: 3
                color: "#5B8CFF"
            }
            Text {
                width: parent.width
                text: lamina.titulo
                color: "#FFFFFF"
                font.family: "Inter"
                font.pixelSize: Math.max(24, lamina.alto * 0.075)
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
            Text {
                width: parent.width
                text: lamina.cuerpo
                color: "#C9D1E6"
                font.family: "Inter"
                font.pixelSize: Math.max(15, lamina.alto * 0.038)
                lineHeight: 1.25
                wrapMode: Text.WordWrap
            }
            Text {
                width: parent.width
                visible: text.length > 0
                text: lamina.detalle
                color: "#8FB0FF"
                font.family: "Inter"
                font.pixelSize: Math.max(14, lamina.alto * 0.032)
                font.weight: Font.Medium
                wrapMode: Text.WordWrap
            }
        }
    }

    Lamina {
        titulo: pase.t("Te damos la bienvenida a UnaiOS", "Welcome to UnaiOS")
        cuerpo: pase.t(
            "La instalación tarda unos minutos. Mientras tanto, un vistazo a lo que te espera.",
            "Installation takes a few minutes. Meanwhile, here is a quick look at what awaits you.")
    }

    Lamina {
        titulo: pase.t("Un escritorio a tu manera", "A desktop made your way")
        cuerpo: pase.t(
            "Elige la disposición que te resulte más cómoda —al estilo de Windows, de macOS, de Ubuntu o la propia de UnaiOS— y cámbiala cuando quieras: tema claro u oscuro, color de acento, fondo, tipografías…",
            "Pick the layout that feels most comfortable — Windows style, macOS style, Ubuntu style or UnaiOS's own — and change it whenever you like: light or dark theme, accent colour, wallpaper, fonts…")
        detalle: pase.t("Todo está en el Centro UnaiOS.", "It is all in the UnaiOS Hub.")
    }

    Lamina {
        titulo: pase.t("Rápido desde que lo enciendes", "Fast from the moment you switch it on")
        cuerpo: pase.t(
            "Arranque silencioso y optimizado, memoria comprimida para que el equipo no se quede corto y perfiles de energía para elegir entre autonomía y rendimiento.",
            "A quiet, optimised start-up, compressed memory so the computer does not run short, and power profiles to choose between battery life and performance.")
    }

    Lamina {
        titulo: pase.t("Seguro sin que tengas que pensarlo", "Secure without having to think about it")
        cuerpo: pase.t(
            "Cortafuegos activo desde el primer arranque, actualizaciones de seguridad automáticas, aplicaciones aisladas y cifrado de disco opcional. La cuenta de administrador está bloqueada: solo tú decides, con tu contraseña.",
            "A firewall that is on from the first start, automatic security updates, sandboxed applications and optional disk encryption. The administrator account is locked: only you decide, with your password.")
    }

    Lamina {
        titulo: pase.t("Tus programas, de Linux y de Windows", "Your programs, from Linux and Windows")
        cuerpo: pase.t(
            "Miles de aplicaciones a un clic en la tienda Discover, con el catálogo de Flathub. Y muchos programas de Windows funcionan con solo abrir su instalador .exe.",
            "Thousands of applications one click away in the Discover store, with the Flathub catalogue. And many Windows programs work just by opening their .exe installer.")
    }

    Lamina {
        titulo: pase.t("Todo el sistema en una palabra: unai", "The whole system in one word: unai")
        cuerpo: pase.t(
            "Si prefieres la terminal, la orden «unai» actualiza, instala, limpia y personaliza el sistema con palabras sencillas.",
            "If you prefer the terminal, the “unai” command updates, installs, cleans and customises the system in plain words.")
        detalle: pase.t("unai estado   ·   unai actualizar   ·   unai tema oscuro",
                        "unai status   ·   unai update   ·   unai theme dark")
    }

    function onActivate() {
        detectarIdioma()
        pase.currentSlide = 0
    }

    function onLeave() {
    }

    Component.onCompleted: detectarIdioma()
}
