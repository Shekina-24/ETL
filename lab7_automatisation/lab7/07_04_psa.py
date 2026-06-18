import sqlite3
import pandas as pd
import hashlib
import uuid
import glob
import shutil
from datetime import datetime
from pathlib import Path

DB_PATH = "data/dw_salaan.db"

def create_psa_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS psa_salaire_raw (
            psa_id          INTEGER PRIMARY KEY AUTOINCREMENT,
            psa_loaded_at   TEXT NOT NULL,
            psa_source_file TEXT NOT NULL,
            psa_batch_id    TEXT NOT NULL,
            psa_row_hash    TEXT NOT NULL,
            id_salarie TEXT, SEXE TEXT, AGE TEXT, PCS TEXT, REG TEXT,
            REVENU_num TEXT, VOLCOT_num TEXT, DIPLOME TEXT,
            RATIO_SMIC TEXT, TRANCHE_REVENU TEXT,
            IS_BAS_REVENU TEXT, IS_HAUTS_REVENUS TEXT, updated_at TEXT
        )
    """)
    conn.commit()

def compute_row_hash(row):
    content = "|".join(str(v) for v in row.values)
    return hashlib.md5(content.encode()).hexdigest()

def load_to_psa(filepath):
    df = pd.read_csv(filepath, sep=";")
    batch_id    = str(uuid.uuid4())
    loaded_at   = datetime.now().isoformat()
    source_file = Path(filepath).name

    df["psa_row_hash"]    = df.apply(compute_row_hash, axis=1)
    df["psa_loaded_at"]   = loaded_at
    df["psa_source_file"] = source_file
    df["psa_batch_id"]    = batch_id

    conn = sqlite3.connect(DB_PATH)
    try:
        create_psa_table(conn)
        existing_hashes = set(
            pd.read_sql("SELECT psa_row_hash FROM psa_salaire_raw", conn)
            ["psa_row_hash"].tolist()
        )
        new_rows = df[~df["psa_row_hash"].isin(existing_hashes)]
        new_rows.to_sql("psa_salaire_raw", conn, if_exists="append", index=False)
        conn.commit()
        return {
            "batch_id":       batch_id,
            "total_rows":     len(df),
            "new_rows":       len(new_rows),
            "duplicate_rows": len(df) - len(new_rows),
        }
    finally:
        conn.close()

def replay_from_psa(batch_id):
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql(
            "SELECT * FROM psa_salaire_raw WHERE psa_batch_id = ?",
            conn, params=(batch_id,)
        )
    finally:
        conn.close()

def list_batches():
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql("""
            SELECT psa_batch_id, psa_source_file,
                   MIN(psa_loaded_at) AS loaded_at,
                   COUNT(*)           AS nb_lignes
            FROM   psa_salaire_raw
            GROUP  BY psa_batch_id, psa_source_file
            ORDER  BY loaded_at DESC
        """, conn)
    finally:
        conn.close()

if __name__ == "__main__":
    files = glob.glob("data/incoming/salaan_delta_*.csv")
    if not files:
        Path("data/incoming").mkdir(parents=True, exist_ok=True)
        shutil.copy("data/salaan_delta.csv",
                    "data/incoming/salaan_delta_20230801.csv")
        files = ["data/incoming/salaan_delta_20230801.csv"]

    for f in files:
        stats = load_to_psa(f)
        print(f"PSA chargee : {stats}")

    batch = stats["batch_id"]
    df_replay = replay_from_psa(batch)
    print(f"Replay batch {batch[:8]}... : {len(df_replay)} lignes")

    print("\n=== Batches PSA ===")
    print(list_batches())
