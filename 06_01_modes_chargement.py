import sqlite3, pandas as pd

DB = "data/dw_salaan.db"

COLS_STAGING = ["id_salarie","REG","PCS","SEXE","AGE","DIPLOME",
                "REVENU_num","VOLCOT_num","RATIO_SMIC",
                "TRANCHE_REVENU","IS_BAS_REVENU","IS_HAUTS_REVENUS"]

def full_load(df: pd.DataFrame):
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM fact_salaire_staging")
    cols_present = [c for c in COLS_STAGING if c in df.columns]
    rows         = df[cols_present].astype(str).values.tolist()
    placeholders = ",".join(["?"] * len(cols_present))
    cols_str     = ",".join(cols_present)
    conn.executemany(
        f"INSERT OR IGNORE INTO fact_salaire_staging ({cols_str}) VALUES ({placeholders})",
        rows
    )
    conn.commit()
    conn.close()
    print(f"[Full Load] {len(rows)} lignes chargees dans fact_salaire_staging.")

def delta_load(delta: pd.DataFrame, watermark: str):
    delta["updated_at"] = pd.to_datetime(delta["updated_at"], errors="coerce")
    wm       = pd.to_datetime(watermark)
    new_rows = delta[delta["updated_at"] > wm]
    conn     = sqlite3.connect(DB)
    cols_present = [c for c in COLS_STAGING if c in new_rows.columns]
    rows         = new_rows[cols_present + ["updated_at"]].astype(str).values.tolist()
    placeholders = ",".join(["?"] * (len(cols_present) + 1))
    cols_str     = ",".join(cols_present + ["updated_at"])
    conn.executemany(
        f"INSERT OR IGNORE INTO fact_salaire_staging ({cols_str}) VALUES ({placeholders})",
        rows
    )
    conn.commit()
    conn.close()
    print(f"[Delta Load] watermark={watermark} -> {len(rows)} lignes.")

def upsert_load(delta: pd.DataFrame):
    conn         = sqlite3.connect(DB)
    cols_present = [c for c in COLS_STAGING if c in delta.columns]
    rows         = delta[cols_present].astype(str).values.tolist()
    placeholders = ",".join(["?"] * len(cols_present))
    cols_str     = ",".join(cols_present)
    conn.executemany(
        f"INSERT OR REPLACE INTO fact_salaire_staging ({cols_str}) VALUES ({placeholders})",
        rows
    )
    conn.commit()
    cnt = conn.execute("SELECT COUNT(*) FROM fact_salaire_staging").fetchone()
    print(f"[Upsert] staging contient {cnt[0]} lignes.")
    conn.close()

# -- Execution --
enrich = pd.read_csv("data/salaan_enrich.csv", dtype=str, low_memory=False)
delta  = pd.read_csv("data/salaan_delta.csv",  sep=";", dtype=str)

full_load(enrich)
delta_load(delta, watermark="2022-01-01 00:00:00")
upsert_load(delta)
upsert_load(delta)
print("Ex1 OK")

print("""
 QUESTION 1 : 
- Sans DELETE FROM, chaque execution du Full Load ajouterait les
  lignes aux existantes -> doublons et donnees obsoletes.
- DELETE FROM vide la table avant de recharger -> on garantit
  que la staging reflete exactement l'etat actuel de la source.
""")

print("""
 QUESTION 2 : 
- Si le pipeline plante apres l'insertion mais avant la mise a jour
  du watermark, au prochain run les memes lignes seront rechargees.
- Resultat : DOUBLONS dans la table cible si INSERT au lieu de
  INSERT OR REPLACE.
- Regle d'or : mettre a jour le watermark APRES le commit reussi.
""")

print("""
 QUESTION 3 : 
- INSERT OR REPLACE : si la cle existe deja (id_salarie UNIQUE),
  l'ancienne ligne est supprimee et la nouvelle est inseree.
- Peu importe combien de fois on execute l'upsert,
  le resultat final est toujours le meme (meme nombre de lignes).
""")

print("""
 QUESTION 4 : 
- Full Load : chargement initial ou recalcul complet.
  Ex : re-charger toutes les donnees 2022 apres une correction INSEE.
- Delta Load : nouveaux salaries depuis la derniere extraction.
  Ex : charger uniquement les CDI signes apres le 1er decembre 2022.
- Upsert : mise a jour de salaires existants + nouveaux salaries.
  Ex : un salarie change de region -> mise a jour sans doublon.
""")