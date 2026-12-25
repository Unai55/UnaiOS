#!/usr/bin/env python3
"""Pruebas de los módulos propios del instalador, fuera de Calamares.

    sudo python3 tools/pruebas/instalador.py

Cargan cada módulo (unaios-prepare, unaios-finalize, unaios-cerrar) con un
«libcalamares» simulado y lo ejercitan con volúmenes cifrados de verdad
(LUKS2 sobre archivos temporales), sin tocar ningún disco. Necesitan ser root
y tener cryptsetup y util-linux (losetup, mkswap, swapon): sirven el entorno
de compilación de UnaiOS o cualquier Linux.

Lo que no pueden comprobar —que el sistema instalado arranque— se prueba en
una máquina virtual con tools/vm.py (véase docs/compilar.md).
"""

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import types
from pathlib import Path

RAIZ_DEL_PROYECTO = Path(__file__).resolve().parents[2]
MODULOS = RAIZ_DEL_PROYECTO / "distro/config/includes.chroot/usr/lib/calamares/modules"
FRASE = "frase de prueba 123"
GB = 1024 ** 3

os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
sys.dont_write_bytecode = True

# ── libcalamares simulado ────────────────────────────────────────────────────
registro = []
almacen = {}
lib = types.ModuleType("libcalamares")
lib.utils = types.SimpleNamespace(
    warning=lambda mensaje: registro.append("AVISO " + str(mensaje)),
    debug=lambda mensaje: registro.append("nota " + str(mensaje)),
    gettext_languages=lambda: ["es_ES"])
lib.job = types.SimpleNamespace(setprogress=lambda progreso: None, configuration={})
lib.globalstorage = types.SimpleNamespace(value=lambda clave: almacen.get(clave),
                                          insert=lambda clave, valor: almacen.__setitem__(clave, valor))
sys.modules["libcalamares"] = lib


def cargar(nombre):
    ruta = MODULOS / nombre / "main.py"
    spec = importlib.util.spec_from_file_location(nombre.replace("-", "_"), ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# ── Utilidades ───────────────────────────────────────────────────────────────
fallos = []
omitidas = []


def comprobar(nombre, condicion, detalle=""):
    print(("  bien  " if condicion else "  MAL   ") + nombre
          + ("" if condicion else "  → " + str(detalle)))
    if not condicion:
        fallos.append(nombre)


def sh(*orden, entrada=None):
    return subprocess.run(orden, input=entrada, capture_output=True, check=False)


def avisos():
    return [linea for linea in registro if linea.startswith("AVISO")]


T = tempfile.mkdtemp(prefix="unaios-pruebas-")


def contenedor(nombre, tipo="luks2", frase=FRASE, resumen=None):
    """Archivo con formato LUKS que hace de partición cifrada. «resumen» es el
    algoritmo de resumen (el particionador de Calamares usa «sha512»)."""
    archivo = os.path.join(T, nombre + ".img")
    subprocess.run(["truncate", "-s", "64M", archivo], check=True)
    orden = ["cryptsetup", "luksFormat", "--batch-mode", "--type", tipo, "--iter-time", "200", "--key-file=-"]
    if tipo == "luks2":
        orden += ["--pbkdf-memory", "65536"]
    if resumen:
        orden += ["--hash", resumen]
    subprocess.run(orden + [archivo], input=frase.encode(), check=True)
    return archivo


def cabecera(dispositivo):
    return json.loads(sh("cryptsetup", "luksDump", "--dump-json-metadata", dispositivo).stdout)


def raiz_nueva(crypttab):
    raiz = tempfile.mkdtemp(prefix="raiz-", dir=T)
    os.makedirs(os.path.join(raiz, "etc"))
    with open(os.path.join(raiz, "etc/crypttab"), "w", encoding="utf-8") as archivo:
        archivo.write(crypttab)
    return raiz


def lee(raiz, relativa):
    try:
        with open(os.path.join(raiz, relativa), encoding="utf-8") as archivo:
            return archivo.read()
    except OSError:
        return None


def permisos(ruta):
    return stat.S_IMODE(os.stat(ruta).st_mode)


def abre(dispositivo, frase):
    return sh("cryptsetup", "open", "--test-passphrase", "--key-file=-", dispositivo,
              entrada=frase.encode()).returncode == 0


BASE = "# comentario\nluks-R UUID=aaaa none luks\nluks-W UUID=bbbb none luks\n"


# ── unaios-prepare ───────────────────────────────────────────────────────────
def probar_preparar():
    m = cargar("unaios-prepare")

    print("1. crypttab")
    r = raiz_nueva(BASE)
    m.reescribir_crypttab(r, {"luks-W": ("/etc/cryptsetup-keys.d/luks-W.key", "1")})
    c = lee(r, "etc/crypttab").splitlines()
    comprobar("llave con ranura", c[2].split() == ["luks-W", "UUID=bbbb", "/etc/cryptsetup-keys.d/luks-W.key",
                                                   "luks,discard,key-slot=1"], c[2])
    comprobar("raíz con contraseña", c[1].split() == ["luks-R", "UUID=aaaa", "none", "luks,discard"], c[1])
    comprobar("comentario intacto", c[0] == "# comentario")
    antes = lee(r, "etc/crypttab")
    m.reescribir_crypttab(r, {"luks-W": ("/etc/cryptsetup-keys.d/luks-W.key", "1")})
    comprobar("repetir no cambia nada", lee(r, "etc/crypttab") == antes)
    comprobar("permisos 600", permisos(os.path.join(r, "etc/crypttab")) == 0o600)
    r = raiz_nueva(BASE)
    m.reescribir_crypttab(r, {"luks-W": ("/etc/cryptsetup-keys.d/luks-W.key", None)})
    comprobar("llave sin ranura conocida", lee(r, "etc/crypttab").splitlines()[2].split()[3] == "luks,discard")
    r = raiz_nueva(BASE)
    m.reescribir_crypttab(r, {}, ("luks-R", "luks-W"))
    c = lee(r, "etc/crypttab").splitlines()
    comprobar("compartidos: raíz",
              c[1].split() == ["luks-R", "UUID=aaaa", "none", "luks,discard,keyscript=decrypt_keyctl"], c[1])
    comprobar("compartidos: intercambio",
              c[2].split() == ["luks-W", "UUID=bbbb", "none", "luks,discard,keyscript=decrypt_keyctl,initramfs"], c[2])
    antes = lee(r, "etc/crypttab")
    m.reescribir_crypttab(r, {}, ("luks-R", "luks-W"))
    comprobar("compartidos: repetir no cambia nada", lee(r, "etc/crypttab") == antes)
    r = raiz_nueva("luks-R UUID=aaaa /crypto_keyfile.bin luks\n"
                   "luks-W UUID=bbbb /crypto_keyfile.bin luks,keyscript=/bin/cat\n")
    m.reescribir_crypttab(r, {})
    c = lee(r, "etc/crypttab").splitlines()
    comprobar("llave del initramfs", all(l.split()[3] == "luks,discard,keyscript=/bin/cat" for l in c), c)
    comprobar("volúmenes descritos", m.volumenes_en_crypttab(raiz_nueva(BASE)) == {"luks-R", "luks-W"})

    print("2. llaves secundarias")
    dR, dW, dH = contenedor("R"), contenedor("W"), contenedor("H")
    pR = {"mountPoint": "/", "device": dR, "luksMapperName": "luks-R", "luksPassphrase": FRASE, "fs": "ext4"}
    pW = {"device": dW, "luksMapperName": "luks-W", "luksPassphrase": FRASE, "fs": "linuxswap", "claimed": True}
    pH = {"mountPoint": "/home", "device": dH, "luksMapperName": "luks-H", "luksPassphrase": FRASE, "fs": "ext4"}
    pB = {"mountPoint": "/boot", "device": "/dev/null", "fs": "ext4"}
    r = raiz_nueva(BASE + "luks-H UUID=cccc none luks\n")
    llaves = m.crear_llaves_secundarias(r, [pB, pR, pW, pH], pR)
    comprobar("llaves para intercambio y /home", set(llaves) == {"luks-W", "luks-H"}, llaves)
    comprobar("ranura 1", llaves.get("luks-W", (None, None))[1] == "1", llaves)
    datos = json.loads(sh("cryptsetup", "luksDump", "--dump-json-metadata", dW).stdout)
    kdf = datos["keyslots"]["1"]["kdf"]
    comprobar("derivación mínima para la llave", kdf["type"] == "pbkdf2" and kdf["iterations"] == 1000, kdf)
    comprobar("la contraseña sigue con Argon2", datos["keyslots"]["0"]["kdf"]["type"].startswith("argon2"))
    llave = os.path.join(r, "etc/cryptsetup-keys.d/luks-W.key")
    comprobar("archivo 400 en carpeta 700",
              permisos(llave) == 0o400 and permisos(os.path.dirname(llave)) == 0o700)
    comprobar("la llave abre el volumen por su ranura",
              sh("cryptsetup", "open", "--test-passphrase", "--key-file", llave, "--key-slot", "1", dW).returncode == 0)
    comprobar("raíz sin llave", m.ranuras(dR) == {"0": "argon2id"}, m.ranuras(dR))
    r2 = raiz_nueva(BASE)
    pW2 = dict(pW, device=contenedor("W2"))
    llaves = m.crear_llaves_secundarias(r2, [pB, pR, pW2], pR, omitir=pW2)
    comprobar("«omitir» no crea llave", llaves == {} and m.ranuras(pW2["device"]) == {"0": "argon2id"}, llaves)
    mala = dict(pW, device=contenedor("W3"), luksPassphrase="otra distinta")
    registro.clear()
    llaves = m.crear_llaves_secundarias(raiz_nueva(BASE), [pR, mala], pR)
    comprobar("contraseña errónea: sin llave y con aviso", llaves == {} and bool(avisos()), registro[-3:])
    comprobar("la contraseña no aparece en el registro",
              not any(FRASE in linea or "otra distinta" in linea for linea in registro))

    print("3. elección de la hibernación")
    m.memoria_del_equipo = lambda: 8 * GB
    m.nucleo_bloqueado = lambda: False
    m.grafica_sin_hibernacion = lambda: False
    tam = {dR: 100 * GB, dW: 9 * GB, "/dev/x2": 9 * GB}
    m.tamano_de = lambda dispositivo: tam.get(dispositivo, 0)
    libre_R = {"mountPoint": "/", "device": "/dev/x1", "fs": "ext4"}
    libre_W = {"device": "/dev/x2", "fs": "linuxswap", "claimed": True,
               "uuid": "0b37d478-d764-4d85-8fd6-34a70b06912e"}
    vacia = raiz_nueva(BASE)

    def eleccion(instalar, intercambio):
        return {"install": instalar, "swap": intercambio}

    comprobar("borrar + hibernación, cifrado",
              m.elegir_reanudacion(vacia, [pB, pR, pW], eleccion("erase", "suspend")) is pW)
    comprobar("borrar + intercambio pequeño",
              m.elegir_reanudacion(vacia, [pB, pR, pW], eleccion("erase", "small")) is None)
    comprobar("borrar + sin intercambio",
              m.elegir_reanudacion(vacia, [pB, pR], eleccion("erase", "none")) is None)
    comprobar("borrar + hibernación, sin cifrar",
              m.elegir_reanudacion(vacia, [libre_R, libre_W], eleccion("erase", "suspend")) is libre_W)
    comprobar("manual, intercambio ≥ memoria",
              m.elegir_reanudacion(vacia, [libre_R, libre_W], eleccion("manual", "suspend")) is libre_W)
    tam["/dev/x2"] = 4 * GB
    comprobar("manual, intercambio < memoria",
              m.elegir_reanudacion(vacia, [libre_R, libre_W], eleccion("manual", "suspend")) is None)
    tam["/dev/x2"] = 9 * GB
    comprobar("sin datos de elección: decide el tamaño",
              m.elegir_reanudacion(vacia, [libre_R, libre_W], None) is libre_W)
    comprobar("raíz cifrada e intercambio sin cifrar",
              m.elegir_reanudacion(vacia, [pB, pR, libre_W], eleccion("manual", "x")) is None)
    comprobar("raíz sin cifrar e intercambio cifrado",
              m.elegir_reanudacion(vacia, [libre_R, pW], eleccion("manual", "x")) is None)
    m.nucleo_bloqueado = lambda: True
    comprobar("arranque seguro", m.elegir_reanudacion(vacia, [pB, pR, pW], eleccion("erase", "suspend")) is None)
    m.nucleo_bloqueado = lambda: False
    m.grafica_sin_hibernacion = lambda: True
    comprobar("gráfica virtio", m.elegir_reanudacion(vacia, [pB, pR, pW], eleccion("erase", "suspend")) is None)
    m.grafica_sin_hibernacion = lambda: False
    con_llave = raiz_nueva(BASE)
    open(os.path.join(con_llave, "crypto_keyfile.bin"), "w").close()
    comprobar("/boot dentro del disco cifrado",
              m.elegir_reanudacion(con_llave, [pR, pW], eleccion("erase", "suspend")) is None)
    comprobar("intercambio sin identificador",
              m.elegir_reanudacion(vacia, [libre_R, dict(libre_W, uuid="")], eleccion("erase", "suspend")) is None)

    print("4. cifrado completo")
    pW4 = dict(pW, device=contenedor("W4"))
    tam[pW4["device"]] = 9 * GB
    r = raiz_nueva(BASE)
    arranque, reanudacion = m.completar_cifrado(r, [pB, pR, pW4], pW4)
    c = lee(r, "etc/crypttab")
    comprobar("con hibernación: una sola contraseña",
              arranque is False and reanudacion is pW4 and c.count("keyscript=decrypt_keyctl") == 2
              and "initramfs" in c.splitlines()[2], c)
    comprobar("con hibernación: sin llave en disco",
              not os.path.exists(os.path.join(r, "etc/cryptsetup-keys.d"))
              and m.ranuras(pW4["device"]) == {"0": "argon2id"})
    origen = m.configurar_reanudacion(r, reanudacion)
    comprobar("reanudar desde el volumen abierto",
              origen == "/dev/mapper/luks-W"
              and lee(r, "etc/initramfs-tools/conf.d/resume") == "RESUME=/dev/mapper/luks-W\n", origen)
    comprobar("hibernar permitido", lee(r, "etc/systemd/sleep.conf.d/50-unaios-hibernacion.conf") is None)
    m.escribir_ajustes_de_grub(r, arranque, origen)
    g = lee(r, "etc/default/grub.d/55-unaios-instalacion.cfg")
    comprobar("parámetro de arranque",
              g is not None and 'resume=/dev/mapper/luks-W"' in g and "CRYPTODISK" not in g, g)
    salida = subprocess.run(
        ["sh", "-c", 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"; . "$1"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"', "x",
         os.path.join(r, "etc/default/grub.d/55-unaios-instalacion.cfg")], capture_output=True, text=True, check=False)
    comprobar("el archivo de GRUB es válido",
              salida.stdout.strip() == "quiet splash resume=/dev/mapper/luks-W", salida.stdout + salida.stderr)

    pW5 = dict(pW, device=contenedor("W5"))
    r = raiz_nueva(BASE)
    arranque, reanudacion = m.completar_cifrado(r, [pB, pR, pW5], None)
    c = lee(r, "etc/crypttab").splitlines()
    comprobar("sin hibernación: llave con ranura",
              reanudacion is None
              and c[2].split()[2:] == ["/etc/cryptsetup-keys.d/luks-W.key", "luks,discard,key-slot=1"], c[2])
    origen = m.configurar_reanudacion(r, reanudacion)
    bloqueo = lee(r, "etc/systemd/sleep.conf.d/50-unaios-hibernacion.conf")
    comprobar("sin hibernación: RESUME=none y «Hibernar» retirado",
              origen is None and lee(r, "etc/initramfs-tools/conf.d/resume") == "RESUME=none\n"
              and bloqueo is not None and "AllowHibernation=no" in bloqueo)
    m.escribir_ajustes_de_grub(r, arranque, origen)
    comprobar("sin ajustes de GRUB", lee(r, "etc/default/grub.d/55-unaios-instalacion.cfg") is None)
    m.escribir_ajustes_de_grub(r, arranque, "/dev/mapper/luks-W", True)
    salida = subprocess.run(
        ["sh", "-c", 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"; . "$1"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"', "x",
         os.path.join(r, "etc/default/grub.d/55-unaios-instalacion.cfg")], capture_output=True, text=True, check=False)
    comprobar("instalado desde el modo gráfico seguro: lo conserva",
              salida.stdout.strip() == "quiet splash resume=/dev/mapper/luks-W nomodeset",
              salida.stdout + salida.stderr)
    m.escribir_ajustes_de_grub(r, arranque, origen, True)
    salida = subprocess.run(
        ["sh", "-c", 'GRUB_CMDLINE_LINUX_DEFAULT=""; . "$1"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"', "x",
         os.path.join(r, "etc/default/grub.d/55-unaios-instalacion.cfg")], capture_output=True, text=True, check=False)
    comprobar("modo gráfico seguro sin nada más que añadir", salida.stdout.strip() == "nomodeset",
              salida.stdout + salida.stderr)
    m.escribir_ajustes_de_grub(r, arranque, origen)
    comprobar("y se retira al instalar de nuevo en modo normal",
              lee(r, "etc/default/grub.d/55-unaios-instalacion.cfg") is None)

    r = raiz_nueva("luks-R UUID=aaaa none luks\n")          # crypttab sin el intercambio
    pW6 = dict(pW, device=contenedor("W6"))
    registro.clear()
    arranque, reanudacion = m.completar_cifrado(r, [pB, pR, pW6], pW6)
    comprobar("crypttab incompleto: se renuncia a hibernar",
              reanudacion is None and "decrypt_keyctl" not in lee(r, "etc/crypttab") and bool(avisos()))

    r = raiz_nueva("")
    origen = m.configurar_reanudacion(r, libre_W)
    comprobar("sin cifrar: reanudar por UUID",
              origen == "UUID=0b37d478-d764-4d85-8fd6-34a70b06912e"
              and lee(r, "etc/initramfs-tools/conf.d/resume") == "RESUME=" + origen + "\n")
    m.configurar_reanudacion(r, None)
    m.configurar_reanudacion(r, libre_W)
    comprobar("al activar se retira el bloqueo",
              lee(r, "etc/systemd/sleep.conf.d/50-unaios-hibernacion.conf") is None)

    print("5. /boot dentro del disco cifrado (lo abre GRUB)")
    pR7 = dict(pR, device=contenedor("R7"))
    r = raiz_nueva("luks-R UUID=aaaa /crypto_keyfile.bin luks\n")
    open(os.path.join(r, "crypto_keyfile.bin"), "w").close()
    arranque, reanudacion = m.completar_cifrado(r, [pR7], None)
    comprobar("se detecta", arranque is True and reanudacion is None)
    comprobar("la contraseña pasa a PBKDF2, que GRUB entiende", m.ranuras(pR7["device"]) == {"0": "pbkdf2"},
              m.ranuras(pR7["device"]))
    comprobar("la contraseña sigue abriendo el volumen", abre(pR7["device"], FRASE))
    comprobar("no se crean llaves en disco", not os.path.exists(os.path.join(r, "etc/cryptsetup-keys.d")))
    comprobar("initramfs legible solo por el administrador",
              lee(r, "etc/initramfs-tools/conf.d/unaios-permisos") == "UMASK=0077\n")
    comprobar("crypttab con la llave del initramfs",
              lee(r, "etc/crypttab").split()[2:] == ["/crypto_keyfile.bin", "luks,discard,keyscript=/bin/cat"],
              lee(r, "etc/crypttab"))
    m.escribir_ajustes_de_grub(r, arranque, None)
    g = lee(r, "etc/default/grub.d/55-unaios-instalacion.cfg")
    comprobar("GRUB con soporte de discos cifrados", g is not None and "GRUB_ENABLE_CRYPTODISK=y" in g, g)
    antiguo = dict(pR, device=contenedor("R8", tipo="luks1"))
    try:
        m.hacer_legible_para_grub(antiguo)
        comprobar("LUKS1 no necesita cambios", abre(antiguo["device"], FRASE))
    except m.ErrorDePreparacion as error:
        comprobar("LUKS1 no necesita cambios", False, error)
    ilegible = dict(pR, device=contenedor("R9"), luksPassphrase="otra distinta")
    try:
        m.hacer_legible_para_grub(ilegible)
        comprobar("si GRUB no podría abrirlo, la instalación se detiene con un aviso claro", False)
    except m.ErrorDePreparacion:
        comprobar("si GRUB no podría abrirlo, la instalación se detiene con un aviso claro", True)

    print("6. /boot cifrado en un equipo BIOS: lo que GRUB necesita llevar dentro")
    de_calamares = {
        "keyslots": {"0": {"kdf": {"type": "pbkdf2", "hash": "sha256"}, "af": {"hash": "sha256"}},
                     "1": {"kdf": {"type": "argon2id"}, "af": {"hash": "sha1"}}},
        "digests": {"0": {"type": "pbkdf2", "hash": "sha512"}}}
    comprobar("resúmenes de las ranuras que GRUB usa y de la comprobación",
              m.modulos_de_grub_para(de_calamares) == ({"gcry_sha256", "gcry_sha512"}, []),
              m.modulos_de_grub_para(de_calamares))
    raro = {"keyslots": {"0": {"kdf": {"type": "pbkdf2", "hash": "blake2b-512"}, "af": {"hash": "sha1"}}},
            "digests": {"0": {"type": "pbkdf2", "hash": "sha384"}}}
    comprobar("algoritmo que GRUB no tiene",
              m.modulos_de_grub_para(raro) == ({"gcry_sha1", "gcry_sha512"}, ["blake2b-512"]),
              m.modulos_de_grub_para(raro))
    comprobar("cabecera vacía", m.modulos_de_grub_para({}) == (set(), []))

    # Un volumen como los que crea el instalador (SHA-512), con su llave de arranque.
    pR10 = dict(pR, device=contenedor("R10", resumen="sha512"))
    r = raiz_nueva("luks-R UUID=aaaa /crypto_keyfile.bin luks\n")
    llave = os.path.join(r, "crypto_keyfile.bin")
    with open(llave, "wb") as archivo:
        archivo.write(os.urandom(2048))
    os.chmod(llave, 0o600)
    sh("cryptsetup", "luksAddKey", "--batch-mode", "--pbkdf-memory", "65536", "--iter-time", "200",
       "--key-file=-", pR10["device"], llave, entrada=FRASE.encode())
    comprobar("preparado: contraseña y llave con Argon2",
              m.ranuras(pR10["device"]) == {"0": "argon2id", "1": "argon2id"}, m.ranuras(pR10["device"]))
    arranque, _reanudacion = m.completar_cifrado(r, [pR10], None)
    datos = cabecera(pR10["device"])
    tipos = {numero: ranura["kdf"]["type"] for numero, ranura in datos["keyslots"].items()}
    comprobar("contraseña y llave pasan a PBKDF2", arranque is True and tipos == {"0": "pbkdf2", "1": "pbkdf2"}, tipos)
    iteraciones = sorted(ranura["kdf"]["iterations"] for ranura in datos["keyslots"].values())
    comprobar("la llave, con la derivación mínima; la contraseña, con la completa",
              iteraciones[0] == 1000 and iteraciones[1] > 20000, iteraciones)
    comprobar("la llave sigue abriendo el volumen",
              sh("cryptsetup", "open", "--test-passphrase", "--key-file", llave, pR10["device"]).returncode == 0)
    comprobar("la contraseña sigue abriendo el volumen", abre(pR10["device"], FRASE))
    comprobar("la comprobación de la clave sigue en SHA-512", datos["digests"]["0"]["hash"] == "sha512")

    # «dpkg-divert» simulado: aparta el programa como lo haría el de verdad.
    desvios = []

    def desviar(raiz, orden, **_opciones):
        desvios.append(orden)
        real = os.path.join(raiz, m.GRUB_INSTALL)
        if orden[0] != "dpkg-divert" or not os.path.isfile(real):
            return 1, ""
        if not os.path.exists(os.path.join(raiz, m.GRUB_INSTALL_ORIGINAL)):
            os.rename(real, os.path.join(raiz, m.GRUB_INSTALL_ORIGINAL))
        return 0, ""

    def sistema_con_grub(modulos=("gcry_sha256", "gcry_sha512")):
        raiz = raiz_nueva("")
        os.makedirs(os.path.join(raiz, "usr/sbin"))
        os.makedirs(os.path.join(raiz, "usr/lib/grub/i386-pc"))
        with open(os.path.join(raiz, m.GRUB_INSTALL), "w", encoding="utf-8") as archivo:
            archivo.write("#!/bin/sh\necho original\n")
        os.chmod(os.path.join(raiz, m.GRUB_INSTALL), 0o755)
        for modulo in modulos:
            open(os.path.join(raiz, "usr/lib/grub/i386-pc", modulo + ".mod"), "w").close()
        return raiz

    en_destino_real = m.en_destino
    m.en_destino = desviar
    try:
        r = sistema_con_grub()
        comprobar("volumen del instalador: hace falta SHA-512",
                  m.preparar_grub_para_cifrado(r, pR10) == ["gcry_sha256", "gcry_sha512"])
        comprobar("se aparta el programa original con dpkg-divert",
                  desvios[-1] == ["dpkg-divert", "--local", "--rename", "--divert", "/usr/sbin/grub-install.distrib",
                                  "--add", "/usr/sbin/grub-install"], desvios[-1:])
        envoltorio = lee(r, m.GRUB_INSTALL) or ""
        comprobar("queda el envoltorio, ejecutable, y el original aparte",
                  'MODULOS="gcry_sha256 gcry_sha512"' in envoltorio
                  and permisos(os.path.join(r, m.GRUB_INSTALL)) == 0o755
                  and lee(r, m.GRUB_INSTALL_ORIGINAL) == "#!/bin/sh\necho original\n", envoltorio[:200])
        comprobar("repetirlo no estropea nada",
                  m.preparar_grub_para_cifrado(r, pR10) == ["gcry_sha256", "gcry_sha512"]
                  and lee(r, m.GRUB_INSTALL) == envoltorio
                  and lee(r, m.GRUB_INSTALL_ORIGINAL) == "#!/bin/sh\necho original\n")

        r = sistema_con_grub()
        hechos = len(desvios)
        comprobar("volumen con SHA-256: no se toca nada",
                  m.preparar_grub_para_cifrado(r, pR7) == [] and len(desvios) == hechos
                  and lee(r, m.GRUB_INSTALL) == "#!/bin/sh\necho original\n")
        comprobar("LUKS1: no se toca nada",
                  m.preparar_grub_para_cifrado(r, antiguo) == [] and len(desvios) == hechos)

        def debe_detenerse(nombre, raiz, particion):
            try:
                m.preparar_grub_para_cifrado(raiz, particion)
                comprobar(nombre, False, "no se detuvo")
            except m.ErrorDePreparacion:
                comprobar(nombre, lee(raiz, m.GRUB_INSTALL) == "#!/bin/sh\necho original\n",
                          "grub-install quedó cambiado")

        debe_detenerse("si GRUB no trae el módulo, la instalación se detiene",
                       sistema_con_grub(modulos=("gcry_sha256",)), pR10)
        m.en_destino = lambda raiz, orden, **_opciones: (1, "")
        debe_detenerse("si no se puede apartar el programa, la instalación se detiene", sistema_con_grub(), pR10)
    finally:
        m.en_destino = en_destino_real

    # El envoltorio, ejecutado de verdad con un «original» que repite lo que recibe.
    eco = os.path.join(T, "eco")
    with open(eco, "w", encoding="utf-8") as archivo:
        archivo.write('#!/bin/sh\nfor a in "$@"; do printf "[%s]" "$a"; done\n')
    os.chmod(eco, 0o755)
    guion = os.path.join(T, "grub-install")
    with open(guion, "w", encoding="utf-8") as archivo:
        archivo.write(m.texto_del_envoltorio(["gcry_sha512"], original=eco))
    os.chmod(guion, 0o755)

    def envuelto(*argumentos):
        return subprocess.run([guion] + list(argumentos), capture_output=True, text=True, check=False).stdout

    comprobar("sintaxis del envoltorio", sh("sh", "-n", guion).returncode == 0)
    comprobar("BIOS: añade los módulos",
              envuelto("--target=i386-pc", "--recheck", "--force", "/dev/sda")
              == "[--modules=gcry_sha512][--target=i386-pc][--recheck][--force][/dev/sda]",
              envuelto("--target=i386-pc", "--recheck", "--force", "/dev/sda"))
    comprobar("BIOS, opción separada", envuelto("--target", "i386-pc", "/dev/sda")
              == "[--modules=gcry_sha512][--target][i386-pc][/dev/sda]", envuelto("--target", "i386-pc", "/dev/sda"))
    comprobar("UEFI: no cambia nada",
              envuelto("--target=x86_64-efi", "--efi-directory=/boot/efi")
              == "[--target=x86_64-efi][--efi-directory=/boot/efi]")
    comprobar("módulos pedidos a mano: se suman",
              envuelto("--modules=part_gpt lvm", "--target=i386-pc", "/dev/sda")
              == "[--modules=part_gpt lvm][--target=i386-pc][/dev/sda][--modules=part_gpt lvm gcry_sha512]",
              envuelto("--modules=part_gpt lvm", "--target=i386-pc", "/dev/sda"))
    comprobar("argumentos con espacios intactos",
              envuelto("--target=i386-pc", "--boot-directory=/mnt/a b", "/dev/sda")
              == "[--modules=gcry_sha512][--target=i386-pc][--boot-directory=/mnt/a b][/dev/sda]")
    esperado = "[/dev/sda]" if os.path.isdir("/sys/firmware/efi") else "[--modules=gcry_sha512][/dev/sda]"
    comprobar("sin objetivo: decide el tipo de arranque del equipo", envuelto("/dev/sda") == esperado,
              envuelto("/dev/sda"))
    with open(guion, "w", encoding="utf-8") as archivo:
        archivo.write(m.texto_del_envoltorio(["gcry_sha512"], original=os.path.join(T, "no-existe")))
    falta = subprocess.run([guion, "/dev/sda"], capture_output=True, text=True, check=False)
    comprobar("sin el programa original: error claro", falta.returncode == 127 and "no se encuentra" in falta.stderr,
              (falta.returncode, falta.stderr))

    print("7. destino del cargador en el particionado manual (BIOS)")
    discos = {"/dev/sda", "/dev/sdb", "/dev/nvme0n1"}
    m.es_disco = lambda nodo: nodo in discos
    m.disco_de = lambda dispositivo: {"/dev/sdb2": "/dev/sdb"}.get(dispositivo, "")

    def sesion(dispositivos, elecciones=()):
        lineas = ["=== START CALAMARES 3.3.14",
                  "2026-12-25 - 14:25:15 [6]:     LIST OF DETECTED DEVICES: ",
                  "2026-12-25 - 14:25:15 [6]:     .. node\tcapacity\tname\tprettyName ",
                  '2026-12-25 - 14:25:15 [6]:     .. "/dev/zzz" 1 DevName$0 DevNamePretty$0 ',
                  "2026-12-25 - 14:25:15 [6]:     .. 1 devices detected. ",
                  "2026-12-25 - 14:28:31 [6]:     LIST OF DETECTED DEVICES: ",
                  "2026-12-25 - 14:28:31 [6]:     .. node\tcapacity\tname\tprettyName "]
        lineas += ['2026-12-25 - 14:28:31 [6]:     .. "%s" 32212254720 DevName$56e2 DevNamePretty$e35a ' % d
                   for d in dispositivos]
        lineas += ["2026-12-25 - 14:28:31 [6]:     .. %d devices detected. " % len(dispositivos),
                   "2026-12-25 - 14:28:31 [6]: OsproberEntryList PartUtils::runOsprober(DeviceModel*)",
                   '2026-12-25 - 14:28:31 [6]:     .. "/dev/sdb" 1 esto ya no es la lista ']
        lineas += ['2026-12-25 - 14:30:00 [6]:     PCM::setBootLoaderInstallPath "%s" ' % e for e in elecciones]
        lineas += ["2026-12-25 - 14:35:43 [6]:     FillGlobalStorageJob writing empty bootLoader value "]
        return "\n".join(lineas) + "\n"

    manual = [{"mountPoint": "/", "device": "/dev/sdb2", "fs": "ext4"}]
    recuperar = m.recuperar_destino_del_cargador
    comprobar("se recupera el disco que se veía en pantalla",
              recuperar(manual, "bios", {}, sesion(["/dev/sda", "/dev/sdb"])) == "/dev/sda")
    comprobar("vale la última lista de discos y solo los discos enteros",
              recuperar(manual, "bios", {}, sesion(["/dev/vg0", "/dev/nvme0n1", "/dev/sda"])) == "/dev/nvme0n1")
    comprobar("«No instalar el gestor de arranque» se respeta",
              recuperar(manual, "bios", {}, sesion(["/dev/sda"], ["/dev/sda", ""])) is None)
    comprobar("una elección anterior de no instalarlo, luego cambiada, no cuenta",
              recuperar(manual, "bios", {}, sesion(["/dev/sda"], ["", "/dev/sdb"])) == "/dev/sda")
    comprobar("si el instalador sí anotó el destino, no se toca",
              recuperar(manual, "bios", {"installPath": "/dev/sdb"}, sesion(["/dev/sda"])) is None)
    comprobar("UEFI: no se toca", recuperar(manual, "efi", {}, sesion(["/dev/sda"])) is None)
    comprobar("sin lista de discos: el disco del sistema",
              recuperar(manual, "bios", {}, "=== START CALAMARES\nnada útil\n") == "/dev/sdb")
    registro.clear()
    comprobar("sin registro: no se adivina, y se avisa",
              recuperar(manual, "bios", {}, "") is None and bool(avisos()), registro)
    registro.clear()
    comprobar("sin ningún disco reconocible: se avisa",
              recuperar([{"mountPoint": "/", "device": "/dev/x"}], "bios", {}, sesion(["/dev/vg0"])) is None
              and bool(avisos()), registro)
    comprobar("lectura de la elección",
              m.eleccion_de_cargador(sesion([], ["/dev/sda"])) == "/dev/sda"
              and m.eleccion_de_cargador(sesion([], ["/dev/sda", ""])) == ""
              and m.eleccion_de_cargador(sesion([])) is None)


# ── unaios-finalize ──────────────────────────────────────────────────────────
def probar_finalizar():
    print("8. registro de la instalación")
    m = cargar("unaios-finalize")
    cache, raiz = os.path.join(T, "cache"), os.path.join(T, "instalado")
    os.makedirs(os.path.join(cache, "calamares"))
    os.makedirs(raiz)
    entorno = {clave: os.environ.get(clave) for clave in ("XDG_CACHE_HOME", "HOME")}
    os.environ["XDG_CACHE_HOME"] = cache
    os.environ["HOME"] = os.path.join(T, "nadie")
    try:
        destino = os.path.join(raiz, "var/log/unaios-instalacion.log")
        if not os.path.isfile("/root/.cache/calamares/session.log"):
            comprobar("sin registro: no crea nada",
                      m.guardar_registro(raiz) is False and not os.path.exists(destino))
        contenido = "línea 1\nlínea 2 — ñ\n".encode("utf-8") * 2000
        with open(os.path.join(cache, "calamares/session.log"), "wb") as archivo:
            archivo.write(contenido)
        comprobar("con registro: se copia", m.guardar_registro(raiz) is True)
        with open(destino, "rb") as archivo:
            comprobar("contenido idéntico", archivo.read() == contenido)
        comprobar("permisos 600", permisos(destino) == 0o600, oct(permisos(destino)))
        # Si ya había algo (incluso un enlace que apunta fuera), se sustituye sin seguirlo.
        os.remove(destino)
        fuera = os.path.join(T, "fuera")
        with open(fuera, "w", encoding="utf-8") as archivo:
            archivo.write("intacto")
        os.symlink(fuera, destino)
        comprobar("enlace previo: se sustituye", m.guardar_registro(raiz) is True and not os.path.islink(destino))
        with open(fuera, encoding="utf-8") as archivo:
            comprobar("el archivo de fuera queda intacto", archivo.read() == "intacto")
        comprobar("permisos 600 tras sustituir", permisos(destino) == 0o600)
    finally:
        for clave, valor in entorno.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


# ── unaios-cerrar ────────────────────────────────────────────────────────────
def probar_cerrar():
    print("9. soltar el disco al terminar")
    m = cargar("unaios-cerrar")
    nombres = ("unaios-prueba-R", "unaios-prueba-W")
    bucles = []
    abierto = None

    def bucle(nombre, megas):
        archivo = os.path.join(T, nombre)
        sh("truncate", "-s", "%dM" % megas, archivo)
        dispositivo = sh("losetup", "--find", "--show", archivo).stdout.decode().strip()
        if dispositivo:
            bucles.append(dispositivo)
        return dispositivo

    def estado():
        with open("/proc/swaps", encoding="utf-8") as archivo:
            activos = archivo.read()
        existe_w = os.path.exists("/dev/mapper/" + nombres[1])
        return (os.path.exists("/dev/mapper/" + nombres[0]), existe_w,
                existe_w and os.path.realpath("/dev/mapper/" + nombres[1]) in activos,
                bool(dP) and dP in activos)

    dR, dW, dP = bucle("cerrar-R", 64), bucle("cerrar-W", 64), bucle("cerrar-P", 32)
    try:
        if not (dR and dW and dP):
            omitidas.append("soltar el disco (no hay dispositivos de bucle disponibles)")
            return
        for dispositivo, nombre in ((dR, nombres[0]), (dW, nombres[1])):
            sh("cryptsetup", "luksFormat", "--batch-mode", "--type", "luks2", "--pbkdf-memory", "65536",
               "--iter-time", "100", "--key-file=-", dispositivo, entrada=FRASE.encode())
            sh("cryptsetup", "open", "--key-file=-", dispositivo, nombre, entrada=FRASE.encode())
        sh("mkswap", "/dev/mapper/" + nombres[1])
        sh("mkswap", dP)
        if sh("swapon", "/dev/mapper/" + nombres[1]).returncode != 0 or sh("swapon", dP).returncode != 0:
            omitidas.append("soltar el disco (este entorno no deja activar intercambio de prueba)")
            return
        almacen["partitions"] = [
            {"mountPoint": "/", "device": dR, "luksMapperName": nombres[0], "fs": "ext4"},
            {"device": dW, "luksMapperName": nombres[1], "fs": "linuxswap", "claimed": True},
            {"device": dP, "fs": "linuxswap", "claimed": True},
            {"device": "/dev/null", "fs": "linuxswap", "claimed": False},                  # intercambio ajeno
            {"device": "/dev/null", "luksMapperName": "no;valido", "mountPoint": "/x", "fs": "ext4"},
        ]
        registro.clear()
        comprobar("preparado: todo abierto y activo", estado() == (True, True, True, True), estado())
        # Mientras algo use la raíz no debe cerrarse, pero el resto sí.
        abierto = os.open("/dev/mapper/" + nombres[0], os.O_RDONLY)
        comprobar("nunca falla", m.run() is None)
        comprobar("volumen en uso: se deja abierto; intercambio soltado",
                  estado() == (True, False, False, False), estado())
        os.close(abierto)
        abierto = None
        comprobar("segunda pasada sin errores", m.run() is None)
        comprobar("todo cerrado", estado() == (False, False, False, False), estado())
        comprobar("sin avisos", not avisos(), avisos())
        # Sin memoria de sobra no se desactiva el intercambio.
        sh("cryptsetup", "open", "--key-file=-", dW, nombres[1], entrada=FRASE.encode())
        sh("swapon", "/dev/mapper/" + nombres[1])
        real = m.memoria_disponible
        m.memoria_disponible = lambda: 0
        m.run()
        m.memoria_disponible = real
        comprobar("sin memoria libre: el intercambio se deja activo", estado()[1:3] == (True, True), estado())
        almacen["partitions"] = None
        comprobar("sin particiones: no hace nada", m.run() is None)
    finally:
        if abierto is not None:
            os.close(abierto)
        almacen.pop("partitions", None)
        sh("swapoff", "/dev/mapper/" + nombres[1])
        if dP:
            sh("swapoff", dP)
        for nombre in nombres:
            if os.path.exists("/dev/mapper/" + nombre):
                sh("cryptsetup", "close", nombre)
        for dispositivo in bucles:
            sh("losetup", "-d", dispositivo)


def principal():
    if os.geteuid() != 0:
        print("Estas pruebas crean volúmenes cifrados de prueba: hay que ejecutarlas como root.", file=sys.stderr)
        return 2
    for herramienta in ("cryptsetup", "losetup", "mkswap", "swapon", "truncate"):
        if shutil.which(herramienta) is None:
            print("Falta «%s»." % herramienta, file=sys.stderr)
            return 2
    try:
        probar_preparar()
        probar_finalizar()
        probar_cerrar()
    finally:
        shutil.rmtree(T, ignore_errors=True)
    for nombre in omitidas:
        print("  (omitida: %s)" % nombre)
    print("\nRESULTADO:", "todo bien" if not fallos else "FALLOS: " + ", ".join(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(principal())
