import subprocess
import sys
import logging
import time

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

scripts = [
    ('Audit qualite',          '03_01_audit_qualite.py'),
    ('Valeurs manquantes',     '03_02_valeurs_manquantes.py'),
    ('Doublons',               '03_03_doublons.py'),
    ('Decodage et derivees',   '03_04_decodage.py'),
    ('Scaling',                '03_05_scaling.py'),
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

logging.info("Pipeline Lab 3 terminé avec succès.")