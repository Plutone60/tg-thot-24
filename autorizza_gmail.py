#!/usr/bin/env python3
"""autorizza_gmail.py - rifa' il consenso Gmail e crea gmail_token.json.

Serve quando gmail_token.json e' scaduto o revocato (errore invalid_grant).
Si lancia sul PC con browser: apre la pagina di accesso Google.
Accedi con l'account Gmail che deve mandare gli avvisi e accetta.

Requisiti: client_secret.json in questa cartella (lo stesso di autorizza.py).
Librerie: google-auth-oauthlib google-api-python-client.

Uso:
    python autorizza_gmail.py

Produce gmail_token.json in questa cartella. Poi copia il contenuto di
gmail_token.json nel segreto GitHub GMAIL_TOKEN_JSON
(Settings -> Secrets and variables -> Actions -> Update secret).
Non incollarlo in chat.
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",  # invio email di avviso
]


def main():
    segreto = BASE / "client_secret.json"
    if not segreto.exists():
        print("Manca client_secret.json in questa cartella.", file=sys.stderr)
        sys.exit(1)
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(segreto), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    uscita = BASE / "gmail_token.json"
    uscita.write_text(creds.to_json(), encoding="utf-8")
    print("Fatto: creato", uscita)
    print("Copia il contenuto di gmail_token.json nel segreto GMAIL_TOKEN_JSON.")


if __name__ == "__main__":
    main()
