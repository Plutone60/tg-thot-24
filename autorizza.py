#!/usr/bin/env python3
"""autorizza.py - rifa' il consenso YouTube e crea token.json.

Serve quando token.json e' scaduto o revocato (errore invalid_grant).
Si lancia sul PC con browser: apre la pagina di accesso Google.
Accedi con l'account del canale "Le verita' di Thot" e accetta.

Requisiti: client_secret.json in questa cartella (scaricato da Google Cloud,
tipo "App desktop"). Librerie: google-auth-oauthlib google-api-python-client.

Uso:
    python autorizza.py

Produce token.json in questa cartella. Poi copia il contenuto di token.json
nel segreto del progetto YOUTUBE_TOKEN_JSON (Freebuff: Settings -> Project
settings -> Secrets). Non incollarlo in chat.
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",  # serve per la miniatura
]


def main():
    segreto = BASE / "client_secret.json"
    if not segreto.exists():
        print("Manca client_secret.json in questa cartella.", file=sys.stderr)
        sys.exit(1)
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(segreto), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    uscita = BASE / "token.json"
    uscita.write_text(creds.to_json(), encoding="utf-8")
    print("Fatto: creato", uscita)
    print("Copia il contenuto di token.json nel segreto YOUTUBE_TOKEN_JSON.")


if __name__ == "__main__":
    main()
