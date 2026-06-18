import sqlite3
import pandas as pd
from datetime import date

DB    = "data/dim_region.db"
MAJ   = pd.read_csv("data/regions_maj.csv", dtype=str)
TODAY = str(date.today())

# ============================================================
# SCD TYPE 1 : Ecrasement
# ============================================================
def scd_type1(updates: pd.DataFrame):
    conn = sqlite3.connect(DB)
    cur  = conn.cursor()
    for _, row in updates.iterrows():
        cur.execute("""
            UPDATE dim_region
            SET pib_par_hab = ?, taux_chomage = ?
            WHERE code_insee = ?
        """, (row['pib_par_hab'], row['taux_chomage'], row['code_insee']))
    conn.commit()
    res = cur.execute(
        "SELECT code_insee, pib_par_hab, taux_chomage FROM dim_region"
    ).fetchall()
    print("[SCD1] Etat après écrasement :")
    for r in res:
        print(" ", r)
    conn.close()

# ============================================================
# SCD TYPE 2 : Versionnage
# ============================================================
def scd_type2(updates: pd.DataFrame):
    conn = sqlite3.connect(DB)
    cur  = conn.cursor()
    for col, default in [("date_debut", "2000-01-01"),
                         ("date_fin",   "9999-12-31")]:
        try:
            cur.execute(
                f"ALTER TABLE dim_region ADD COLUMN {col} TEXT DEFAULT '{default}'"
            )
        except Exception:
            pass
    conn.commit()

    for _, row in updates.iterrows():
        existing = cur.execute("""
            SELECT pib_par_hab FROM dim_region
            WHERE code_insee = ? AND is_current = 1
        """, (row['code_insee'],)).fetchone()

        if existing and str(existing[0]) != str(row['pib_par_hab']):
            cur.execute("""
                UPDATE dim_region
                SET is_current = 0, date_fin = ?
                WHERE code_insee = ? AND is_current = 1
            """, (TODAY, row['code_insee']))
            cur.execute("""
                INSERT INTO dim_region
                (code_insee, libelle, pib_par_hab, taux_chomage,
                 is_current, date_debut, date_fin)
                SELECT ?, libelle, ?, ?, 1, ?, '9999-12-31'
                FROM dim_region WHERE code_insee = ?
                AND is_current = 0
                ORDER BY date_fin DESC LIMIT 1
            """, (row['code_insee'], row['pib_par_hab'],
                  row['taux_chomage'], TODAY, row['code_insee']))
    conn.commit()

    res = cur.execute("""
        SELECT code_insee, pib_par_hab, is_current, date_debut, date_fin
        FROM dim_region ORDER BY code_insee, date_debut
    """).fetchall()
    print("[SCD2] Versions :")
    for r in res:
        print(" ", r)
    conn.close()


# SCD TYPE 3 : Conservation valeur précédente

def scd_type3(updates: pd.DataFrame):
    conn = sqlite3.connect(DB)
    cur  = conn.cursor()
    try:
        cur.execute(
            "ALTER TABLE dim_region ADD COLUMN prev_pib INTEGER DEFAULT NULL"
        )
        conn.commit()
    except Exception:
        pass

    for _, row in updates.iterrows():
        existing = cur.execute("""
            SELECT pib_par_hab FROM dim_region
            WHERE code_insee = ? AND is_current = 1
        """, (row['code_insee'],)).fetchone()

        if existing:
            cur.execute("""
                UPDATE dim_region
                SET prev_pib = pib_par_hab, pib_par_hab = ?
                WHERE code_insee = ? AND is_current = 1
            """, (row['pib_par_hab'], row['code_insee']))
    conn.commit()

    res = cur.execute("""
        SELECT code_insee, pib_par_hab, prev_pib
        FROM dim_region WHERE is_current = 1
    """).fetchall()
    print("[SCD3] PIB actuel / précédent :")
    for r in res:
        print(" ", r)
    conn.close()

# -- Exécution séquentielle --
print("=== SCD Type 1 ===")
scd_type1(MAJ)
print("\n=== SCD Type 2 ===")
scd_type2(MAJ)
print("\n=== SCD Type 3 ===")
scd_type3(MAJ)
print("\nEx5 OK")


# REPONSES AUX QUESTIONS

print("""
QUESTION 1 : 
- Avant SCD2 : 1 version (is_current=1, pib=27000)
- Après SCD2 : 2 versions :
  * Ancienne : is_current=0, date_fin=TODAY, pib=27000
  * Nouvelle : is_current=1, date_debut=TODAY, pib=28500
- Total : 2 versions pour la région '32' (Hauts-de-France).
""")

print("""
 QUESTION 2 : 
- SCD Type 1 : écrasement direct.
- Justification : une faute de frappe est une ERREUR, pas un
  changement légitime. On ne veut pas garder d'historique de
  l'erreur dans la base -> on écrase directement.
- Exemple : 'Ile-de-Fance' -> 'Ile-de-France' : on corrige
  sans créer une nouvelle version car la version incorrecte
  n'a aucune valeur analytique.
""")

print("""
 QUESTION 3 :
- Chaque changement crée une nouvelle ligne -> la table grossit
  sans limite si la dimension change fréquemment.
-.
- Risques :
  * Performance dégradée des jointures (plus de lignes à filtrer)
  * Coût de stockage croissant
  * Complexité des requêtes (toujours filtrer is_current=1)
- Solution : partitionner la table par is_current ou archiver
  les vieilles versions après N ans.
""")

print("""
 QUESTION 4 :
- SCD Type 3 ne conserve que LA VALEUR PRÉCÉDENTE (prev_pib).
- Si le PIB change 3 fois : PIB1 -> PIB2 -> PIB3 :
  * Après changement 1 : pib=PIB2, prev_pib=PIB1 
  * Après changement 2 : pib=PIB3, prev_pib=PIB2  PIB1 PERDU
  * La valeur originale PIB1 est définitivement perdue.
- SCD Type 3 ne permet de comparer que N vs N-1.
- Pour plus d'historique, utiliser SCD Type 2.
""")