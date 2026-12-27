# Regole fisse per TG Thot 24

Valgono per ogni edizione, manuale o automatica.

## Voce

- Usare sempre la voce femminile `it-IT-Isabella:DragonHDLatestNeural` (config.json, campo `voce`).
  Non cambiarla e non usare voci maschili.
- Formato 48 kHz 16 bit mono, SSML con `<lang xml:lang="it-IT">`, rate +0%, pitch +0Hz. Nessun clone.

## Pronunce

- Le parole difficili si correggono in `voce.py`, elenco `PRONUNCE`, con IPA.
  Esempi gia' presenti: ipotesi, iscrivervi, iscrivetevi, choc/shock, Discord.
- Quando si aggiunge una parola straniera o difficile, aggiungere la sua voce in `PRONUNCE`
  e anche nel dizionario PLS pubblico (`dizionario_italiano.pls`), con la stessa IPA
  (minuscola e con l'iniziale maiuscola).
- Controllare sempre l'accento delle parole composte e delle sdrucciole (es. micronido:
  accento sulla i di "ni", IPA `mikroˈnido`). Se la voce sbaglia l'accento, correggere in
  `PRONUNCE` prima di pubblicare e verificare con `testo_ssml` che il `<phoneme>` sia presente.
- I numeri si leggono in lettere, senza la "e" tra migliaia e unità: 2003 = "duemilatré",
  23 = "ventitré", 33 = "trentatré", 1003 = "milletré". Nei composti con "tre" l'accento
  va sull'ultima e. `voce.py` converte da solo le cifre in parole (`numeri_in_parole`):
  nel copione si possono lasciare le cifre, la voce le legge gia' accentate.

- Dizionario di pronuncia PLS pubblico (GitHub Pages): `config.json` -> `lessico_url`.
  `voce.py` lo inserisce nella SSML con `<lexicon uri="..."/>` dentro `<voice>`.

## Pause (obbligatorio prima di pubblicare)

- Dopo `python voce.py` lanciare `python controlla_pause.py` e leggere l'esito.
- Regola: pause da 0,14 s in su solo dopo virgola, punto, due punti o punto e virgola.
- Micro-pause da 0,10 a 0,13 s ammesse solo su punteggiatura, a fine frase o nel marchio.
- Se l'esito e' "DA CONTROLLARE", riscrivere la frase in `testo.txt`, rigenerare l'audio
  e ricontrollare. Non pubblicare con pause interne lunghe.
- Il controllo misura i silenzi sul WAV (soglia 350, passo 10 ms) e stima la posizione
  nel testo; per i casi dubbi leggere il contesto stampato.

## Copione

- Gli argomenti vengono SOLO dagli spunti del canale FlashTV (`config.json` -> `spunti`), usati come
  idee e mai come fonte. I fatti vengono solo dai nostri feed RSS.
- Uno spunto vale solo se una notizia di oggi dei nostri feed lo conferma (controllo automatico in
  `scrivi_copione.py`: almeno due parole utili in comune tra spunto e notizia).
  Se nessuno spunto e' confermato, il giro salta e non si pubblica nulla.
- Niente elezioni o politica estera senza impatto sull'Italia, gossip, sport minore.
- 3-4 capitoli, 70-95 parole ognuno, frasi corte, titolo max 100 caratteri, invito a iscriversi.
- Niente nomi di minori o privati; per indagati usare "secondo gli inquirenti" e
  "presunzione di innocenza". Niente trattini lunghi, niente "Il Commento".

## Pubblicazione

- Pubblicare ogni video subito, senza programmazione (niente `publishAt`, niente `--tra-minuti`).
  Un'eventuale richiesta di minuti di attesa non va applicata: il video va online appena caricato.
- La pausa notturna 1:30-7:30 resta valida: in quella fascia il monitor salta il giro e pubblica
  al primo giro utile.
