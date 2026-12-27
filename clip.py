#!/usr/bin/env python3
"""clip.py - trova e scarica video clip dal web (Pixabay) per ogni capitolo.

Chiave API gratuita di Pixabay: variabile d'ambiente PIXABAY_API_KEY
oppure file pixabay_api_key.txt in questa cartella.
Se la chiave manca, o un capitolo non trova un video, il capitolo resta senza
clip e video.py usa la foto di foto.py.

Le query vengono da servizio.json (campo "video" di ogni capitolo, poi campo
"foto", poi il luogo). Una clip e' accettata solo se i suoi tag Pixabay
contengono almeno una parola della query: meglio nessuna clip (si usa la foto)
che una clip non pertinente. Licenza Pixabay: uso libero anche commerciale,
senza obbligo di attribuzione (il credito e' comunque scritto nel video e nella
descrizione).
"""
import json
import os
import re
import shutil
import subprocess
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
UA = "TGThot24/1.0 (canale YouTube Le verita di Thot; uso editoriale)"
API = "https://pixabay.com/api/videos/"

PAROLE_VUOTE = {
    "della", "delle", "degli", "della", "nella", "nelle", "sulla", "sulle",
    "dallo", "dagli", "dello", "alla", "alle", "allo", "con", "per", "del",
    "dei", "dei", "sul", "sulla", "tra", "fra", "una", "uno", "gli", "che",
    "non", "piu", "più",
}


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        percorso = shutil.which("ffmpeg")
        if not percorso:
            raise SystemExit("ffmpeg non trovato: installa imageio-ffmpeg (pip install -r requirements.txt).")
        return percorso


def chiave():
    chiave_api = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not chiave_api:
        f = BASE / "pixabay_api_key.txt"
        if f.exists():
            chiave_api = f.read_text(encoding="utf-8").strip()
    return chiave_api


def _parole(testo):
    return [
        w for w in re.findall(r"[A-Za-zÀ-ÿ0-9']+", str(testo).lower())
        if len(w) >= 4 and w not in PAROLE_VUOTE
    ]


def _radici(testo):
    """Radici di 5 caratteri delle parole utili, per confrontare query e tag."""
    t = unicodedata.normalize("NFKD", str(testo or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return {
        w[:5]
        for w in re.findall(r"[a-z0-9]+", t)
        if len(w) >= 4 and w not in PAROLE_VUOTE
    }


def pertinenza(query, tags):
    """Quante radici della query compaiono nei tag Pixabay della clip."""
    return len(_radici(query) & _radici(tags))


def query_capitolo(cap, luogo):
    """Query di ricerca per il capitolo: prima quelle scritte dall'AI, poi dalle foto."""
    q = []
    video = cap.get("video") or []
    if isinstance(video, str):
        video = [v.strip() for v in video.split(",") if v.strip()]
    q += [str(x).strip() for x in video if str(x).strip()]

    luogo_parole = set(_parole(luogo))
    foto = cap.get("foto") or []
    if isinstance(foto, str):
        foto = [x.strip() for x in foto.split(",") if x.strip()]
    for f in foto:
        f = str(f).strip()
        if not f:
            continue
        parole = [w for w in _parole(f) if w not in luogo_parole]
        if len(parole) >= 2:
            q.append(" ".join(parole[:2]))
        if parole:
            q.append(parole[0])

    if luogo:
        q.append(luogo)

    visti, ordinate = set(), []
    for x in q:
        k = x.lower().strip()
        if k and k not in visti:
            visti.add(k)
            ordinate.append(x)
    return ordinate


def cerca(query, chiave_api, escludi=None, limite=20):
    """Restituisce candidati video (MP4) da Pixabay per la query."""
    escludi = escludi or set()
    parametri = {
        "key": chiave_api,
        "q": query,
        "lang": "it",
        "video_type": "film",
        "orientation": "horizontal",
        "min_width": "1280",
        "safesearch": "true",
        "order": "popular",
        "per_page": str(limite),
    }
    url = API + "?" + urllib.parse.urlencode(parametri)
    richiesta = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(richiesta, timeout=30) as risposta:
        dati = json.loads(risposta.read().decode("utf-8"))
    candidati = []
    for hit in dati.get("hits") or []:
        vid = str(hit.get("id", ""))
        if not vid or vid in escludi:
            continue
        if int(hit.get("duration") or 0) < 4:
            continue
        files = hit.get("videos") or {}
        scelto = None
        # prima un file almeno HD e non troppo grande, poi il migliore disponibile
        for nome in ("large", "medium", "small"):
            v = files.get(nome) or {}
            if v.get("url") and int(v.get("width") or 0) >= 1280 and int(v.get("size") or 0) <= 60_000_000:
                scelto = v
                break
        if not scelto:
            for nome in ("large", "medium", "small", "tiny"):
                v = files.get(nome) or {}
                if v.get("url"):
                    scelto = v
                    break
        if not scelto:
            continue
        tags = str(hit.get("tags") or "").strip()
        punteggio = pertinenza(query, tags)
        # Una clip senza nessuna parola della query nei tag non e' pertinente.
        if tags and punteggio < 1:
            continue
        candidati.append({
            "id": vid,
            "titolo": f"Pixabay {vid}",
            "url": scelto["url"],
            "durata": int(hit.get("duration") or 0),
            "credito": f"{hit.get('user') or 'autore Pixabay'} / Pixabay",
            "query": query,
            "punteggio": punteggio,
        })
        if len(candidati) >= 8:
            break
    # Prima le clip con piu' parole della query nei tag (a pari merito, ordine Pixabay).
    candidati.sort(key=lambda c: -c["punteggio"])
    return candidati


def scarica(url, destinazione):
    richiesta = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(richiesta, timeout=120) as risposta, open(destinazione, "wb") as f:
        while True:
            blocco = risposta.read(1 << 16)
            if not blocco:
                break
            f.write(blocco)
    if destinazione.stat().st_size < 50_000:
        raise ValueError("file troppo piccolo")


def valido(percorso):
    """Controlla con ffmpeg che il video si legga davvero."""
    try:
        r = subprocess.run(
            [ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", str(percorso),
             "-t", "0.2", "-f", "null", "-"],
            capture_output=True, text=True, timeout=60,
        )
        return r.returncode == 0
    except Exception:
        return False


def prepara_video(servizio, capitoli, cfg, build_dir, verbose=True):
    """Scarica un video clip diverso per ogni capitolo. Restituisce elenco di dizionari o None."""
    if not cfg.get("video_attivi", True):
        return []
    cartella = build_dir / "video"
    cartella.mkdir(exist_ok=True)
    for vecchio in cartella.glob("cap*.mp4"):
        vecchio.unlink()
    crediti_file = cartella / "crediti.json"
    if crediti_file.exists():
        crediti_file.unlink()

    chiave_api = chiave()
    if not chiave_api:
        if verbose:
            print("  video: manca PIXABAY_API_KEY, uso le foto", flush=True)
        return []

    luogo = str(servizio.get("luogo", "") or "").strip()
    usati = set()
    risultati = []
    for i, cap in enumerate(capitoli, 1):
        scelta = None
        for q in query_capitolo(cap, luogo):
            try:
                candidati = cerca(q, chiave_api, escludi=usati)
            except Exception as e:
                if verbose:
                    print(f"  video cap {i}: errore ricerca '{q}': {e}", flush=True)
                continue
            for cand in candidati:
                destinazione = cartella / f"cap{i:02d}.mp4"
                try:
                    scarica(cand["url"], destinazione)
                    if not valido(destinazione):
                        raise ValueError("video non valido")
                except Exception:
                    try:
                        destinazione.unlink()
                    except OSError:
                        pass
                    continue
                usati.add(cand["id"])
                scelta = {
                    "capitolo": i,
                    "titolo_capitolo": str(cap.get("titolo", "")),
                    "file": str(destinazione),
                    "titolo": cand["titolo"],
                    "credito": cand["credito"],
                    "query": q,
                }
                if verbose:
                    print(f"  video cap {i}: {q} -> {cand['titolo']} ({cand['durata']} s)", flush=True)
                break
            if scelta:
                break
        if not scelta and verbose:
            print(f"  video cap {i}: nessun video trovato, uso la foto", flush=True)
        risultati.append(scelta)

    crediti = [r for r in risultati if r]
    crediti_file.write_text(json.dumps(crediti, ensure_ascii=False, indent=2), encoding="utf-8")
    return risultati


if __name__ == "__main__":
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    capitoli = [c for c in servizio.get("capitoli", []) if str(c.get("testo", "")).strip()]
    prepara_video(servizio, capitoli, cfg, BASE / "build")
