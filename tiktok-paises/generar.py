#!/usr/bin/env python3
"""Generador de vídeos verticales para TikTok (1080x1920, 30 fps).

Uso:
    python generar.py videos/afganistan.json            # fotogramas de prueba + vídeo
    python generar.py videos/afganistan.json --prueba   # solo los 3 fotogramas de prueba
"""
import asyncio
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

# ---------------------------------------------------------------- ajustes
W, H, FPS = 1080, 1920, 30
VOZ = "es-MX-JorgeNeural"
ZONA_ABAJO = 350        # px libres abajo (interfaz de TikTok)
ZONA_DERECHA = 150      # px libres a la derecha (botones de TikTok)
MARGEN_IZQ = 70
TEXTO_ANCHO = W - ZONA_DERECHA - MARGEN_IZQ      # 860 px
TEXTO_CENTRO_X = MARGEN_IZQ + TEXTO_ANCHO // 2   # 500
TEXTO_CENTRO_Y = 880                             # centro de la zona útil
INICIO_VOZ = 0.15       # s de silencio antes de que hable
COLA = 0.6              # s extra tras la narración
AMARILLO = (255, 214, 10)
BLANCO = (255, 255, 255)

RAIZ = Path(__file__).resolve().parent
FUENTES = [
    RAIZ / "fuentes" / "Inter-Black.otf",
    Path("/usr/share/fonts/opentype/inter/Inter-Black.otf"),
    Path("C:/Windows/Fonts/ariblk.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Black.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("C:/Windows/Fonts/arialbd.ttf"),
    Path("/Library/Fonts/Arial Bold.ttf"),
]


def fuente(tam):
    for f in FUENTES:
        if f.exists():
            return ImageFont.truetype(str(f), tam)
    sys.exit("No encuentro una fuente negrita. Copia una .ttf/.otf en fuentes/Inter-Black.otf")


# ---------------------------------------------------------------- utilidades
def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def leer_env(ruta):
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def duracion_audio(ruta):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(ruta)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def texto_limpio(texto):
    """Texto sin los asteriscos de resaltado (lo que se narra)."""
    return texto.replace("*", "")


def palabras_marcadas(texto):
    """Devuelve [(palabra, resaltada)] — *así* se marca en amarillo."""
    res, dentro = [], False
    for trozo in re.split(r"(\*)", texto):
        if trozo == "*":
            dentro = not dentro
            continue
        res += [(p, dentro) for p in trozo.split()]
    return res


# ---------------------------------------------------------------- 1. fotos
# Solo fotos reales: se descartan imágenes generadas con IA, renders, mapas, dibujos...
NO_IA = re.compile(
    r"\b(ai|a\.i\.)[- ]?(generated|art|image|created)|generated (by|with) (ai|artificial)|"
    r"artificial intelligence|inteligencia artificial|midjourney|dall[-·\s]?e|stable ?diffusion|"
    r"firefly|generative|text-to-image|PD-algorithm|neural network", re.I)
NO_FOTO = re.compile(
    r"\b(map|mapa|flag|bandera|coat of arms|logo|diagram|chart|drawing|illustration|"
    r"vector|render(ing)?|3d|cgi|clip ?art|cartoon|painting|poster|stamp|banknote|coin|"
    r"screenshot|infographic)s?\b", re.I)
HEADERS_WIKI = {"User-Agent": "tiktok-paises/1.0 (generador de videos educativos)"}


def sin_html(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t or "")).strip()


def es_valida(*textos):
    t = " | ".join(textos)
    return not NO_IA.search(t) and not NO_FOTO.search(t)


def buscar_wikimedia(consulta, usadas):
    """Wikimedia Commons: fotos documentales reales del lugar, con licencia libre."""
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=HEADERS_WIKI, timeout=30, params={
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{consulta} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 40,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata|commonmetadata",
        "iiurlwidth": 2560})
    r.raise_for_status()
    paginas = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    validas = []
    for p in paginas:
        info = (p.get("imageinfo") or [{}])[0]
        md = {k: v.get("value", "") for k, v in (info.get("extmetadata") or {}).items()}
        titulo = p["title"]
        if p["pageid"] in usadas or info.get("mime") != "image/jpeg":
            continue
        if min(info.get("width", 0), info.get("height", 0)) < 1000:
            continue
        if not es_valida(titulo, md.get("Categories", ""), sin_html(md.get("ImageDescription")),
                         md.get("LicenseShortName", ""), md.get("Credit", "")):
            continue
        camara = any(m.get("name") in ("Make", "Model") for m in info.get("commonmetadata") or [])
        validas.append((camara, {
            "id": p["pageid"], "descarga": info.get("thumburl") or info["url"],
            "fuente": "Wikimedia Commons", "titulo": titulo.removeprefix("File:"),
            "autor": sin_html(md.get("Artist")) or "autor desconocido",
            "licencia": md.get("LicenseShortName", ""), "licencia_url": md.get("LicenseUrl", ""),
            "url": info.get("descriptionurl", "")}))
    # entre las 10 más relevantes, preferir las que tienen datos EXIF de cámara (foto real)
    con_camara = [m for c, m in validas[:10] if c]
    return con_camara[0] if con_camara else (validas[0][1] if validas else None)


def buscar_pexels(consulta, usadas):
    clave = os.environ.get("PEXELS_API_KEY")
    if not clave:
        print("  (sin PEXELS_API_KEY en .env: no se busca en Pexels)")
        return None
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": clave}, timeout=30,
                     params={"query": consulta, "orientation": "portrait", "per_page": 30})
    r.raise_for_status()
    for f in r.json().get("photos", []):
        if f["id"] in usadas or not es_valida(f.get("alt") or "", f.get("url", "")):
            continue
        return {"id": f["id"], "descarga": f["src"]["original"] + "?auto=compress&cs=tinysrgb&h=2400",
                "fuente": "Pexels", "titulo": f.get("alt") or "", "autor": f["photographer"],
                "autor_url": f["photographer_url"], "licencia": "Licencia de Pexels",
                "licencia_url": "https://www.pexels.com/license/", "url": f["url"]}
    return None


def descargar_foto(escena, i, carpeta, usadas):
    foto, meta_ruta = carpeta / f"foto_{i:02d}.jpg", carpeta / f"foto_{i:02d}.json"
    clave_cache = {"buscar": escena.get("buscar"), "foto": escena.get("foto"), "fuente_pedida": escena.get("fuente")}
    if foto.exists() and meta_ruta.exists():
        meta = json.loads(meta_ruta.read_text(encoding="utf-8"))
        if all(meta.get(k) == v for k, v in clave_cache.items()):
            usadas.add(meta.get("id"))
            return meta

    if escena.get("foto"):  # foto elegida a mano: ruta local o URL
        origen = escena["foto"]
        meta = {"id": origen, "fuente": "manual", "autor": escena.get("credito", "(añade 'credito' en el JSON)"),
                "url": origen if origen.startswith("http") else ""}
        if origen.startswith("http"):
            r = requests.get(origen, headers=HEADERS_WIKI, timeout=60)
            r.raise_for_status()
            foto.write_bytes(r.content)
        else:
            foto.write_bytes((RAIZ / origen).read_bytes())
    else:
        fuentes = {"wikimedia": buscar_wikimedia, "pexels": buscar_pexels}
        orden = [escena["fuente"]] if escena.get("fuente") else ["wikimedia", "pexels"]
        meta = None
        for nombre in orden:
            meta = fuentes[nombre](escena["buscar"], usadas)
            if meta:
                break
        if not meta:
            sys.exit(f"No hay foto real válida para '{escena['buscar']}'. Cambia 'buscar' o usa 'foto'.")
        r = requests.get(meta.pop("descarga"), headers=HEADERS_WIKI, timeout=60)
        r.raise_for_status()
        foto.write_bytes(r.content)
    meta.update(clave_cache)
    usadas.add(meta["id"])
    meta_ruta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  foto {i}: {meta['fuente']} — {meta['autor']}")
    return meta


def guardar_creditos(metas, carpeta, pais):
    lineas = [f"Créditos de las fotos del vídeo sobre {pais}", ""]
    for i, m in enumerate(metas, 1):
        linea = f"Escena {i}: {m.get('titulo') or 'foto'} — {m['autor']} ({m['fuente']}"
        linea += f", {m['licencia']})" if m.get("licencia") else ")"
        lineas.append(linea)
        for k in ("url", "licencia_url"):
            if m.get(k):
                lineas.append(f"    {m[k]}")
    lineas += ["", "Texto corto para la descripción de TikTok:",
               "Fotos: " + "; ".join(f"{m['autor']}" + (f" ({m['licencia']})" if m.get("licencia") else "")
                                     for m in metas)]
    (carpeta / "creditos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")

# ---------------------------------------------------------------- 2. voz
async def _tts(texto, mp3):
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, VOZ, boundary="WordBoundary")
    except TypeError:  # versiones antiguas de edge-tts ya emiten WordBoundary
        com = edge_tts.Communicate(texto, VOZ)
    tiempos = []
    with open(mp3, "wb") as f:
        async for trozo in com.stream():
            if trozo["type"] == "audio":
                f.write(trozo["data"])
            elif trozo["type"] == "WordBoundary":
                tiempos.append(trozo["offset"] / 1e7)  # unidades de 100 ns
    return tiempos


def generar_voz(escena, i, carpeta):
    mp3, info_ruta = carpeta / f"voz_{i:02d}.mp3", carpeta / f"voz_{i:02d}.json"
    narrado = texto_limpio(escena["texto"])
    if mp3.exists() and info_ruta.exists():
        info = json.loads(info_ruta.read_text(encoding="utf-8"))
        if info.get("texto") == narrado and info.get("voz") == VOZ:
            return info
    tiempos = asyncio.run(_tts(narrado, mp3))
    info = {"texto": narrado, "voz": VOZ, "duracion": duracion_audio(mp3), "palabras": tiempos}
    info_ruta.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  voz {i}: {info['duracion']:.1f} s")
    return info


# ---------------------------------------------------------------- 3. diseño
def mascara_oscura():
    """Oscurece un poco todo, más arriba (barra) y bastante más abajo."""
    m = Image.new("L", (1, H))
    for y in range(H):
        a = 55                                         # base ligera
        if y < 260:
            a += int(90 * (1 - y / 260))               # arriba, para la barra
        if y > 1050:
            a += int(165 * ((y - 1050) / (H - 1050)) ** 1.3)  # degradado inferior
        m.putpixel((0, y), min(a, 235))
    return m.resize((W, H))


def ficha_palabra(palabra, color, f, borde):
    """Palabra en RGBA con borde y sombra suave."""
    caja = f.getbbox(palabra, stroke_width=borde)
    pad = borde + 18
    tw, th = caja[2] - caja[0] + 2 * pad, caja[3] - caja[1] + 2 * pad
    org = (pad - caja[0], pad - caja[1])
    sombra = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(sombra).text((org[0] + 4, org[1] + 8), palabra, font=f, fill=170,
                                stroke_width=borde)
    sombra = sombra.filter(ImageFilter.GaussianBlur(9))
    tile = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    tile.putalpha(sombra)
    ImageDraw.Draw(tile).text(org, palabra, font=f, fill=color + (255,),
                              stroke_width=borde, stroke_fill=(15, 15, 15, 255))
    return tile, org


def maquetar_texto(texto):
    """Elige tamaño de letra y reparte las palabras en líneas dentro de la zona segura."""
    palabras = palabras_marcadas(texto)
    for tam in range(104, 50, -4):
        f = fuente(tam)
        borde = max(4, tam // 14)
        esp = f.getlength(" ")
        lineas, actual, ancho = [], [], 0
        for p, res in palabras:
            w = f.getlength(p) + 2 * borde
            if actual and ancho + esp + w > TEXTO_ANCHO:
                lineas.append(actual)
                actual, ancho = [], 0
            actual.append((p, res, w))
            ancho += (esp if len(actual) > 1 else 0) + w
        lineas.append(actual)
        if len(lineas) <= 5 and all(w <= TEXTO_ANCHO for l in lineas for _, _, w in l):
            break
    alto_linea = int(tam * 1.18)
    y0 = TEXTO_CENTRO_Y - alto_linea * len(lineas) // 2
    fichas = []
    for n, linea in enumerate(lineas):
        total = sum(w for _, _, w in linea) + esp * (len(linea) - 1)
        x = TEXTO_CENTRO_X - total / 2
        for p, res, w in linea:
            tile, org = ficha_palabra(p, AMARILLO if res else BLANCO, f, borde)
            fichas.append({"tile": tile, "x": int(x - org[0] + borde), "y": int(y0 + n * alto_linea - org[1] + borde)})
            x += w + esp
    return fichas


def ficha_contador(texto):
    f = fuente(40)
    caja = f.getbbox(texto)
    tw, th = caja[2] - caja[0], caja[3] - caja[1]
    tile = Image.new("RGBA", (tw + 48, th + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((0, 0, tile.width - 1, tile.height - 1), radius=tile.height // 2,
                        fill=AMARILLO + (255,))
    d.text((24 - caja[0], 15 - caja[1]), texto, font=f, fill=(20, 20, 20, 255))
    return tile


def ease_out_back(t):
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def ease_in_out(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


class Escena:
    def __init__(self, i, datos, voz, foto, contador, inicio_global, total_global):
        self.i = i
        self.inicio_global, self.total_global = inicio_global, total_global
        self.n = round(self.duracion(datos, voz) * FPS)
        self.dur = self.n / FPS
        # foto preparada al 120 % del cuadro para el zoom lento
        img = ImageOps.exif_transpose(Image.open(foto)).convert("RGB")
        self.base = ImageOps.fit(img, (int(W * 1.2), int(H * 1.2)), Image.LANCZOS)
        self.acercar = i % 2 == 0
        self.deriva = (-1 if i % 4 < 2 else 1, -1 if i % 3 == 0 else 1)
        self.fichas = maquetar_texto(datos["texto"])
        self.aparicion = self.tiempos_palabras(voz, len(self.fichas))
        self.contador = ficha_contador(contador) if contador else None

    @staticmethod
    def duracion(datos, voz):
        return float(datos.get("duracion") or (INICIO_VOZ + voz["duracion"] + COLA))

    def tiempos_palabras(self, voz, n):
        t = voz.get("palabras") or []
        habla = min(voz["duracion"], self.dur - INICIO_VOZ)
        if len(t) != n:  # si no cuadran, reparto uniforme durante la narración
            t = [habla * 0.85 * k / max(n, 1) for k in range(n)]
        return [INICIO_VOZ + min(x, habla) - 0.05 for x in t]

    def fotograma(self, k):
        t = k / FPS
        p = ease_in_out(k / max(self.n - 1, 1))
        # Ken Burns: zoom 1.0 -> 1.15 (o al revés) con un poco de desplazamiento
        z = 1.0 + 0.15 * (p if self.acercar else 1 - p)
        bw, bh = self.base.size
        cw, ch = bw / z, bh / z
        mx, my = (bw - cw) / 2, (bh - ch) / 2
        cx = mx + mx * 0.6 * self.deriva[0] * (p - 0.5)
        cy = my + my * 0.6 * self.deriva[1] * (p - 0.5)
        frame = self.base.resize((W, H), Image.BILINEAR, box=(cx, cy, cx + cw, cy + ch))
        frame.paste((0, 0, 0), (0, 0, W, H), MASCARA)

        # barra de progreso
        prog = (self.inicio_global + t) / self.total_global
        frame.paste((255, 255, 255), (40, 40, W - 40, 52), BARRA_FONDO)
        ImageDraw.Draw(frame).rounded_rectangle((40, 40, 40 + max(12, int((W - 80) * prog)), 51),
                                                radius=6, fill=AMARILLO)
        # contador 2/6
        if self.contador:
            a = min(1, t / 0.3)
            esc = 0.6 + 0.4 * ease_out_back(a)
            tile = self.contador if esc == 1 else self.contador.resize(
                (max(1, int(self.contador.width * esc)), max(1, int(self.contador.height * esc))))
            frame.paste(tile, (60 + (self.contador.width - tile.width) // 2,
                               84 + (self.contador.height - tile.height) // 2), tile)
        # texto palabra a palabra, sincronizado con la voz
        for ficha, t0 in zip(self.fichas, self.aparicion):
            a = (t - t0) / 0.28
            if a <= 0:
                continue
            tile = ficha["tile"]
            x, y = ficha["x"], ficha["y"]
            if a < 1:
                esc = 0.55 + 0.45 * ease_out_back(a)
                nw, nh = max(1, int(tile.width * esc)), max(1, int(tile.height * esc))
                t2 = tile.resize((nw, nh), Image.BILINEAR)
                t2.putalpha(t2.getchannel("A").point(lambda v, a=a: int(v * min(1, a * 1.6))))
                x += (tile.width - nw) // 2
                y += (tile.height - nh) // 2 + int(25 * (1 - a))
                tile = t2
            frame.paste(tile, (x, y), tile)
        return frame


MASCARA = mascara_oscura()
BARRA_FONDO = Image.new("L", (W - 80, 12), 0)
ImageDraw.Draw(BARRA_FONDO).rounded_rectangle((0, 0, W - 81, 11), radius=6, fill=90)


# ---------------------------------------------------------------- 4/5. render
def renderizar_escena(esc, salida):
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(FPS), str(salida)],
        stdin=subprocess.PIPE)
    for k in range(esc.n):
        proc.stdin.write(esc.fotograma(k).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit(f"ffmpeg falló al renderizar {salida}")


def audio_escena(mp3, dur, salida):
    ms = int(INICIO_VOZ * 1000)
    ffmpeg("-i", str(mp3), "-af", f"adelay={ms}|{ms},apad", "-t", f"{dur:.3f}",
           "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(salida))


def concatenar(archivos, lista, salida):
    lista.write_text("".join(f"file '{a.resolve().as_posix()}'\n" for a in archivos), encoding="utf-8")
    ffmpeg("-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(salida))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    solo_prueba = "--prueba" in sys.argv
    leer_env(RAIZ / ".env")

    guion = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    pais, escenas = guion["pais"], guion["escenas"]
    nombre = slug(pais)
    carpeta = RAIZ / "salida" / nombre
    carpeta.mkdir(parents=True, exist_ok=True)

    print("1) Fotos reales (Wikimedia Commons / Pexels)")
    usadas = set()
    metas = [descargar_foto(e, i, carpeta, usadas) for i, e in enumerate(escenas, 1)]
    guardar_creditos(metas, carpeta, pais)

    print("2) Voz en off")
    voces = [generar_voz(e, i, carpeta) for i, e in enumerate(escenas, 1)]

    # numeración: todas las escenas menos gancho y cierre
    datos = [i for i, e in enumerate(escenas) if e.get("tipo", "dato") == "dato"]
    duraciones = [Escena.duracion(e, v) for e, v in zip(escenas, voces)]
    duraciones = [round(d * FPS) / FPS for d in duraciones]
    total = sum(duraciones)
    inicios = [sum(duraciones[:i]) for i in range(len(escenas))]

    def crear(i):
        cont = f"{datos.index(i) + 1}/{len(datos)}" if i in datos else None
        return Escena(i, escenas[i], voces[i], carpeta / f"foto_{i + 1:02d}.jpg",
                      cont, inicios[i], total)

    print("3) Fotogramas de prueba")
    muestras = [0, datos[len(datos) // 2] if datos else 0, len(escenas) - 1]
    for n, i in enumerate(muestras, 1):
        esc = crear(i)
        k = min(esc.n - 1, int(max(esc.aparicion + [0]) * FPS) + 12)  # con todo el texto visible
        ruta = carpeta / f"prueba_{n}.jpg"
        esc.fotograma(k).save(ruta, quality=92)
        print(f"  {ruta.relative_to(RAIZ)}")
    if solo_prueba:
        print("Revisa los fotogramas y vuelve a ejecutar sin --prueba para renderizar.")
        return

    print(f"4) Renderizando {len(escenas)} escenas ({total:.1f} s)")
    videos, audios = [], []
    for i in range(len(escenas)):
        esc = crear(i)
        v, a = carpeta / f"escena_{i + 1:02d}.mp4", carpeta / f"voz_{i + 1:02d}.wav"
        renderizar_escena(esc, v)
        audio_escena(carpeta / f"voz_{i + 1:02d}.mp3", esc.dur, a)
        videos.append(v)
        audios.append(a)
        print(f"  escena {i + 1}/{len(escenas)} lista ({esc.dur:.1f} s)")

    print("5) Uniendo")
    concatenar(videos, carpeta / "lista_video.txt", carpeta / "video_mudo.mp4")
    concatenar(audios, carpeta / "lista_audio.txt", carpeta / "voz_completa.wav")
    final = RAIZ / "salida" / f"{nombre}.mp4"
    ffmpeg("-i", str(carpeta / "video_mudo.mp4"), "-i", str(carpeta / "voz_completa.wav"),
           "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", str(final))
    print(f"Listo: {final.relative_to(RAIZ)}  (créditos en {(carpeta / 'creditos.txt').relative_to(RAIZ)})")


if __name__ == "__main__":
    main()
