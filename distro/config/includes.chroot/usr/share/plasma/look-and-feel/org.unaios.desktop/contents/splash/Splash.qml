/*
    UnaiOS — pantalla de carga de la sesión.
    Continúa la animación de arranque: mismo fondo, mismo logotipo.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick

Rectangle {
    id: root
    color: "#0B1020"

    // KSplash avanza esta propiedad de 1 a 6 mientras se carga el escritorio.
    property int stage

    // Tamaños proporcionales a la pantalla (1 en 1080p, 2 en 4K sin escalado).
    readonly property real unidad: Math.max(1, Math.min(width, height) / 1080)

    Item {
        id: contenido
        anchors.fill: parent
        opacity: 0

        Image {
            id: logo
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -Math.round(24 * root.unidad)
            width: Math.round(128 * root.unidad)
            height: width
            source: "images/logo.png"
            sourceSize.width: 256
            sourceSize.height: 256
            smooth: true
            mipmap: true
        }

        Rectangle {
            id: pista
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logo.bottom
            anchors.topMargin: Math.round(56 * root.unidad)
            width: Math.round(220 * root.unidad)
            height: Math.max(3, Math.round(4 * root.unidad))
            radius: height / 2
            color: "#1B2440"

            Rectangle {
                height: parent.height
                radius: parent.radius
                color: "#5B8CFF"
                width: Math.max(parent.height, parent.width * Math.min(1, root.stage / 6))

                Behavior on width {
                    NumberAnimation {
                        duration: 450
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    OpacityAnimator {
        target: contenido
        from: 0
        to: 1
        duration: 450
        easing.type: Easing.OutCubic
        running: true
    }
}
