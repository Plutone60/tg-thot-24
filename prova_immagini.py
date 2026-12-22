#!/usr/bin/env python3
"""prova_immagini.py - controlla se la chiave Gemini puo' generare immagini (Nano Banana).

Manda una sola richiesta di immagine e dice se funziona o perche' no
(per esempio quota zero sul piano gratuito = fatturazione non attiva).
Se l'immagine arriva, la salva in build/immagini_ai_prova.png.

Uso: python prova_immagini.py
"""
import base64
import json
import urllib.error
import urllib.request
from pathlib import Path

from scrivi_copione import chiave_api

BASE = Path(__file__).resolve().parent
PROMPT = (
    "Fotografia realistica in stile reportage, senza testo e senza loghi: cielo grigio di tempesta, "
    "pioggia forte su una strada di un paese italiano in collina, case con tetti di tegole, nessuna persona."
)


def prova(modello, chiave, base_url):
    corpo = {
        "contents": [{"parts": [{"text": PROMPT}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}},
    }
    url = base_url.rstrip("/") + f"/models/{modello}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST")
    req.add_header("x-goog-api-key", chiave)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            dati = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        errore = e.read().decode("utf-8", "replace")
        try:
            errore = json.loads(errore)["error"]["message"]
        except Exception:
            errore = errore[:300]
        return None, f"HTTP {e.code}: {errore[:400]}"
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return None, f"Errore di rete: {getattr(e, 'reason', e)}"
    for parte in dati.get("candidates", [{}])[0].get("content", {}).get("parts", []):
        d = parte.get("inlineData") or parte.get("inline_data")
        if d and d.get("data"):
            return base64.b64decode(d["data"]), "OK"
    return None, "Risposta senza immagine: " + json.dumps(dati)[:300]


def main():
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    chiave = chiave_api(cfg)
    if not chiave:
        raise SystemExit("Manca la chiave Gemini.")
    modelli = cfg.get("immagini_ai", {}).get("models") or ["gemini-nano-banana-3", "gemini-3.1-flash-lite-image"]
    base_url = cfg["llm"]["base_url"]
    for modello in modelli:
        print(f"Prova {modello}...", flush=True)
        dati, esito = prova(modello, chiave, base_url)
        print(f"  {modello}: {esito}", flush=True)
        if dati:
            out = BASE / "build"
            out.mkdir(exist_ok=True)
            percorso = out / "immagini_ai_prova.png"
            percorso.write_bytes(dati)
            print(f"Immagine salvata: {percorso} ({len(dati)} byte)", flush=True)
            return
    raise SystemExit("Nessun modello ha generato l'immagine.")


if __name__ == "__main__":
    main()
