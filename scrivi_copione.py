#!/usr/bin/env python3
"""scrivi_copione.py - sceglie la notizia e scrive il copione con Google Gemini (AI Studio).

Legge notizie.json, chiede al modello una sola notizia (monotematica) e un
copione in 3-4 capitoli, controlla il risultato e salva servizio.json.

Chiave API, in ordine di ricerca:
  1) variabile d'ambiente GEMINI_API_KEY (o quella indicata in config.json -> llm.api_key_env)
  2) file gemini_api_key.txt in questa cartella (contiene solo la chiave)

Uso:
    python scrivi_copione.py
"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

from fai_servizio import controlli

BASE = Path(__file__).resolve().parent

REGOLE = """Sei il caporedattore di TG Thot 24, telegiornale italiano breve per YouTube.
Scrivi in italiano semplice e vivo, stile telegiornale, senza opinioni personali.

REGOLE OBBLIGATORIE:
1. UNA SOLA NOTIZIA per video, scelta SOLO tra le NOTIZIE DI OGGI fornite (i nostri feed RSS).
   Preferisci i fatti con più interesse per il pubblico italiano: cronaca nera/giudiziaria di forte
   impatto, misure concrete (pensioni, bollette, tasse, sanità, lavoro, scioperi), meteo e allerte
   in Italia, grandi eventi sportivi, casi seguiti dal pubblico.
   Evita economia astratta, borse, conferenze diplomatiche, elezioni e politica estera senza impatto
   sull'Italia, gossip, sport minore. NON scegliere una notizia già trattata nei video precedenti
   elencati qui sotto: scegli un argomento diverso.
2. Solo fatti presenti nelle notizie fornite. Non inventare nomi, numeri, date o dichiarazioni.
3. Privacy: mai nomi di minori o privati cittadini (usa "un bambino di sei mesi", "la docente",
   "il compagno"). Per indagati e imputati usa sempre "secondo gli inquirenti", "indagini in corso",
   "presunzione di innocenza".
4. Linguaggio sobrio: niente dettagli cruenti, niente sensazionalismo.
5. Struttura: 4 capitoli con titoli brevi (2-4 parole). Ogni capitolo DEVE avere 70-95 parole:
   scrivi almeno 75 parole per capitolo e contale prima di rispondere. Un capitolo piu' corto
   di 70 parole e' un errore. Se un capitolo e' corto, aggiungi altri dettagli dalla notizia.
   Il primo capitolo apre con una frase breve e incisiva (8-12 parole).
   FRASI CORTI: massimo 12-14 parole per frase, una sola idea per frase. Usa il punto
   per dividere le idee, non lunghe catene con virgole. Evita le frasi lunghe: la voce
   deve leggere senza pause a metà frase.
   L'ultimo capitolo è la chiusura e contiene l'invito a iscriversi, per esempio:
   "Se questo servizio vi è piaciuto, iscrivetevi al canale per restare sempre aggiornati.
   Da TG Thot 24 è tutto."
6. Niente trattini lunghi, niente elenchi di numeri, niente sezione "Il Commento".
7. Titolo YouTube incisivo e vero, massimo 100 caratteri, con "| TG Thot 24" in fondo.
8. Accenti solo sui nomi propri difficili (es. Garòfano, Santobòno), mai su parole comuni.
   Scrivi "TG Thot 24" normale: la voce lo legge "Ti Gi Tot ventiquattro".
   Evita parole troncate o straniere come "choc": scrivi "scioccante".
   Evita le parole composte con accento incerto (per esempio "micronido"): preferisci
   un sinonimo chiaro, come "asilo".
9. Per ogni capitolo indica "foto": 2-3 brevi frasi di ricerca in italiano per trovare una
   foto del SOGGETTO della notizia su Wikimedia Commons (es. "tabaccheria", "pacchetto di
   sigarette", "banconote euro", "aula di tribunale", "Palazzo di Giustizia Milano").
   Mai monumenti, piazze, duomi, "centro storico", panorami o il solo nome di una citta':
   sono fuori tema e non si usano.
   Indica anche "video": 1 espressione breve (1-2 parole, meglio in italiano, oppure in inglese
   semplice) per cercare una clip di repertorio su Pixabay che mostri ESATTAMENTE il soggetto
   del capitolo: un oggetto, un animale, un veicolo o una scena di cronaca precisa
   (es. "tabaccheria", "sigarette", "cigarette pack", "banconote", "ambulanza",
   "auto della polizia", "aula di tribunale", "casello autostradale", "fuochi d'artificio",
   "bollette luce", "aereo elettrico"). Usa solo la parola specifica del soggetto della notizia.
   Sono VIETATE le parole generiche e le scene di vita quotidiana: citta', city, strada, street,
   traffico, traffic, highway, autostrada, rotatoria, notizie, news, studio, telegiornale,
   giornalista, innovazione, tecnologia, computer, dati, sicurezza, persone, mare, spiaggia,
   cielo, natura, drone. Se il capitolo non ha un soggetto concreto da mostrare, lascia "video"
   vuoto: in quel caso il video usa la foto del capitolo. Meglio nessuna clip che una clip
   fuori tema.
   Indica anche "luogo": solo se la notizia dice davvero la citta' o la zona del fatto
   (es. "Milano"). Se la notizia non lo dice, lascia "luogo" vuoto: non usare la citta' del
   giornale che ha pubblicato l'articolo.

10. Scegli UNA SOLA NOTIZIA dall'elenco NOTIZIE DI OGGI.
   - I fatti, i numeri e le dichiarazioni devono venire SOLO dalle NOTIZIE DI OGGI.
   - Non scegliere una notizia gia' trattata nei video precedenti.
   - Nel campo "notizia" metti il numero della NOTIZIA DI OGGI scelta.

Rispondi SOLO con un oggetto JSON valido, senza testo attorno.
Se non c'e' nessuna notizia adatta: {"nessuno": true}
Altrimenti:
{"notizia": <numero della notizia scelta>,
 "titolo": "...",
 "sottotitolo": "...",
 "luogo": "...",
 "capitoli": [{"titolo": "...", "testo": "...", "foto": ["...", "..."], "video": ["...", "..."]}, ...]}"""


def parole_totali(servizio):
    return sum(len(str(c.get("testo", "")).split()) for c in servizio.get("capitoli", []))


def chiave_api(cfg):
    llm = cfg["llm"]
    chiave = os.environ.get(llm.get("api_key_env", "GEMINI_API_KEY"), "").strip()
    if not chiave:
        f = BASE / llm.get("api_key_file", "gemini_api_key.txt")
        if f.exists():
            chiave = f.read_text(encoding="utf-8").strip()
    return chiave


def contenuto_risposta(dati):
    blocco = (dati.get("promptFeedback") or {}).get("blockReason")
    if blocco:
        raise SystemExit(f"Richiesta bloccata dai filtri di sicurezza di Gemini: {blocco}")
    try:
        parti = dati["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Risposta API senza contenuto.")
    testi = [str(p.get("text", "")) for p in parti if isinstance(p, dict) and not p.get("thought")]
    contenuto = "".join(testi).strip()
    if not contenuto:
        raise RuntimeError("Risposta API vuota.")
    return contenuto


def chiama_llm(messaggi, cfg, modello):
    llm = cfg["llm"]
    chiave = chiave_api(cfg)
    if not chiave:
        raise SystemExit(
            f"Manca la chiave API Gemini ({llm.get('api_key_env', 'GEMINI_API_KEY')}): "
            f"mettila nella variabile o in {llm.get('api_key_file', 'gemini_api_key.txt')}."
        )
    istruzioni = "\n\n".join(m["content"] for m in messaggi if m["role"] == "system")
    contenuti = []
    for m in messaggi:
        if m["role"] == "system":
            continue
        ruolo = "model" if m["role"] == "assistant" else "user"
        contenuti.append({"role": ruolo, "parts": [{"text": m["content"]}]})
    corpo = {
        "contents": contenuti,
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 6000,
            "responseMimeType": "application/json",
        },
    }
    if istruzioni:
        corpo["systemInstruction"] = {"parts": [{"text": istruzioni}]}
    url = llm["base_url"].rstrip("/") + f"/models/{modello}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST")
    req.add_header("x-goog-api-key", chiave)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            dati = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        dettaglio = e.read().decode("utf-8", "replace")[:400]
        if e.code == 429 or e.code >= 500:
            raise RuntimeError(f"Errore API {e.code}: {dettaglio}")
        raise SystemExit(f"Errore API {e.code}: {dettaglio}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise RuntimeError(f"Errore di rete: {getattr(e, 'reason', e)}")
    return contenuto_risposta(dati)


def estrai_json(testo):
    inizio = testo.find("{")
    fine = testo.rfind("}")
    if inizio < 0 or fine <= inizio:
        raise ValueError("La risposta non contiene JSON.")
    return json.loads(testo[inizio : fine + 1])


def titoli_pubblicati():
    storico = BASE / "published_history.json"
    if not storico.exists():
        return []
    try:
        dati = json.loads(storico.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(dati, dict):
        dati = dati.get("pubblicazioni", [])
    return [str(v.get("titolo", "")).strip() for v in dati if isinstance(v, dict) and v.get("titolo")]


PAROLE_VUOTE = {
    "della", "delle", "degli", "nella", "nelle", "sulla", "sulle", "dallo", "dagli",
    "nell", "nello", "dall", "dalla", "dalle", "sull", "sullo", "alla", "alle", "allo",
    "agli", "nel", "del", "dal", "sul", "col", "con", "per", "tra", "fra", "dei",
    "questo", "questa", "questi", "queste", "quello", "quella", "quelli", "quelle",
    "questo", "questa", "questi", "queste", "nuovo", "nuova", "nuovi", "nuove",
    "ancora", "dopo", "oggi", "anche", "come", "sono", "viene", "vengono", "hanno",
    "essere", "stato", "stata", "senza", "perché", "perche", "tutto", "tutta",
    "notizie", "ultima", "ultimo", "ore", "giorno", "giorni", "ecco", "cosa",
    "thot", "tgthot", "canale", "video",
}


def parole_chiave(testo):
    pulito = re.sub(r"[^a-zàèéìíòóùú0-9]+", " ", testo.lower())
    return {w for w in pulito.split() if len(w) >= 4 and w not in PAROLE_VUOTE}


def argomento_doppione(servizio, titoli):
    """Restituisce il titolo precedente simile, se il nuovo video ripete lo stesso argomento."""
    mie = parole_chiave(servizio.get("titolo", "") + " " + servizio.get("sottotitolo", ""))
    if not mie:
        return None
    for titolo in titoli:
        comuni = mie & parole_chiave(titolo)
        if len(comuni) >= 2:
            return titolo
    return None


def fonte_scelta(dati, notizie):
    try:
        indice = int(dati.get("notizia"))
    except (TypeError, ValueError):
        return ""
    if 1 <= indice <= len(notizie):
        return str(notizie[indice - 1].get("fonte", "")).strip()
    return ""


def normalizza(dati, notizie):
    if not isinstance(dati, dict):
        raise ValueError("La risposta JSON non e' un oggetto.")
    capitoli = []
    for c in dati.get("capitoli") or []:
        if not isinstance(c, dict):
            continue
        testo = re.sub(r"\s+", " ", str(c.get("testo", ""))).strip()
        if testo:
            foto = c.get("foto") or []
            if isinstance(foto, str):
                foto = [x.strip() for x in foto.split(",") if x.strip()]
            foto = [str(x).strip() for x in foto if str(x).strip()][:3]
            video = c.get("video") or []
            if isinstance(video, str):
                video = [x.strip() for x in video.split(",") if x.strip()]
            video = [str(x).strip() for x in video if str(x).strip()][:3]
            capitoli.append({"titolo": str(c.get("titolo", "")).strip(), "testo": testo, "foto": foto, "video": video})
    if not capitoli:
        raise ValueError("Nessun capitolo con testo.")
    servizio = {
        "titolo": str(dati.get("titolo", "")).strip(),
        "sottotitolo": str(dati.get("sottotitolo", "")).strip(),
        "luogo": str(dati.get("luogo", "")).strip(),
        "capitoli": capitoli,
    }
    fonte = fonte_scelta(dati, notizie)
    if fonte:
        servizio["fonte"] = fonte
    return servizio


def main():
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    percorso = BASE / "notizie.json"
    if not percorso.exists():
        raise SystemExit("Manca notizie.json: lancia prima scan_news.py")
    try:
        notizie = json.loads(percorso.read_text(encoding="utf-8"))
    except Exception as e:
        raise SystemExit(f"notizie.json non leggibile: {e}")
    if not isinstance(notizie, list) or not notizie:
        raise SystemExit("notizie.json e' vuoto: lancia prima scan_news.py")

    elenco = "\n".join(
        f"{i}. [{n.get('fonte', '')}] {n.get('titolo', '')} - {str(n.get('sommario', ''))[:220]}"
        for i, n in enumerate(notizie[:60], 1)
    )
    gia_fatti = titoli_pubblicati()
    blocco_gia = ""
    if gia_fatti:
        blocco_gia = (
            "\n\nARGOMENTI GIÀ TRATTATI IN VIDEO PRECEDENTI (non ripeterli, scegli un'altra notizia):\n"
            + "\n".join("- " + t for t in gia_fatti[-20:])
        )
    # Il prompt e la risposta devono restare JSON anche nei tentativi di correzione.
    messaggi = [
        {"role": "system", "content": REGOLE},
        {"role": "user", "content": (
            "NOTIZIE DI OGGI:\n" + elenco + blocco_gia
            + "\n\nScegli la notizia piu' adatta e scrivi il copione. Metti in 'notizia' il numero "
            "della NOTIZIA DI OGGI scelta. Se nessuna notizia va bene rispondi solo {\"nessuno\": true}."
        )},
    ]

    servizio = None
    ultimo_errore = ""
    motivo_scarto = ""
    llm = cfg["llm"]
    modelli = [llm["model"]] + [m for m in llm.get("models_fallback", []) if m and m != llm["model"]]
    tentativi = 20
    MAX_ERRORI = 1
    MAX_CORREZIONI = 2
    messaggi_iniziali = list(messaggi)
    indice_modello = 0
    errori_modello = 0
    correzioni_modello = 0
    ripiego = None
    avvisi_ripiego = []

    def ruota_modello():
        nonlocal indice_modello, errori_modello, correzioni_modello, messaggi
        if len(modelli) > 1:
            indice_modello = (indice_modello + 1) % len(modelli)
        errori_modello = 0
        correzioni_modello = 0
        messaggi = list(messaggi_iniziali)

    def correggi(testo_utente, testo_modello):
        nonlocal correzioni_modello
        messaggi.append({"role": "assistant", "content": testo_modello})
        messaggi.append({"role": "user", "content": testo_utente})
        correzioni_modello += 1
        if correzioni_modello >= MAX_CORREZIONI:
            ruota_modello()

    for tentativo in range(1, tentativi + 1):
        modello = modelli[indice_modello % len(modelli)]
        print(f"Scrittura copione, tentativo {tentativo}/{tentativi} ({modello})...", flush=True)
        try:
            risposta = chiama_llm(messaggi, cfg, modello)
        except RuntimeError as e:
            ultimo_errore = str(e)
            print(f"Errore temporaneo: {ultimo_errore}", flush=True)
            errori_modello += 1
            if errori_modello >= MAX_ERRORI:
                ruota_modello()
            if tentativo < tentativi:
                time.sleep(min(15, 3 * tentativo))
            continue
        errori_modello = 0
        try:
            dati = estrai_json(risposta)
        except Exception as e:
            print(f"Risposta non valida: {e}", flush=True)
            correggi(f"Risposta non valida ({e}). Rispondi solo con il JSON.", risposta)
            continue
        if isinstance(dati, dict) and dati.get("nessuno") is True:
            print("Nessuna notizia adatta oggi: non pubblico.")
            raise SystemExit(3)
        try:
            candidato = normalizza(dati, notizie)
        except Exception as e:
            print(f"Risposta non valida: {e}", flush=True)
            correggi(f"Risposta non valida ({e}). Rispondi solo con il JSON.", risposta)
            continue
        idx = dati.get("notizia") if isinstance(dati, dict) else None
        problema_notizia = ""
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            idx = 0
        if not (1 <= idx <= len(notizie)):
            problema_notizia = "il campo 'notizia' non indica una notizia di oggi"
        if problema_notizia:
            print(f"Notizia non valida: {problema_notizia}", flush=True)
            motivo_scarto = problema_notizia
            correggi(
                f"Problema: {problema_notizia}. Scegli una NOTIZIA DI OGGI dall'elenco "
                "e riscrivi il copione. Rispondi solo con il JSON.",
                risposta,
            )
            continue
        print(
            f"Notizia scelta: {idx} [{notizie[idx - 1].get('fonte', '')}] "
            f"'{str(notizie[idx - 1].get('titolo', ''))[:70]}'",
            flush=True,
        )
        avvisi = controlli(candidato)
        doppione = argomento_doppione(candidato, gia_fatti)
        if not avvisi and not doppione:
            servizio = candidato
            break
        if not doppione and avvisi and all("parole. Intervallo" in a for a in avvisi):
            # Copione con solo la lunghezza dei capitoli fuori misura: buon ripiego se non arriva di meglio.
            if ripiego is None or parole_totali(candidato) > parole_totali(ripiego):
                ripiego = candidato
                avvisi_ripiego = avvisi
        if doppione:
            motivo_scarto = f"argomento gia' trattato: {doppione}"
            print(f"Argomento già trattato: {doppione}", flush=True)
            correggi(
                f"Hai scelto un argomento già trattato nel video '{doppione}'. "
                "Scegli un'altra notizia dall'elenco e riscrivi il copione. Rispondi solo con il JSON.",
                risposta,
            )
            continue
        motivo_scarto = "; ".join(avvisi)
        print("Avvisi: " + motivo_scarto, flush=True)
        correggi(
            "Correggi il copione: " + motivo_scarto
            + ". Porta i capitoli indicati tra 70 e 95 parole, usa solo fatti presenti nelle NOTIZIE DI OGGI "
            "e non inventare nomi, numeri o date. Rispondi solo con il JSON.",
            risposta,
        )

    if not servizio and ripiego is not None:
        servizio = ripiego
        print(
            "Nessun copione perfetto: uso il migliore trovato "
            f"({parole_totali(servizio)} parole totali, avvisi: " + "; ".join(avvisi_ripiego) + ").",
            flush=True,
        )
    if not servizio:
        messaggio = "Nessun copione valido in questo giro: non pubblico."
        if motivo_scarto:
            messaggio += f" Ultimo problema: {motivo_scarto}."
        if ultimo_errore:
            messaggio += f" Ultimo errore: {ultimo_errore}"
        print(messaggio)
        raise SystemExit(3)

    (BASE / "servizio.json").write_text(json.dumps(servizio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Titolo: {servizio['titolo']} ({len(servizio['titolo'])} caratteri)")
    if servizio.get("fonte"):
        print(f"Fonte: {servizio['fonte']}")
    for i, c in enumerate(servizio["capitoli"], 1):
        print(f"  {i}. {c['titolo']} ({len(c['testo'].split())} parole)")
    avvisi = controlli(servizio)
    if avvisi:
        print("Avvisi rimasti: " + "; ".join(avvisi))


if __name__ == "__main__":
    main()
