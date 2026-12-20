#!/usr/bin/env python3
"""pubblica.py - carica il video su YouTube.

Credenziali, in ordine di ricerca:
  1) file client_secret.json e token.json in questa cartella
  2) variabili d'ambiente YOUTUBE_CLIENT_SECRET_JSON e YOUTUBE_TOKEN_JSON
     (contengono il testo dei due file JSON)

Serve: YouTube Data API v3 attiva, librerie google-api-python-client e google-auth-oauthlib.
Uso:
    python pubblica.py --video out/TG_Thot_24_....mp4 --titolo "Titolo" --descrizione "Testo" --miniatura out/miniatura.png
    python pubblica.py ... --privato
Il video viene pubblicato subito, senza programmazione.
Aggiorna published_history.json (usato da scan_news.py per l'anti-saturazione).
"""
import argparse
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def file_credenziale(nome, variabile):
    percorso = BASE / nome
    if percorso.exists():
        return str(percorso)
    testo = os.environ.get(variabile, "").strip()
    if testo:
        tmp = Path(tempfile.gettempdir()) / f"tgthot_{nome}"
        tmp.write_text(testo, encoding="utf-8")
        return str(tmp)
    return ""


def servizio():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token = file_credenziale("token.json", "YOUTUBE_TOKEN_JSON")
    segreto = file_credenziale("client_secret.json", "YOUTUBE_CLIENT_SECRET_JSON")
    creds = None
    if token:
        creds = Credentials.from_authorized_user_file(token, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not segreto:
                raise SystemExit("Mancano client_secret.json / YOUTUBE_CLIENT_SECRET_JSON.")
            flow = InstalledAppFlow.from_client_secrets_file(segreto, SCOPES)
            creds = flow.run_local_server(port=0)
        destinazione = Path(token) if token else BASE / "token.json"
        destinazione.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def aggiorna_storico(vid, titolo, privacy, data=None):
    storico = BASE / "published_history.json"
    voci = []
    if storico.exists():
        try:
            dati = json.loads(storico.read_text(encoding="utf-8"))
            if isinstance(dati, list):
                voci = dati
            elif isinstance(dati, dict):
                voci = dati.get("pubblicazioni", [])
            else:
                voci = []
        except Exception:
            voci = []
    voci.append({
        "data": (data or datetime.datetime.now(ZoneInfo("Europe/Rome")).replace(tzinfo=None)).isoformat(timespec="seconds"),
        "video_id": vid,
        "link": f"https://youtu.be/{vid}",
        "titolo": titolo,
        "visibilita": privacy,
    })
    storico.write_text(json.dumps(voci, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--titolo", required=True)
    ap.add_argument("--descrizione", default="")
    ap.add_argument("--miniatura", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--privato", action="store_true")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        raise SystemExit(f"Video non trovato: {video}")

    from googleapiclient.http import MediaFileUpload

    yt = servizio()
    privacy = "private" if args.privato else "public"
    snippet = {"title": args.titolo[:100], "description": args.descrizione, "categoryId": "25"}
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    if tags:
        snippet["tags"] = tags
    stato = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    corpo = {
        "snippet": snippet,
        "status": stato,
    }
    media = MediaFileUpload(str(video), chunksize=-1, resumable=True, mimetype="video/mp4")
    richiesta = yt.videos().insert(part="snippet,status", body=corpo, media_body=media)
    risposta = None
    while risposta is None:
        stato, risposta = richiesta.next_chunk()
        if stato:
            print(f"Caricamento: {int(stato.progress() * 100)}%")
    vid = risposta["id"]
    sn = risposta.get("snippet", {})
    print(f"Canale: {sn.get('channelTitle', '?')} ({sn.get('channelId', '?')})")
    print(f"Pubblicato: https://youtu.be/{vid}")

    if args.miniatura and Path(args.miniatura).exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(args.miniatura)).execute()
            print("Miniatura applicata.")
        except Exception as e:
            print(f"Avviso: miniatura non applicata: {e}", file=sys.stderr)
    elif args.miniatura:
        print(f"Avviso: miniatura non trovata: {args.miniatura}", file=sys.stderr)

    aggiorna_storico(vid, args.titolo, privacy, None)
    print("Storico aggiornato: published_history.json")


if __name__ == "__main__":
    main()
