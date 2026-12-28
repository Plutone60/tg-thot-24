#!/usr/bin/env python3
"""verifica_youtube.py - controlla se il token YouTube e' ancora valido.

Non pubblica niente: prova solo a rinnovare il token con Google.
Serve a capire subito se YOUTUBE_TOKEN_JSON e' scaduto o revocato.

Uso:
    python verifica_youtube.py
Esce con 0 se il token e' valido, 1 se manca o non vale.
"""
import sys

from pubblica import SCOPES, file_credenziale


def main():
    percorso = file_credenziale("token.json", "YOUTUBE_TOKEN_JSON")
    if not percorso:
        print("Manca il token YouTube (token.json o YOUTUBE_TOKEN_JSON).")
        return 1
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials.from_authorized_user_file(percorso, SCOPES)
    if not creds.refresh_token:
        print("Il token YouTube non ha il refresh token: rifai l'autorizzazione con autorizza.py.")
        return 1
    try:
        creds.refresh(Request())
    except Exception as e:
        print(f"Token YouTube NON valido: {e}")
        print("Rifai l'autorizzazione con autorizza.py e aggiorna il segreto YOUTUBE_TOKEN_JSON.")
        return 1
    print("Token YouTube valido: il rinnovo con Google e' riuscito.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
