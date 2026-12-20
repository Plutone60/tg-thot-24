#!/usr/bin/env python3
"""invia_email.py - manda un'email di avviso dopo ogni pubblicazione.

Legge l'ultima voce di published_history.json e invia l'avviso con la Gmail API.
Credenziali: gmail_token.json locale oppure variabile GMAIL_TOKEN_JSON.
Se il token non c'e', salta l'invio senza bloccare il ciclo.
"""
import base64
import json
import os
import sys
import tempfile
from email.message import EmailMessage
from pathlib import Path

BASE = Path(__file__).resolve().parent
DESTINATARIO = "pino.renzelli@gmail.com"
SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def file_credenziale(nome, *variabili):
    percorso = BASE / nome
    if percorso.exists():
        return str(percorso)
    for variabile in variabili:
        testo = os.environ.get(variabile, "").strip()
        if testo:
            tmp = Path(tempfile.gettempdir()) / f"tgthot_{nome}"
            tmp.write_text(testo, encoding="utf-8")
            return str(tmp)
    return ""


def ultima_pubblicazione():
    storico = BASE / "published_history.json"
    try:
        dati = json.loads(storico.read_text(encoding="utf-8"))
        voci = dati if isinstance(dati, list) else dati.get("pubblicazioni", [])
        if voci:
            return voci[-1]
    except Exception:
        pass
    return {}


def main():
    token = file_credenziale("gmail_token.json", "GMAIL_TOKEN_JSON")
    if not token:
        print("Email non configurata: salto l'avviso.")
        return
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(token, SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        Path(token).write_text(creds.to_json(), encoding="utf-8")

    voce = ultima_pubblicazione()
    link = voce.get("link") or f"https://youtu.be/{voce.get('video_id', '')}"
    titolo = voce.get("titolo", "Nuovo video")
    msg = EmailMessage()
    msg["To"] = DESTINATARIO
    msg["Subject"] = "TG Thot 24: nuovo video pubblicato"
    msg.set_content(
        "Nuovo video pubblicato sul canale Le verità di Thot.\n\n"
        f"Titolo: {titolo}\n"
        f"Link: {link}\n"
    )
    grezzo = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    servizio_gmail = build("gmail", "v1", credentials=creds)
    servizio_gmail.users().messages().send(userId="me", body={"raw": grezzo}).execute()
    print("Email di avviso inviata a", DESTINATARIO)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Avviso: email non inviata: {e}", file=sys.stderr)
