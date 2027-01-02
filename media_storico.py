#!/usr/bin/env python3
"""media_storico.py - memoria dei video clip e delle foto gia' usati nei giri precedenti.

Serve a non rimettere la stessa clip o la stessa foto in video diversi.
Il file media_usati.json viene salvato nel repository dal workflow.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
FILE = BASE / "media_usati.json"
MAX = 400


def _leggi():
    try:
        dati = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return dati if isinstance(dati, dict) else {}


def carica(chiave):
    """Elenco dei media gia' usati per la chiave ('video' o 'foto')."""
    return [str(x) for x in (_leggi().get(chiave) or []) if str(x).strip()]


def aggiungi(chiave, valori):
    """Aggiunge i media appena usati, tenendo solo gli ultimi MAX."""
    dati = _leggi()
    lista = [str(x) for x in (dati.get(chiave) or []) if str(x).strip()]
    for v in valori:
        v = str(v or "").strip()
        if v and v not in lista:
            lista.append(v)
    dati[chiave] = lista[-MAX:]
    FILE.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
