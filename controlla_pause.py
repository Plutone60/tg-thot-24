#!/usr/bin/env python3
"""controlla_pause.py - verifica le pause dell'audio dopo voce.py.

Legge audio/seg01.wav, seg02.wav ... e servizio.json, poi misura i silenzi
(soglia 350, passo 10 ms) e controlla le regole:

- pause da 0,14 s in su solo dopo virgola, punto, due punti o punto e virgola;
- micro-pause da 0,10 a 0,13 s ammesse solo su punteggiatura, a fine frase
  o nel marchio TG Thot 24 (chiusura geminata).

La posizione di ogni pausa nel testo e' stimata in proporzione al tempo:
serve per capire dove guardare, non e' un allineamento esatto.

Uso:
    python controlla_pause.py
Uscita: elenco delle pause e esito OK / DA CONTROLLARE (exit 0 sempre).
"""
import array
import json
import sys
import wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
SOGLIA = 350
PASSO_SECONDI = 0.01
PAUSA_LUNGA = 0.14
PAUSA_MINIMA = 0.10
PUNTEGGIATURA = set(".,;:!?")
# Parole del marchio: le micro-pause qui sono accettate.
MARCHIO = "da tg thot ventiquattro è tutto"


def pause_segmento(percorso):
    with wave.open(str(percorso), "rb") as w:
        freq = w.getframerate()
        campioni = array.array("h")
        campioni.frombytes(w.readframes(w.getnframes()))
    passo = max(1, int(freq * PASSO_SECONDI))
    durata = len(campioni) / float(freq)
    pause = []
    inizio = None
    for k in range(0, len(campioni), passo):
        blocco = campioni[k:k + passo]
        silenzio = blocco and max(blocco) < SOGLIA and min(blocco) > -SOGLIA
        if silenzio and inizio is None:
            inizio = k
        elif not silenzio and inizio is not None:
            dur = (k - inizio) / float(freq)
            if dur >= PAUSA_MINIMA:
                pause.append((inizio / float(freq), dur))
            inizio = None
    if inizio is not None:
        dur = (len(campioni) - inizio) / float(freq)
        if dur >= PAUSA_MINIMA:
            pause.append((inizio / float(freq), dur))
    return durata, pause


def distanza_punteggiatura(testo, pos):
    """Distanza in caratteri dalla punteggiatura piu' vicina (prima o dopo)."""
    prima = pos - 1
    while prima >= 0 and testo[prima] not in PUNTEGGIATURA:
        prima -= 1
    dopo = pos
    while dopo < len(testo) and testo[dopo] not in PUNTEGGIATURA:
        dopo += 1
    d_prima = pos - prima if prima >= 0 else 10 ** 6
    d_dopo = dopo - pos if dopo < len(testo) else 10 ** 6
    return min(d_prima, d_dopo)


def controlla_capitolo(indice, titolo, testo, percorso):
    durata, pause = pause_segmento(percorso)
    problemi = []
    print(f"\nCapitolo {indice}: {titolo} ({durata:.1f} s)")
    if not pause:
        print("  nessuna pausa rilevata")
        return problemi
    for t, dur in pause:
        pos = int(t / durata * len(testo)) if durata > 0 else 0
        ctx = testo[max(0, pos - 30):pos + 30].replace("\n", " ")
        if dur >= PAUSA_LUNGA:
            dist = distanza_punteggiatura(testo, pos)
            if dist <= 25:
                esito = "ok (punteggiatura)"
            else:
                esito = "DA VERIFICARE (lontano da punteggiatura)"
                problemi.append(f"capitolo {indice}, {t:.2f}s: pausa {dur:.2f}s in «{ctx}»")
            print(f"  pausa {t:6.2f}s  {dur:.2f}s  {esito}  ...{ctx}...")
        else:
            marchio = MARCHIO in ctx.lower()
            fine = pos >= len(testo) - 40
            dist = distanza_punteggiatura(testo, pos)
            if marchio or fine or dist <= 25:
                esito = "micro ok"
            else:
                esito = "micro da verificare"
                problemi.append(f"capitolo {indice}, {t:.2f}s: micro-pausa {dur:.2f}s in «{ctx}»")
            print(f"  micro {t:6.2f}s  {dur:.2f}s  {esito}  ...{ctx}...")
    return problemi


def main():
    servizio = json.loads((BASE / "servizio.json").read_text(encoding="utf-8"))
    problemi = []
    for i, cap in enumerate(servizio.get("capitoli", []), 1):
        seg = BASE / "audio" / f"seg{i:02d}.wav"
        if not seg.exists():
            print(f"Manca {seg}: lancia prima voce.py", file=sys.stderr)
            continue
        problemi += controlla_capitolo(i, cap.get("titolo", ""), str(cap.get("testo", "")), seg)
    print()
    if problemi:
        print("Esito: DA CONTROLLARE")
        for p in problemi:
            print("  - " + p)
    else:
        print("Esito: OK. Pause lunghe solo su punteggiatura; micro-pause ammesse.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
