"""Construit la vitrine statique de MediaEater (dossier _site/) pour Cloudflare Pages.

Commande de build Pages (aucune dépendance, bibliothèque standard seulement) :
    python3 vitrine/construire.py
Dossier de sortie : _site

L'archive MediaEater.zip contient l'appli et son code source. MediaEater.exe n'y est jamais :
il est recompilé sur chaque PC et contient des chemins locaux.
"""
import shutil
import time
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "vitrine"
SORTIE = RACINE / "_site"
DANS_LE_ZIP = ["mediaeater.pyw", "mediaeater.ico", "README.md", "LICENSE", "requirements.txt"]

shutil.rmtree(SORTIE, ignore_errors=True)
shutil.copytree(SOURCE, SORTIE, ignore=shutil.ignore_patterns("construire.py", "__pycache__"))

# Numéro de version dans les liens CSS, pour que les navigateurs prennent la nouvelle feuille
v = str(int(time.time()))
for page in SORTIE.glob("*.html"):
    page.write_text(page.read_text(encoding="utf-8").replace("{{v}}", v), encoding="utf-8")

with zipfile.ZipFile(SORTIE / "MediaEater.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for nom in DANS_LE_ZIP:
        z.write(RACINE / nom, f"MediaEater/{nom}")
assert not any(n.lower().endswith(".exe") for n in zipfile.ZipFile(SORTIE / "MediaEater.zip").namelist())

print("_site/ prêt :", sorted(p.name for p in SORTIE.iterdir()))
