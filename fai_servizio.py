#!/usr/bin/env python3
"""fai_servizio.py - prepara il copione del TG (servizio.json) e lo controlla.

Uso:
    python fai_servizio.py --testo testo.txt
    python fai_servizio.py --notizia 1      (bozza automatica da notizie.json)

Formato di testo.txt:
    TITOLO: Garlasco, indagato a Milano il perito De Stefano
    SOTTOTITOLO: La svolta sul DNA 2014
    FONTI: ANSA / TGcom24 / Sky TG24      (facoltativo)
    # Apertura
    VIDEO: pioggia, neve                 (facoltativo, per le clip Pixabay)
    Testo del primo capitolo...
    # Il punto sul DNA
    Testo del secondo capitolo...
    # Chiusura
    Se questo servizio vi è piaciuto, vi invitiamo a iscrìvervi al canale...
"""
import argparse
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent

CHIUSURA = (
    "Se questo servizio vi è piaciuto, vi invitiamo a iscrìvervi al canale "
    "per restare sempre aggiornati sulle notizie più importanti. "
    "Da TG Tòt ventiquattro è tutto."
)


def da_testo(percorso):
    titolo, sottotitolo, luogo, fonti, capitoli, corrente = "", "", "", "", [], None
    for riga in Path(percorso).read_text(encoding="utf-8").splitlines():
        r = riga.strip()
        if r.upper().startswith("TITOLO:"):
            titolo = r.split(":", 1)[1].strip()
        elif r.upper().startswith("SOTTOTITOLO:"):
            sottotitolo = r.split(":", 1)[1].strip()
        elif r.upper().startswith("LUOGO:"):
            luogo = r.split(":", 1)[1].strip()
        elif r.upper().startswith("FONTI:"):
            fonti = r.split(":", 1)[1].strip()
        elif r.startswith("#"):
            corrente = {"titolo": r.lstrip("#").strip(), "testo": "", "foto": [], "video": []}
            capitoli.append(corrente)
        elif r.upper().startswith("FOTO:") and corrente is not None:
            corrente["foto"] = [x.strip() for x in r.split(":", 1)[1].split(",") if x.strip()]
        elif r.upper().startswith("VIDEO:") and corrente is not None:
            corrente["video"] = [x.strip() for x in r.split(":", 1)[1].split(",") if x.strip()]
        elif r and corrente is not None:
            corrente["testo"] = (corrente["testo"] + " " + r).strip()
    if not titolo:
        raise SystemExit("Manca la riga 'TITOLO:' in cima al file.")
    if not capitoli:
        raise SystemExit("Manca almeno un capitolo con '#' davanti.")
    servizio = {"titolo": titolo, "sottotitolo": sottotitolo, "capitoli": capitoli}
    if luogo:
        servizio["luogo"] = luogo
    if fonti:
        servizio["fonte"] = fonti
    return servizio


def da_notizia(indice):
    percorso = BASE / "notizie.json"
    if not percorso.exists():
        raise SystemExit("Manca notizie.json: lancia prima scan_news.py")
    try:
        notizie = json.loads(percorso.read_text(encoding="utf-8"))
    except Exception as e:
        raise SystemExit(f"notizie.json non leggibile: {e}")
    if not isinstance(notizie, list) or not notizie:
        raise SystemExit("notizie.json e' vuoto: lancia prima scan_news.py")
    if not (1 <= indice <= len(notizie)):
        raise SystemExit(f"Indice fuori elenco (1-{len(notizie)}).")
    n = notizie[indice - 1]
    capitoli = [
        {"titolo": "La notizia", "testo": f"{n.get('titolo', '')}. {n.get('sommario', '')}".strip()},
        {"titolo": "Chiusura", "testo": CHIUSURA},
    ]
    return {"titolo": n.get("titolo", ""), "sottotitolo": f"Bozza automatica - fonte {n.get('fonte', '')}", "capitoli": capitoli}


def controlli(servizio):
    avvisi = []
    titolo = str(servizio.get("titolo", "")).strip()
    if not titolo:
        avvisi.append("Titolo mancante.")
    elif len(titolo) > 100:
        avvisi.append("Titolo oltre 100 caratteri.")
    caps = servizio.get("capitoli", [])
    if not (3 <= len(caps) <= 4):
        avvisi.append(f"Capitoli: {len(caps)}. Le regole chiedono 3 o 4 capitoli.")
    for i, c in enumerate(caps, 1):
        testo = str(c.get("testo", ""))
        titolo_cap = str(c.get("titolo", ""))
        parole = len(testo.split())
        if not (70 <= parole <= 95):
            avvisi.append(f"Capitolo {i} ({titolo_cap}): {parole} parole. Intervallo consigliato 70-95.")
        if any(segno in testo for segno in ("—", "–", " - ")):
            avvisi.append(f"Capitolo {i}: togli i trattini lunghi, usa virgole o punti.")
        if "commento" in titolo_cap.lower():
            avvisi.append(f"Capitolo {i}: la sezione 'Il Commento' non va usata.")
    if not any("iscr" in str(c.get("testo", "")).lower() for c in caps):
        avvisi.append("Manca l'invito a iscriversi nella chiusura.")
    return avvisi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testo", help="file di testo con i capitoli")
    ap.add_argument("--notizia", type=int, help="numero della notizia in notizie.json")
    args = ap.parse_args()
    if not args.testo and not args.notizia:
        ap.error("Indica --testo file.txt oppure --notizia N")
    if args.testo and not Path(args.testo).exists():
        ap.error(f"File non trovato: {args.testo}")

    servizio = da_testo(args.testo) if args.testo else da_notizia(args.notizia)
    for c in servizio["capitoli"]:
        c["testo"] = re.sub(r"\s+", " ", c["testo"]).strip()
    (BASE / "servizio.json").write_text(json.dumps(servizio, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Titolo: {servizio['titolo']} ({len(servizio['titolo'])} caratteri)")
    print(f"Capitoli: {len(servizio['capitoli'])}")
    for i, c in enumerate(servizio["capitoli"], 1):
        print(f"  {i}. {c['titolo']} ({len(c['testo'].split())} parole)")
    avvisi = controlli(servizio)
    if avvisi:
        print("\nAvvisi da sistemare prima della voce:")
        for a in avvisi:
            print("  - " + a)
    else:
        print("\nControllo copione: tutto in regola.")
    print(f"\nSalvato in: {BASE / 'servizio.json'}")


if __name__ == "__main__":
    main()
