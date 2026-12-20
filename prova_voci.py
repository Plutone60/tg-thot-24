#!/usr/bin/env python3
"""prova_voci.py - genera lo stesso testo di prova con piu' voci Azure italiane.

Serve per ascoltare le voci e scegliere quella che suona piu' umana.
Produce file MP3 in prova_voci/.
"""
import json
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

from voce import credenziali, normalizza_pronuncia, sintetizza_documento

BASE = Path(__file__).resolve().parent
USCITA = BASE / "prova_voci"

VOCI = [
    ("1_giuseppe_multilingue_attuale", "it-IT-GiuseppeMultilingualNeural"),
    ("2_giuseppe_hd", "it-IT-Giuseppe:DragonHDV3Neural"),
    ("3_isabella_hd", "it-IT-Isabella:DragonHDLatestNeural"),
    ("4_alessio_hd", "it-IT-Alessio:DragonHDLatestNeural"),
]

# Frasi brevi, con le parole che prima erano sbagliate.
# - ipotesi (ipotèsi, accento sulla e) e iscrivetevi (iscri-VE-te-vi): accento con scrittura fonetica (IPA)
# - TG Thot 24: scritto come si dice (Ti Gi Tot ventiquattro)
FRASI = [
    "Buongiorno.",
    "Ecco un test di pronuncia per il nostro telegiornale.",
    "L'Antitrust valuta l'<phoneme alphabet=\"ipa\" ph=\"ipoˈtɛzi\">ipotesi</phoneme> di clausole vessatorie.",
    "L'autopsia sarà fissata per il 23 dicembre.",
    "Un debito maturato altrove non deve fermare la fornitura.",
    "Le regole chiedono correttezza ed equità.",
    "L'obiettivo delle autorità resta quello di tutelare i cittadini.",
    "L'istruttoria mira a fare piena luce sui contratti.",
    "Se il servizio vi piace, <phoneme alphabet=\"ipa\" ph=\"iskriˈvetevi\">iscrivetevi</phoneme> al canale.",
    "Da Ti Gi Tot ventiquattro è tutto.",
]


def corpo():
    parti = []
    for f in FRASI:
        # normalizza le elisioni (l'autopsia -> lautopsia) solo sul testo fuori dai tag phoneme
        if "<phoneme" in f:
            prima, resto = f.split("<phoneme", 1)
            parti.append(escape(normalizza_pronuncia(prima)) + "<phoneme" + resto)
        else:
            parti.append(escape(normalizza_pronuncia(f)))
    return " ".join(parti)


def documento(voce, cfg):
    return (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{cfg["lingua"]}">'
        f'<voice name="{voce}">'
        f'<lang xml:lang="{cfg["lingua"]}">'
        f'<prosody rate="{cfg.get("velocita", "+0%")}" pitch="{cfg.get("tono", "+0Hz")}">{corpo()}</prosody>'
        f'</lang></voice></speak>'
    )


def main():
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    chiave, regione = credenziali(cfg)
    USCITA.mkdir(exist_ok=True)
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    for nome, voce in VOCI:
        doc = documento(voce, cfg)
        try:
            dati = sintetizza_documento(doc, cfg, chiave, regione)
        except urllib.error.HTTPError as e:
            print(f"{nome}: errore Azure {e.code}: {e.read().decode('utf-8', 'replace')[:200]}", file=sys.stderr)
            continue
        if dati[:4] != b"RIFF":
            print(f"{nome}: risposta non valida: {dati[:150]!r}", file=sys.stderr)
            continue
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "v.wav"
            wav.write_bytes(dati)
            mp3 = USCITA / f"{nome}.mp3"
            r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav), "-b:a", "192k", str(mp3)])
            if r.returncode != 0:
                print(f"{nome}: conversione mp3 fallita", file=sys.stderr)
                continue
        durata = (len(dati) - 44) / 2 / 48000.0
        print(f"{nome}: {voce} -> {mp3.name} ({len(mp3.read_bytes())} byte, circa {durata:.1f} s)")


if __name__ == "__main__":
    main()
