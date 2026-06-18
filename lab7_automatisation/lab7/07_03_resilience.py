import sqlite3
import glob
import shutil
import pandas as pd
from pathlib import Path
from datetime import datetime
from tenacity import (
    retry, stop_after_attempt, wait_exponential,
    retry_if_exception_type, before_sleep_log,
)
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = "data/dw_salaan.db"
INCOMING_DIR = "data/incoming/salaan_delta_*.csv"
PROCESSED_DIR = "data/processed"
DEAD_LETTER_DIR = "data/dead_letter"

def detect_separator(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        first_line = f.readline()
    return ";" if ";" in first_line else ","

@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    retry=retry_if_exception_type((sqlite3.OperationalError, FileNotFoundError)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)
def load_file_with_retry(filepath):
    sep = detect_separator(filepath)
    df = pd.read_csv(filepath, sep=sep)

    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.execute("PRAGMA table_info(fact_salaire_staging)")
        existing_cols = [r[1] for r in cursor.fetchall()]
        if existing_cols:
            common_cols = [c for c in df.columns if c in existing_cols]
            df = df[common_cols]

        # INSERT OR REPLACE pour eviter les conflits de cle unique
        placeholders = ", ".join(["?" ] * len(df.columns))
        cols = ", ".join(df.columns)
        sql = f"INSERT OR REPLACE INTO fact_salaire_staging ({cols}) VALUES ({placeholders})"
        conn.executemany(sql, df.values.tolist())
        conn.commit()
        logger.info(f"{len(df)} lignes inserees/remplacees")
        return len(df)
    finally:
        conn.close()

def move_to_processed(filepath):
    Path(PROCESSED_DIR).mkdir(parents=True, exist_ok=True)
    src = Path(filepath)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = Path(PROCESSED_DIR) / f"{src.stem}_{timestamp}{src.suffix}"
    shutil.move(str(src), str(dest))
    logger.info(f"Fichier deplace : {dest.name}")

def process_incoming_files():
    files = sorted(glob.glob(INCOMING_DIR))
    if not files:
        logger.info("Aucun fichier en attente dans incoming/")
        return
    total = 0
    errors = []
    for f in files:
        try:
            n = load_file_with_retry(f)
            total += n
            logger.info(f"OK : {f} ({n} lignes)")
            move_to_processed(f)
        except Exception as e:
            logger.error(f"ERREUR definitive sur {f} : {e}")
            errors.append(f)
            Path(DEAD_LETTER_DIR).mkdir(exist_ok=True)
            shutil.move(f, Path(DEAD_LETTER_DIR) / Path(f).name)
    logger.info(f"Traitement termine : {total} lignes, {len(errors)} erreur(s)")

if __name__ == "__main__":
    process_incoming_files()
