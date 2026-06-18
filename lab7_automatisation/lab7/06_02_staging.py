import sqlite3, pandas as pd

DB = "data/dw_salaan.db"

COLS_STAGING = ["id_salarie","REG","PCS","SEXE","AGE","DIPLOME",
                "REVENU_num","VOLCOT_num","RATIO_SMIC",
                "TRANCHE_REVENU","IS_BAS_REVENU","IS_HAUTS_REVENUS"]

# Chargement
enrich = pd.read_csv("data/salaan_enrich.csv", dtype=str, low_memory=False)
conn   = sqlite3.connect(DB)

# -- Phase 1 : chargement bulk vers la staging --
conn.execute("DELETE FROM fact_salaire_staging")
conn.commit()

cols_present = [c for c in COLS_STAGING if c in enrich.columns]
enrich_stg   = enrich[cols_present]
enrich_stg.to_sql("fact_salaire_staging", conn,
                  if_exists="append", index=False, chunksize=1000)
conn.commit()
print(f"[Staging] {len(enrich_stg)} lignes chargees.")

# -- Phase 2 : validation qualité --
staging = pd.read_sql("SELECT * FROM fact_salaire_staging", conn)
staging["REVENU_num"] = pd.to_numeric(staging["REVENU_num"], errors="coerce")
staging["VOLCOT_num"] = pd.to_numeric(staging["VOLCOT_num"], errors="coerce")

mask_valid = (
    staging["REVENU_num"].notna() & (staging["REVENU_num"] > 0) &
    staging["VOLCOT_num"].notna() &
    (staging["VOLCOT_num"] > 0) & (staging["VOLCOT_num"] <= 360) &
    staging["REG"].notna()
)
valid   = staging[mask_valid]
rejetes = staging[~mask_valid].copy()

print(f"[Staging] Valides : {len(valid)}, Rejets : {len(rejetes)}")

# -- Phase 3 : transfert vers la table cible validée --
valid.to_sql("fact_salaire_staging_valid", conn,
             if_exists="replace", index=False)
conn.commit()
conn.close()
print("Ex2 OK")

print("""
 QUESTION 1 : 
- executemany naif envoie toutes les lignes en une seule transaction
  -> si ca plante a mi-chemin, rien n'est inséré (tout ou rien).
- to_sql(chunksize=1000) divise en batches de 1000 lignes :
  * Chaque batch est une transaction independante
  * Moins de memoire utilisee (pas tout en RAM d'un coup)
  * Meilleure gestion des erreurs (on sait quel batch a echoue)
  * Pour 96 501 lignes : ~97 transactions de 1000 lignes
""")

print("""
 QUESTION 2 : 
- La source (CSV) est une zone de confiance partielle :
  on ne peut pas la modifier en cas d'erreur.
- La staging est sous notre controle : on peut tronquer,
  rejouer, corriger sans impacter la source ni la cible DW.
- Isolation : un probleme de qualite en staging n'affecte pas
  la table de faits fact_salaire (deja validee).
- Rollback simple : DELETE FROM fact_salaire_staging et on repart.
""")

print("""
 QUESTION 3 :
- Les donnees du Lab 3 (salaan_clean.csv) ont VOLCOT_num entre 0 et 1
  et REVENU_num > 0 -> tres peu de rejets attendus (~0%).
- Mais VOLCOT dans notre fichier est en jours (1-360), pas en EQTP.
- Apres normalisation (VOLCOT/360), certaines valeurs peuvent
  sortir de ]0;1] si VOLCOT = 0 -> quelques rejets possibles.
- Estimation : moins de 5% de rejets sur donnees Lab 3 enrichies.
""")

print("""
 QUESTION 4 : 
- Strategie 1 : ne pas committer tant que la validation n'est pas
  complete -> conn.commit() uniquement apres validation OK.
  Si exception : conn.rollback() annule tout.

- Strategie 2 : staging en deux tables :
  * fact_salaire_staging (brut, toujours intact)
  * fact_salaire_staging_valid (valide, recree a chaque run)
  -> Si validation echoue, fact_salaire_staging reste intact
  pour rejouer.

- Strategie 3 : transaction explicite avec try/except :
  try: conn.commit() except: conn.rollback()
""")