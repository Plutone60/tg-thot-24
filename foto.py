#!/usr/bin/env python3
"""foto.py - trova e scarica foto dal web (Wikimedia Commons) per ogni capitolo.

Le query vengono da servizio.json (campo "foto" di ogni capitolo, campo "luogo"
del servizio). Se una query non trova foto, prova con altre query dello stesso
capitolo e poi con foto generiche del luogo. Ogni capitolo usa una foto diversa.
"""
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

import media_storico

BASE = Path(__file__).resolve().parent
UA = "TGThot24/1.0 (canale YouTube Le verita di Thot; uso editoriale)"
API = "https://commons.wikimedia.org/w/api.php"
API_PIXABAY = "https://pixabay.com/api/"

SCARTA = (
    "logo", "stemma", "coat of arms", "flag", "bandiera", "mappa", "map",
    "planimetria", "diagram", "grafico", "icon", "symbol", "simbolo",
    "locator", "cartina", "banner", "stemm", "centro storico",
)


def _pulisci_html(testo):
    testo = re.sub(r"<[^>]+>", " ", str(testo or ""))
    return re.sub(r"\s+", " ", html.unescape(testo)).strip()


def _credito(ii):
    em = ii.get("extmetadata") or {}

    def valore(chiave):
        dato = em.get(chiave) or {}
        return _pulisci_html(dato.get("value", "")) if isinstance(dato, dict) else ""

    autore = valore("Artist") or valore("Credit") or "autore non indicato"
    licenza = valore("LicenseShortName") or "licenza libera"
    autore = autore[:120]
    return f"{autore} / {licenza} / Wikimedia Commons"


def apri_con_attesa(richiesta, timeout=30, tentativi=3, attese=(2, 4)):
    """Apre l'URL. Con 429 (troppe richieste) o errore di rete aspetta e riprova."""
    for n in range(tentativi):
        try:
            return urllib.request.urlopen(richiesta, timeout=timeout)
        except urllib.error.HTTPError as e:
            if (e.code != 429 and e.code < 500) or n == tentativi - 1:
                raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if n == tentativi - 1:
                raise
        time.sleep(attese[min(n, len(attese) - 1)])
    raise RuntimeError("Troppi tentativi senza risposta.")


def chiave_pixabay():
    chiave = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not chiave:
        f = BASE / "pixabay_api_key.txt"
        if f.exists():
            chiave = f.read_text(encoding="utf-8").strip()
    return chiave


def cerca_pixabay(query, chiave_api, limite=6):
    """Restituisce foto orizzontali da Pixabay per la query."""
    parametri = {
        "key": chiave_api,
        "q": query,
        "lang": "it",
        "image_type": "photo",
        "orientation": "horizontal",
        "min_width": "1200",
        "safesearch": "true",
        "order": "popular",
        "per_page": "20",
    }
    url = API_PIXABAY + "?" + urllib.parse.urlencode(parametri)
    richiesta = urllib.request.Request(url, headers={"User-Agent": UA})
    with apri_con_attesa(richiesta, timeout=30) as risposta:
        dati = json.loads(risposta.read().decode("utf-8"))
    candidati = []
    for hit in dati.get("hits") or []:
        url_foto = hit.get("largeImageURL") or hit.get("webformatURL")
        if not url_foto:
            continue
        pid = str(hit.get("id", ""))
        candidati.append({
            "titolo": f"Pixabay {pid}",
            "url": url_foto,
            "credito": f"{hit.get('user') or 'autore Pixabay'} / Pixabay",
        })
        if len(candidati) >= limite:
            break
    return candidati


def cerca(query, escludi=None, limite=12):
    """Restituisce candidati immagine (JPEG/PNG orizzontali) da Wikimedia Commons."""
    escludi = escludi or set()
    parametri = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": "25",
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1400",
    }
    url = API + "?" + urllib.parse.urlencode(parametri)
    richiesta = urllib.request.Request(url, headers={"User-Agent": UA})
    with apri_con_attesa(richiesta, timeout=30) as risposta:
        dati = json.loads(risposta.read().decode("utf-8"))
    pagine = (dati.get("query") or {}).get("pages") or {}
    candidati = []
    for pagina in sorted(pagine.values(), key=lambda v: v.get("index", 99)):
        titolo = str(pagina.get("title", ""))
        if not titolo or titolo in escludi:
            continue
        if any(parola in titolo.lower() for parola in SCARTA):
            continue
        info = (pagina.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        larg, alt = int(info.get("width", 0)), int(info.get("height", 0))
        if larg < 900 or alt < 550:
            continue
        rapporto = larg / max(1, alt)
        if not (1.15 <= rapporto <= 2.3):
            continue
        indirizzo = info.get("thumburl") or info.get("url")
        if not indirizzo:
            continue
        candidati.append({
            "titolo": titolo,
            "url": indirizzo,
            "credito": _credito(info),
        })
        if len(candidati) >= limite:
            break
    return candidati


def scarica(url, destinazione):
    richiesta = urllib.request.Request(url, headers={"User-Agent": UA})
    with apri_con_attesa(richiesta, timeout=60) as risposta:
        dati = risposta.read()
    if len(dati) < 5000:
        raise ValueError("file troppo piccolo")
    img = Image.open(io_bytes(dati))
    img.load()
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(destinazione, "JPEG", quality=88, optimize=True)


def io_bytes(dati):
    import io
    return io.BytesIO(dati)


def prepara_foto(servizio, capitoli, cfg, build_dir, verbose=True):
    """Scarica una foto diversa per ogni capitolo. Restituisce elenco di dizionari o None."""
    if not cfg.get("foto_attive", True):
        return []
    cartella = build_dir / "foto"
    cartella.mkdir(exist_ok=True)
    for vecchia in cartella.glob("cap*.jpg"):
        vecchia.unlink()

    # Niente ripieghi generici tipo "<citta> centro storico": meglio nessuna foto che una foto fuori tema.
    storico_foto = set(media_storico.carica("foto"))
    usate = set()
    usate_pixabay = set()
    chiave_px = chiave_pixabay()
    risultati = []
    for i, cap in enumerate(capitoli, 1):
        query = cap.get("foto") or []
        if isinstance(query, str):
            query = [q.strip() for q in query.split(",") if q.strip()]
        query = [str(q).strip() for q in query if str(q).strip()]

        scelta = None
        for q in query:
            try:
                candidati = cerca(q, escludi=usate | storico_foto)
            except Exception as e:
                if verbose:
                    print(f"  foto cap {i}: errore ricerca '{q}': {e}", flush=True)
                continue
            for cand in candidati:
                destinazione = cartella / f"cap{i:02d}.jpg"
                try:
                    scarica(cand["url"], destinazione)
                except Exception:
                    continue
                usate.add(cand["titolo"])
                scelta = {
                    "capitolo": i,
                    "titolo_capitolo": str(cap.get("titolo", "")),
                    "file": str(destinazione),
                    "foto": cand["titolo"],
                    "credito": cand["credito"],
                    "query": q,
                }
                if verbose:
                    print(f"  foto cap {i}: {q} -> {cand['titolo']}", flush=True)
                break
            if scelta:
                break
        if not scelta and chiave_px:
            for q in query:
                try:
                    candidati = cerca_pixabay(q, chiave_px)
                except Exception as e:
                    if verbose:
                        print(f"  foto cap {i}: errore Pixabay '{q}': {e}", flush=True)
                    continue
                for cand in candidati:
                    if cand["titolo"] in usate_pixabay or cand["titolo"] in storico_foto:
                        continue
                    destinazione = cartella / f"cap{i:02d}.jpg"
                    try:
                        scarica(cand["url"], destinazione)
                    except Exception:
                        continue
                    usate_pixabay.add(cand["titolo"])
                    scelta = {
                        "capitolo": i,
                        "titolo_capitolo": str(cap.get("titolo", "")),
                        "file": str(destinazione),
                        "foto": cand["titolo"],
                        "credito": cand["credito"],
                        "query": q,
                    }
                    if verbose:
                        print(f"  foto cap {i}: ripiego Pixabay '{q}' -> {cand['titolo']}", flush=True)
                    break
                if scelta:
                    break
        if not scelta:
            if verbose:
                print(f"  foto cap {i}: nessuna foto trovata", flush=True)
        risultati.append(scelta)

    crediti = [r for r in risultati if r]
    if crediti:
        media_storico.aggiungi("foto", [r.get("foto") for r in crediti])
    (cartella / "crediti.json").write_text(
        json.dumps(crediti, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return risultati


if __name__ == "__main__":
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    capitoli = [c for c in servizio.get("capitoli", []) if str(c.get("testo", "")).strip()]
    prepara_foto(servizio, capitoli, cfg, BASE / "build")
