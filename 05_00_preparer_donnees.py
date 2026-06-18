import pandas as pd
import sqlite3
import os

os.makedirs('data',   exist_ok=True)
os.makedirs('output', exist_ok=True)

# --- Vérification et adaptation des colonnes ---
df = pd.read_csv('data/salaan_clean.csv', dtype=str, low_memory=False)
print(f"Colonnes disponibles : {list(df.columns)}")

# Renommage pour compatibilité Lab 5
rename_map = {}
if 'DIPLOME_impute' in df.columns and 'DIPLOME' not in df.columns:
    rename_map['DIPLOME_impute'] = 'DIPLOME'
if rename_map:
    df = df.rename(columns=rename_map)

# TPPRED absent -> on crée une colonne fictive basée sur VOLCOT_num
if 'TPPRED' not in df.columns:
    df['VOLCOT_num_tmp'] = pd.to_numeric(df.get('VOLCOT_num', df.get('VOLCOT', 0)), errors='coerce')
    df['TPPRED'] = df['VOLCOT_num_tmp'].apply(lambda x: 'C' if pd.notna(x) and x >= 0.9 else 'P')
    df = df.drop(columns=['VOLCOT_num_tmp'])
    print("TPPRED créé depuis VOLCOT_num")

# PCS : on garde le premier chiffre pour avoir 3,4,5,6
if 'PCS' in df.columns:
    df['PCS'] = df['PCS'].astype(str).str[0]

# SECT : dans notre fichier O=privé, A=public -> on mappe vers 1 et 2
if 'SECT' in df.columns:
    df['SECT'] = df['SECT'].map({'O': '1', 'A': '2', 'X': '2'}).fillna('1')

# Sauvegarde du fichier adapté
df.to_csv('data/salaan_clean.csv', index=False)
print(f"salaan_clean.csv adapté : {len(df):,} lignes")

# Vérification colonnes attendues
COLS_ATTENDUES = ['SEXE','AGE','PCS','REVENU_num','SALETP_impute',
                  'VOLCOT_num','DIPLOME','TPPRED','SECT','REG']
manquantes = [c for c in COLS_ATTENDUES if c not in df.columns]
if manquantes:
    print(f"  Colonnes encore manquantes : {manquantes}")
else:
    print(" Toutes les colonnes attendues sont présentes")

# --- Référentiel seuils salariaux ---
ref_seuils = pd.DataFrame([
    {'code_insee':'11','seuil_bas':18000,'seuil_hauts':55000},
    {'code_insee':'24','seuil_bas':16000,'seuil_hauts':42000},
    {'code_insee':'27','seuil_bas':15500,'seuil_hauts':40000},
    {'code_insee':'28','seuil_bas':16000,'seuil_hauts':41000},
    {'code_insee':'32','seuil_bas':15500,'seuil_hauts':40000},
    {'code_insee':'44','seuil_bas':16500,'seuil_hauts':43000},
    {'code_insee':'52','seuil_bas':16000,'seuil_hauts':41000},
    {'code_insee':'53','seuil_bas':16000,'seuil_hauts':41000},
    {'code_insee':'75','seuil_bas':17000,'seuil_hauts':50000},
    {'code_insee':'76','seuil_bas':16500,'seuil_hauts':42000},
    {'code_insee':'84','seuil_bas':17000,'seuil_hauts':45000},
    {'code_insee':'93','seuil_bas':16500,'seuil_hauts':44000},
])
ref_seuils.to_csv('data/ref_seuils.csv', index=False)
print("ref_seuils.csv créé")

# --- dim_region SQLite ---
conn = sqlite3.connect('data/dim_region.db')
cur  = conn.cursor()
cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_region (
        code_insee   TEXT PRIMARY KEY,
        libelle      TEXT,
        pib_par_hab  INTEGER,
        taux_chomage REAL,
        is_current   INTEGER DEFAULT 1
    )""")
regions = [
    ('11','Ile-de-France',       53000, 7.2),
    ('24','Centre-Val de Loire', 31000, 7.8),
    ('27','Bourgogne-Fr.-Comte', 29000, 8.1),
    ('28','Normandie',           31000, 8.5),
    ('32','Hauts-de-France',     27000,11.2),
    ('44','Grand Est',           30000, 8.8),
    ('52','Pays de la Loire',    32000, 7.0),
    ('53','Bretagne',            31000, 7.3),
    ('75','Nouvelle-Aquitaine',  32000, 7.9),
    ('76','Occitanie',           30000, 9.5),
    ('84','Auvergne-Rh.-Alpes',  35000, 7.6),
    ('93','PACA',                33000, 9.8),
]
cur.executemany(
    "INSERT OR IGNORE INTO dim_region VALUES (?,?,?,?,1)", regions)
conn.commit()
conn.close()
print("dim_region.db initialisée (12 régions)")

# --- Fichier mise à jour SCD ---
maj = pd.DataFrame([
    {'code_insee':'32','pib_par_hab':28500,'taux_chomage':10.8},
    {'code_insee':'76','pib_par_hab':31000,'taux_chomage':9.1},
])
maj.to_csv('data/regions_maj.csv', index=False)
print("regions_maj.csv créé")