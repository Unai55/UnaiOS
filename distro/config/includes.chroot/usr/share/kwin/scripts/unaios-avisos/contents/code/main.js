/*
    UnaiOS — avisos en su sitio.

    SPDX-License-Identifier: GPL-3.0-or-later

    Lo que pasa, medido en una sesión X11 con Plasma 6.3: de vez en cuando un
    aviso, nada más aparecer en su sitio, pide a KWin un cambio de tamaño
    acompañado de una posición con un cero que no toca: (0,0), o su columna
    con la altura 0. KWin obedece, que es lo que debe hacer con una petición
    de la aplicación, y el aviso se queda en la esquina superior izquierda o
    pegado al borde de arriba, porque Plasma no vuelve a colocarlo. Es el
    fallo 499970 de KDE («Notifications on X11 sometimes appear at (0,0)»,
    agrupado con el 481736), que Plasma 6.3 no corrige.

    La causa probable: Plasma crea la ventana antes de saber dónde va y le
    cambia el tamaño mientras KWin la adopta. Qt recuerda la posición que le
    van confirmando y la repite en cada cambio de tamaño; si la última
    confirmación que ha leído es de antes de que la ventana llegara a su
    sitio, pide volver atrás.

    Un aviso de Plasma nunca toca el borde superior ni el izquierdo: guarda
    siempre un margen con los bordes de su pantalla. Este guion recuerda el
    último sitio bueno de cada aviso y lo devuelve a él, con el tamaño nuevo,
    en dos casos:

    - Al momento, si llega al borde con un cambio de tamaño: es la petición
      con la posición caducada.
    - Un instante después, si llegó al borde sin cambiar de tamaño y sigue
      ahí. Plasma coloca los avisos en dos pasos (primero la columna, luego la
      altura) y con la posición caducada el primero pasa por el borde; lo
      normal es que el segundo lo arregle solo, y entonces no se toca nada.

    En Wayland las aplicaciones no colocan así sus ventanas y el guion no llega
    a actuar.
*/

// Milisegundos que se le dan a Plasma para terminar de colocar un aviso que
// ha pasado por el borde sin cambiar de tamaño.
const ESPERA = 150;

// Cada salto responde a una petición de la aplicación, y un aviso hace pocas.
// El tope solo evita un tira y afloja si algo insistiera sin fin.
const TOPE = 24;

// Los repasos pendientes comparten un solo reloj: uno por aviso se quedaría
// en memoria después de cerrarse el aviso.
let pendientes = [];
const reloj = new QTimer();
reloj.interval = ESPERA;
reloj.singleShot = true;
reloj.timeout.connect(() => {
    const repasos = pendientes;
    pendientes = [];
    repasos.forEach((repasar) => repasar());
});

function enElBorde(rectangulo) {
    return rectangulo.x === 0 || rectangulo.y === 0;
}

function vigilar(ventana) {
    if (!ventana.notification && !ventana.criticalNotification) {
        return;
    }
    // Solo los avisos de Plasma: los que dibuje por su cuenta otro programa no
    // tienen este fallo, y dónde se ponen es cosa suya.
    if (String(ventana.resourceClass).toLowerCase().indexOf("plasmashell") === -1) {
        return;
    }

    let bueno = null;
    let devueltos = 0;
    let cerrada = false;

    function apuntar(rectangulo) {
        bueno = { x: rectangulo.x, y: rectangulo.y };
    }

    function devolver(como) {
        if (cerrada || bueno === null || devueltos >= TOPE) {
            return;
        }
        const ahora = ventana.frameGeometry;
        if (!enElBorde(ahora)) {
            return;
        }
        devueltos += 1;
        const estaba = "(" + ahora.x + "," + ahora.y + ")";
        // Un rectángulo nuevo, para moverla de una sola vez: cambiar «x» e «y»
        // sobre el que da la ventana la movería en dos pasos.
        ventana.frameGeometry = {
            x: bueno.x,
            y: bueno.y,
            width: ahora.width,
            height: ahora.height
        };
        console.info("unaios-avisos: aviso devuelto a su sitio (" + bueno.x + "," + bueno.y
            + ") " + como + "; estaba en " + estaba);
    }

    function repasar() {
        devolver("tras esperar");
    }

    if (!enElBorde(ventana.frameGeometry)) {
        apuntar(ventana.frameGeometry);
    }

    ventana.frameGeometryChanged.connect((anterior) => {
        const ahora = ventana.frameGeometry;
        if (!enElBorde(ahora)) {
            apuntar(ahora);
            return;
        }
        if (ahora.width !== anterior.width || ahora.height !== anterior.height) {
            devolver("al momento");
            return;
        }
        if (pendientes.indexOf(repasar) === -1) {
            pendientes.push(repasar);
        }
        reloj.start();
    });

    ventana.closed.connect(() => {
        cerrada = true;
        pendientes = pendientes.filter((otro) => otro !== repasar);
    });
}

workspace.windowAdded.connect(vigilar);
workspace.windowList().forEach(vigilar);
