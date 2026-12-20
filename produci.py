#!/usr/bin/env python3
"""produci.py - fa tutto in fila: voce Azure + video Full HD.

Uso:
    python produci.py
Prima devi aver preparato servizio.json con fai_servizio.py.
"""
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def esegui(script):
    print(f"\n=== {script} ===", flush=True)
    r = subprocess.run([sys.executable, str(BASE / script)], cwd=str(BASE))
    if r.returncode != 0:
        sys.exit(r.returncode)


if __name__ == "__main__":
    esegui("voce.py")
    esegui("video.py")
