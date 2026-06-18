import subprocess
import sys
import logging
import time
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

scripts = [
    ('Preparation donnees',  '04_00_preparer_donnees.py'),
    ('Diagnostic sources',   '04_01_diag_sources.py'),
    ('Dimension conformee',  '04_02_conform_region.py'),
    ('Drill Across',         '04_03_drill_across.py'),
    ('Screens + Error Event','04_04_screens.py'),
    ('Audit Dimension',      '04_05_audit_dimension.py'),
]

for nom, script in scripts:
    t0     = time.time()
    logging.info(f"Lancement : {script}")
    result = subprocess.run(
        [sys.executable, script],
        capture_output=True, text=True
    )
    duree  = time.time() - t0
    if result.returncode == 0:
        logging.info(f"[OK] {nom} - {duree:.2f}s")
    else:
        logging.error(f"[ERREUR] {nom} :\n{result.stderr}")
        sys.exit(1)

logging.info("Pipeline Lab 4 terminé avec succès.")
print("\n--- Fichiers produits ---")
for f in sorted(os.listdir('output')):
    taille = os.path.getsize(f'output/{f}')
    print(f"output/{f} ({taille} octets)")