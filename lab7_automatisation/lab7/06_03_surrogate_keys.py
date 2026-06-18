import sqlite3, pandas as pd
from datetime import datetime

DB  = "data/dw_salaan.db"
RUN = datetime.now().strftime("%Y%m%d%H%M%S")

# Chargement et concaténation
enrich = pd.read_csv("data/salaan_enrich.csv", dtype=str, low_memory=False)
delta  = pd.read_csv("data/salaan_delta.csv",  sep=";", dtype=str)
df     = pd.concat([enrich, delta], ignore_index=True)

for col in ["REVENU_num","VOLCOT_num","RATIO_SMIC"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Mapping tables
conn       = sqlite3.connect(DB)
map_region = pd.read_sql("SELECT natural_key, sk_region FROM dim_region_mapping", conn)
map_pcs    = pd.read_sql("SELECT natural_key, sk_pcs FROM dim_pcs_mapping", conn)

# Résolution des SKs
df = pd.merge(df, map_region, left_on="REG", right_on="natural_key", how="left")
df = pd.merge(df, map_pcs,    left_on="PCS", right_on="natural_key", how="left",
              suffixes=("","_pcs"))

# Séparation ok / rejets
ok      = df[df["sk_region"].notna() & df["sk_pcs"].notna()].copy()
rejetes = df[df["sk_region"].isna()  | df["sk_pcs"].isna()].copy()
print(f"[SK] OK: {len(ok)}, Rejets: {len(rejetes)}")

# Insertion dans fact_salaire
ok["sk_region"] = ok["sk_region"].astype(int)
ok["sk_pcs"]    = ok["sk_pcs"].astype(int)

rows_ok = ok[["sk_region","sk_pcs","id_salarie","SEXE","AGE","DIPLOME",
              "REVENU_num","VOLCOT_num","RATIO_SMIC",
              "TRANCHE_REVENU","IS_BAS_REVENU","IS_HAUTS_REVENUS"]].values.tolist()
conn.executemany("""INSERT OR IGNORE INTO fact_salaire
    (sk_region,sk_pcs,id_salarie,SEXE,AGE,DIPLOME,
     REVENU_num,VOLCOT_num,RATIO_SMIC,
     TRANCHE_REVENU,IS_BAS_REVENU,IS_HAUTS_REVENUS)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", rows_ok)

# Insertion des rejets dans etl_rejets
if len(rejetes) > 0:
    rows_rej = []
    for _, row in rejetes.iterrows():
        raison = "REG inconnue" if pd.isna(row.get("sk_region")) else "PCS inconnue"
        rows_rej.append((f"06_03_{RUN}", str(row.get("id_salarie","")), raison))
    conn.executemany(
        "INSERT INTO etl_rejets (pipeline, natural_key, raison) VALUES (?,?,?)",
        rows_rej
    )

conn.commit()
n_fact = conn.execute("SELECT COUNT(*) FROM fact_salaire").fetchone()[0]
n_rej  = conn.execute("SELECT COUNT(*) FROM etl_rejets").fetchone()[0]
print(f"[SK] fact_salaire={n_fact} lignes, etl_rejets={n_rej} lignes")

print("\nDetail des rejets :")
rejets_db = pd.read_sql("SELECT * FROM etl_rejets", conn)
print(rejets_db.to_string(index=False))
conn.close()
print("Ex3 OK")

print("""
 QUESTION 1 :
- REG=99 n'existe pas dans dim_region_mapping qui ne contient
  que les 12 régions metropolitaines (codes 11 a 93).
- sk_region est NaN apres le merge left -> rejet.

""")

print("""
 QUESTION 2 :
- INSERT OR IGNORE : si la cle existe deja, on ignore silencieusement.
  La ligne existante n'est PAS modifiee.
  Idéal pour fact_salaire : on ne veut pas ecraser les faits historiques.

- INSERT OR REPLACE : si la cle existe, on supprime et reinsere.
  La SK AUTOINCREMENT augmente a chaque remplacement.
  Idéal pour la staging ou les dimensions (mise a jour souhaitee).
""")

print("""
 QUESTION 3 : 
- REG est un texte de longueur variable -> jointures lentes sur texte.
- sk_region est un entier -> jointures ultra-rapides.
""")

print("""
QUESTION 4 : 
- Standard professionnel : alerte si taux de rejet > 0.1%
- Pour 96 501 lignes : alerte si plus de ~96 rejets.
- Dans notre cas : 1 rejet sur 96506 lignes = 0.001% -> OK.
- En production : envoyer un email/Slack si taux depasse le seuil,
  bloquer le pipeline si taux > 1% (donnees trop degradees).
""")