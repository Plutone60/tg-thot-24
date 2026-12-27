#!/usr/bin/env python3
"""automatico.py - ciclo completo automatico di TG Thot 24.

Passi: controllo anti-saturazione -> scan notizie -> copione AI -> voce Azure
-> video Full HD -> pubblicazione YouTube -> storico.

Uso:
    python automatico.py --prova          # fa tutto tranne la pubblicazione
    python automatico.py                  # pubblica se le regole lo permettono
    python automatico.py --forza          # ignora l'anti-saturazione
    python automatico.py --testo testo.txt  # copione scritto a mano (salta l'AI)
    python automatico.py --ogni-ora       # resta acceso e riprova ogni ora al minuto :30
"""
import argparse
import datetime
import json
import subprocess
import sys
import time
import wave
from pathlib import Path

from scan_news import stato_pubblicazione

BASE = Path(__file__).resolve().parent


def esegui(script, argomenti=(), codici_ok=(0,)):
    print(f"\n=== {script} ===", flush=True)
    r = subprocess.run([sys.executable, str(BASE / script), *argomenti], cwd=str(BASE))
    if r.returncode not in codici_ok:
        raise SystemExit(f"{script} si e' fermato con errore {r.returncode}.")
    return r.returncode


def durata_wav(percorso):
    with wave.open(str(percorso), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def descrizione(servizio, cfg):
    audio = BASE / "audio"
    pausa = float(cfg.get("pausa_secondi", 0.48))
    righe = [servizio["titolo"], ""]
    if servizio.get("sottotitolo"):
        righe += [servizio["sottotitolo"], ""]
    righe.append("Capitoli:")
    t = 0.0
    for i, cap in enumerate(servizio["capitoli"], 1):
        seg = audio / f"seg{i:02d}.wav"
        if seg.exists():
            m, s = divmod(int(t), 60)
            righe.append(f"{m:02d}:{s:02d} {cap['titolo']}")
            t += durata_wav(seg) + pausa
    fonte = str(servizio.get("fonte", "")).strip()
    fonti = fonte or ", ".join(cfg.get("fonti_testo", ["ANSA", "TGcom24", "RaiNews"]))
    righe += ["", "TG Thot 24 - Le verità di Thot", "Fonti: " + fonti]
    video_usati, foto_usate = [], []
    crediti_file = BASE / "build" / "crediti.json"
    if crediti_file.exists():
        try:
            crediti = json.loads(crediti_file.read_text(encoding="utf-8"))
        except Exception:
            crediti = []
        video_usati = [c for c in crediti if isinstance(c, dict) and c.get("tipo") == "video"]
        foto_usate = [c for c in crediti if isinstance(c, dict) and c.get("tipo") != "video"]
    else:
        crediti_file = BASE / "build" / "foto" / "crediti.json"
        if crediti_file.exists():
            try:
                foto_usate = json.loads(crediti_file.read_text(encoding="utf-8"))
            except Exception:
                foto_usate = []
    if video_usati:
        righe += ["", "Video:"]
        for c in video_usati:
            righe.append(f"- {c.get('titolo_capitolo', '')}: {c.get('credito', '')}")
    if foto_usate:
        righe += ["", "Foto:"]
        for c in foto_usate:
            righe.append(f"- {c.get('titolo_capitolo', '')}: {c.get('credito', '')}")
    return "\n".join(righe)


def ultimo_video():
    out = BASE / "out"
    appunti = out / "ultimo_video.txt"
    if appunti.exists():
        percorso = Path(appunti.read_text(encoding="utf-8").strip())
        if percorso.exists():
            return percorso
    video = list(out.glob("*.mp4"))
    if not video:
        return None
    return max(video, key=lambda p: p.stat().st_mtime)


def ciclo(args):
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))

    if not args.forza and not args.prova:
        ok, messaggio = stato_pubblicazione(cfg)
        if not ok:
            print("Salto questo giro: " + messaggio)
            return

    esegui("scan_news.py")
    if args.testo:
        esegui("fai_servizio.py", ["--testo", args.testo])
    else:
        codice = esegui("scrivi_copione.py", codici_ok=(0, 3))
        if codice == 3:
            print("\nGiro saltato: nessuno spunto Flash TV confermato dalle notizie di oggi. Nessuna pubblicazione.")
            return
    esegui("voce.py")
    esegui("controlla_pause.py")
    esegui("video.py")

    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    video = ultimo_video()
    if not video:
        raise SystemExit("Video non trovato in out/.")
    miniatura = BASE / "out" / "miniatura.png"

    if args.prova:
        print(f"\nPROVA: video pronto in {video}, niente pubblicazione.")
        return

    esegui("pubblica.py", [
        "--video", str(video),
        "--titolo", servizio["titolo"],
        "--descrizione", descrizione(servizio, cfg),
        "--miniatura", str(miniatura),
        "--tags", ",".join(cfg.get("tags", [])),
    ])
    esegui("invia_email.py")
    print("\nCiclo finito: edizione pubblicata.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prova", action="store_true", help="non pubblica")
    ap.add_argument("--forza", action="store_true", help="ignora l'anti-saturazione")
    ap.add_argument("--testo", help="usa un copione scritto a mano")
    ap.add_argument("--ogni-ora", action="store_true", help="ripete ogni ora al minuto :30")
    args = ap.parse_args()

    if not args.ogni_ora:
        ciclo(args)
        return

    from zoneinfo import ZoneInfo
    roma = ZoneInfo("Europe/Rome")
    while True:
        adesso = datetime.datetime.now(roma)
        prossimo = adesso.replace(minute=30, second=0, microsecond=0)
        if prossimo <= adesso:
            prossimo += datetime.timedelta(hours=1)
        print(f"Prossimo controllo: {prossimo:%d/%m %H:%M} (ora italiana)", flush=True)
        # dorme a passi brevi: se la macchina si sospende, al risveglio riprende subito
        while datetime.datetime.now(roma) < prossimo:
            restano = (prossimo - datetime.datetime.now(roma)).total_seconds()
            time.sleep(max(1, min(30, restano)))
        try:
            ciclo(args)
        except SystemExit as e:
            print(f"Errore nel ciclo: {e}", flush=True)
        except Exception as e:
            print(f"Errore imprevisto: {e}", flush=True)


if __name__ == "__main__":
    main()
