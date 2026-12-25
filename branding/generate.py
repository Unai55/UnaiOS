#!/usr/bin/env python3
"""Genera todos los recursos gráficos de UnaiOS a partir de código y SVG.

Salida (con la misma estructura que tendrá en el sistema instalado):

    <out>/usr/share/wallpapers/...        fondos de pantalla (claro y oscuro)
    <out>/usr/share/grub/themes/unaios/   tema del menú de arranque
    <out>/usr/share/plymouth/themes/...   animación de arranque
    <out>/usr/share/unaios/branding/      logotipos
    <out>/usr/share/icons/hicolor/...     iconos de las aplicaciones propias
    <out>/etc/calamares/branding/unaios/  imágenes del instalador
    <out>/usr/share/plasma/look-and-feel/ vistas previas de los temas globales

Uso: generate.py <directorio-de-salida> [--rapido]
"""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent

# ── Paleta de la marca ───────────────────────────────────────────────────────
ACCENT = "#5B8CFF"
VIOLET = "#8B6CFF"
TEAL = "#22D3C5"
INK = "#0B1020"
SURFACE = "#131A2E"
TEXT = "#E6EAF5"
MUTED = "#8C94AB"


def rgb(value: str) -> np.ndarray:
    value = value.lstrip("#")
    return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def rgb8(value: str, alpha: int | None = None) -> tuple:
    value = value.lstrip("#")
    out = tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    return out if alpha is None else out + (alpha,)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ramp(stops, t):
    """Interpola una lista de (posición, color) sobre la matriz t (0..1)."""
    positions = np.array([p for p, _ in stops], dtype=np.float32)
    colors = np.stack([rgb(c) for _, c in stops])
    out = np.empty(t.shape + (3,), dtype=np.float32)
    for channel in range(3):
        out[..., channel] = np.interp(t, positions, colors[:, channel])
    return out


def find_font(pattern: str) -> str:
    """Localiza un archivo de fuente con fontconfig."""
    result = subprocess.run(["fc-match", "-f", "%{file}", pattern],
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def render_svg(path: Path, size: int) -> Image.Image:
    data = subprocess.run(["rsvg-convert", "-w", str(size), "-h", str(size), str(path)],
                          capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(data)).convert("RGBA")


def save_png(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "PNG", optimize=True)


def save_jpg(image: Image.Image, path: Path, quality: int = 94) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(path, "JPEG", quality=quality, subsampling=0, optimize=True)


# ── Fondos de pantalla ───────────────────────────────────────────────────────
# Cada fondo es un paisaje abstracto: cielo en degradado, un resplandor en el
# horizonte y varias capas de colinas suaves. Todo se calcula por píxel, así
# que sale nítido a cualquier resolución.

WALLPAPERS = {
    "UnaiOS": {
        "name": "Alba",
        "seed": 7,
        "dark": {
            "sky": [(0.0, "#04060F"), (0.30, "#0A1030"), (0.55, "#1B1F5E"), (0.72, "#3F3596"), (1.0, "#5E49B8")],
            "glow": ("#FF86B8", 0.42), "glow2": ("#6FA2FF", 0.30),
            "ridges": ["#4A3FA6", "#37389A", "#272F80", "#182260", "#0D1740", "#080E28"],
            "rim": "#9FB6FF", "stars": 0.9,
        },
        "light": {
            "sky": [(0.0, "#CFE0FF"), (0.35, "#E4ECFF"), (0.60, "#F6EAF7"), (0.78, "#FFE3D6"), (1.0, "#FFD9C7")],
            "glow": ("#FFC7A6", 0.55), "glow2": ("#FFFFFF", 0.45),
            "ridges": ["#C4CCFF", "#A9B7FB", "#8D9FF4", "#7186EA", "#566CDB", "#4458C4"],
            "rim": "#FFFFFF", "stars": 0.0,
        },
    },
    "UnaiOS-Brasa": {
        "name": "Brasa",
        "seed": 21,
        "dark": {
            "sky": [(0.0, "#0A0510"), (0.30, "#1E0B28"), (0.55, "#4A1238"), (0.72, "#8C2440"), (1.0, "#C9483A")],
            "glow": ("#FFB45E", 0.55), "glow2": ("#FF6B6B", 0.30),
            "ridges": ["#8A2B4E", "#6C2148", "#4F193F", "#361233", "#210B24", "#130616"],
            "rim": "#FFC08A", "stars": 0.6,
        },
        "light": {
            "sky": [(0.0, "#FFE9D6"), (0.35, "#FFF1E2"), (0.60, "#FFE2D2"), (0.78, "#FFCDB8"), (1.0, "#FFBFA6")],
            "glow": ("#FFF3C9", 0.60), "glow2": ("#FFFFFF", 0.40),
            "ridges": ["#FFC3B0", "#FBA898", "#F28C84", "#E47076", "#CF586C", "#B64661"],
            "rim": "#FFFFFF", "stars": 0.0,
        },
    },
    "UnaiOS-Bosque": {
        "name": "Bosque",
        "seed": 33,
        "dark": {
            "sky": [(0.0, "#030B0E"), (0.30, "#06181E"), (0.55, "#0B2E33"), (0.72, "#135049"), (1.0, "#1F7A63")],
            "glow": ("#B9F27C", 0.38), "glow2": ("#3BE0C4", 0.32),
            "ridges": ["#1C6B5C", "#16564F", "#114342", "#0C3136", "#082229", "#05151B"],
            "rim": "#A6F0D8", "stars": 0.7,
        },
        "light": {
            "sky": [(0.0, "#D5F3EC"), (0.35, "#E6F8F1"), (0.60, "#F2FBEA"), (0.78, "#F8F6D2"), (1.0, "#F5EFC0")],
            "glow": ("#FFF6B8", 0.55), "glow2": ("#FFFFFF", 0.40),
            "ridges": ["#BDE9D6", "#9FDCC6", "#7FCBB4", "#5FB7A1", "#439F8C", "#2F8676"],
            "rim": "#FFFFFF", "stars": 0.0,
        },
    },
    "UnaiOS-Grafito": {
        "name": "Grafito",
        "seed": 54,
        "dark": {
            "sky": [(0.0, "#050608"), (0.30, "#0C0E13"), (0.55, "#171A22"), (0.72, "#262B37"), (1.0, "#3A4152")],
            "glow": ("#8FA3C8", 0.30), "glow2": ("#5B8CFF", 0.18),
            "ridges": ["#343B4B", "#2A303E", "#212631", "#191D26", "#12151C", "#0B0D12"],
            "rim": "#AEB9D4", "stars": 0.5,
        },
        "light": {
            "sky": [(0.0, "#E3E7EF"), (0.35, "#EEF1F6"), (0.60, "#F5F6FA"), (0.78, "#F1F1F5"), (1.0, "#E9EAF0")],
            "glow": ("#FFFFFF", 0.60), "glow2": ("#DCE6FF", 0.40),
            "ridges": ["#D5DAE5", "#C2C9D8", "#AEB6C9", "#99A2B8", "#848EA6", "#707A93"],
            "rim": "#FFFFFF", "stars": 0.0,
        },
    },
}

WALLPAPER_SIZES = [(3840, 2160), (2560, 1440), (1920, 1080)]


def render_wallpaper(width: int, height: int, spec: dict, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    aspect = width / height
    ys = (np.arange(height, dtype=np.float32) + 0.5) / height
    xs = (np.arange(width, dtype=np.float32) + 0.5) / height  # x en unidades de alto
    x, y = np.meshgrid(xs, ys)
    pixel = 1.0 / height

    image = ramp(spec["sky"], y / 0.74)  # el cielo termina hacia el 74 % de la altura

    # Estrellas tenues en la parte alta (solo variantes oscuras)
    if spec["stars"] > 0:
        count = int(260 * aspect)
        star_layer = np.zeros((height, width), dtype=np.float32)
        sx = rng.uniform(0, width, count)
        sy = rng.uniform(0, height * 0.52, count) ** 1.0
        brightness = rng.uniform(0.15, 0.75, count) * spec["stars"]
        radius = rng.uniform(0.6, 1.5, count) * (height / 2160.0)
        for cx, cy, b, r in zip(sx, sy, brightness, radius):
            x0, x1 = int(max(cx - 4 * r - 1, 0)), int(min(cx + 4 * r + 2, width))
            y0, y1 = int(max(cy - 4 * r - 1, 0)), int(min(cy + 4 * r + 2, height))
            if x0 >= x1 or y0 >= y1:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
            spot = np.exp(-((gx - cx) ** 2 + (gy - cy) ** 2) / (2 * r * r)) * b
            fade = 1.0 - smoothstep(0.30, 0.52, cy / height)
            star_layer[y0:y1, x0:x1] = np.maximum(star_layer[y0:y1, x0:x1], spot * fade)
        image = 1.0 - (1.0 - image) * (1.0 - star_layer[..., None] * rgb("#DDE6FF"))

    # Resplandor del horizonte (mezcla tipo "pantalla")
    def glow(color, strength, cx, cy, rx, ry):
        nonlocal image
        d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
        g = np.exp(-d * 1.6) * strength
        image = 1.0 - (1.0 - image) * (1.0 - g[..., None] * rgb(color))

    glow(spec["glow"][0], spec["glow"][1], aspect * 0.64, 0.70, aspect * 0.42, 0.20)
    glow(spec["glow2"][0], spec["glow2"][1], aspect * 0.30, 0.66, aspect * 0.50, 0.26)

    # Capas de colinas, de la más lejana a la más cercana
    ridges = spec["ridges"]
    rim = rgb(spec["rim"])
    count = len(ridges)
    for index, color in enumerate(ridges):
        depth = index / (count - 1)
        base = 0.585 + 0.33 * depth ** 1.15
        line = np.full(width, base, dtype=np.float32)
        u = xs / aspect
        for harmonic in range(3):
            amplitude = (0.050 - 0.012 * harmonic) * (0.55 + 0.75 * depth) * rng.uniform(0.6, 1.0)
            frequency = rng.uniform(0.55, 1.25) * (1.0 + harmonic * 1.15)
            phase = rng.uniform(0, 2 * math.pi)
            line += amplitude * np.sin(2 * math.pi * frequency * u + phase)
        distance = y - line[None, :]
        coverage = smoothstep(-1.1 * pixel, 1.1 * pixel, distance)

        layer_color = rgb(color)
        highlight = np.exp(-np.clip(distance, 0, None) / (0.030 + 0.030 * depth))
        shade = np.clip(distance / 0.45, 0, 1)
        layer = (layer_color[None, None, :] * (1.0 - 0.32 * shade[..., None])
                 + (rim - layer_color)[None, None, :] * (highlight * (0.34 - 0.20 * depth))[..., None])
        # Bruma: las capas lejanas se funden un poco con el cielo
        haze = 0.30 * (1.0 - depth) ** 2
        layer = layer * (1.0 - haze) + image * haze
        image = image * (1.0 - coverage[..., None]) + layer * coverage[..., None]

    # Viñeta suave y grano fino (evita el bandeado de los degradados)
    vx = (x / aspect - 0.5) * 2.0
    vy = (y - 0.5) * 2.0
    vignette = 1.0 - 0.16 * np.clip(vx * vx * 0.55 + vy * vy * 0.75, 0, 1.4)
    image *= vignette[..., None]
    image += rng.normal(0.0, 0.0045, size=(height, width, 1)).astype(np.float32)
    image += rng.uniform(-0.5 / 255, 0.5 / 255, size=image.shape).astype(np.float32)

    return Image.fromarray((np.clip(image, 0, 1) * 255.0 + 0.5).astype(np.uint8), "RGB")


def build_wallpapers(out: Path, quick: bool) -> dict[str, Image.Image]:
    previews = {}
    sizes = WALLPAPER_SIZES[-1:] if quick else WALLPAPER_SIZES
    for package, definition in WALLPAPERS.items():
        base = out / "usr/share/wallpapers" / package
        for variant, folder in (("light", "images"), ("dark", "images_dark")):
            master = render_wallpaper(*sizes[0], definition[variant], definition["seed"])
            for width, height in sizes:
                image = master if (width, height) == sizes[0] else master.resize((width, height), Image.LANCZOS)
                save_jpg(image, base / "contents" / folder / f"{width}x{height}.jpg")
            previews[f"{package}:{variant}"] = master.resize((1920, 1080), Image.LANCZOS)
            print(f"  fondo {definition['name']} ({variant})")
        save_jpg(previews[f"{package}:dark"].resize((500, 281), Image.LANCZOS),
                 base / "contents/screenshot.jpg", quality=88)
        metadata = {
            "KPlugin": {
                "Authors": [{"Name": "UnaiOS"}],
                "Id": package,
                "License": "CC-BY-SA-4.0",
                "Name": definition["name"],
            }
        }
        (base / "metadata.json").write_text(json.dumps(metadata, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    return previews


# ── Logotipos e iconos ───────────────────────────────────────────────────────

def wordmark(text: str, size: int, color: str, weight: str = "semibold") -> Image.Image:
    font = ImageFont.truetype(find_font(f"Inter:{weight}"), size)
    box = font.getbbox(text)
    image = Image.new("RGBA", (box[2] - box[0] + 8, box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(image).text((4 - box[0], 4 - box[1]), text, font=font, fill=rgb8(color, 255))
    return image


def logo_lockup(tile: int, text_size: int, gap: int, color: str = TEXT) -> Image.Image:
    """Logotipo con el nombre debajo, sobre fondo transparente."""
    mark = render_svg(HERE / "logo.svg", tile)
    label = wordmark("UnaiOS", text_size, color)
    width = max(mark.width, label.width)
    image = Image.new("RGBA", (width, mark.height + gap + label.height), (0, 0, 0, 0))
    image.alpha_composite(mark, ((width - mark.width) // 2, 0))
    image.alpha_composite(label, ((width - label.width) // 2, mark.height + gap))
    return image


def build_logos(out: Path) -> None:
    branding = out / "usr/share/unaios/branding"
    branding.mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "logo.svg", branding / "logo.svg")
    shutil.copy(HERE / "logo-mono.svg", branding / "logo-mono.svg")
    for size in (64, 128, 256, 512):
        save_png(render_svg(HERE / "logo.svg", size), branding / f"logo-{size}.png")
    save_png(logo_lockup(160, 44, 26), branding / "logo-lockup.png")

    icons = out / "usr/share/icons/hicolor"
    sources = {"unaios-logo": HERE / "logo.svg"}
    for svg in sorted((HERE / "icons").glob("*.svg")):
        sources[svg.stem] = svg
    for name, svg in sources.items():
        target = icons / "scalable/apps" / f"{name}.svg"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(svg, target)
        for size in (16, 22, 24, 32, 48, 64, 128, 256):
            save_png(render_svg(svg, size), icons / f"{size}x{size}/apps/{name}.png")
    pixmaps = out / "usr/share/pixmaps"
    pixmaps.mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "logo.svg", pixmaps / "unaios-logo.svg")


# ── Menú de arranque (GRUB) ──────────────────────────────────────────────────

GRUB_ITEM_HEIGHT = 46   # igual que «item_height» en theme.txt
GRUB_BAR_HEIGHT = 4     # grosor visible de la barra de cuenta atrás

def boot_background(width: int, height: int) -> Image.Image:
    """Fondo sobrio y de pocos colores: GRUB lo decodifica en un instante."""
    scale = 2
    w, h = width * scale, height * scale
    ys = (np.arange(h, dtype=np.float32) + 0.5) / h
    xs = (np.arange(w, dtype=np.float32) + 0.5) / h
    x, y = np.meshgrid(xs, ys)
    aspect = w / h
    image = ramp([(0.0, "#070A16"), (0.6, "#0B1020"), (1.0, "#0E1530")], y)
    d = ((x - aspect * 0.5) / (aspect * 0.42)) ** 2 + ((y - 0.20) / 0.34) ** 2
    image = 1.0 - (1.0 - image) * (1.0 - (np.exp(-d * 1.8) * 0.16)[..., None] * rgb(ACCENT))
    rng = np.random.default_rng(11)
    for index, color in enumerate(["#111A3A", "#0D142E", "#0A1024"]):
        u = xs / aspect
        line = 0.80 + 0.07 * index + 0.030 * np.sin(2 * math.pi * (0.7 + 0.35 * index) * u + rng.uniform(0, 6.28)) \
            + 0.012 * np.sin(2 * math.pi * (1.9 + 0.5 * index) * u + rng.uniform(0, 6.28))
        coverage = smoothstep(-1.0 / h, 1.0 / h, y - line[None, :])
        image = image * (1.0 - coverage[..., None]) + rgb(color)[None, None, :] * coverage[..., None]
    big = Image.fromarray((np.clip(image, 0, 1) * 255.0 + 0.5).astype(np.uint8), "RGB")
    return big.resize((width, height), Image.LANCZOS)


def rounded_box(size: int, radius: int, fill: tuple, outline: tuple | None = None, scale: int = 4,
                height: int | None = None) -> Image.Image:
    height = size if height is None else height
    big = Image.new("RGBA", (size * scale, height * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle((0, 0, size * scale - 1, height * scale - 1), radius * scale, fill=fill,
                           outline=outline, width=scale if outline else 0)
    return big.resize((size, height), Image.LANCZOS)


def nine_slice(image: Image.Image, corner: int, prefix: str, folder: Path) -> None:
    size = image.width
    spans = {"w": (0, corner), "c": (corner, size - corner), "e": (size - corner, size)}
    rows = {"n": (0, corner), "c": (corner, size - corner), "s": (size - corner, size)}
    for row_name, (top, bottom) in rows.items():
        for column_name, (left, right) in spans.items():
            if row_name == "c" and column_name == "c":
                suffix = "c"
            elif row_name == "c":
                suffix = column_name
            elif column_name == "c":
                suffix = row_name
            else:
                suffix = row_name + column_name
            save_png(image.crop((left, top, right, bottom)), folder / f"{prefix}_{suffix}.png")


def build_grub_theme(out: Path) -> None:
    theme = out / "usr/share/grub/themes/unaios"
    theme.mkdir(parents=True, exist_ok=True)

    background = boot_background(1920, 1080).convert("RGBA")
    lockup = logo_lockup(132, 40, 22)
    background.alpha_composite(lockup, ((1920 - lockup.width) // 2, 132))
    save_png(background.convert("RGB"), theme / "background.png")

    # Recuadro de la entrada elegida. GRUB no reserva sitio para los bordes superior
    # e inferior de este recuadro (lo dibujaría encima de la entrada siguiente), así
    # que se compone solo de tres piezas de alto completo: izquierda, centro y
    # derecha. El alto debe coincidir con «item_height» de theme.txt.
    selection = rounded_box(64, 12, rgb8(ACCENT, 82), rgb8(ACCENT, 150), height=GRUB_ITEM_HEIGHT)
    cap = 18
    save_png(selection.crop((0, 0, cap, selection.height)), theme / "select_w.png")
    save_png(selection.crop((cap, 0, selection.width - cap, selection.height)), theme / "select_c.png")
    save_png(selection.crop((selection.width - cap, 0, selection.width, selection.height)), theme / "select_e.png")

    nine_slice(rounded_box(48, 10, rgb8("#0B1020", 235), rgb8("#27304F", 255)), 14, "terminal_box", theme)

    # Cuenta atrás. GRUB no admite barras de menos de 28 px de alto, así que la
    # línea fina se consigue con márgenes transparentes arriba y abajo.
    margin = (28 - GRUB_BAR_HEIGHT) // 2
    clear = Image.new("RGBA", (8, margin), (0, 0, 0, 0))
    save_png(clear, theme / "progress_bar_n.png")
    save_png(clear, theme / "progress_bar_s.png")
    save_png(Image.new("RGBA", (8, GRUB_BAR_HEIGHT), rgb8("#27304F", 255)), theme / "progress_bar_c.png")
    save_png(Image.new("RGBA", (8, GRUB_BAR_HEIGHT), rgb8(ACCENT, 255)), theme / "progress_highlight_c.png")

    # GRUB nombra cada fuente como «<nombre> Regular <tamaño>»; theme.txt usa esos nombres.
    fonts = {
        "inter-regular-18.pf2": ("Inter:style=Regular", "Inter", 18),
        "inter-regular-14.pf2": ("Inter:style=Regular", "Inter", 14),
        "inter-semibold-18.pf2": ("Inter:style=SemiBold", "Inter SemiBold", 18),
        "mono-14.pf2": ("JetBrains Mono:style=Regular", "JetBrains Mono", 14),
    }
    for filename, (pattern, name, size) in fonts.items():
        subprocess.run(["grub-mkfont", "-n", name, "-s", str(size), "-o", str(theme / filename),
                        find_font(pattern)], check=True, capture_output=True)


# ── Animación de arranque (Plymouth) ─────────────────────────────────────────

def build_plymouth_theme(out: Path) -> None:
    """Imágenes del tema (plugin «two-step»): logotipo, indicador y diálogo de contraseña.

    Plymouth escala todo x2 por su cuenta en pantallas de alta densidad.
    """
    theme = out / "usr/share/plymouth/themes/unaios"
    theme.mkdir(parents=True, exist_ok=True)

    save_png(logo_lockup(150, 42, 26), theme / "watermark.png")

    def spinner(size: int, turn: float) -> Image.Image:
        scale = 4
        s = size * scale
        ys, xs = np.mgrid[0:s, 0:s].astype(np.float32)
        cx = cy = (s - 1) / 2.0
        radius = np.hypot(xs - cx, ys - cy)
        angle = (np.arctan2(ys - cy, xs - cx) - turn * 2 * math.pi) % (2 * math.pi)
        thickness = s * 0.085
        ring = smoothstep(thickness / 2 + 1.5, thickness / 2 - 1.5, np.abs(radius - (s / 2 - thickness)))
        tail = np.clip(angle / (2 * math.pi * 0.80), 0, 1) ** 1.6
        tail[angle > 2 * math.pi * 0.80] = 0
        alpha = ring * tail
        color = rgb(ACCENT)[None, None, :] * (1 - tail[..., None]) + rgb(TEAL)[None, None, :] * tail[..., None]
        rgba = np.dstack([color, alpha[..., None]])
        image = Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
        return image.resize((size, size), Image.LANCZOS)

    frames = 30  # Plymouth reproduce 30 imágenes por segundo: una vuelta por segundo.
    for index in range(frames):
        save_png(spinner(44, index / frames), theme / f"throbber-{index + 1:04d}.png")

    entry = Image.new("RGBA", (320 * 4, 46 * 4), (0, 0, 0, 0))
    ImageDraw.Draw(entry).rounded_rectangle(
        (0, 0, entry.width - 1, entry.height - 1), 12 * 4,
        fill=rgb8("#161D33", 255), outline=rgb8("#33406B", 255), width=5)
    save_png(entry.resize((320, 46), Image.LANCZOS), theme / "entry.png")

    bullet = Image.new("RGBA", (12 * 4, 12 * 4), (0, 0, 0, 0))
    ImageDraw.Draw(bullet).ellipse((6, 6, bullet.width - 6, bullet.height - 6), fill=rgb8(TEXT, 255))
    save_png(bullet.resize((12, 12), Image.LANCZOS), theme / "bullet.png")

    unit = 4
    lock = Image.new("RGBA", (30 * unit, 34 * unit), (0, 0, 0, 0))
    draw = ImageDraw.Draw(lock)
    draw.arc((7 * unit, 2 * unit, 23 * unit, 22 * unit), 180, 360, fill=rgb8(MUTED, 255), width=int(3.2 * unit))
    draw.line((8.6 * unit, 12 * unit, 8.6 * unit, 17 * unit), fill=rgb8(MUTED, 255), width=int(3.2 * unit))
    draw.line((21.4 * unit, 12 * unit, 21.4 * unit, 17 * unit), fill=rgb8(MUTED, 255), width=int(3.2 * unit))
    draw.rounded_rectangle((4 * unit, 15 * unit, 26 * unit, 32 * unit), 4 * unit, fill=rgb8(MUTED, 255))
    save_png(lock.resize((30, 34), Image.LANCZOS), theme / "lock.png")


# ── Instalador (Calamares) ───────────────────────────────────────────────────

def build_installer_art(out: Path, previews: dict[str, Image.Image]) -> None:
    branding = out / "etc/calamares/branding/unaios"
    branding.mkdir(parents=True, exist_ok=True)
    save_png(render_svg(HERE / "logo.svg", 256), branding / "logo.png")
    save_png(render_svg(HERE / "logo.svg", 64), branding / "icon.png")

    banner = previews["UnaiOS:dark"].resize((960, 540), Image.LANCZOS).crop((0, 110, 960, 430)).convert("RGBA")
    shade = Image.new("RGBA", banner.size, rgb8(INK, 70))
    banner = Image.alpha_composite(banner, shade)
    lockup = logo_lockup(96, 34, 16)
    banner.alpha_composite(lockup, ((banner.width - lockup.width) // 2, (banner.height - lockup.height) // 2))
    save_png(banner.convert("RGB"), branding / "welcome.png")

    slide = previews["UnaiOS:dark"].resize((1280, 720), Image.LANCZOS).filter(ImageFilter.GaussianBlur(18)).convert("RGBA")
    slide = Image.alpha_composite(slide, Image.new("RGBA", slide.size, rgb8(INK, 120)))
    save_jpg(slide, branding / "slide-bg.jpg", quality=86)


# ── Vistas previas de los temas globales ─────────────────────────────────────

def build_theme_previews(out: Path, previews: dict[str, Image.Image]) -> None:
    for package, variant, panel, ink in (
        ("org.unaios.desktop", "dark", rgb8("#131A2E", 225), rgb8(TEXT, 255)),
        ("org.unaios.light.desktop", "light", rgb8("#F6F8FC", 230), rgb8("#1B2333", 255)),
    ):
        folder = out / "usr/share/plasma/look-and-feel" / package / "contents/previews"
        base = previews[f"UnaiOS:{variant}"].resize((1280, 720), Image.LANCZOS).convert("RGBA")
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.rounded_rectangle((330, 654, 950, 706), 16, fill=panel)
        tile = render_svg(HERE / "logo.svg", 34)
        overlay.alpha_composite(tile, (346, 663))
        for index in range(6):
            left = 500 + index * 46
            draw.rounded_rectangle((left, 665, left + 30, 695), 8, fill=ink[:3] + (60,))
        draw.rounded_rectangle((858, 672, 934, 688), 6, fill=ink[:3] + (90,))
        window = (250, 130, 1030, 560)
        draw.rounded_rectangle(window, 14, fill=panel[:3] + (245,))
        draw.rounded_rectangle((250, 130, 1030, 170), 14, fill=panel[:3] + (255,))
        for index, color in enumerate((ACCENT, "#3DDC97", "#FF5C7A")):
            draw.ellipse((980 - index * 24, 143, 994 - index * 24, 157), fill=rgb8(color, 255))
        for index in range(5):
            draw.rounded_rectangle((280, 200 + index * 44, 280 + 160 + (index * 53) % 140, 220 + index * 44), 6,
                                   fill=ink[:3] + (70,))
        composed = Image.alpha_composite(base, overlay)
        save_png(composed.resize((600, 337), Image.LANCZOS).convert("RGB"), folder / "preview.png")
        save_jpg(composed.convert("RGB"), folder / "fullscreenpreview.jpg", quality=88)

        if variant == "dark":
            # La pantalla de carga es una sola (oscura, como el arranque) y la usan los dos temas.
            splash = out / "usr/share/plasma/look-and-feel" / package / "contents/splash/images"
            save_png(render_svg(HERE / "logo.svg", 256), splash / "logo.png")
            shot = Image.new("RGBA", (1280, 720), rgb8(INK, 255))
            mark = render_svg(HERE / "logo.svg", 128)
            shot.alpha_composite(mark, ((1280 - 128) // 2, 720 // 2 - 64 - 24))
            bar = ImageDraw.Draw(shot)
            bar.rounded_rectangle((530, 416, 750, 420), 2, fill=rgb8("#1B2440", 255))
            bar.rounded_rectangle((530, 416, 660, 420), 2, fill=rgb8(ACCENT, 255))
            save_png(shot.resize((600, 337), Image.LANCZOS).convert("RGB"), folder / "splash.png")


# ── Esquemas de color (escritorio y terminal) ────────────────────────────────

SCHEMES = {
    "UnaiOSDark": {
        "name": "UnaiOS Oscuro",
        "window": "#131A2E", "window_alt": "#1A2238",
        "view": "#0E1426", "view_alt": "#131A2E",
        "button": "#1E2742", "button_alt": "#27314F",
        "header": "#0F1528", "header_alt": "#131A2E", "header_inactive": "#131A2E",
        "tooltip": "#1B2440", "tooltip_alt": "#131A2E", "tooltip_text": "#E6EAF5",
        "selection": "#5B8CFF", "selection_alt": "#3F6FE6", "selection_text": "#FFFFFF",
        "complementary": "#0B1020", "complementary_alt": "#131A2E", "complementary_text": "#E6EAF5",
        "text": "#E6EAF5", "inactive": "#8C94AB", "active": "#7AA5FF", "link": "#7AA5FF", "visited": "#B39BFF",
        "negative": "#FF5C7A", "neutral": "#FFB454", "positive": "#3DDC97",
        "focus": "#5B8CFF", "hover": "#7AA5FF",
        "disabled": "56,56,56", "icons": "Papirus-Dark", "lookandfeel": "org.unaios.desktop",
    },
    "UnaiOSLight": {
        "name": "UnaiOS Claro",
        "window": "#EFF2F8", "window_alt": "#E4E9F3",
        "view": "#FFFFFF", "view_alt": "#F5F7FB",
        "button": "#FCFDFF", "button_alt": "#E4E9F3",
        "header": "#E3E8F2", "header_alt": "#EFF2F8", "header_inactive": "#EFF2F8",
        "tooltip": "#FFFFFF", "tooltip_alt": "#EFF2F8", "tooltip_text": "#1B2333",
        "selection": "#4F7DF5", "selection_alt": "#3D6BE0", "selection_text": "#FFFFFF",
        "complementary": "#131A2E", "complementary_alt": "#1A2238", "complementary_text": "#E6EAF5",
        "text": "#1B2333", "inactive": "#6B7385", "active": "#2F5FE0", "link": "#2F5FE0", "visited": "#7A52D6",
        "negative": "#D92B4B", "neutral": "#B86E00", "positive": "#128A54",
        "focus": "#4F7DF5", "hover": "#6C93F7",
        "disabled": "112,111,110", "icons": "Papirus", "lookandfeel": "org.unaios.light.desktop",
    },
}

UI_FONT = "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
UI_FONT_SMALL = "Inter,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
UI_FONT_TITLE = "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1"
MONO_FONT = "JetBrains Mono,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"


def _triplet(value: str) -> str:
    return ",".join(str(channel) for channel in rgb8(value))


def color_groups(scheme: dict) -> str:
    """Grupos [Colors:*], [ColorEffects:*] y [WM] en el formato de KDE."""
    def group(title: str, background: str, alternate: str, text: str, inactive: str | None = None) -> str:
        on_accent = title == "Colors:Selection"
        lines = [
            f"[{title}]",
            f"BackgroundAlternate={_triplet(alternate)}",
            f"BackgroundNormal={_triplet(background)}",
            f"DecorationFocus={_triplet(scheme['focus'])}",
            f"DecorationHover={_triplet(scheme['hover'])}",
            f"ForegroundActive={_triplet(text if on_accent else scheme['active'])}",
            f"ForegroundInactive={_triplet('#DCE6FF' if on_accent else (inactive or scheme['inactive']))}",
            f"ForegroundLink={_triplet(text if on_accent else scheme['link'])}",
            f"ForegroundNegative={_triplet(scheme['negative'])}",
            f"ForegroundNeutral={_triplet(scheme['neutral'])}",
            f"ForegroundNormal={_triplet(text)}",
            f"ForegroundPositive={_triplet(scheme['positive'])}",
            f"ForegroundVisited={_triplet(text if on_accent else scheme['visited'])}",
        ]
        return "\n".join(lines)

    dark_muted = "#8C94AB"
    parts = [
        "\n".join([
            "[ColorEffects:Disabled]", f"Color={scheme['disabled']}", "ColorAmount=0", "ColorEffect=0",
            "ContrastAmount=0.65", "ContrastEffect=1", "IntensityAmount=0.1", "IntensityEffect=2",
        ]),
        "\n".join([
            "[ColorEffects:Inactive]", "ChangeSelectionColor=true", "Color=112,111,110", "ColorAmount=0.025",
            "ColorEffect=2", "ContrastAmount=0.1", "ContrastEffect=2", "Enable=false",
            "IntensityAmount=0", "IntensityEffect=0",
        ]),
        group("Colors:Button", scheme["button"], scheme["button_alt"], scheme["text"]),
        group("Colors:Complementary", scheme["complementary"], scheme["complementary_alt"],
              scheme["complementary_text"], dark_muted),
        group("Colors:Header", scheme["header"], scheme["header_alt"], scheme["text"]),
        group("Colors:Header][Inactive", scheme["header_inactive"], scheme["header_alt"], scheme["text"]),
        group("Colors:Selection", scheme["selection"], scheme["selection_alt"], scheme["selection_text"]),
        group("Colors:Tooltip", scheme["tooltip"], scheme["tooltip_alt"], scheme["tooltip_text"]),
        group("Colors:View", scheme["view"], scheme["view_alt"], scheme["text"]),
        group("Colors:Window", scheme["window"], scheme["window_alt"], scheme["text"]),
    ]
    return "\n\n".join(parts)


def wm_group(scheme: dict, with_font: bool) -> str:
    lines = ["[WM]", f"activeBackground={_triplet(scheme['header'])}", f"activeBlend={_triplet(scheme['text'])}"]
    if with_font:
        lines.append(f"activeFont={UI_FONT_TITLE}")
    lines += [
        f"activeForeground={_triplet(scheme['text'])}",
        f"inactiveBackground={_triplet(scheme['header_inactive'])}",
        f"inactiveBlend={_triplet(scheme['inactive'])}",
        f"inactiveForeground={_triplet(scheme['inactive'])}",
    ]
    return "\n".join(lines)


def konsole_scheme(description: str, background: str, foreground: str, palette: list[tuple[str, str]],
                   opacity: float) -> str:
    def faint(value: str) -> str:
        base, back = rgb(value), rgb(background)
        mixed = base * 0.66 + back * 0.34
        return ",".join(str(int(round(channel * 255))) for channel in mixed)

    lines = [
        "[Background]", f"Color={_triplet(background)}", "",
        "[BackgroundFaint]", f"Color={_triplet(background)}", "",
        "[BackgroundIntense]", f"Color={_triplet(background)}", "",
    ]
    for index, (normal, intense) in enumerate(palette):
        lines += [
            f"[Color{index}]", f"Color={_triplet(normal)}", "",
            f"[Color{index}Faint]", f"Color={faint(normal)}", "",
            f"[Color{index}Intense]", f"Color={_triplet(intense)}", "",
        ]
    lines += [
        "[Foreground]", f"Color={_triplet(foreground)}", "",
        "[ForegroundFaint]", f"Color={faint(foreground)}", "",
        "[ForegroundIntense]", f"Color={_triplet(foreground)}", "Bold=true", "",
        "[General]", "Anchor=0.5,0.5", "Blur=true", "ColorRandomization=false", f"Description={description}",
        "FillStyle=Tile", f"Opacity={opacity}", "Wallpaper=", "WallpaperFlipType=NoFlip", "WallpaperOpacity=1", "",
    ]
    return "\n".join(lines)


def build_color_schemes(out: Path) -> None:
    schemes_dir = out / "usr/share/color-schemes"
    schemes_dir.mkdir(parents=True, exist_ok=True)
    for key, scheme in SCHEMES.items():
        text = "\n\n".join([
            color_groups(scheme),
            "\n".join(["[General]", f"ColorScheme={key}", f"Name={scheme['name']}", "shadeSortColumn=true"]),
            "\n".join(["[KDE]", "contrast=4"]),
            wm_group(scheme, with_font=False),
        ]) + "\n"
        (schemes_dir / f"{key}.colors").write_text(text, encoding="utf-8")

    # Valores por defecto de todo el sistema: el tema oscuro, con sus colores
    # incluidos para que también los vean el gestor de ventanas y la pantalla de acceso.
    default = SCHEMES["UnaiOSDark"]
    kdeglobals = "\n\n".join([
        color_groups(default),
        "\n".join([
            "[General]", "ColorScheme=UnaiOSDark", f"Name={default['name']}", "shadeSortColumn=true",
            f"font={UI_FONT}", f"menuFont={UI_FONT}", f"toolBarFont={UI_FONT}",
            f"smallestReadableFont={UI_FONT_SMALL}", f"fixed={MONO_FONT}",
            "TerminalApplication=konsole", "TerminalService=org.kde.konsole.desktop",
            "BrowserApplication=firefox-esr.desktop",
        ]),
        "\n".join(["[Icons]", f"Theme={default['icons']}"]),
        "\n".join([
            "[KDE]", "AnimationDurationFactor=0.7071", f"LookAndFeelPackage={default['lookandfeel']}",
            "contrast=4", "widgetStyle=Breeze",
        ]),
        wm_group(default, with_font=True),
    ]) + "\n"
    xdg = out / "etc/xdg"
    xdg.mkdir(parents=True, exist_ok=True)
    (xdg / "kdeglobals").write_text(kdeglobals, encoding="utf-8")

    konsole = out / "usr/share/konsole"
    konsole.mkdir(parents=True, exist_ok=True)
    (konsole / "UnaiOS.colorscheme").write_text(konsole_scheme(
        "UnaiOS Oscuro", INK, TEXT,
        [("#1B2440", "#4C5674"), ("#FF5C7A", "#FF8AA0"), ("#3DDC97", "#72E8B5"), ("#FFB454", "#FFCB85"),
         ("#5B8CFF", "#8BAEFF"), ("#8B6CFF", "#AB95FF"), ("#22D3C5", "#62E4D9"), ("#C8CFE0", "#FFFFFF")],
        0.95), encoding="utf-8")
    (konsole / "UnaiOSClaro.colorscheme").write_text(konsole_scheme(
        "UnaiOS Claro", "#FAFBFE", "#1B2333",
        [("#1B2333", "#4C5674"), ("#D92B4B", "#EF4C69"), ("#128A54", "#17A866"), ("#B86E00", "#D98600"),
         ("#2F5FE0", "#4F7DF5"), ("#7A52D6", "#9471E6"), ("#0E8F86", "#12ADA2"), ("#8C94AB", "#C8CFE0")],
        1), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rapido", action="store_true", help="solo 1920x1080 (para pruebas)")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    print("Fondos de pantalla")
    previews = build_wallpapers(out, args.rapido)
    print("Logotipos e iconos")
    build_logos(out)
    print("Tema del menú de arranque")
    build_grub_theme(out)
    print("Animación de arranque")
    build_plymouth_theme(out)
    print("Imágenes del instalador")
    build_installer_art(out, previews)
    print("Vistas previas de los temas")
    build_theme_previews(out, previews)
    print("Esquemas de color")
    build_color_schemes(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
