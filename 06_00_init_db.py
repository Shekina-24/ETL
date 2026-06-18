import sqlite3, os, pandas as pd

os.makedirs("data",   exist_ok=True)
os.makedirs("output", exist_ok=True)

# --- Copie et préparation de salaan_enrich.csv depuis le Lab 5 ---
SRC = "output/salaan_enrich.csv"
DST = "data/salaan_enrich.csv"

if not os.path.exists(DST):
    import shutil
    shutil.copy(SRC, DST)
    print(f"salaan_enrich.csv copié depuis {SRC}")

df_check = pd.read_csv(DST, nrows=2)
if 'id_salarie' not in df_check.columns:
    df_enrich = pd.read_csv(DST)
    df_enrich.insert(0, 'id_salarie', range(len(df_enrich)))
    df_enrich.to_csv(DST, index=False)
    print(f"id_salarie ajouté ({len(df_enrich)} lignes)")
else:
    print(f"salaan_enrich.csv : prêt ({len(pd.read_csv(DST))} lignes)")
del df_check

conn = sqlite3.connect("data/dw_salaan.db")
cur  = conn.cursor()

cur.executescript("""
    CREATE TABLE IF NOT EXISTS fact_salaire (
        sk_salaire       INTEGER PRIMARY KEY AUTOINCREMENT,
        sk_region        INTEGER NOT NULL,
        sk_pcs           INTEGER NOT NULL,
        id_salarie       TEXT,
        SEXE             TEXT,
        AGE              TEXT,
        DIPLOME          TEXT,
        REVENU_num       REAL,
        VOLCOT_num       REAL,
        RATIO_SMIC       REAL,
        TRANCHE_REVENU   TEXT,
        IS_BAS_REVENU    INTEGER,
        IS_HAUTS_REVENUS INTEGER,
        loaded_at        TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS dim_pcs (
        sk_pcs      INTEGER PRIMARY KEY AUTOINCREMENT,
        code_pcs    TEXT NOT NULL UNIQUE,
        libelle_pcs TEXT
    );
    CREATE TABLE IF NOT EXISTS dim_region (
        sk_region   INTEGER PRIMARY KEY AUTOINCREMENT,
        code_reg    TEXT NOT NULL UNIQUE,
        libelle_reg TEXT
    );
    CREATE TABLE IF NOT EXISTS dim_region_mapping (
        sk_region   INTEGER NOT NULL,
        natural_key TEXT NOT NULL,
        src_system  TEXT NOT NULL DEFAULT 'SALAAN',
        UNIQUE(natural_key, src_system)
    );
    CREATE TABLE IF NOT EXISTS dim_pcs_mapping (
        sk_pcs      INTEGER NOT NULL,
        natural_key TEXT NOT NULL,
        src_system  TEXT NOT NULL DEFAULT 'SALAAN',
        UNIQUE(natural_key, src_system)
    );
    CREATE TABLE IF NOT EXISTS fact_salaire_staging (
        id_salarie       TEXT UNIQUE,
        REG              TEXT,
        PCS              TEXT,
        SEXE             TEXT,
        AGE              TEXT,
        DIPLOME          TEXT,
        REVENU_num       TEXT,
        SALETP_impute    TEXT,
        VOLCOT_num       TEXT,
        RATIO_SMIC       TEXT,
        TRANCHE_REVENU   TEXT,
        IS_BAS_REVENU    TEXT,
        IS_HAUTS_REVENUS TEXT,
        updated_at       TEXT
    );
    CREATE TABLE IF NOT EXISTS fact_salaire_today (
        sk_region   INTEGER NOT NULL,
        sk_pcs      INTEGER NOT NULL,
        id_salarie  TEXT,
        REVENU_num  REAL,
        VOLCOT_num  REAL,
        RATIO_SMIC  REAL,
        loaded_at   TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS etl_rejets (
        rejet_id    INTEGER PRIMARY KEY AUTOINCREMENT,
        pipeline    TEXT,
        run_date    TEXT DEFAULT (datetime('now')),
        natural_key TEXT,
        raison      TEXT
    );
    CREATE TABLE IF NOT EXISTS etl_audit_log (
        log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
        pipeline_name   TEXT NOT NULL,
        run_id          TEXT NOT NULL,
        run_date        TEXT DEFAULT (datetime('now')),
        step_name       TEXT NOT NULL,
        rows_extracted  INTEGER DEFAULT 0,
        rows_inserted   INTEGER DEFAULT 0,
        rows_rejected   INTEGER DEFAULT 0,
        duration_sec    REAL    DEFAULT 0,
        status          TEXT    DEFAULT 'RUNNING',
        watermark_from  TEXT,
        watermark_to    TEXT
    );
    CREATE TABLE IF NOT EXISTS etl_watermarks (
        pipeline_name TEXT PRIMARY KEY,
        watermark_col TEXT,
        watermark_val TEXT,
        updated_at    TEXT DEFAULT (datetime('now'))
    );
""")

# Dimensions
regions = [
    (1,'11','Ile-de-France'),
    (2,'24','Centre-Val de Loire'),
    (3,'27','Bourgogne-Fr.-Comte'),
    (4,'28','Normandie'),
    (5,'32','Hauts-de-France'),
    (6,'44','Grand Est'),
    (7,'52','Pays de la Loire'),
    (8,'53','Bretagne'),
    (9,'75','Nouvelle-Aquitaine'),
    (10,'76','Occitanie'),
    (11,'84','Auvergne-Rh.-Alpes'),
    (12,'93','PACA'),
]
for sk, code, lib in regions:
    cur.execute("INSERT OR IGNORE INTO dim_region VALUES (?,?,?)", (sk, code, lib))
    cur.execute("INSERT OR IGNORE INTO dim_region_mapping (sk_region, natural_key) VALUES (?,?)", (sk, code))

pcs = [
    (1,'3','Cadres et professions intellectuelles sup.'),
    (2,'4','Professions intermediaires'),
    (3,'5','Employes'),
    (4,'6','Ouvriers'),
]
for sk, code, lib in pcs:
    cur.execute("INSERT OR IGNORE INTO dim_pcs VALUES (?,?,?)", (sk, code, lib))
    cur.execute("INSERT OR IGNORE INTO dim_pcs_mapping (sk_pcs, natural_key) VALUES (?,?)", (sk, code))

cur.execute("""INSERT OR IGNORE INTO etl_watermarks (pipeline_name, watermark_col, watermark_val)
               VALUES ('salaan_delta','updated_at','2022-01-01 00:00:00')""")
conn.commit()
conn.close()
print("dw_salaan.db initialisée (12 régions, 4 PCS).")