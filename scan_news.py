#!/usr/bin/env python3
"""scan_news.py - legge i feed RSS e stampa le notizie del momento.

Uso:
    python scan_news.py
    python scan_news.py --max 40
Salva l'elenco in notizie.json e controlla lo storico published_history.json
(intervallo minimo tra due pubblicazioni, fascia notturna).
"""
import argparse
import datetime
import html
import json
import re
import socket
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser

BASE = Path(__file__).resolve().parent
ROMA = ZoneInfo("Europe/Rome")


def adesso_roma():
    """Ora locale italiana, senza fuso orario (come le date dello storico)."""
    return datetime.datetime.now(ROMA).replace(tzinfo=None)


def pulisci(testo):
    testo = html.unescape(testo or "")
    testo = re.sub(r"<[^>]+>", " ", testo)
    return re.sub(r"\s+", " ", testo).strip()


def chiave(titolo):
    return re.sub(r"[^a-z0-9]+", " ", titolo.lower()).strip()


def leggi_storico():
    storico = BASE / "published_history.json"
    if not storico.exists():
        return []
    try:
        dati = json.loads(storico.read_text(encoding="utf-8"))
    except Exception:
        return None
    if isinstance(dati, list):
        return dati
    if isinstance(dati, dict):
        voci = dati.get("pubblicazioni", [])
        return voci if isinstance(voci, list) else []
    return None


def data_voce(voce):
    if not isinstance(voce, dict):
        return None
    valore = voce.get("data") or voce.get("published_at") or voce.get("timestamp") or ""
    try:
        testo = str(valore).replace("Z", "+00:00")
        return datetime.datetime.fromisoformat(testo).replace(tzinfo=None)
    except Exception:
        return None


def stato_pubblicazione(cfg):
    voci = leggi_storico()
    if voci is None:
        return True, "Storico non leggibile: controlla a mano."
    if not voci:
        return True, "Nessuna pubblicazione registrata: puoi pubblicare."
    date = [d for d in (data_voce(v) for v in voci) if d]
    if not date:
        return True, "Storico vuoto: puoi pubblicare."
    adesso = adesso_roma()
    ultima = max(date)
    ore = (adesso - ultima).total_seconds() / 3600.0
    dalle = float(cfg.get("notte_dalle", 0))
    alle = float(cfg.get("notte_alle", 7))
    ora = adesso.hour + adesso.minute / 60.0
    notte = (ora >= dalle or ora < alle) if dalle > alle else (dalle <= ora < alle)
    if notte:
        return False, f"Fascia notturna: pubblica solo per notizie eclatanti. Ultima uscita {ore:.1f} ore fa."
    intervallo = float(cfg.get("intervallo_min_ore", 2.5))
    if ore < intervallo:
        return False, f"Anti-saturazione: ultima uscita {ore:.1f} ore fa, attendi {intervallo - ore:.1f} ore."
    return True, f"Puoi pubblicare (ultima uscita {ore:.1f} ore fa)."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=80)
    ap.add_argument("--config", default=str(BASE / "config.json"))
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    socket.setdefaulttimeout(20)
    viste = set()
    per_feed = []
    for feed in cfg["feed"]:
        try:
            dati = feedparser.parse(feed["url"])
        except Exception as e:
            print(f"[{feed['nome']}] errore: {e}", file=sys.stderr)
            continue
        if dati.bozo and not dati.entries:
            print(f"[{feed['nome']}] feed non leggibile: {getattr(dati, 'bozo_exception', '')}", file=sys.stderr)
            continue
        voci_feed = []
        for voce in dati.entries[:15]:
            titolo = pulisci(voce.get("title", ""))
            if not titolo:
                continue
            k = chiave(titolo)
            if k in viste:
                continue
            viste.add(k)
            voci_feed.append({
                "fonte": feed["nome"],
                "titolo": titolo,
                "sommario": pulisci(voce.get("summary", ""))[:400],
                "link": voce.get("link", ""),
                "data": voce.get("published", ""),
            })
        if voci_feed:
            per_feed.append(voci_feed)

    # Un giro alla volta da ogni feed, cosi' tutte le fonti entrano nell'elenco.
    notizie = []
    posizione = 0
    while len(notizie) < args.max:
        aggiunta = False
        for voci_feed in per_feed:
            if posizione < len(voci_feed):
                notizie.append(voci_feed[posizione])
                aggiunta = True
                if len(notizie) >= args.max:
                    break
        if not aggiunta:
            break
        posizione += 1
    (BASE / "notizie.json").write_text(json.dumps(notizie, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Notizie trovate: {len(notizie)}\n")
    for i, n in enumerate(notizie, 1):
        print(f"{i:2d}. [{n['fonte']}] {n['titolo']}")

    # Spunti: titoli di altri canali usati solo come idea di argomento, mai come fonte.
    spunti, visti = [], set()
    for feed in cfg.get("spunti", []):
        try:
            dati = feedparser.parse(feed["url"])
        except Exception as e:
            print(f"[{feed.get('nome', 'spunti')}] errore: {e}", file=sys.stderr)
            continue
        for voce in dati.entries[:15]:
            titolo = pulisci(voce.get("title", ""))
            k = chiave(titolo)
            if not titolo or k in visti:
                continue
            visti.add(k)
            spunti.append({
                "fonte": feed.get("nome", "spunti"),
                "titolo": titolo,
                "link": voce.get("link", ""),
                "data": voce.get("published", ""),
            })
    (BASE / "spunti.json").write_text(json.dumps(spunti, ensure_ascii=False, indent=2), encoding="utf-8")
    if spunti:
        print(f"\nSpunti di argomento (solo idee, da verificare con le notizie): {len(spunti)}")
        for s in spunti[:10]:
            print(f"  - [{s['fonte']}] {s['titolo']}")

    ok, messaggio = stato_pubblicazione(cfg)
    print("\n" + ("PUBBLICAZIONE: " if ok else "ATTENDI: ") + messaggio)
    print(f"Elenco salvato in: {BASE / 'notizie.json'}")


if __name__ == "__main__":
    main()
