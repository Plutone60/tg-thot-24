#!/usr/bin/env python3
"""voce.py - genera l'audio del servizio con Azure Speech ufficiale.

Voce: it-IT-Isabella:DragonHDLatestNeural (config.json), 48 kHz 16 bit WAV,
blocco SSML <lang xml:lang="it-IT">, rate +0%, pitch +0Hz. Nessun clone.

Tutti i capitoli vengono letti in un'unica sintesi SSML, con pause brevi tra
le frasi e una pausa più ampia tra i capitoli: la voce mantiene così un tono
continuo e naturale. L'audio viene poi diviso nei segmenti dei capitoli
(audio/seg01.wav ...) per sincronizzare il video.

Chiave Azure, in ordine di ricerca:
  1) variabili d'ambiente AZURE_SPEECH_KEY e AZURE_SPEECH_REGION
  2) file azure_speech_config.json in questa cartella:
     {"key": "...", "region": "italynorth"}   (accetta anche subscription_key / chiave)

Uso:
    python voce.py
Produce:
    audio/seg01.wav, seg02.wav ...   (un file per capitolo, senza la pausa)
    audio/servizio.wav               (capitoli uniti con la pausa)
"""
import array
import json
import os
import re
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path
from xml.sax.saxutils import escape

BASE = Path(__file__).resolve().parent


def credenziali(cfg):
    chiave = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    regione = (os.environ.get("AZURE_SPEECH_REGION", "").strip() or cfg.get("regione", "")).strip().lower()
    if not chiave:
        f = BASE / "azure_speech_config.json"
        if f.exists():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                chiave = str(d.get("key") or d.get("subscription_key") or d.get("chiave") or "").strip()
                regione = str(d.get("region") or d.get("regione") or regione).strip().lower()
            except Exception as e:
                print(f"azure_speech_config.json non leggibile: {e}", file=sys.stderr)
    return chiave, regione


def documento_ssml(corpo, cfg):
    lessico = str(cfg.get("lessico_url", "") or "").strip()
    riga_lessico = f'<lexicon uri="{escape(lessico, {chr(34): "&quot;"})}"/>' if lessico else ""
    return (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{cfg["lingua"]}">'
        f'<voice name="{cfg["voce"]}">'
        f'{riga_lessico}'
        f'<lang xml:lang="{cfg["lingua"]}">'
        f'<prosody rate="{cfg.get("velocita", "+0%")}" pitch="{cfg.get("tono", "+0Hz")}">{corpo}</prosody>'
        f'</lang></voice></speak>'
    )


def ssml(testo, cfg):
    return documento_ssml(escape(testo), cfg)


PAT_ELISIONE = re.compile(r"\b([lLdD])'([A-Za-zÀ-Ýà-ù]+)")
VOCALI = "aeiouàèéìíòóùú"


def normalizza_pronuncia(testo):
    """Evita che Azure legga "l" e "d" come lettere (elle, di) davanti a vocale.

    Unisce l'elisione alla parola: l'autopsia -> lautopsia, d'indagine -> dindagine.
    Le sigle tutte maiuscole (l'ONU) restano invariate.
    """
    t = str(testo).replace("’", "'").replace("‘", "'")

    def sostituisci(m):
        parola = m.group(2)
        if parola[0].lower() not in VOCALI:
            return m.group(0)
        if len(parola) > 1 and parola.isupper():
            return m.group(0)
        return (m.group(1) + parola).lower()

    return PAT_ELISIONE.sub(sostituisci, t)


# Numeri scritti in lettere, con l'accento corretto (duemilatré, ventitré).
_UNITA = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove"]
_DIECI = {
    10: "dieci", 11: "undici", 12: "dodici", 13: "tredici", 14: "quattordici",
    15: "quindici", 16: "sedici", 17: "diciassette", 18: "diciotto", 19: "diciannove",
}
_DECINE = ["", "", "venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta"]
NUMERO = re.compile(r"\d{1,9}")


def _sotto_100(n):
    if n < 10:
        return _UNITA[n]
    if n < 20:
        return _DIECI[n]
    decina, unita = divmod(n, 10)
    base = _DECINE[decina]
    if unita == 0:
        return base
    if unita in (1, 8):
        base = base[:-1]
    return base + _UNITA[unita]


def _sotto_1000(n):
    if n < 100:
        return _sotto_100(n)
    centinaia, resto = divmod(n, 100)
    testa = "cento" if centinaia == 1 else _UNITA[centinaia] + "cento"
    return testa + (_sotto_100(resto) if resto else "")


def _componi_numero(n):
    if n < 1000:
        return _sotto_1000(n)
    if n < 1000000:
        migliaia, resto = divmod(n, 1000)
        testa = "mille" if migliaia == 1 else _sotto_1000(migliaia) + "mila"
        return testa + (_sotto_1000(resto) if resto else "")
    milioni, resto = divmod(n, 1000000)
    testa = "un milione" if milioni == 1 else numero_in_parole(milioni) + " milioni"
    return testa + ((" " + numero_in_parole(resto)) if resto else "")


def numero_in_parole(n):
    """Numero intero in lettere, all'italiana: 2003 -> duemilatré, 23 -> ventitré."""
    testo = _componi_numero(n)
    # L'accento va sull'ultima e solo quando il numero finisce con "tre" (duemilatré,
    # ventitré, centotré). Dentro "ventitremila" invece non si accentua.
    if n != 3 and testo.endswith("tre"):
        testo = testo[:-3] + "tré"
    return testo


def numeri_in_parole(testo):
    """Sostituisce i numeri interi isolati con le parole corrispondenti.

    Non tocca date (20/12), orari (21.50), decimali (2,5), percentuali,
    codici attaccati a lettere (28enne) o numeri con lo zero iniziale.
    """
    def sostituisci(m):
        s = m.group(0)
        i, j = m.start(), m.end()
        prima = testo[i - 1] if i > 0 else ""
        prima2 = testo[i - 2] if i > 1 else ""
        dopo = testo[j] if j < len(testo) else ""
        dopo2 = testo[j + 1] if j + 1 < len(testo) else ""
        if prima.isalnum() or prima in "/:-":
            return s
        if prima in ".," and prima2.isdigit():
            return s
        if dopo.isalnum() or dopo in "/:-":
            return s
        if dopo in ".," and dopo2.isdigit():
            return s
        if len(s) > 1 and s.startswith("0"):
            return s
        return numero_in_parole(int(s))
    return NUMERO.sub(sostituisci, testo)


# Parole con accento spesso sbagliato dalla voce: scrittura fonetica IPA.
PRONUNCE = [
    (r"\b([ld]?)(ipotesi)\b", "ipoˈtɛzi"),
    # iscrivervi / iscrivetevi: accento sulla e di "ve" (iscri-VE-te-vi)
    (r"\b([ld]?)(iscrivervi)\b", "iskriˈvervi"),
    (r"\b([ld]?)(iscrivetevi)\b", "iskriˈvetevi"),
    # choc / shock si legge "scioc"
    (r"\b()(choc|shock)\b", "ʃɔk"),
    # Discord si legge "discord" all'italiana
    (r"\b()(Discord)\b", "disˈkɔrd"),
    # Gansbaai (Sudafrica) si legge "gansbai"
    (r"\b()(Gansbaai)\b", "ˈɡansbai"),
    # micronido / micronidi: accento sulla i di "ni" (micro-NI-do), non su "cro"
    (r"\b()(micronido)\b", "mikroˈnido"),
    (r"\b()(micronidi)\b", "mikroˈnidi"),
    # monitorare: accento sulla o di "to" (moni-TÒ-ra-no), non su "ni"
    (r"\b()(monitorano)\b", "moniˈtɔrano"),
    (r"\b()(monitora)\b", "moniˈtɔra"),
    (r"\b()(monitoro)\b", "moniˈtɔro"),
    (r"\b()(monitorare)\b", "monitoˈrare"),
    # nomi spagnoli della cronaca (Jordy Alcivar, Heilyn Martinez, Manabí)
    (r"\b()(Jordy)\b", "ˈdʒordi"),
    (r"\b()(Alcivar)\b", "alsiˈvar"),
    (r"\b()(Heilyn)\b", "ˈeilin"),
    (r"\b()(Martinez)\b", "marˈtines"),
    (r"\b()(Manabí)\b", "manaˈbi"),
]
# La sigla del canale si legge "Ti Gi Tot ventiquattro".
MARCHIO = re.compile(r"\bTG\s+Thot(?:\s+24|\s+ventiquattro)?\b", re.I)


def testo_ssml(testo):
    """Testo pronto per la voce: elisioni unite, sigla e nomi difficili corretti."""
    t = re.sub(r"\s+", " ", str(testo)).strip().replace("’", "'").replace("‘", "'")
    t = MARCHIO.sub("Ti Gi Tot ventiquattro", t)
    t = numeri_in_parole(t)
    t = escape(normalizza_pronuncia(t))
    for schema, ipa in PRONUNCE:
        def sost(m, ipa=ipa):
            parola = m.group(0)
            pre = m.group(1).lower()
            return f'<phoneme alphabet="ipa" ph="{pre}{ipa}">{parola}</phoneme>'
        t = re.sub(schema, sost, t, flags=re.I)
    return t


def corpo_edizione(capitoli, cfg):
    """Testo SSML di tutti i capitoli con pause tra frasi e tra capitoli."""
    pausa_frase = int(round(float(cfg.get("pausa_frase_secondi", 0.18)) * 1000))
    pausa_cap = int(round(float(cfg.get("pausa_capitoli_ssml", 1.0)) * 1000))
    sep_frase = f'<break time="{pausa_frase}ms"/>' if pausa_frase > 0 else " "
    blocchi = []
    for cap in capitoli:
        testo = str(cap.get("testo", "")).strip()
        if not testo:
            continue
        frasi = [f.strip() for f in re.split(r"(?<=[.!?])\s+", testo) if f.strip()]
        blocchi.append(sep_frase.join(testo_ssml(f) for f in frasi))
    cap_pausa = f'<break time="{pausa_cap}ms"/>' if pausa_cap > 0 else " "
    return cap_pausa.join(blocchi)


def sintetizza_documento(doc, cfg, chiave, regione):
    url = f"https://{regione}.tts.speech.microsoft.com/cognitiveservices/v1"
    req = urllib.request.Request(url, data=doc.encode("utf-8"), method="POST")
    req.add_header("Ocp-Apim-Subscription-Key", chiave)
    req.add_header("Content-Type", "application/ssml+xml")
    req.add_header("X-Microsoft-OutputFormat", cfg["formato_audio"])
    req.add_header("User-Agent", "TGThot24")
    with urllib.request.urlopen(req, timeout=120) as risposta:
        return risposta.read()


def sintetizza(testo, cfg, chiave, regione):
    return sintetizza_documento(ssml(testo, cfg), cfg, chiave, regione)


def durata_wav(percorso):
    with wave.open(str(percorso), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def leggi_campioni(percorso):
    with wave.open(str(percorso), "rb") as w:
        canali, larghezza, freq, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        dati = w.readframes(n)
    if canali != 1 or larghezza != 2:
        raise ValueError("formato WAV inatteso")
    campioni = array.array("h")
    campioni.frombytes(dati)
    if sys.byteorder != "little":
        campioni.byteswap()
    return freq, campioni


def scrivi_campioni(percorso, freq, campioni):
    dati = array.array("h", campioni)
    if sys.byteorder != "little":
        dati.byteswap()
    with wave.open(str(percorso), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(freq)
        w.writeframes(dati.tobytes())


def taglia_capitoli(campioni, freq, quanti):
    """Divide l'audio nei capitoli, usando le pause lunghe tra un capitolo e l'altro."""
    if quanti <= 1:
        return [(0, len(campioni))]
    passo = max(1, int(freq * 0.02))
    soglia = 350
    minimo = int(freq * 0.45)
    n = len(campioni)
    pause = []
    inizio = None
    for i in range(0, n, passo):
        blocco = campioni[i:i + passo]
        silenzio = blocco and max(blocco) < soglia and min(blocco) > -soglia
        if silenzio:
            if inizio is None:
                inizio = i
        elif inizio is not None:
            if i - inizio >= minimo:
                pause.append((inizio, i))
            inizio = None
    if inizio is not None and n - inizio >= minimo:
        pause.append((inizio, n))

    interne = [p for p in pause if p[0] > 0 and p[1] < n]
    if len(interne) < quanti - 1:
        return None
    scelte = sorted(sorted(interne, key=lambda p: p[1] - p[0], reverse=True)[:quanti - 1])
    if any((b - a) < int(freq * 0.9) for a, b in scelte):
        return None
    span = []
    cursore = 0
    for a, b in scelte:
        span.append((cursore, a))
        cursore = b
    span.append((cursore, n))
    if any((b - a) / freq < 4.0 for a, b in span):
        return None
    return span


def unisci(segmenti, pausa_secondi, uscita):
    primo = wave.open(str(segmenti[0]), "rb")
    canali, larghezza, freq = primo.getnchannels(), primo.getsampwidth(), primo.getframerate()
    primo.close()
    pausa = b"\x00" * int(freq * pausa_secondi) * canali * larghezza
    with wave.open(str(uscita), "wb") as out:
        out.setnchannels(canali)
        out.setsampwidth(larghezza)
        out.setframerate(freq)
        for i, seg in enumerate(segmenti):
            with wave.open(str(seg), "rb") as w:
                out.writeframes(w.readframes(w.getnframes()))
            if i < len(segmenti) - 1:
                out.writeframes(pausa)


def main():
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    chiave, regione = credenziali(cfg)
    if not chiave or not regione:
        print("Mancano la chiave Azure o la regione.", file=sys.stderr)
        print("Metti AZURE_SPEECH_KEY e AZURE_SPEECH_REGION oppure azure_speech_config.json.", file=sys.stderr)
        sys.exit(2)

    capitoli = [c for c in servizio.get("capitoli", []) if str(c.get("testo", "")).strip()]
    if not capitoli:
        print("Nessun testo da leggere.", file=sys.stderr)
        sys.exit(1)

    audio = BASE / "audio"
    audio.mkdir(exist_ok=True)
    for vecchio in list(audio.glob("seg*.wav")) + [audio / "servizio.wav"]:
        if vecchio.exists():
            vecchio.unlink()

    def errore_azure(e):
        dettaglio = e.read().decode("utf-8", "replace")[:300]
        print(f"Errore Azure {e.code}: {dettaglio}", file=sys.stderr)
        sys.exit(1)

    segmenti = []

    # 1) Sintesi unica di tutta l'edizione: tono continuo e pause naturali.
    print(f"Sintesi unica di {len(capitoli)} capitoli ...", flush=True)
    try:
        doc = documento_ssml(corpo_edizione(capitoli, cfg), cfg)
        dati = sintetizza_documento(doc, cfg, chiave, regione)
    except urllib.error.HTTPError as e:
        errore_azure(e)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"Errore di rete: {getattr(e, 'reason', e)}", file=sys.stderr)
        sys.exit(1)
    if dati[:4] != b"RIFF":
        print("Risposta Azure non valida (non e' un WAV): " + dati[:200].decode("utf-8", "replace"), file=sys.stderr)
        sys.exit(1)

    intero = audio / "_edizione.wav"
    intero.write_bytes(dati)
    try:
        freq, campioni = leggi_campioni(intero)
        span = taglia_capitoli(campioni, freq, len(capitoli))
    except Exception as e:
        print(f"Audio non analizzabile: {e}", file=sys.stderr)
        span = None
    if span and len(span) == len(capitoli):
        for i, (a, b) in enumerate(span, 1):
            percorso = audio / f"seg{i:02d}.wav"
            scrivi_campioni(percorso, freq, campioni[a:b])
            segmenti.append(percorso)
            print(f"   capitolo {i}: {durata_wav(percorso):.1f} s")
    else:
        print("Divisione automatica non riuscita: sintetizzo capitolo per capitolo.", flush=True)
        for i, cap in enumerate(capitoli, 1):
            testo = testo_ssml(str(cap["testo"]).strip())
            print(f"Sintesi {i}/{len(capitoli)}: {cap.get('titolo', '')} ...", flush=True)
            try:
                dati = sintetizza_documento(documento_ssml(testo, cfg), cfg, chiave, regione)
            except urllib.error.HTTPError as e:
                errore_azure(e)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                print(f"Errore di rete: {getattr(e, 'reason', e)}", file=sys.stderr)
                sys.exit(1)
            if dati[:4] != b"RIFF":
                print("Risposta Azure non valida (non e' un WAV): " + dati[:200].decode("utf-8", "replace"), file=sys.stderr)
                sys.exit(1)
            percorso = audio / f"seg{i:02d}.wav"
            percorso.write_bytes(dati)
            segmenti.append(percorso)
            print(f"   salvato {percorso.name} ({durata_wav(percorso):.1f} s)")
    if intero.exists():
        intero.unlink()

    unito = audio / "servizio.wav"
    unisci(segmenti, float(cfg.get("pausa_secondi", 0.85)), unito)
    print(f"\nAudio completo: {unito} ({durata_wav(unito):.1f} s)")
    print("Riascolta il file prima di passare al video.")


if __name__ == "__main__":
    main()
