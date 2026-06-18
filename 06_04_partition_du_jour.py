import sqlite3, pandas as pd, os

DB = "data/dw_salaan.db"
os.makedirs("output", exist_ok=True)
conn = sqlite3.connect(DB)

# -- 4a : Chargement delta vers fact_salaire_today --
delta = pd.read_csv("data/salaan_delta.csv", sep=";", dtype=str)
for col in ["REVENU_num","VOLCOT_num","RATIO_SMIC"]:
    delta[col] = pd.to_numeric(delta[col], errors="coerce")

map_region = pd.read_sql("SELECT natural_key, sk_region FROM dim_region_mapping", conn)
map_pcs    = pd.read_sql("SELECT natural_key, sk_pcs FROM dim_pcs_mapping", conn)
delta = pd.merge(delta, map_region, left_on="REG", right_on="natural_key", how="left")
delta = pd.merge(delta, map_pcs,    left_on="PCS", right_on="natural_key", how="left",
                 suffixes=("","_pcs"))
ok = delta[delta["sk_region"].notna() & delta["sk_pcs"].notna()].copy()
ok["sk_region"] = ok["sk_region"].astype(int)
ok["sk_pcs"]    = ok["sk_pcs"].astype(int)

COLS_TODAY = ["sk_region","sk_pcs","id_salarie","REVENU_num","VOLCOT_num","RATIO_SMIC"]
ok[COLS_TODAY].to_sql("fact_salaire_today", conn, if_exists="append", index=False)
conn.commit()
print(f"[LoadToday] {len(ok)} lignes -> fact_salaire_today")

# -- 4b : Rapport UNION ALL --
rapport = pd.read_sql("""
    SELECT sk_region, sk_pcs, id_salarie, REVENU_num, VOLCOT_num,
           'history' AS source
    FROM fact_salaire
    UNION ALL
    SELECT sk_region, sk_pcs, id_salarie, REVENU_num, VOLCOT_num,
           'today' AS source
    FROM fact_salaire_today
    ORDER BY REVENU_num DESC
""", conn)
rapport.to_csv("output/rapport_temps_reel.csv", sep=";", index=False)
print(f"[Rapport] {len(rapport)} lignes combinees (history + today)")
print(rapport[["id_salarie","REVENU_num","source"]].head(10))

# -- 4c : Fusion nocturne --
today = pd.read_sql("SELECT * FROM fact_salaire_today", conn)
for _, row in today.iterrows():
    conn.execute("""
        INSERT OR IGNORE INTO fact_salaire
        (sk_region, sk_pcs, id_salarie, REVENU_num, VOLCOT_num, RATIO_SMIC)
        VALUES (?,?,?,?,?,?)
    """, (int(row["sk_region"]), int(row["sk_pcs"]), row.get("id_salarie"),
          row["REVENU_num"], row["VOLCOT_num"], row["RATIO_SMIC"]))

conn.execute("DELETE FROM fact_salaire_today")
conn.commit()

n_today = conn.execute("SELECT COUNT(*) FROM fact_salaire_today").fetchone()[0]
n_hist  = conn.execute("SELECT COUNT(*) FROM fact_salaire").fetchone()[0]
print(f"[NightlyMerge] fact_salaire={n_hist}, fact_salaire_today={n_today} (vide)")
conn.close()
print("Ex4 OK")

print("""
 QUESTION 1 : 
- Sans UNION ALL, les nouveaux salaries du jour sont invisibles
  jusqu'au batch nocturne -> reporting en retard de 24h.
- UNION ALL combine en temps reel l'historique et les donnees du jour
  -> les analystes voient les donnees immediatement.
- Cout : requete plus lente (deux tables scannees) mais acceptable
  car fact_salaire_today est petite (donnees du jour seulement).
""")

print("""
 QUESTION 2 : 
- Si on purge AVANT d'inserer dans fact_salaire et que le pipeline
  plante, les donnees du jour sont perdues definitivement.
- En purgeant APRES le commit reussi dans fact_salaire, on garantit
  que les donnees existent dans au moins une table a tout moment.
- Ordre correct : INSERT OR IGNORE -> commit -> DELETE -> commit.
""")

print("""
 QUESTION 3 : 
- Les lignes deja inserees dans fact_salaire le restent.
- Les lignes pas encore inserees restent dans fact_salaire_today.
- Au prochain run : INSERT OR IGNORE re-tente les insertions.
  Les lignes deja presentes sont ignorees (pas de doublons).
- fact_salaire_today n'est PAS purgee -> elle contient toujours
  les donnees non fusionnees -> UNION ALL reste coherent.
""")

print("""
 QUESTION 4 : 
- Utiliser une transaction SQLite explicite :
  conn.execute("BEGIN TRANSACTION")
  -> inserer toutes les lignes dans fact_salaire
  -> purger fact_salaire_today
  conn.execute("COMMIT")
  Si exception : conn.execute("ROLLBACK")
  -> soit tout est fait, soit rien -> atomique.

""")