#!/usr/bin/env python3
"""verifica_youtube.py - controlla se i token YouTube e Gmail sono ancora validi.

Non pubblica niente e non manda email: prova solo a rinnovare i token con Google.
Serve a capire subito se YOUTUBE_TOKEN_JSON o GMAIL_TOKEN_JSON sono scaduti o revocati.

Uso:
    python verifica_youtube.py
Esce con 0 se i token sono validi, 1 se manca o non vale almeno uno.
"""
import sys

from pubblica import SCOPES, file_credenziale


def main():
    esito = 0
    percorso = file_credenziale("token.json", "YOUTUBE_TOKEN_JSON")
    if not percorso:
        print("Manca il token YouTube (token.json o YOUTUBE_TOKEN_JSON).")
        esito = 1
    else:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        creds = Credentials.from_authorized_user_file(percorso, SCOPES)
        if not creds.refresh_token:
            print("Il token YouTube non ha il refresh token: rifai l'autorizzazione con autorizza.py.")
            esito = 1
        else:
            try:
                creds.refresh(Request())
                print("Token YouTube valido: il rinnovo con Google e' riuscito.")
            except Exception as e:
                print(f"Token YouTube NON valido: {e}")
                print("Rifai l'autorizzazione con autorizza.py e aggiorna il segreto YOUTUBE_TOKEN_JSON.")
                esito = 1

    from invia_email import SCOPES as GMAIL_SCOPES, file_credenziale as file_gmail

    gmail = file_gmail("gmail_token.json", "GMAIL_TOKEN_JSON")
    if not gmail:
        print("Manca il token Gmail (gmail_token.json o GMAIL_TOKEN_JSON): avvisi email disattivati.")
        esito = 1
    else:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        creds_g = Credentials.from_authorized_user_file(gmail, GMAIL_SCOPES)
        if not creds_g.refresh_token:
            print("Il token Gmail non ha il refresh token: rifai l'autorizzazione con autorizza_gmail.py.")
            esito = 1
        else:
            try:
                creds_g.refresh(Request())
                print("Token Gmail valido: il rinnovo con Google e' riuscito.")
            except Exception as e:
                print(f"Token Gmail NON valido: {e}")
                print("Rifai l'autorizzazione con autorizza_gmail.py e aggiorna il segreto GMAIL_TOKEN_JSON.")
                esito = 1
    return esito


if __name__ == "__main__":
    sys.exit(main())
