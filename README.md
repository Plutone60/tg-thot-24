# TG Thot 24 — progetto video automatico

Pipeline in Python: legge le notizie, sceglie la notizia con un'AI, scrive il copione,
genera la voce ufficiale Microsoft Azure `it-IT-Isabella:DragonHDLatestNeural` pura,
monta il video Full HD e lo pubblica su YouTube.

## Comando unico

```
python automatico.py --prova     # tutto tranne la pubblicazione (ignora anti-saturazione e fascia notturna)
python automatico.py             # pubblica se le regole lo permettono
python automatico.py --forza     # ignora l'anti-saturazione
python automatico.py --testo testo.txt   # copione scritto a mano (salta l'AI)
python automatico.py --ogni-ora  # resta acceso e riprova ogni ora al minuto :30
```

Il ciclo controlla l'intervallo minimo (2,5 ore), la fascia di pausa (01:30-07:30),
poi: `scan_news.py` -> `scrivi_copione.py` -> `voce.py` -> `video.py` -> `pubblica.py`.

Per una prova dal sito GitHub senza pubblicare: Actions -> TG Thot 24 -> Run workflow,
metti `prova` su true. Fa tutto il ciclo (notizie, copione, voce, clip video) ma non carica
il video su YouTube. Nel campo `testo` puoi mettere un file di copione scritto a mano
(per esempio `testo.txt`) al posto del copione AI. Il campo `forza` su true pubblica
subito, saltando l'anti-saturazione (resta la fascia notturna).

## Chiavi necessarie

Variabili d'ambiente (segreto del progetto) oppure file in questa cartella:

| Variabile | A cosa serve |
|---|---|
| `AZURE_SPEECH_KEY` | voce Azure (con `AZURE_SPEECH_REGION=italynorth`) |
| `GEMINI_API_KEY` | scrittura del copione con Google Gemini (AI Studio) |
| `YOUTUBE_CLIENT_SECRET_JSON` | contenuto di `client_secret.json` (Google Cloud) |
| `YOUTUBE_TOKEN_JSON` | contenuto di `token.json` (consenso Google gia' dato) |
| `PIXABAY_API_KEY` | (facoltativa) video clip di repertorio Pixabay; senza chiave restano le foto |

In alternativa ai due JSON YouTube si possono mettere i file `client_secret.json` e
`token.json` in questa cartella. Per Gemini si puo' usare anche `gemini_api_key.txt`.

## Rifare l'autorizzazione YouTube (token scaduto)

Se `pubblica.py` da' l'errore `invalid_grant: Token has been expired or revoked`,
il consenso Google e' scaduto o revocato. Serve un nuovo `token.json`.

1. Sul PC, nella cartella `TG_Thot_24`, fai doppio clic su `autorizza youtube.bat`.
   Si apre il browser: accedi con l'account del canale "Le verita' di Thot" e accetta.
   Tieni aperti browser e finestra fino al messaggio "Fatto: creato ... token.json".
2. Apri il nuovo `token.json` nella cartella e copia tutto il contenuto, graffe comprese.
3. In Freebuff apri Settings -> Project settings -> Secrets, aggiungi il segreto
   `YOUTUBE_TOKEN_JSON` e incolla il contenuto come valore. Salva.
4. Non incollare il token in chat. Quando il segreto e' salvato, chiedi di riprovare
   la pubblicazione.

`autorizza youtube.bat` lancia `autorizza.py`, che chiede i permessi per caricare video
e impostare la miniatura. Servono `client_secret.json` nella cartella e le librerie di
`requirements.txt`. Il file `token.json` e' un segreto: non va condiviso ne' messo in git.

## Farlo girare da solo ogni ora (Windows)

Serve un PC acceso con l'utente che ha fatto l'accesso a Windows. Estrarre il pacchetto
nella cartella `TG_Thot_24` sul PC (per esempio `C:\Users\<nome>\Desktop\ANTIGRAVITY\TG_Thot_24`).

1. Copia nella cartella i segreti (non sono dentro il pacchetto):
   `client_secret.json`, `token.json`, `azure_speech_config.json` e `gemini_api_key.txt`.
   Se mancano, crea i file cosi':
   - `azure_speech_config.json` con `{"key": "CHIAVE_AZURE", "region": "italynorth"}`;
   - `gemini_api_key.txt` con dentro solo la chiave API di Google AI Studio
     (la prendi su https://aistudio.google.com/apikey).
2. Apri PowerShell nella cartella e lancia:

```
powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1
```

Lo script installa le librerie, controlla i segreti e registra l'attivita' di Windows
"TG Thot 24": ogni ora al minuto :30 parte `avvia.bat`, che lancia `automatico.py`
e scrive tutto in `log.txt`. Se il PC era spento o in sospensione al momento del giro,
Windows recupera il giro appena il PC torna disponibile. Se l'anti-saturazione blocca il giro,
non pubblica.

Per avviare subito un giro: `powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1 -AvviaOra`.
Per togliere l'attivita': `powershell -ExecutionPolicy Bypass -File .\installa_attivita.ps1 -Rimuovi`.

## Passi separati

1. `python scan_news.py` — feed RSS, `notizie.json`, `spunti.json` (titoli di altri canali
   TV come FlashTV, usati solo come idea di argomento), stato pubblicazione.
2. `python scrivi_copione.py` — l'AI sceglie una notizia e scrive 4 capitoli (70-95 parole).
   Oppure `python fai_servizio.py --testo testo.txt`.
3. `python voce.py` — `audio/seg01.wav`... e `audio/servizio.wav`.
   Poi `python controlla_pause.py` — controlla che le pause stiano solo sulla punteggiatura.
4. `python video.py` — `out/TG_Thot_24_<data>_<titolo>.mp4` e `out/miniatura.png`.
5. `python pubblica.py --video ... --titolo ... --descrizione ... --miniatura ...`
   Aggiorna `published_history.json`.

## Impostazioni

`config.json`: voce, velocita', tono, pausa, risoluzione, fps, codificatore
(`libx264`; su PC con NVIDIA si puo' mettere `h264_nvenc`), durata scheda ISCRIVITI,
intervallo anti-saturazione, modello Gemini (`llm`), feed RSS, tag YouTube, spunti (`spunti`,
canali come FlashTV: solo idee di argomento, verificate con le notizie RSS).

## Note

- La voce e' quella ufficiale Azure, senza cloni (vedi `AGENTS.md` per le regole fisse).
- Il video usa una clip video per capitolo (da Pixabay, se c'e' la chiave `PIXABAY_API_KEY`),
  con ripiego su una foto (da Wikimedia Commons) se la clip manca. La clip sta nel riquadro
  grande centrale (1156x650 px al centro dello schermo). A schermo non c'e' il testo
  dell'articolo letto dalla voce: restano solo la testata, il credito, la fascia con titolo
  e sottotitolo del servizio e la barra notizie in basso, che scorre con caratteri grandi
  (34 px, altezza 64 px, testo in grassetto bianco).
- Gli spunti (`spunti` in `config.json`) sono solo titoli di altri canali TV (FlashTV):
  l'AI puo' prendere l'idea dell'argomento, ma i fatti devono venire solo dai feed RSS
  (ANSA, RaiNews, TGcom24 e gli altri). Nessun video viene scaricato da YouTube.
- I font sono in `font/` (DejaVu, licenza libera).
- La riga FONTI del video e della descrizione usa la fonte della notizia scelta dall'AI
  (campo `fonte` in `servizio.json`). Se il copione e' scritto a mano, usa `fonti_testo` di `config.json`.
- `.gitignore` esclude i segreti (`client_secret.json`, `token.json`, `azure_speech_config.json`,
  `gemini_api_key.txt` e file simili come `*_key.txt` o `.env`) e i file prodotti (audio, video, log,
  storico). Non usare `git add -f` su questi file.
