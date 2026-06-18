import sqlite3, pandas as pd, time
from datetime import datetime

DB  = "data/dw_salaan.db"
RUN = datetime.now().strftime("%Y%m%d%H%M%S")
t0  = time.time()

conn = sqlite3.connect(DB)

# -- Etape 1 : lire le watermark courant --
row = conn.execute(
    "SELECT watermark_val FROM etl_watermarks WHERE pipeline_name = 'salaan_delta'"
).fetchone()
watermark_from = row[0] if row else "2022-01-01 00:00:00"
print(f"[Watermark] from = {watermark_from}")

# -- Etape 2 : enregistrer debut dans l'audit log --
conn.execute("""INSERT INTO etl_audit_log
    (pipeline_name, run_id, step_name, watermark_from, status)
    VALUES (?,?,?,?,'RUNNING')""",
    ("salaan_delta", RUN, "delta_load_fact_salaire", watermark_from))
conn.commit()
log_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

# -- Etape 3 : Delta Load filtre par watermark --
delta = pd.read_csv("data/salaan_delta.csv", sep=";", dtype=str)
delta["updated_at"] = pd.to_datetime(delta["updated_at"])
wm_dt    = pd.to_datetime(watermark_from)
new_rows = delta[delta["updated_at"] > wm_dt].copy()
print(f"[Delta] {len(new_rows)} nouvelles lignes apres filtre watermark")

# Mapping et SKs
map_region = pd.read_sql("SELECT natural_key, sk_region FROM dim_region_mapping", conn)
map_pcs    = pd.read_sql("SELECT natural_key, sk_pcs FROM dim_pcs_mapping", conn)

for col in ["REVENU_num","VOLCOT_num","RATIO_SMIC"]:
    new_rows[col] = pd.to_numeric(new_rows[col], errors="coerce")

new_rows = pd.merge(new_rows, map_region, left_on="REG", right_on="natural_key", how="left")
new_rows = pd.merge(new_rows, map_pcs,    left_on="PCS", right_on="natural_key", how="left",
                    suffixes=("","_pcs"))

ok      = new_rows[new_rows["sk_region"].notna() & new_rows["sk_pcs"].notna()].copy()
rejetes = new_rows[new_rows["sk_region"].isna()  | new_rows["sk_pcs"].isna()]

if len(ok) > 0:
    ok["sk_region"] = ok["sk_region"].astype(int)
    ok["sk_pcs"]    = ok["sk_pcs"].astype(int)
    conn.executemany("""INSERT OR IGNORE INTO fact_salaire
        (sk_region,sk_pcs,id_salarie,REVENU_num,VOLCOT_num,RATIO_SMIC,
         TRANCHE_REVENU,IS_BAS_REVENU,IS_HAUTS_REVENUS)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        ok[["sk_region","sk_pcs","id_salarie","REVENU_num","VOLCOT_num","RATIO_SMIC",
            "TRANCHE_REVENU","IS_BAS_REVENU","IS_HAUTS_REVENUS"]].values.tolist())

conn.commit()
watermark_to = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# -- Etape 4 : MAJ watermark et cloture audit log --
conn.execute("""UPDATE etl_watermarks
    SET watermark_val = ?, updated_at = ?
    WHERE pipeline_name = 'salaan_delta'""",
    (watermark_to, watermark_to))

conn.execute("""UPDATE etl_audit_log
    SET status='SUCCESS', rows_extracted=?, rows_inserted=?,
        rows_rejected=?, duration_sec=?, watermark_to=?
    WHERE log_id=?""",
    (len(new_rows), len(ok), len(rejetes),
     round(time.time()-t0, 2), watermark_to, log_id))
conn.commit()

# -- Verification --
audit = pd.read_sql(
    "SELECT * FROM etl_audit_log ORDER BY log_id DESC LIMIT 5", conn)
print(audit[["pipeline_name","rows_extracted","rows_inserted","duration_sec","status"]])
conn.close()
print("Ex5 OK -- Relancez le script : 0 nouvelle ligne (watermark avance)")

print("""
=== QUESTION 1 : Que se passe-t-il si on relance immediatement ? ===
- Le watermark a ete mis a jour a la date/heure courante.
- Au prochain run : delta["updated_at"] > watermark_to
- Toutes les lignes de salaan_delta.csv ont updated_at = 2022-12-01
  qui est ANTERIEUR au nouveau watermark -> 0 ligne filtree.
- rows_extracted = 0, rows_inserted = 0 -> run rapide et sans effet.
- C'est le comportement attendu : idempotence garantie.
""")

print("""
=== QUESTION 2 :
- Scenario de crash : pipeline plante apres insertion mais avant
  MAJ watermark -> au prochain run, les memes lignes sont rechargees.
  Avec INSERT OR IGNORE : pas de doublons -> comportement correct.

- Si on met a jour le watermark AVANT le commit :
  crash entre MAJ watermark et commit -> les lignes ne sont pas
  inserees MAIS le watermark est avance -> ces lignes sont perdues
  definitivement au prochain run (filtrees par le watermark).
  PERTE DE DONNEES irrecuperable.

- Regle absolue : watermark = derniere preuve d'insertion reussie.
""")

print("""
=== QUESTION 3 : 
- duration_sec : si la duree augmente progressivement d'un run
  a l'autre -> degradation des performances (table qui grossit,
  index manquant, ressources insuffisantes).
- rows_extracted vs rows_inserted : si rows_inserted << rows_extracted
  -> beaucoup de doublons ou de rejets -> probleme de qualite source.
- Comparaison entre runs successifs :
  SELECT run_date, rows_inserted, duration_sec FROM etl_audit_log
  ORDER BY log_id -> courbe de tendance manuelle.
""")

print("""
ques
""")