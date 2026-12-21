#!/usr/bin/env python3
"""video.py - monta il video Full HD del TG Thot 24.

Uso:
    python video.py
Legge:
    config.json, servizio.json, audio/seg01.wav..., audio/servizio.wav, notizie.json (se c'e')
Produce:
    build/            (immagini dei capitoli)
    out/TG_Thot_24_<data>_<titolo>.mp4
    out/miniatura.png
"""
import datetime
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from clip import prepara_video
from foto import prepara_foto

BASE = Path(__file__).resolve().parent
FONT_BOLD = BASE / "font" / "DejaVuSans-Bold.ttf"
FONT_REG = BASE / "font" / "DejaVuSans.ttf"

BLU_SCURO = (10, 22, 48)
BLU = (16, 42, 92)
PANNELLO = (12, 24, 52)
ROSSO = (200, 24, 30)
GIALLO = (255, 204, 0)
BIANCO = (255, 255, 255)
GRIGIO = (190, 200, 215)
BLU_BOTTONE = (24, 110, 220)

MESI = ["GEN", "FEB", "MAR", "APR", "MAG", "GIU", "LUG", "AGO", "SET", "OTT", "NOV", "DIC"]

ALTEZZA_TICKER = 64
FONT_TICKER = 34


def font(percorso, dim):
    return ImageFont.truetype(str(percorso), dim)


def sfondo(w, h):
    img = Image.new("RGB", (w, h), BLU_SCURO)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(BLU_SCURO[i] + (BLU[i] - BLU_SCURO[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    return img


def a_capo(draw, testo, fnt, larghezza_max):
    righe, riga = [], ""
    for parola in testo.split():
        prova = (riga + " " + parola).strip()
        if draw.textlength(prova, font=fnt) <= larghezza_max or not riga:
            riga = prova
        else:
            righe.append(riga)
            riga = parola
    if riga:
        righe.append(riga)
    return righe


def rimpicciolisci(draw, testo, percorso, dim, dim_min, larghezza_max):
    f = font(percorso, dim)
    while draw.textlength(testo, font=f) > larghezza_max and f.size > dim_min:
        f = font(percorso, f.size - 2)
    return f


def testata(draw, w, data, fonti):
    # pillola rossa a sinistra
    f = font(FONT_BOLD, 26)
    testo = "TG THOT 24"
    tw = draw.textlength(testo, font=f)
    draw.rounded_rectangle([24, 14, 24 + tw + 40, 58], radius=10, fill=ROSSO)
    draw.text((44, 21), testo, font=f, fill=BIANCO)
    # data e fonti al centro
    f2 = font(FONT_REG, 22)
    info = f"{data}  •  FONTI: {' / '.join(fonti)}"
    draw.text((24 + tw + 70, 24), info, font=f2, fill=BIANCO)
    # logo a destra
    f4 = font(FONT_BOLD, 26)
    nome = "TG Thot 24"
    nx = w - 24 - draw.textlength(nome, font=f4)
    draw.text((nx, 22), nome, font=f4, fill=BIANCO)
    cx, cy, r = nx - 40, 36, 26
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GIALLO)
    f3 = font(FONT_BOLD, 22)
    draw.text((cx - draw.textlength("LT", font=f3) / 2, cy - 14), "LT", font=f3, fill=BLU_SCURO)


def fascia_bassa(draw, w, h, titolo, sottotitolo):
    y0 = h - 250
    if sottotitolo:
        et = sottotitolo.upper()
        f = rimpicciolisci(draw, et, FONT_BOLD, 22, 16, w - 160)
        tw = draw.textlength(et, font=f)
        draw.rectangle([48, y0, 48 + tw + 32, y0 + 36], fill=ROSSO)
        draw.text((64, y0 + 6 + (22 - f.size) // 2), et, font=f, fill=BIANCO)
    draw.rectangle([48, y0 + 36, w - 48, y0 + 136], fill=PANNELLO)
    draw.rectangle([48, y0 + 36, 54, y0 + 136], fill=ROSSO)
    ft = rimpicciolisci(draw, titolo, FONT_BOLD, 34, 22, w - 140)
    draw.text((72, y0 + 48), titolo, font=ft, fill=BIANCO)
    if sottotitolo:
        fs = font(FONT_REG, 24)
        draw.text((72, y0 + 94), sottotitolo, font=fs, fill=GRIGIO)


def ticker(draw, w, h, altre=None):
    """Sfondo della barra notizie in basso. Il testo scorre in overlay (vedi striscia_ticker)."""
    draw.rectangle([0, h - ALTEZZA_TICKER, w, h], fill=(6, 14, 32))


def striscia_ticker(altre, uscita):
    """Immagine trasparente con i titoli in fila, da far scorrere sulla barra in basso."""
    f = font(FONT_BOLD, FONT_TICKER)
    testo = "  •  ".join(altre) + "  •  "
    misura = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    larghezza = int(misura.textlength(testo, font=f)) + 8
    img = Image.new("RGBA", (larghezza, ALTEZZA_TICKER), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((4, ALTEZZA_TICKER // 2), testo, font=f, fill=BIANCO + (255,), anchor="lm")
    img.save(uscita)
    return uscita


def badge_ticker(uscita):
    """Badge rosso fisso TG THOT 24, disegnato sopra il testo che scorre."""
    f = font(FONT_BOLD, FONT_TICKER)
    testo = "TG THOT 24"
    misura = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    larghezza = int(misura.textlength(testo, font=f)) + 44
    img = Image.new("RGBA", (larghezza, ALTEZZA_TICKER), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, larghezza, ALTEZZA_TICKER], fill=ROSSO + (255,))
    d.text((22, ALTEZZA_TICKER // 2), testo, font=f, fill=BIANCO + (255,), anchor="lm")
    img.save(uscita)
    return uscita


def incolla_foto(img, d, w, h, percorso, credito):
    """Inserisce la foto del capitolo a destra del pannello testo."""
    fx, fy, fw, fh = 1076, 110, 796, 560
    try:
        foto = Image.open(percorso)
        foto = ImageOps.fit(foto.convert("RGB"), (fw, fh), centering=(0.5, 0.45))
    except Exception:
        return
    img.paste(foto, (fx, fy))
    d.rectangle([fx - 3, fy - 3, fx + fw + 2, fy + fh + 2], outline=BIANCO, width=3)
    d.rectangle([fx, fy + fh - 6, fx + fw, fy + fh], fill=ROSSO)
    if credito:
        f = font(FONT_REG, 17)
        testo = "FOTO: " + credito
        righe = a_capo(d, testo, f, fw - 8)
        y = fy + fh + 14
        for riga in righe[:3]:
            d.text((fx, y), riga, font=f, fill=GRIGIO)
            y += 24


def scrivi_credito(d, credito, prefisso, fx=1076, fy=110, fw=796, fh=560):
    """Scrive il credito della foto o del video sotto il riquadro del capitolo."""
    if not credito:
        return
    f = font(FONT_REG, 17)
    testo = prefisso + credito
    righe = a_capo(d, testo, f, fw - 8)
    y = fy + fh + 14
    for riga in righe[:3]:
        d.text((fx, y), riga, font=f, fill=GRIGIO)
        y += 24


def immagine_capitolo(cfg, numero, totale, titolo, testo, uscita, data, fonti, altre, titolo_servizio, sottotitolo, foto=None, credito="", video=False):
    w, h = cfg["larghezza"], cfg["altezza"]
    img = sfondo(w, h)
    d = ImageDraw.Draw(img)
    testata(d, w, data, fonti)

    # pannello del capitolo
    px, py, pw, ph = 48, 110, 1000, 560
    d.rectangle([px, py, px + pw, py + ph], fill=PANNELLO)
    d.rectangle([px, py, px + pw, py + 6], fill=ROSSO)
    d.text((px + 32, py + 28), f"CAPITOLO {numero} DI {totale}", font=font(FONT_BOLD, 24), fill=GIALLO)
    ft = rimpicciolisci(d, titolo, FONT_BOLD, 46, 28, pw - 64)
    d.text((px + 32, py + 64), titolo, font=ft, fill=BIANCO)
    d.rectangle([px + 32, py + 132, px + 200, py + 136], fill=ROSSO)

    spazio = ph - 180
    fnt = font(FONT_REG, 30)
    while True:
        righe = a_capo(d, testo, fnt, pw - 64)
        passo = int(fnt.size * 1.4)
        if len(righe) * passo <= spazio or fnt.size <= 20:
            break
        fnt = font(FONT_REG, fnt.size - 2)
    y = py + 160
    for riga in righe[: max(1, spazio // passo)]:
        d.text((px + 32, y), riga, font=fnt, fill=BIANCO)
        y += passo

    if video:
        scrivi_credito(d, credito, "VIDEO: ")
    elif foto:
        incolla_foto(img, d, w, h, foto, credito)

    fascia_bassa(d, w, h, titolo_servizio, sottotitolo)
    ticker(d, w, h, altre)
    img.save(uscita)


def immagine_iscriviti(cfg, uscita, data, fonti, altre):
    w, h = cfg["larghezza"], cfg["altezza"]
    img = sfondo(w, h)
    d = ImageDraw.Draw(img)
    testata(d, w, data, fonti)

    # riquadro rosso con angoli tondi
    bx0, by0, bx1, by1 = 300, 330, w - 300, 620
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=40, fill=ROSSO)
    # logo circolare
    cx, cy, r = bx0 + 110, (by0 + by1) // 2, 70
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BIANCO, outline=GIALLO, width=6)
    d.text((cx - d.textlength("LT", font=font(FONT_BOLD, 56)) / 2, cy - 34), "LT", font=font(FONT_BOLD, 56), fill=ROSSO)
    # testi
    d.text((bx0 + 210, by0 + 55), "Le verità di Thot", font=font(FONT_BOLD, 72), fill=BIANCO)
    d.text((bx0 + 214, by0 + 150), "TG THOT 24  •  ATTIVA LA CAMPANELLA PER LE NOTIZIE", font=font(FONT_BOLD, 24), fill=GIALLO)
    # campanella
    bell_x, bell_y = bx1 - 150, by0 + 40
    d.ellipse([bell_x, bell_y, bell_x + 100, bell_y + 100], fill=GIALLO)
    d.text((bell_x + 50 - d.textlength("!", font=font(FONT_BOLD, 64)) / 2, bell_y + 12), "!", font=font(FONT_BOLD, 64), fill=ROSSO)
    # pulsante ISCRIVITI
    bw, bh = 360, 90
    x0, y0 = bx1 - bw - 40, by1 - bh + 20
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=45, fill=BLU_BOTTONE)
    f = font(FONT_BOLD, 44)
    d.text((x0 + (bw - d.textlength("ISCRIVITI", font=f)) / 2, y0 + 20), "ISCRIVITI", font=f, fill=BIANCO)

    ticker(d, w, h, altre)
    img.save(uscita)


def miniatura(cfg, titolo, uscita):
    w, h = 1280, 720
    img = sfondo(w, h)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 84], fill=ROSSO)
    d.text((36, 14), "TG THOT 24", font=font(FONT_BOLD, 48), fill=BIANCO)
    f = font(FONT_BOLD, 72)
    righe = a_capo(d, titolo, f, w - 80)
    while len(righe) * 86 > 420 and f.size > 40:
        f = font(FONT_BOLD, f.size - 4)
        righe = a_capo(d, titolo, f, w - 80)
    y = 150
    for riga in righe:
        d.text((40, y), riga, font=f, fill=BIANCO)
        y += 86
    d.rectangle([40, h - 120, 40 + 420, h - 100], fill=GIALLO)
    d.text((40, h - 90), "Le verità di Thot", font=font(FONT_REG, 40), fill=GIALLO)
    img.save(uscita)


def durata_wav(percorso):
    with wave.open(str(percorso), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        percorso = shutil.which("ffmpeg")
        if not percorso:
            raise SystemExit("ffmpeg non trovato: installa imageio-ffmpeg (pip install -r requirements.txt).")
        return percorso


def misura_volume(percorso):
    r = subprocess.run(
        [ffmpeg(), "-hide_banner", "-i", str(percorso), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    out = r.stderr
    mean = re.search(r"mean_volume:\s*([-\d.]+) dB", out)
    mx = re.search(r"max_volume:\s*([-\d.]+) dB", out)
    return (mean.group(1) if mean else "?"), (mx.group(1) if mx else "?")


def altre_notizie(titolo_scelto):
    f = BASE / "notizie.json"
    if not f.exists():
        return ["TG Thot 24", "Le verità di Thot"]
    try:
        notizie = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return ["TG Thot 24", "Le verità di Thot"]
    altre = [n["titolo"] for n in notizie if n["titolo"] != titolo_scelto][:8]
    return altre or ["TG Thot 24", "Le verità di Thot"]


def ffmpeg_segmento_png(png, uscita, durata, fps):
    """Crea un segmento video (senza audio) da un'immagine ferma."""
    cmd = [
        ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(fps), "-t", f"{durata:.3f}", "-i", str(png),
        "-vf", "format=yuv420p",
        "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-an", str(uscita),
    ]
    return subprocess.run(cmd, capture_output=True, text=True)


def ffmpeg_segmento_clip(png, clip, uscita, durata, fps):
    """Crea un segmento video con la clip mandata in loop nel riquadro del capitolo."""
    fx, fy, fw, fh = 1076, 110, 796, 560
    filtro = (
        f"[1:v]scale={fw}:{fh}:force_original_aspect_ratio=increase,"
        f"crop={fw}:{fh},fps={fps},setsar=1[clip];"
        f"[0:v][clip]overlay={fx}:{fy}:eof_action=repeat,"
        f"drawbox=x={fx - 3}:y={fy - 3}:w={fw + 6}:h={fh + 6}:color=white:t=3,"
        f"drawbox=x={fx}:y={fy + fh - 6}:w={fw}:h=6:color=0xC8181E:t=fill,"
        "format=yuv420p[v]"
    )
    cmd = [
        ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(fps), "-t", f"{durata:.3f}", "-i", str(png),
        "-stream_loop", "-1", "-i", str(clip),
        "-filter_complex", filtro,
        "-map", "[v]", "-t", f"{durata:.3f}",
        "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-an", str(uscita),
    ]
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    audio = BASE / "audio"
    unito = audio / "servizio.wav"
    if not unito.exists():
        print("Manca audio/servizio.wav: lancia prima voce.py", file=sys.stderr)
        sys.exit(1)

    build = BASE / "build"
    build.mkdir(exist_ok=True)
    out = BASE / "out"
    out.mkdir(exist_ok=True)

    oggi = datetime.date.today()
    data = f"{oggi.day} {MESI[oggi.month - 1]} {oggi.year}"
    fonte = str(servizio.get("fonte", "")).strip()
    fonti = [fonte] if fonte else cfg.get("fonti_testo", ["ANSA", "TGcom24", "RaiNews"])
    altre = altre_notizie(servizio["titolo"])

    pausa = float(cfg.get("pausa_secondi", 0.48))
    fps = str(cfg.get("fps", 30))
    capitoli = [c for c in servizio["capitoli"] if c["testo"].strip()]
    durate = []
    for i, cap in enumerate(capitoli, 1):
        seg = audio / f"seg{i:02d}.wav"
        if not seg.exists():
            print(f"Manca {seg.name}: rigenera l'audio con voce.py", file=sys.stderr)
            sys.exit(1)
        durate.append(durata_wav(seg) + pausa)
    durata_iscriviti = float(cfg.get("durata_iscriviti", 8.0))

    print("Ricerca video per i capitoli...", flush=True)
    try:
        clip_capitoli = prepara_video(servizio, capitoli, cfg, build)
    except Exception as e:
        print(f"Avviso: video non caricati ({e})", file=sys.stderr)
        clip_capitoli = []
    print("Ricerca foto per i capitoli...", flush=True)
    try:
        foto_capitoli = prepara_foto(servizio, capitoli, cfg, build)
    except Exception as e:
        print(f"Avviso: foto non caricate ({e})", file=sys.stderr)
        foto_capitoli = []

    segmenti, media_usati = [], []
    for i, cap in enumerate(capitoli, 1):
        img = build / f"cap{i:02d}.png"
        seg_mp4 = build / f"cap{i:02d}.mp4"
        clip = clip_capitoli[i - 1] if i - 1 < len(clip_capitoli) else None
        foto = foto_capitoli[i - 1] if i - 1 < len(foto_capitoli) else None
        montato = False
        if clip:
            immagine_capitolo(cfg, i, len(capitoli), cap["titolo"], cap["testo"], img, data, fonti, altre,
                              servizio["titolo"], servizio.get("sottotitolo", ""),
                              video=True, credito=clip["credito"])
            r = ffmpeg_segmento_clip(img, clip["file"], seg_mp4, durate[i - 1], fps)
            if r.returncode == 0 and seg_mp4.exists():
                montato = True
                media_usati.append({
                    "tipo": "video",
                    "capitolo": i,
                    "titolo_capitolo": cap.get("titolo", ""),
                    "credito": clip["credito"],
                })
            else:
                print(f"Avviso: clip del capitolo {i} non montata, uso la foto. {r.stderr[-300:]}", file=sys.stderr)
        if not montato:
            immagine_capitolo(cfg, i, len(capitoli), cap["titolo"], cap["testo"], img, data, fonti, altre,
                              servizio["titolo"], servizio.get("sottotitolo", ""),
                              foto=foto["file"] if foto else None, credito=foto["credito"] if foto else "")
            r = ffmpeg_segmento_png(img, seg_mp4, durate[i - 1], fps)
            if r.returncode != 0:
                print("Errore ffmpeg:\n" + r.stderr[-1500:], file=sys.stderr)
                sys.exit(1)
            if foto:
                media_usati.append({
                    "tipo": "foto",
                    "capitolo": i,
                    "titolo_capitolo": cap.get("titolo", ""),
                    "credito": foto["credito"],
                })
        segmenti.append(seg_mp4)

    fine = build / "iscriviti.png"
    immagine_iscriviti(cfg, fine, data, fonti, altre)
    fine_mp4 = build / "iscriviti.mp4"
    r = ffmpeg_segmento_png(fine, fine_mp4, durata_iscriviti, fps)
    if r.returncode != 0:
        print("Errore ffmpeg:\n" + r.stderr[-1500:], file=sys.stderr)
        sys.exit(1)
    segmenti.append(fine_mp4)
    durate.append(durata_iscriviti)
    (build / "crediti.json").write_text(
        json.dumps(media_usati, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lista = build / "lista.txt"
    with lista.open("w", encoding="utf-8") as f:
        for seg in segmenti:
            f.write(f"file '{seg.as_posix()}'\n")

    slug = re.sub(r"[^A-Za-z0-9]+", "_", servizio["titolo"]).strip("_")[:60]
    uscita = out / f"TG_Thot_24_{oggi.day:02d}{MESI[oggi.month - 1]}{oggi.year}_{slug}.mp4"

    striscia_png = build / "ticker.png"
    badge_png = build / "badge.png"
    striscia_ticker(altre, striscia_png)
    badge_ticker(badge_png)

    cmd = [
        ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(lista),
        "-i", str(unito),
        "-i", str(striscia_png),
        "-i", str(badge_png),
        "-filter_complex",
        # fps=30 prima dell'overlay: senza, il concat da' un solo fotogramma per capitolo
        # e il testo del ticker resterebbe fermo.
        f"[0:v]fps={fps}[base];"
        "[base][2:v]overlay=x='main_w-mod(t*120,main_w+overlay_w)':y='main_h-overlay_h':eval=frame[v1];"
        "[v1][3:v]overlay=x=0:y='main_h-overlay_h':eval=frame[v]",
        "-map", "[v]", "-map", "1:a",
        "-c:v", cfg.get("codificatore", "libx264"), "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", fps,
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{sum(durate):.3f}",
        "-movflags", "+faststart",
        str(uscita),
    ]
    print("Rendering in corso...", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("Errore ffmpeg:\n" + r.stderr[-1500:], file=sys.stderr)
        sys.exit(1)

    thumb = out / "miniatura.png"
    miniatura(cfg, servizio["titolo"], thumb)
    (out / "ultimo_video.txt").write_text(str(uscita), encoding="utf-8")
    mean, mx = misura_volume(uscita)
    print(f"\nVideo: {uscita}")
    print(f"Durata: {sum(durate):.1f} s   Volume medio: {mean} dB   Picco: {mx} dB")
    print(f"Miniatura: {thumb}")


if __name__ == "__main__":
    main()
